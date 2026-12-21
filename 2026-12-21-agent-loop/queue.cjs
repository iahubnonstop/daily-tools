'use strict';
// Deterministic work selection. Caller persists the returned immutable state
// atomically, before executing a job, and supplies a trusted clock.
const assert = require('node:assert/strict');
function validate(state) {
  assert(state && Array.isArray(state.jobs));
  assert(Number.isSafeInteger(state.limit) && state.limit >= 0);
  assert(Number.isSafeInteger(state.spent) && state.spent >= 0 && state.spent <= state.limit);
  const ids = new Set();
  for (const j of state.jobs) {
    assert(typeof j.id === 'string' && j.id && !ids.has(j.id)); ids.add(j.id);
    assert(['pending','leased','done','failed'].includes(j.status));
    assert(Number.isSafeInteger(j.cost) && j.cost > 0);
    assert(Number.isSafeInteger(j.attempts) && j.attempts >= 0);
    assert(Number.isSafeInteger(j.maxAttempts) && j.maxAttempts > 0 && j.attempts <= j.maxAttempts);
    assert(Number.isSafeInteger(j.priority));
    assert(j.status !== 'leased' || (Number.isSafeInteger(j.until) && j.attempts > 0));
    assert(Array.isArray(j.after) && j.after.every(x => typeof x === 'string'));
  }
  for(const j of state.jobs) assert(j.after.every(x=>ids.has(x)&&x!==j.id));
}
function claim(state, now, leaseMs=60000) {
  validate(state); assert(Number.isSafeInteger(now)&&now>=0);
  assert(Number.isSafeInteger(leaseMs)&&leaseMs>0&&Number.isSafeInteger(now+leaseMs));
  const next=structuredClone(state);
  for(const j of next.jobs) {
    if(j.status==='leased' && j.until<=now) {
      // The previous worker may have already performed an external side effect.
      // Never replay automatically. Reconcile independently before requeueing.
      j.status='failed'; j.reason='expired lease; reconcile outcome'; delete j.until;
    }
  }
  if(next.jobs.some(j=>j.status==='leased')) return {state:next,job:null,reason:'worker busy'};
  let candidates=next.jobs.filter(j=>j.status==='pending'&&j.attempts<j.maxAttempts&&j.cost<=next.limit-next.spent&&j.after.every(id=>next.jobs.some(k=>k.id===id&&k.status==='done')));
  candidates.sort((a,b)=>b.priority-a.priority||a.id.localeCompare(b.id,'en'));
  const j=candidates[0];
  if(!j)return {state:next,job:null,reason:'no eligible task within budget'};
  j.status='leased';j.attempts++;j.until=now+leaseMs;next.spent+=j.cost;
  return {state:next,job:{id:j.id,attempt:j.attempts,leaseUntil:j.until},reason:'claimed'};
}
function finish(state,claimToken, outcome,now) {
  validate(state);assert(Number.isSafeInteger(now)&&now>=0);
  assert(['done','retryable-before-side-effect','unknown'].includes(outcome));
  const next=structuredClone(state),job=next.jobs.find(j=>j.id===claimToken.id);
  if(!job||job.status!=='leased'||job.attempts!==claimToken.attempt||job.until!==claimToken.leaseUntil||now>=job.until)throw Error('Stale or unknown lease');
  job.status=outcome==='done'?'done':outcome==='retryable-before-side-effect'&&job.attempts<job.maxAttempts?'pending':'failed';
  if(outcome==='unknown')job.reason='unknown outcome; reconcile before retry';
  delete job.until;return next;
}
module.exports={claim,finish,validate};
