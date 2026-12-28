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

import dns from 'node:dns/promises';
import fs from 'node:fs';
import https from 'node:https';
import { createRequire } from 'node:module';
import net from 'node:net';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const require = createRequire(import.meta.url);

const { createAdmission } = require('../publication/kit/admission');
const { readSiteConfig } = require('../publication/kit/config');
const proofKit = require('../publication/kit/proof');
const { LAYOUT, SHA256 } = require('../publication/kit/release');

const DEFAULT_TIMEOUT_MS = 15_000;
export const MAX_DESCRIPTOR_BYTES = 256 * 1024;
const KEY_STAGES = new Set(['admitted', 'invoked', 'completed', 'readmitted', 'abandoned']);

// Outcomes for which a digest needs no scheduled retry: a report was
// published for it, its evidence was already current, or a report was
// recovered for it. This is narrower than the admission lifecycle's
// conclusive outcomes, which also settle an invocation on `retained` and
// `not-published`; neither of those produced a report for the digest, so
// the scheduled backup must retry instead of skipping.
export const SKIPPABLE_OUTCOMES = new Set(['published', 'unchanged', 'recovered']);

const IPV4_NON_GLOBAL_CIDRS = [
  [0x00000000, 8],
  [0x0a000000, 8],
  [0x64400000, 10],
  [0x7f000000, 8],
  [0xa9fe0000, 16],
  [0xac100000, 12],
  [0xc0000000, 24],
  [0xc0000200, 24],
  [0xc0586300, 24],
  [0xc0a80000, 16],
  [0xc6120000, 15],
  [0xc6336400, 24],
  [0xcb007100, 24],
  [0xe0000000, 4],
  [0xf0000000, 4],
];

function parseIpv4(address) {
  const parts = address.split('.');
  if (parts.length !== 4) return null;
  let value = 0;
  for (const part of parts) {
    if (!/^\d+$/.test(part)) return null;
    const octet = Number(part);
    if (octet < 0 || octet > 255) return null;
    value = ((value << 8) | octet) >>> 0;
  }
  return value;
}

function inIpv4Cidr(value, base, prefixLen) {
  const mask = prefixLen === 0 ? 0 : (~0 << (32 - prefixLen)) >>> 0;
  return (value & mask) === (base & mask);
}

function parseIpv6Groups(address) {
  if (address.includes('%')) return null;
  let normalized = address.toLowerCase();
  const lastColon = normalized.lastIndexOf(':');
  if (lastColon !== -1 && normalized.slice(lastColon + 1).includes('.')) {
    const ipv4 = parseIpv4(normalized.slice(lastColon + 1));
    if (ipv4 === null) return null;
    const high = ((ipv4 >>> 16) & 0xffff).toString(16);
    const low = (ipv4 & 0xffff).toString(16);
    normalized = `${normalized.slice(0, lastColon + 1)}${high}:${low}`;
  }
  const halves = normalized.split('::');
  if (halves.length > 2) return null;
  const left = halves[0] ? halves[0].split(':') : [];
  const right = halves.length === 2 && halves[1] ? halves[1].split(':') : [];
  const missing = 8 - (left.length + right.length);
  if ((halves.length === 1 && missing !== 0) || (halves.length === 2 && missing < 1)) {
    return null;
  }
  const groups = [...left, ...Array(Math.max(0, missing)).fill('0'), ...right];
  if (groups.length !== 8) return null;
  const values = [];
  for (const group of groups) {
    if (!/^[0-9a-f]{1,4}$/.test(group)) return null;
    values.push(parseInt(group, 16));
  }
  return values;
}

function isPublicIpv6Groups(g) {
  if ((g[0] & 0xe000) !== 0x2000) return false;
  if (g[0] === 0x2001 && (g[1] === 0x0000 || g[1] === 0x0db8)) return false;
  if (g[0] === 0x2001 && g[1] === 0x0002 && g[2] === 0x0000) return false;
  if (g[0] === 0x2001 && ((g[1] & 0xfff0) === 0x0010 || (g[1] & 0xfff0) === 0x0020)) {
    return false;
  }
  if (g[0] === 0x2002) return false;
  if (g[0] === 0x3fff && (g[1] & 0xf000) === 0x0000) return false;
  return true;
}

export function isPublicUnicastIp(address) {
  if (typeof address !== 'string' || !address || address.includes('%')) {
    return false;
  }
  const family = net.isIP(address);
  if (family === 4) {
    const value = parseIpv4(address);
    return (
      value !== null &&
      !IPV4_NON_GLOBAL_CIDRS.some(([base, prefix]) => inIpv4Cidr(value, base, prefix))
    );
  }
  if (family === 6) {
    const groups = parseIpv6Groups(address);
    return groups !== null && isPublicIpv6Groups(groups);
  }
  return false;
}

export function validatePublicHttpsUrl(rawUrl) {
  if (typeof rawUrl !== 'string' || !rawUrl || /[\u0000-\u001f\u007f]/.test(rawUrl)) {
    throw new Error('descriptor URL is malformed');
  }
  let parsed;
  try {
    parsed = new URL(rawUrl);
  } catch {
    throw new Error('descriptor URL is malformed');
  }
  if (parsed.protocol !== 'https:') {
    throw new Error('descriptor URL must use https');
  }
  if (parsed.username || parsed.password) {
    throw new Error('descriptor URL must not contain credentials');
  }
  if (parsed.port) {
    throw new Error('descriptor URL must use default https port');
  }
  const host = parsed.hostname.toLowerCase();
  if (
    !host ||
    host === 'localhost' ||
    host.endsWith('.localhost') ||
    net.isIP(host.replace(/^\[|\]$/g, '')) !== 0 ||
    !host.includes('.')
  ) {
    throw new Error('descriptor URL host must be a public domain name');
  }
  return parsed;
}

export async function defaultFetchUrl(
  rawUrl,
  {
    timeoutMs = DEFAULT_TIMEOUT_MS,
    maxBytes = MAX_DESCRIPTOR_BYTES,
    lookupAll = (host) => dns.lookup(host, { all: true, verbatim: true }),
    requestImpl = https.request,
  } = {},
) {
  const parsed = validatePublicHttpsUrl(rawUrl);
  const resolved = await lookupAll(parsed.hostname);
  if (!Array.isArray(resolved) || resolved.length === 0) {
    throw new Error('descriptor host resolution returned no addresses');
  }
  for (const entry of resolved) {
    if (!entry || !isPublicUnicastIp(entry.address)) {
      throw new Error('descriptor host resolved to a non-public address');
    }
  }
  const pinned = resolved[0];
  return new Promise((resolve, reject) => {
    let settled = false;
    const finish = (err, value) => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      if (err) reject(err);
      else resolve(value);
    };

    const req = requestImpl(
      {
        protocol: 'https:',
        hostname: parsed.hostname,
        port: 443,
        path: `${parsed.pathname}${parsed.search}`,
        method: 'GET',
        servername: parsed.hostname,
        agent: false,
        headers: {
          Host: parsed.hostname,
          Accept: 'application/json',
          'User-Agent': 'GRCInsight-Schedule-Preflight/1',
        },
        lookup: (_host, opts, cb) => {
          if (opts?.all) {
            cb(null, [{ address: pinned.address, family: pinned.family }]);
          } else {
            cb(null, pinned.address, pinned.family);
          }
        },
      },
      (res) => {
        const declaredLength = Number(res.headers?.['content-length']);
        if (Number.isFinite(declaredLength) && declaredLength > maxBytes) {
          req.destroy();
          finish(new Error('descriptor response exceeded size limit'));
          return;
        }
        const chunks = [];
        let total = 0;
        res.on('data', (chunk) => {
          const buf = Buffer.isBuffer(chunk) ? chunk : Buffer.from(chunk);
          total += buf.length;
          if (total > maxBytes) {
            req.destroy();
            finish(new Error('descriptor response exceeded size limit'));
            return;
          }
          chunks.push(buf);
        });
        res.on('end', () => {
          finish(null, {
            status: res.statusCode ?? 0,
            headers: res.headers ?? {},
            body: Buffer.concat(chunks),
          });
        });
        res.on('error', (err) => finish(err));
      },
    );

    const timer = setTimeout(() => {
      req.destroy();
      finish(new Error('descriptor fetch timed out'));
    }, timeoutMs);

    req.on('error', (err) => finish(err));
    req.end();
  });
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

  const effectiveFetch = fetchUrl ?? ((url) => defaultFetchUrl(url, { timeoutMs }));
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

export async function main(argv = process.argv.slice(2), env = process.env, overrides = {}) {
  const options = parseArgs(argv);
  const result = await evaluateSchedulePreflight({
    eventName: options.eventName,
    repoRoot: options.repoRoot,
    remote: options.remote,
    descriptorUrl: options.descriptorUrl,
    timeoutMs: options.timeoutMs,
    fetchUrl: overrides.fetchUrl,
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
