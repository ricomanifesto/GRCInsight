#!/usr/bin/env node
/**
 * Zero-token preflight check for scheduled GRCInsight backup runs.
 *
 * For non-schedule events (repository_dispatch, workflow_dispatch), always
 * permits generation without network or git state lookups. For schedule runs,
 * checks the publication-admission state branch against SentryDigest's live
 * release descriptor so already-processed digests skip Python/LLM execution.
 * Any uncertainty (in-flight invocation, unavailable admission state, or
 * unreachable/invalid descriptor) fails open to allow normal admission.
 */

import fs from 'node:fs';
import { createRequire } from 'node:module';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const require = createRequire(import.meta.url);

const { createAdmission } = require('../publication/kit/admission');
const { readSiteConfig } = require('../publication/kit/config');
const proofKit = require('../publication/kit/proof');
const { LAYOUT, SHA256 } = require('../publication/kit/release');

const DEFAULT_TIMEOUT_MS = 15_000;
const KEY_STAGES = new Set(['admitted', 'invoked', 'completed', 'readmitted', 'abandoned']);

// Outcomes for which a digest needs no scheduled retry: a report was
// published for it, its evidence was already current, or a report was
// recovered for it. This is narrower than the admission lifecycle's
// conclusive outcomes, which also settle an invocation on `retained` and
// `not-published`; neither of those produced a report for the digest, so
// the scheduled backup must retry instead of skipping.
export const SKIPPABLE_OUTCOMES = new Set(['published', 'unchanged', 'recovered']);

async function fetchWithTimeout(url, timeoutMs = DEFAULT_TIMEOUT_MS) {
  if (typeof proofKit.defaultFetchUrl === 'function') {
    return proofKit.defaultFetchUrl(url);
  }
  const response = await fetch(url, {
    redirect: 'manual',
    signal: AbortSignal.timeout(timeoutMs),
  });
  return {
    status: response.status,
    headers: response.headers,
    body: Buffer.from(await response.arrayBuffer()),
  };
}

export function latestByKey(records) {
  const latest = new Map();
  for (const record of records) {
    if (
      record &&
      typeof record === 'object' &&
      typeof record.admission_key === 'string' &&
      typeof record.stage === 'string' &&
      KEY_STAGES.has(record.stage)
    ) {
      latest.set(record.admission_key, record);
    }
  }
  return latest;
}

export function parseDescriptorPayload(rawBytes) {
  let parsed;
  try {
    const text = Buffer.isBuffer(rawBytes) ? rawBytes.toString('utf8') : String(rawBytes ?? '');
    parsed = JSON.parse(text);
  } catch {
    return null;
  }
  if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) {
    return null;
  }
  if (parsed.site !== 'SentryDigest' || parsed.kind !== 'release') {
    return null;
  }
  const releaseKey = parsed.release_key;
  if (typeof releaseKey !== 'string' || !SHA256.test(releaseKey)) {
    return null;
  }
  const identity = parsed.content_identity;
  if (!identity || typeof identity !== 'object' || Array.isArray(identity)) {
    return null;
  }
  const digestContentDigest = identity.digest_content_digest;
  if (typeof digestContentDigest !== 'string' || !SHA256.test(digestContentDigest)) {
    return null;
  }
  return {
    release_key: releaseKey,
    digest_content_digest: digestContentDigest,
  };
}

export function parseArgs(argv) {
  const options = {
    eventName: '',
    repoRoot: '.',
    remote: 'origin',
    descriptorUrl: '',
    githubOutput: '',
    stepSummary: '',
    timeoutMs: DEFAULT_TIMEOUT_MS,
  };
  for (let index = 0; index < argv.length; index += 1) {
    const flag = argv[index];
    const value = argv[index + 1];
    if (!flag.startsWith('--') || value === undefined) {
      throw new Error(`Invalid CLI argument: ${flag}`);
    }
    index += 1;
    switch (flag) {
      case '--event-name':
        options.eventName = value;
        break;
      case '--repo-root':
        options.repoRoot = value;
        break;
      case '--remote':
        options.remote = value;
        break;
      case '--descriptor-url':
        options.descriptorUrl = value;
        break;
      case '--github-output':
        options.githubOutput = value;
        break;
      case '--step-summary':
        options.stepSummary = value;
        break;
      case '--timeout-ms': {
        const parsed = Number(value);
        if (!Number.isFinite(parsed) || parsed <= 0) {
          throw new Error(`Invalid --timeout-ms value: ${value}`);
        }
        options.timeoutMs = parsed;
        break;
      }
      default:
        throw new Error(`Unknown CLI flag: ${flag}`);
    }
  }
  return options;
}

export function formatStepSummary(result) {
  return [
    '## Scheduled backup preflight',
    '',
    '- Decision: Skipped generation (`should_run=false`, `0` model tokens spent)',
    `- Reason: \`${result.reason}\``,
    `- Checked (UTC): \`${result.checked_at}\``,
    `- SentryDigest \`release_key\`: \`${result.release_key}\``,
    `- SentryDigest \`digest_content_digest\`: \`${result.digest_content_digest}\``,
    `- Matching completed admission: \`${result.matched_admission_key}\` (\`${result.matched_outcome}\`)`,
    '',
  ].join('\n');
}

export function writePreflightOutputs(result, { githubOutput, stepSummary } = {}) {
  if (githubOutput) {
    const lines = [
      `should_run=${result.should_run ? 'true' : 'false'}`,
      `reason=${String(result.reason).replace(/[\r\n]+/g, ' ')}`,
    ];
    fs.appendFileSync(githubOutput, `${lines.join('\n')}\n`, 'utf8');
  }
  if (stepSummary && !result.should_run) {
    fs.appendFileSync(stepSummary, formatStepSummary(result), 'utf8');
  }
}

export async function evaluateSchedulePreflight({
  eventName,
  repoRoot = '.',
  remote = 'origin',
  descriptorUrl = '',
  timeoutMs = DEFAULT_TIMEOUT_MS,
  fetchUrl,
  admissionFactory = createAdmission,
  readConfig = readSiteConfig,
  gitEnv = process.env,
  now = () => new Date(),
}) {
  const checkedAt = now().toISOString();

  if (eventName !== 'schedule') {
    return {
      should_run: true,
      reason: 'event_requires_generation',
      event_name: eventName,
      checked_at: checkedAt,
    };
  }

  const effectiveFetch = fetchUrl ?? ((url) => fetchWithTimeout(url, timeoutMs));
  const resolvedRepoRoot = path.resolve(repoRoot);

  let config;
  let records;
  try {
    config = readConfig(resolvedRepoRoot);
    const admission = admissionFactory({
      repoRoot: resolvedRepoRoot,
      remote,
      config,
      consumer: config.site,
      fetchUrl: effectiveFetch,
      gitEnv,
    });
    const state = await admission.readState();
    records = Array.isArray(state?.records) ? state.records : [];
  } catch {
    return {
      should_run: true,
      reason: 'admission_state_unavailable',
      event_name: eventName,
      checked_at: checkedAt,
    };
  }

  const latest = latestByKey(records);
  for (const [key, record] of latest) {
    if (record.stage === 'invoked') {
      return {
        should_run: true,
        reason: 'unresolved_invocation_present',
        event_name: eventName,
        unresolved_key: key,
        checked_at: checkedAt,
      };
    }
  }

  const targetUrl =
    descriptorUrl || proofKit.urlFor(config.origins.SentryDigest.production, LAYOUT.descriptor);

  let descriptor = null;
  try {
    const response = await effectiveFetch(targetUrl);
    if (response && response.status === 200) {
      descriptor = parseDescriptorPayload(response.body);
    }
  } catch {
    descriptor = null;
  }

  if (!descriptor) {
    return {
      should_run: true,
      reason: 'digest_descriptor_unavailable',
      event_name: eventName,
      descriptor_url: targetUrl,
      checked_at: checkedAt,
    };
  }

  const lastCompleted = records.findLast(
    (record) =>
      record &&
      typeof record === 'object' &&
      record.stage === 'completed' &&
      typeof record.digest_content_digest === 'string' &&
      record.digest_content_digest.length > 0,
  );

  if (
    lastCompleted &&
    lastCompleted.digest_content_digest === descriptor.digest_content_digest &&
    typeof lastCompleted.outcome === 'string' &&
    SKIPPABLE_OUTCOMES.has(lastCompleted.outcome)
  ) {
    return {
      should_run: false,
      reason: 'digest_already_completed',
      event_name: eventName,
      checked_at: checkedAt,
      release_key: descriptor.release_key,
      digest_content_digest: descriptor.digest_content_digest,
      matched_admission_key: String(lastCompleted.admission_key || ''),
      matched_outcome: lastCompleted.outcome,
    };
  }

  return {
    should_run: true,
    reason: 'digest_unprocessed',
    event_name: eventName,
    checked_at: checkedAt,
    release_key: descriptor.release_key,
    digest_content_digest: descriptor.digest_content_digest,
  };
}

export async function main(argv = process.argv.slice(2), env = process.env) {
  const options = parseArgs(argv);
  const result = await evaluateSchedulePreflight({
    eventName: options.eventName,
    repoRoot: options.repoRoot,
    remote: options.remote,
    descriptorUrl: options.descriptorUrl,
    timeoutMs: options.timeoutMs,
    gitEnv: env,
  });

  const githubOutput = options.githubOutput || env.GITHUB_OUTPUT || '';
  const stepSummary = options.stepSummary || env.GITHUB_STEP_SUMMARY || '';
  writePreflightOutputs(result, { githubOutput, stepSummary });
  process.stdout.write(`${JSON.stringify(result)}\n`);
  return 0;
}

const isDirectExecution =
  typeof process.argv[1] === 'string' &&
  pathToFileURL(path.resolve(process.argv[1])).href === import.meta.url;

if (isDirectExecution) {
  main().then(
    (code) => {
      process.exitCode = code;
    },
    (error) => {
      process.stderr.write(
        `schedule preflight failed: ${error instanceof Error ? error.message : String(error)}\n`,
      );
      process.exitCode = 1;
    },
  );
}
