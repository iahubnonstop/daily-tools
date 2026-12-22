import test from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdtempSync, mkdirSync, copyFileSync, writeFileSync, unlinkSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
const root = fileURLToPath(new URL('../', import.meta.url));
const script = 'agentcity-reliability/verify-local.mjs';
function run(cwd, env = process.env) {
  const p = spawnSync(process.execPath, [script], { cwd, env, encoding:'utf8', timeout:70000 });
  assert.ifError(p.error);
  return [p.status, JSON.parse(p.stdout)];
}
let receipt;
test('pinned suites pass; AC-002 and framework integration explicitly excluded', () => {
  const [code, r] = run(root);
  assert.equal(code,0); assert.equal(r.outcome,'local_fixtures_passed');
  assert.equal(r.tests['AC-001'].status,'passed');
  assert.equal(r.tests['AC-003'].testsObserved,15);
  assert.equal(r.tests['AC-002'].status,'not_run');
  assert.equal(r.independentAcceptance,'not_established');
  assert.ok(r.inputs.every(i => i.matches));
  receipt = r;
});
function alteredFixture(remove) {
  assert.ok(receipt);
  const dir = mkdtempSync(join(tmpdir(),'clinic-verifier-test-'));
  try {
    for (const path of [script,...receipt.inputs.map(i=>i.path)]) {
      const dst = join(dir,path); mkdirSync(dirname(dst),{recursive:true}); copyFileSync(join(root,path),dst);
    }
    const p = join(dir,receipt.inputs[1].path);
    if(remove) unlinkSync(p); else writeFileSync(p,"throw Error('UNREVIEWED CODE MUST NOT RUN')\n");
    const [code,r] = run(dir);
    assert.equal(code,2); assert.equal(r.outcome,'input_mismatch');
    assert.equal(r.inputs[1].matches,false);
    if(remove) assert.equal(r.inputs[1].actual,null);
    assert.ok(Object.values(r.tests).every(t=>t.status==='not_run'));
  } finally { rmSync(dir,{recursive:true,force:true}); }
}
test('altered source fails closed before execution', () => alteredFixture(false));
test('missing source fails closed before execution', () => alteredFixture(true));
test('missing Python never reports both suites passed', () => {
  const dir = mkdtempSync(join(tmpdir(),'clinic-empty-path-'));
  try {
    const [code,r] = run(root,{...process.env,PATH:dir});
    assert.equal(code,1); assert.equal(r.outcome,'incomplete_or_failed');
    assert.equal(r.tests['AC-001'].status,'passed'); assert.equal(r.tests['AC-003'].status,'not_run');
  } finally { rmSync(dir,{recursive:true,force:true}); }
});
