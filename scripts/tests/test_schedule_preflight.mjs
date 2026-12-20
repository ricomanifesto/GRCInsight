import assert from 'node:assert/strict';
import childProcess from 'node:child_process';
import fs from 'node:fs';
import http from 'node:http';
import { createRequire } from 'node:module';
import os from 'node:os';
import path from 'node:path';
import test from 'node:test';
import { fileURLToPath } from 'node:url';
import { promisify } from 'node:util';

const execFileAsync = promisify(childProcess.execFile);

import {
  evaluateSchedulePreflight,
  formatStepSummary,
  parseDescriptorPayload,
  writePreflightOutputs,
} from '../check_schedule_preflight.mjs';

const require = createRequire(import.meta.url);
const { createAdmission } = require('../../publication/kit/admission');
const { loadSiteConfig } = require('../../publication/kit/config');

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(__dirname, '..', '..');
const SCRIPT_PATH = path.join(REPO_ROOT, 'scripts', 'check_schedule_preflight.mjs');

const RELEASE_KEY = 'a'.repeat(64);
const DIGEST_A = '1'.repeat(64);
const DIGEST_B = '2'.repeat(64);
const FIXED_NOW = () => new Date('2026-12-06T13:00:05.000Z');

const GIT_ENV = {
  ...process.env,
  GIT_CONFIG_GLOBAL: '/dev/null',
  GIT_CONFIG_NOSYSTEM: '1',
  GIT_AUTHOR_NAME: 'Fixture',
  GIT_AUTHOR_EMAIL: 'fixture@example.invalid',
  GIT_COMMITTER_NAME: 'Fixture',
  GIT_COMMITTER_EMAIL: 'fixture@example.invalid',
};

function makeDescriptor({
  site = 'SentryDigest',
  kind = 'release',
  release_key = RELEASE_KEY,
  digest_content_digest = DIGEST_A,
} = {}) {
  return Buffer.from(
    JSON.stringify({
      schema_version: 1,
      site,
      kind,
      release_key,
      content_identity: {
        digest_content_digest,
      },
    }),
  );
}

function fakeConfig() {
  return {
    site: 'GRCInsight',
    origins: {
      SentryDigest: {
        production: 'https://sentrydigest.ricomanifesto.com/',
      },
    },
  };
}

function fakeAdmissionFactory(records) {
  return () => ({
    async readState() {
      return { tip: 'deadbeef', records };
    },
  });
}

function tempDir(t, prefix) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), prefix));
  t.after(() => fs.rmSync(dir, { recursive: true, force: true }));
  return dir;
}

function git(cwd, ...args) {
  const result = childProcess.spawnSync('git', args, {
    cwd,
    env: GIT_ENV,
    encoding: 'utf8',
  });
  assert.equal(result.status, 0, `git ${args.join(' ')} failed: ${result.stderr}`);
  return result.stdout.trim();
}

test('non-schedule events immediately allow generation without network or state calls', async () => {
  for (const eventName of ['repository_dispatch', 'workflow_dispatch']) {
    let fetchCalled = false;
    let stateCalled = false;
    const result = await evaluateSchedulePreflight({
      eventName,
      fetchUrl: async () => {
        fetchCalled = true;
        throw new Error('must not fetch');
      },
      admissionFactory: () => {
        stateCalled = true;
        throw new Error('must not read admission state');
      },
      readConfig: fakeConfig,
      now: FIXED_NOW,
    });
    assert.equal(fetchCalled, false);
    assert.equal(stateCalled, false);
    assert.equal(result.should_run, true);
    assert.equal(result.reason, 'event_requires_generation');
    assert.equal(result.event_name, eventName);
  }
});

test('schedule skips generation when live digest matches latest conclusive completed record', async (t) => {
  const dir = tempDir(t, 'preflight-skip-');
  const outputPath = path.join(dir, 'github-output.txt');
  const summaryPath = path.join(dir, 'step-summary.md');

  const records = [
    {
      stage: 'admitted',
      admission_key: 'digest:1111',
      digest_content_digest: DIGEST_A,
    },
    {
      stage: 'invoked',
      admission_key: 'digest:1111',
    },
    {
      stage: 'completed',
      admission_key: 'digest:1111',
      outcome: 'published',
      digest_content_digest: DIGEST_A,
    },
  ];

  const fetchedUrls = [];
  const result = await evaluateSchedulePreflight({
    eventName: 'schedule',
    fetchUrl: async (url) => {
      fetchedUrls.push(url);
      return { status: 200, body: makeDescriptor({ digest_content_digest: DIGEST_A }) };
    },
    admissionFactory: fakeAdmissionFactory(records),
    readConfig: fakeConfig,
    now: FIXED_NOW,
  });

  assert.deepEqual(fetchedUrls, [
    'https://sentrydigest.ricomanifesto.com/_release/descriptor.json',
  ]);
  assert.equal(result.should_run, false);
  assert.equal(result.reason, 'digest_already_completed');
  assert.equal(result.release_key, RELEASE_KEY);
  assert.equal(result.digest_content_digest, DIGEST_A);
  assert.equal(result.matched_admission_key, 'digest:1111');
  assert.equal(result.matched_outcome, 'published');

  writePreflightOutputs(result, {
    githubOutput: outputPath,
    stepSummary: summaryPath,
  });

  assert.equal(
    fs.readFileSync(outputPath, 'utf8'),
    'should_run=false\nreason=digest_already_completed\n',
  );
  const summary = fs.readFileSync(summaryPath, 'utf8');
  assert.match(summary, /^## Scheduled backup preflight/m);
  assert.match(summary, /2026-12-06T13:00:05\.000Z/);
  assert.match(summary, new RegExp(RELEASE_KEY));
  assert.match(summary, new RegExp(DIGEST_A));
  assert.match(summary, /digest:1111/);
  assert.match(summary, /published/);
  assert.match(summary, /`0` model tokens spent/);
  assert.equal(summary, formatStepSummary(result));
});

test('schedule runs generation when the matching digest only retained or was not published', async () => {
  for (const outcome of ['retained', 'not-published']) {
    const records = [
      {
        stage: 'completed',
        admission_key: 'digest:1111',
        outcome,
        digest_content_digest: DIGEST_A,
      },
    ];

    const result = await evaluateSchedulePreflight({
      eventName: 'schedule',
      fetchUrl: async () => ({
        status: 200,
        body: makeDescriptor({ digest_content_digest: DIGEST_A }),
      }),
      admissionFactory: fakeAdmissionFactory(records),
      readConfig: fakeConfig,
      now: FIXED_NOW,
    });

    assert.equal(result.should_run, true, outcome);
    assert.equal(result.reason, 'digest_unprocessed', outcome);
    assert.equal(result.digest_content_digest, DIGEST_A, outcome);
  }
});

test('schedule skips generation when the matching digest was recovered', async () => {
  const records = [
    {
      stage: 'completed',
      admission_key: 'digest:1111',
      outcome: 'recovered',
      digest_content_digest: DIGEST_A,
    },
  ];

  const result = await evaluateSchedulePreflight({
    eventName: 'schedule',
    fetchUrl: async () => ({
      status: 200,
      body: makeDescriptor({ digest_content_digest: DIGEST_A }),
    }),
    admissionFactory: fakeAdmissionFactory(records),
    readConfig: fakeConfig,
    now: FIXED_NOW,
  });

  assert.equal(result.should_run, false);
  assert.equal(result.reason, 'digest_already_completed');
  assert.equal(result.matched_outcome, 'recovered');
});

test('schedule runs generation when live digest is newer than last completed digest', async () => {
  const records = [
    {
      stage: 'completed',
      admission_key: 'digest:old',
      outcome: 'published',
      digest_content_digest: DIGEST_A,
    },
  ];

  const result = await evaluateSchedulePreflight({
    eventName: 'schedule',
    fetchUrl: async () => ({
      status: 200,
      body: makeDescriptor({ digest_content_digest: DIGEST_B }),
    }),
    admissionFactory: fakeAdmissionFactory(records),
    readConfig: fakeConfig,
    now: FIXED_NOW,
  });

  assert.equal(result.should_run, true);
  assert.equal(result.reason, 'digest_unprocessed');
  assert.equal(result.digest_content_digest, DIGEST_B);
});

test('schedule runs generation when an unresolved invocation is present without fetching descriptor', async () => {
  let fetchCalled = false;
  const records = [
    {
      stage: 'completed',
      admission_key: 'digest:old',
      outcome: 'published',
      digest_content_digest: DIGEST_A,
    },
    {
      stage: 'admitted',
      admission_key: 'digest:in-flight',
      digest_content_digest: DIGEST_B,
    },
    {
      stage: 'invoked',
      admission_key: 'digest:in-flight',
    },
  ];

  const result = await evaluateSchedulePreflight({
    eventName: 'schedule',
    fetchUrl: async () => {
      fetchCalled = true;
      return { status: 200, body: makeDescriptor() };
    },
    admissionFactory: fakeAdmissionFactory(records),
    readConfig: fakeConfig,
    now: FIXED_NOW,
  });

  assert.equal(fetchCalled, false);
  assert.equal(result.should_run, true);
  assert.equal(result.reason, 'unresolved_invocation_present');
  assert.equal(result.unresolved_key, 'digest:in-flight');
});

test('schedule fails open on descriptor network error, non-200 status, or invalid payload', async () => {
  const records = [
    {
      stage: 'completed',
      admission_key: 'digest:1111',
      outcome: 'published',
      digest_content_digest: DIGEST_A,
    },
  ];

  const cases = [
    async () => {
      throw new Error('ECONNRESET');
    },
    async () => ({ status: 503, body: Buffer.from('unavailable') }),
    async () => ({ status: 200, body: Buffer.from('{bad json') }),
    async () => ({ status: 200, body: makeDescriptor({ site: 'GRCInsight' }) }),
    async () => ({ status: 200, body: makeDescriptor({ kind: 'rollback' }) }),
    async () => ({ status: 200, body: makeDescriptor({ release_key: 'short' }) }),
    async () => ({ status: 200, body: makeDescriptor({ digest_content_digest: 'not-hex' }) }),
  ];

  for (const fetchUrl of cases) {
    const result = await evaluateSchedulePreflight({
      eventName: 'schedule',
      fetchUrl,
      admissionFactory: fakeAdmissionFactory(records),
      readConfig: fakeConfig,
      now: FIXED_NOW,
    });
    assert.equal(result.should_run, true);
    assert.equal(result.reason, 'digest_descriptor_unavailable');
  }
});

test('schedule fails open when admission state cannot be read', async () => {
  const result = await evaluateSchedulePreflight({
    eventName: 'schedule',
    admissionFactory: () => ({
      async readState() {
        throw new Error('git fetch failed');
      },
    }),
    readConfig: fakeConfig,
    now: FIXED_NOW,
  });
  assert.equal(result.should_run, true);
  assert.equal(result.reason, 'admission_state_unavailable');
});

test('parseDescriptorPayload validates schema fields strictly', () => {
  assert.deepEqual(parseDescriptorPayload(makeDescriptor()), {
    release_key: RELEASE_KEY,
    digest_content_digest: DIGEST_A,
  });
  assert.equal(parseDescriptorPayload(Buffer.from('[]')), null);
  assert.equal(parseDescriptorPayload(Buffer.from('{}')), null);
});

test('CLI integration reads real publication-admission branch and skips matching live descriptor', async (t) => {
  const dir = tempDir(t, 'preflight-cli-');
  const remote = path.join(dir, 'origin.git');
  const repo = path.join(dir, 'repo');

  git(dir, 'init', '--quiet', '--bare', remote);
  fs.mkdirSync(path.join(repo, 'publication'), { recursive: true });
  git(repo, 'init', '--quiet', '--initial-branch=main');
  git(repo, 'remote', 'add', 'origin', remote);

  const siteJson = fs.readFileSync(path.join(REPO_ROOT, 'publication', 'site.json'), 'utf8');
  fs.writeFileSync(path.join(repo, 'publication', 'site.json'), siteJson, 'utf8');
  git(repo, 'add', '.');
  git(repo, 'commit', '--quiet', '-m', 'init');
  git(repo, 'push', '--quiet', 'origin', 'HEAD:refs/heads/main');

  // Seed a completed release admission on the real publication-admission branch.
  const config = loadSiteConfig(siteJson);
  const feedBody = Buffer.from('<rss><channel><title>Digest</title></channel></rss>\n');
  const { createHash } = await import('node:crypto');
  const sha256Hex = (value) => createHash('sha256').update(value).digest('hex');
  const feedSha = sha256Hex(feedBody);
  const newsSha = sha256Hex('[{"title":"Item"}]\n');
  const sourceRev = '3'.repeat(40);
  const releaseRef = '4'.repeat(40);
  const { buildDescriptor } = require('../../publication/kit/release');
  const digestConfig = loadSiteConfig({
    ...config,
    site: 'SentryDigest',
    repository: 'ricomanifesto/SentryDigest',
  });
  const built = buildDescriptor({
    config: digestConfig,
    kind: 'release',
    sourceRevision: sourceRev,
    sourceCommittedAt: '2026-12-06T06:00:00.000Z',
    publicationMode: { mode: 'active', proof: 'on' },
    payloadEntries: [{ path: 'feed.xml', sha256: feedSha, bytes: feedBody.length }],
    contentIdentity: {
      digest_content_digest: DIGEST_A,
      feed_sha256: feedSha,
      news_data_sha256: newsSha,
    },
  });
  const receiptBytes = Buffer.from(
    JSON.stringify({
      schema_version: 1,
      repository: 'ricomanifesto/SentryDigest',
      git_ref: 'vercel-production',
      git_commit_sha: releaseRef,
      environment: 'production',
      production_host: 'sentrydigest.ricomanifesto.com',
      release_key: built.releaseKey,
    }),
  );
  const admission = createAdmission({
    repoRoot: repo,
    remote: 'origin',
    config,
    consumer: 'GRCInsight',
    gitEnv: GIT_ENV,
    sleep: async () => {},
    fetchUrl: async (url) => {
      if (url.endsWith('_release/descriptor.json')) return { status: 200, body: built.bytes };
      if (url.endsWith('_release/build-receipt.json')) return { status: 200, body: receiptBytes };
      return { status: 200, body: feedBody };
    },
  });
  const admitted = await admission.admit({
    eventName: 'repository_dispatch',
    payload: {
      schema: 'sentrydigest-release/v1',
      site: 'SentryDigest',
      release_key: built.releaseKey,
      release_ref: releaseRef,
      source_revision: sourceRev,
      payload_digest: built.payloadDigest,
      digest_content_digest: DIGEST_A,
      feed_sha256: feedSha,
      news_data_sha256: newsSha,
    },
    runId: '501',
    runAttempt: '1',
  });
  assert.equal(admitted.decision, 'admitted');
  await admission.invoked({ admissionKey: admitted.admission_key, runId: '501' });
  await admission.complete({
    admissionKey: admitted.admission_key,
    runId: '501',
    outcome: 'unchanged',
    binding: 'feed-bytes',
  });

  // Serve the matching descriptor on loopback only.
  const server = http.createServer((req, res) => {
    if (req.url === '/_release/descriptor.json') {
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(built.bytes);
      return;
    }
    res.writeHead(404);
    res.end('not found');
  });
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  t.after(() => server.close());
  const { port } = server.address();

  const outputPath = path.join(dir, 'gh-output.txt');
  const summaryPath = path.join(dir, 'gh-summary.md');

  const { stdout, stderr } = await execFileAsync(
    process.execPath,
    [
      SCRIPT_PATH,
      '--event-name',
      'schedule',
      '--repo-root',
      repo,
      '--remote',
      'origin',
      '--descriptor-url',
      `http://127.0.0.1:${port}/_release/descriptor.json`,
      '--github-output',
      outputPath,
      '--step-summary',
      summaryPath,
    ],
    { encoding: 'utf8', env: GIT_ENV },
  );
  assert.equal(stderr, '');
  const parsed = JSON.parse(stdout.trim());
  assert.equal(parsed.should_run, false);
  assert.equal(parsed.reason, 'digest_already_completed');
  assert.equal(parsed.matched_admission_key, admitted.admission_key);
  assert.equal(parsed.matched_outcome, 'unchanged');
  assert.equal(
    fs.readFileSync(outputPath, 'utf8'),
    'should_run=false\nreason=digest_already_completed\n',
  );
  assert.match(fs.readFileSync(summaryPath, 'utf8'), /## Scheduled backup preflight/);
});
