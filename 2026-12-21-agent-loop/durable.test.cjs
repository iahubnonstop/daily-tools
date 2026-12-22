'use strict';
const assert=require('node:assert/strict');
const {mkdtempSync, rmSync}=require('node:fs');
const {tmpdir}=require('node:os');
const {join}=require('node:path');
const {spawnSync, execFile}=require('node:child_process');
const {promisify}=require('node:util');
const execFileAsync=promisify(execFile);
const {openQueue}=require('./durable.cjs');
const job=(id, priority, after=[])=>({id,priority,cost:1,after,status:'pending',attempts:0,maxAttempts:2});
const initial=()=>({limit:5,spent:0,jobs:[job('check',10),job('report',5,['check']),job('other',1)]});
const dir=mkdtempSync(join(tmpdir(),'queue-recovery-'));
const modulePath=require.resolve('./durable.cjs');
async function main(){
 try {
  const file=join(dir,'crash.sqlite');
  let db=openQueue(file,initial()); db.close();
  // Real separate process: commit claim and then die without close()/finish().
  const crash=spawnSync(process.execPath,['-e',
    'const {openQueue}=require(process.argv[1]);const q=openQueue(process.argv[2]); if(q.claim(100,10).job.id!=="check")process.exit(2);process.kill(process.pid,"SIGKILL")',
    modulePath,file],{encoding:'utf8'});
  assert.equal(crash.signal,'SIGKILL');
  db=openQueue(file,initial());
  assert.equal(db.snapshot().spent,1);
  assert.equal(db.snapshot().jobs[0].status,'leased');
  assert.equal(db.claim(105,10).reason,'worker busy');
  const blocked=db.claim(110,10);
  assert.equal(blocked.reason,'reconciliation required');
  assert.deepEqual(blocked.blocked,['check']);
  assert.equal(blocked.job,null);
  assert.equal(blocked.state.spent,1);
  db.close();
  db=openQueue(file);
  assert.equal(db.claim(111,10).reason,'reconciliation required');
  assert.throws(()=>db.reconcile('check','done','',112),/Evidence/);
  assert.throws(()=>db.finish({id:'check',attempt:1,leaseUntil:110},'done',112),/Stale/);
  db.reconcile('check','done','Verified effect in local fixture',112);
  const a=db.claim(113,10);
  assert.equal(a.job.id,'report');
  db.finish(a.job,'done',114);db.close();
  db=openQueue(file,initial());
  assert.equal(db.snapshot().jobs[0].status,'done');
  assert.equal(db.snapshot().jobs[1].status,'done');
  assert.equal(db.snapshot().spent,2);
  assert.equal(db.snapshot().jobs[0].reconciliations.length,1);
  const b=db.claim(115,10); assert.equal(b.job.id,'other');
  db.finish(b.job,'unknown',116);db.close();
  db=openQueue(file);
  assert.equal(db.claim(117).reason,'reconciliation required');
  db.reconcile('other','verified-no-side-effect','Verified fixture did not execute',118);
  const retry=db.claim(119,10);
  assert.equal(retry.job.id,'other');
  assert.equal(retry.job.attempt,2);
  assert.equal(retry.state.spent,4);
  assert.throws(()=>db.finish(retry.job,'bogus',120));
  assert.equal(db.snapshot().jobs[2].status,'leased');
  db.finish(retry.job,'done',120);db.close();
  db=openQueue(file);
  assert.equal(db.claim(121).job,null);
  assert.equal(db.snapshot().jobs.filter(j=>j.status==='done').length,3);db.close();

  // Two independent processes race on the same database. Only one can claim.
  const concurrent=join(dir,'race.sqlite');
  db=openQueue(concurrent,initial()); db.close();
  const script='const {openQueue}=require(process.argv[1]);const q=openQueue(process.argv[2]);console.log(JSON.stringify(q.claim(100,1000)));q.close()';
  const results=await Promise.all([execFileAsync(process.execPath,['-e',script,modulePath,concurrent]),execFileAsync(process.execPath,['-e',script,modulePath,concurrent])]);
  const claims=results.map(x=>JSON.parse(x.stdout));
  assert.equal(claims.filter(x=>x.job).length,1);
  assert.equal(claims.find(x=>x.job).job.id,'check');
  assert.equal(claims.find(x=>!x.job).reason,'worker busy');
  db=openQueue(concurrent);
  assert.equal(db.snapshot().spent,1);db.close();
  console.log('Durable queue checks passed: SIGKILL/restart, unexpired lease, quarantine, explicit reconciliation, no duplicate, retry budget, rollback, concurrent process claim.');
 } finally { rmSync(dir,{recursive:true,force:true}); }
}
main().catch(e=>{console.error(e);process.exitCode=1;});
