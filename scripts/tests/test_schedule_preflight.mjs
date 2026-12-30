import assert from 'node:assert/strict';
import childProcess from 'node:child_process';
import { EventEmitter } from 'node:events';
import fs from 'node:fs';
import http from 'node:http';
import https from 'node:https';
import { createRequire } from 'node:module';
import net from 'node:net';
import os from 'node:os';
import path from 'node:path';
import test from 'node:test';
import { fileURLToPath } from 'node:url';
import { promisify } from 'node:util';

const execFileAsync = promisify(childProcess.execFile);

import {
  MAX_DESCRIPTOR_BYTES,
  defaultFetchUrl,
  evaluateSchedulePreflight,
  formatStepSummary,
  isPublicUnicastIp,
  main,
  validatePublicHttpsUrl,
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

test('schedule leaves a generation that ended unresolved to admission, which reports the hold', async () => {
  let fetchCalled = false;
  const result = await evaluateSchedulePreflight({
    eventName: 'schedule',
    fetchUrl: async () => {
      fetchCalled = true;
      return { status: 200, body: makeDescriptor({ digest_content_digest: DIGEST_A }) };
    },
    admissionFactory: fakeAdmissionFactory([
      { stage: 'admitted', admission_key: 'digest:held', digest_content_digest: DIGEST_A },
      { stage: 'invoked', admission_key: 'digest:held' },
      { stage: 'unresolved', admission_key: 'digest:held', outcome: 'failed' },
    ]),
    readConfig: fakeConfig,
    now: FIXED_NOW,
  });

  assert.equal(fetchCalled, false);
  assert.equal(result.should_run, true);
  assert.equal(result.reason, 'unresolved_invocation_present');
  assert.equal(result.unresolved_key, 'digest:held');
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

  const outputPath = path.join(dir, 'gh-output.txt');
  const summaryPath = path.join(dir, 'gh-summary.md');

  // Exercise main() against the real publication-admission branch with an injected fetchUrl.
  const chunks = [];
  const origWrite = process.stdout.write.bind(process.stdout);
  process.stdout.write = (chunk) => {
    chunks.push(String(chunk));
    return true;
  };
  let code;
  try {
    code = await main(
      [
        '--event-name',
        'schedule',
        '--repo-root',
        repo,
        '--remote',
        'origin',
        '--descriptor-url',
        'https://sentrydigest.ricomanifesto.com/_release/descriptor.json',
        '--github-output',
        outputPath,
        '--step-summary',
        summaryPath,
      ],
      GIT_ENV,
      {
        fetchUrl: async () => ({ status: 200, headers: {}, body: built.bytes }),
      },
    );
  } finally {
    process.stdout.write = origWrite;
  }
  assert.equal(code, 0);
  const parsed = JSON.parse(chunks.join('').trim());
  assert.equal(parsed.should_run, false);
  assert.equal(parsed.reason, 'digest_already_completed');
  assert.equal(parsed.matched_admission_key, admitted.admission_key);
  assert.equal(parsed.matched_outcome, 'unchanged');
  assert.equal(
    fs.readFileSync(outputPath, 'utf8'),
    'should_run=false\nreason=digest_already_completed\n',
  );
  assert.match(fs.readFileSync(summaryPath, 'utf8'), /## Scheduled backup preflight/);

  // Subprocess CLI refuses http://127.0.0.1 descriptor URLs fail-closed and fails open at preflight.
  const server = http.createServer((req, res) => {
    res.writeHead(200, { 'Content-Type': 'application/json' });
    res.end(built.bytes);
  });
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  t.after(() => server.close());
  const { port } = server.address();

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
    ],
    { encoding: 'utf8', env: GIT_ENV },
  );
  assert.equal(stderr, '');
  const failOpen = JSON.parse(stdout.trim());
  assert.equal(failOpen.should_run, true);
  assert.equal(failOpen.reason, 'digest_descriptor_unavailable');
});

test('defaultFetchUrl rejects non-HTTPS, non-public IPs/DNS, and aborts oversized streams', async () => {
  // Public vs non-public IP checks (IPv4 + IPv6).
  assert.equal(isPublicUnicastIp('93.184.216.34'), true);
  assert.equal(isPublicUnicastIp('2606:2800:220:1:248:1893:25c8:1946'), true);
  for (const badIp of [
    '',
    '127.0.0.1',
    '10.0.0.1',
    '169.254.169.254',
    '192.168.1.1',
    '::1',
    'fc00::1',
    '2001:db8::1',
    '2002::1',
    '2001::1',
    '2001:2::1',
    '2001:10::1',
    '3fff::1',
    '::ffff:127.0.0.1',
    'fe80::1%en0',
  ]) {
    assert.equal(isPublicUnicastIp(badIp), false, badIp);
  }

  // URL policy rejections.
  for (const badUrl of [
    '',
    'not-a-url',
    'http://127.0.0.1/descriptor.json',
    'https://user:pass@sentrydigest.ricomanifesto.com/descriptor.json',
    'https://sentrydigest.ricomanifesto.com:8443/descriptor.json',
    'https://localhost/descriptor.json',
    'https://127.0.0.1/descriptor.json',
    'https://internal/descriptor.json',
  ]) {
    assert.throws(() => validatePublicHttpsUrl(badUrl), badUrl);
  }

  // Non-public DNS answer rejected before making any socket request.
  await assert.rejects(
    defaultFetchUrl('https://sentrydigest.ricomanifesto.com/_release/descriptor.json', {
      lookupAll: async () => [{ address: '10.0.0.1', family: 4 }],
      requestImpl: () => {
        throw new Error('must not connect to non-public IP');
      },
    }),
    /non-public address/,
  );

  // Empty DNS answer rejected.
  await assert.rejects(
    defaultFetchUrl('https://sentrydigest.ricomanifesto.com/_release/descriptor.json', {
      lookupAll: async () => [],
      requestImpl: () => {
        throw new Error('must not connect on empty DNS');
      },
    }),
    /no addresses/,
  );

  // Valid response pins resolved public IP for both scalar and { all: true } lookup modes.
  let pinnedScalar = null;
  let pinnedAll = null;
  let observedAgent = undefined;
  const okResponse = await defaultFetchUrl(
    'https://sentrydigest.ricomanifesto.com/_release/descriptor.json',
    {
      lookupAll: async () => [{ address: '93.184.216.34', family: 4 }],
      requestImpl: (options, onResponse) => {
        observedAgent = options.agent;
        const req = new EventEmitter();
        req.destroy = () => {};
        req.end = () => {
          options.lookup('ignored', {}, (_err, addr, fam) => {
            pinnedScalar = { addr, fam };
          });
          options.lookup('ignored', { all: true, hints: 1024 }, (_err, list) => {
            pinnedAll = list;
          });
          const res = new EventEmitter();
          res.statusCode = 200;
          res.headers = { 'content-type': 'application/json' };
          onResponse(res);
          res.emit('data', Buffer.from('{"ok":true}'));
          res.emit('end');
        };
        return req;
      },
    },
  );
  assert.equal(observedAgent, false);
  assert.deepEqual(pinnedScalar, { addr: '93.184.216.34', fam: 4 });
  assert.deepEqual(pinnedAll, [{ address: '93.184.216.34', family: 4 }]);
  assert.equal(okResponse.status, 200);
  assert.equal(okResponse.body.toString('utf8'), '{"ok":true}');

  // Exercise real Node https.request (autoSelectFamily / opts.all) against a hermetic loopback socket.
  const tcpServer = net.createServer((socket) => socket.end());
  await new Promise((resolve) => tcpServer.listen(0, '127.0.0.1', resolve));
  const { port: loopbackPort } = tcpServer.address();
  try {
    await assert.rejects(
      defaultFetchUrl('https://sentrydigest.ricomanifesto.com/_release/descriptor.json', {
        timeoutMs: 2_000,
        lookupAll: async () => [{ address: '93.184.216.34', family: 4 }],
        requestImpl: (options, onResponse) =>
          https.request(
            {
              ...options,
              port: loopbackPort,
              lookup: (host, opts, cb) =>
                options.lookup(host, opts, (err, result, family) => {
                  if (err) return cb(err);
                  if (Array.isArray(result)) {
                    return cb(
                      null,
                      result.map(() => ({ address: '127.0.0.1', family: 4 })),
                    );
                  }
                  return cb(null, result, family);
                }),
            },
            onResponse,
          ),
      }),
      (err) => {
        assert.notEqual(err.code, 'ERR_INVALID_IP_ADDRESS');
        assert.notEqual(err.name, 'TypeError');
        return true;
      },
    );
  } finally {
    tcpServer.close();
  }

  // Chunked stream exceeding MAX_DESCRIPTOR_BYTES aborts early via req.destroy().
  let lastDestroyed = false;
  let lastPulledChunks = 0;
  const oversizedFetch = (url) =>
    defaultFetchUrl(url, {
      lookupAll: async () => [{ address: '93.184.216.34', family: 4 }],
      requestImpl: (_options, onResponse) => {
        let destroyed = false;
        let pulledChunks = 0;
        const req = new EventEmitter();
        req.destroy = () => {
          destroyed = true;
          lastDestroyed = true;
        };
        req.end = () => {
          const res = new EventEmitter();
          res.statusCode = 200;
          res.headers = {};
          onResponse(res);
          const chunk = Buffer.alloc(16 * 1024, 0x61);
          for (let i = 0; i < 64 && !destroyed; i += 1) {
            pulledChunks += 1;
            lastPulledChunks = pulledChunks;
            res.emit('data', chunk);
          }
          if (!destroyed) res.emit('end');
        };
        return req;
      },
    });

  await assert.rejects(
    oversizedFetch('https://sentrydigest.ricomanifesto.com/_release/descriptor.json'),
    /exceeded size limit/,
  );
  assert.equal(lastDestroyed, true);
  assert.ok(lastPulledChunks > 0 && lastPulledChunks <= MAX_DESCRIPTOR_BYTES / (16 * 1024) + 1);

  // Explicit fast timeout check verifies request abort on stall.
  let timedOutDestroyed = false;
  await assert.rejects(
    defaultFetchUrl('https://sentrydigest.ricomanifesto.com/_release/descriptor.json', {
      timeoutMs: 25,
      lookupAll: async () => [{ address: '93.184.216.34', family: 4 }],
      requestImpl: () => {
        const req = new EventEmitter();
        req.destroy = () => {
          timedOutDestroyed = true;
        };
        req.end = () => {};
        return req;
      },
    }),
    /timed out/,
  );
  assert.equal(timedOutDestroyed, true);

  // Oversized descriptor fails open to digest_descriptor_unavailable in preflight evaluation.
  const preflightResult = await evaluateSchedulePreflight({
    eventName: 'schedule',
    fetchUrl: oversizedFetch,
    admissionFactory: fakeAdmissionFactory([
      {
        stage: 'completed',
        admission_key: 'digest:1111',
        outcome: 'published',
        digest_content_digest: DIGEST_A,
      },
    ]),
    readConfig: fakeConfig,
    now: FIXED_NOW,
  });
  assert.equal(preflightResult.should_run, true);
  assert.equal(preflightResult.reason, 'digest_descriptor_unavailable');
});
