#!/usr/bin/env node
// Run only the explicitly pinned, first-party, dependency-free Clinic tests.
// A receipt is self-reported local evidence, NOT an independent endorsement.
import { createHash } from 'node:crypto';
import { readFileSync, mkdtempSync, mkdirSync, writeFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { spawnSync } from 'node:child_process';
const root = fileURLToPath(new URL('../', import.meta.url));
const pin = '2ee02269010b0830db0b3e8cf2caa215190de48b';
const queue = '2026-12-21-agent-loop/';
const guard = 'agentcity-reliability/AC-003-checkpoint-key-preflight/';
const files = {
  [queue + 'test.cjs']: 'f8c7b8051a91db02c59917c25a5d761163f9faf701ad8967b2dacd1b60883065',
  [queue + 'queue.cjs']: '738c1b3538b0289ca2302eb09c19758a482f9d94046c1d53bd6dfa606a9578a4',
  [queue + 'durable.cjs']: '20465db8eb321bfcb64e3e244b60da9939a9df34716f3cf750521dc0ce34bfeb',
  [queue + 'durable.test.cjs']: 'c758171b488cd1c1716d6ddc0ccbf89b5bacee4c0f3391522e924d01da6e1f48',
  [guard + 'checkpoint_preflight.py']: '41fbed5f14babb09edbc90232581284f1e72d540b10e0ce264a746ee8fa8f410',
  [guard + 'test_checkpoint_preflight.py']: 'b550c391b5669b241076c544c276991763ed8a9e3e41ec7535cff0e5a208ac6e',
};
const sha = data => createHash('sha256').update(data).digest('hex');
const receipt = {
  schema: 'agentcity.local-verification.v1',
  scope: 'Pinned first-party local fixtures only; unsigned self-reported receipt',
  fixtureSourceCommit: pin,
  node: process.version,
  platform: process.platform,
  arch: process.arch,
  runnerSha256: sha(readFileSync(fileURLToPath(import.meta.url))),
  inputs: [],
  tests: {
    'AC-001': { status: 'not_run', scope: 'real local crash/restart/concurrent claim; no external delivery' },
    'AC-002': { status: 'not_run', scope: 'requires separate pinned upstream checkout; see case README' },
    'AC-003': { status: 'not_run', scope: 'standalone utility only (15 tests); excludes actual framework storage tests' },
  },
  independentAcceptance: 'not_established',
};
function checkInputs() {
  const copies = [];
  for (const [path, expected] of Object.entries(files)) {
    let buf;
    try { buf = readFileSync(join(root, path)); }
    catch { receipt.inputs.push({ path, expected, actual: null, matches: false }); continue; }
    const actual = sha(buf);
    receipt.inputs.push({ path, expected, actual, matches: actual === expected });
    copies.push([path, buf]);
  }
  if (receipt.inputs.some(x => !x.matches)) return null;
  return copies;
}
function go() {
  if (process.argv.length !== 2) throw Error('This runner accepts no arguments');
  const copies = checkInputs();
  if (!copies) { receipt.outcome = 'input_mismatch'; return 2; }
  const [major, minor] = process.versions.node.split('.').map(Number);
  if (!['linux','darwin'].includes(process.platform) || major < 22 || (major === 22 && minor < 13)) {
    receipt.outcome = 'unsupported_runtime'; return 2;
  }
  const work = mkdtempSync(join(tmpdir(), 'agentcity-proof-'));
  try {
    const home = join(work, 'home');
    mkdirSync(home);
    // Don't inherit tokens, NODE_OPTIONS, PYTHONPATH, or shell init settings.
    const env = { PATH: process.env.PATH || '/usr/bin:/bin', HOME: home, TMPDIR: work,
      LANG: 'C.UTF-8', LC_ALL: 'C', PYTHONDONTWRITEBYTECODE: '1' };
    for (const [path, buf] of copies) {
      const dst = join(work, path); mkdirSync(dirname(dst), { recursive: true }); writeFileSync(dst, buf);
    }
    const run = (binary, args, dir) => spawnSync(binary, args, {
      cwd: dir, env, shell: false, encoding: 'utf8', timeout: 60000, maxBuffer: 1024 * 1024,
      stdio: ['ignore','pipe','pipe'],
    });
    // Do not store stdout/stderr with environment-specific paths or unexpected content.
    const result = run(process.execPath, ['test.cjs'], join(work, queue));
    const qPassed = result.status === 0 && result.stdout?.includes('Queue checks passed:')
      && result.stdout?.includes('Durable queue checks passed:');
    Object.assign(receipt.tests['AC-001'], {
      status: qPassed ? 'passed' : 'failed', exitCode: result.status,
      signal: result.signal, errorCode: result.error?.code || null
    });
    const ver = run('python3', ['--version'], work);
    if (ver.status === 0 && /^Python 3\.\d+\.\d+\s*$/.test(ver.stdout.trim())) {
      receipt.python = ver.stdout.trim();
      const p = run('python3', ['-B','-s','-m','unittest','-v','test_checkpoint_preflight'], join(work, guard));
      const n = p.stderr?.match(/Ran (\d+) tests? in /);
      const passed = p.status === 0 && n && Number(n[1]) === 15 && /\nOK\s*$/.test(p.stderr);
      Object.assign(receipt.tests['AC-003'], {
        status: passed ? 'passed' : 'failed', testsObserved: n ? Number(n[1]) : null,
        exitCode: p.status, errorCode: p.error?.code || null,
      });
    } else {
      Object.assign(receipt.tests['AC-003'], { reason: 'python3 unavailable or version not recognized' });
    }
    const both = qPassed && receipt.tests['AC-003'].status === 'passed';
    receipt.outcome = both ? 'local_fixtures_passed' : 'incomplete_or_failed';
    return both ? 0 : 1;
  } finally { rmSync(work, { recursive: true, force: true }); }
}
try { process.exitCode = go(); }
catch { receipt.outcome = 'runner_error'; process.exitCode = 2; }
console.log(JSON.stringify(receipt, null, 2));
