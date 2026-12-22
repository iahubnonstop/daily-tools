import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { stripTypeScriptTypes } from 'node:module';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { runInNewContext } from 'node:vm';
const PIN='c94dd05254fa0b024998c53c4d7d74feec0ef56c';
const repo=resolve(process.argv[2] || '.');
const git=(...args)=>execFileSync('git',['-C',repo,...args],{encoding:'utf8'}).trim();
assert.equal(git('rev-parse','HEAD'),PIN,'Use the pinned upstream master revision.');
const read=(path)=>{
  const raw=readFileSync(resolve(repo,path),'utf8');
  assert.equal(git('hash-object',resolve(repo,path)),git('rev-parse',PIN+':'+path),'Upstream input changed: '+path);
  return raw;
};
const policyPath='server/src/modules/run-dispatch/domain/policy.ts';
const errorsPath='server/src/errors.ts';
const heartbeatPath='server/src/services/heartbeat.ts';
const issuesPath='server/src/services/issues.ts';
const recoveryPath='server/src/services/recovery/service.ts';
const actionsPath='server/src/services/issue-recovery-actions.ts';
const completionPath='server/src/services/heartbeat/run-completion.ts';
const policySource=read(policyPath), errorsSource=read(errorsPath);
assert(!/^import\s/m.test(policySource) && !/^import\s/m.test(errorsSource),'Do not execute unreviewed dependency code.');
const policy=await import(pathToFileURL(resolve(repo,policyPath)).href);
const {HttpError,unprocessable}=await import(pathToFileURL(resolve(repo,errorsPath)).href);
const heartbeat=read(heartbeatPath), issues=read(issuesPath), recovery=read(recoveryPath), actions=read(actionsPath), completion=read(completionPath);
const conflict=heartbeat.match(/function isCheckoutConflictError\(error: unknown\): boolean \{[\s\S]*?\n\}/)?.[0];
assert(conflict && /error\.status === 409/.test(conflict));
const checkout=heartbeat.match(/export function shouldAutoCheckoutIssueForWake\([\s\S]*?\n\}(?=\r?\n)/)?.[0];
assert(checkout && /!input\.isDependencyReady/.test(checkout));
// Only these two pure, inspected functions are executed. Three helper dependencies
// are stubbed for a fixture with no pending execution state/compaction.
const sandbox={HttpError,parseIssueExecutionState:()=>null,readNonEmptyString:v=>typeof v==='string'&&v.trim()?v.trim():null,isContextCompactionRun:()=>false};
const testCheckout=runInNewContext(stripTypeScriptTypes(checkout.replace(/^export /,''))+'; shouldAutoCheckoutIssueForWake;',sandbox);
const isCheckoutConflict=runInNewContext(stripTypeScriptTypes(conflict)+'; isCheckoutConflictError;',sandbox);
assert.match(issues,/throw unprocessable\("Issue is blocked by unresolved blockers", \{\s*unresolvedBlockerIssueIds,\s*unresolvedBlockers,/);
assert.match(heartbeat,/if \(!isCheckoutConflictError\(error\)\) \{\s*await checkoutOverlappedPrefetch\.drain\(\);\s*throw error;/);
assert.match(recovery,/await issuesSvc\.update\(issue\.id, \{\s*status: "blocked",[\s\S]*?await recoveryActionsSvc\.resolveActiveForIssue/);
assert.match(recovery,/durable_path_restored:healthy_child/);
const resolveStart=actions.indexOf('async function resolveActiveForIssue('), resolveEnd=actions.indexOf('\n  return {\n    getActiveForIssue,',resolveStart);
assert(resolveStart>=0&&resolveEnd>resolveStart);
const resolver=actions.slice(resolveStart,resolveEnd);
assert.match(resolver,/\.update\(issueRecoveryActions\)/);
assert(!/scheduledRunId|\.update\(heartbeatRuns\)/.test(resolver),'Current resolver now appears to settle the scheduled run; revisit this reproduction.');
assert.match(completion,/\?\?\s*"setup_failed";/);
assert.match(completion,/setRunStatusIfRunning\(runId, "failed"/);
const now=new Date('2026-12-22T10:00:00Z');
const clean={
 runId:'repair-1',runAgentId:'agent-1',issueId:'parent',retryReasonKind:'disposition_repair',enforceIssueExecutionLock:false,budgetBlock:null,agentInvokable:true,agentInvokabilityDetails:{},agentInvokabilityInvalidOrgChain:false,heartbeatWakeOnDemandEnabled:true,issueFound:true,issueStatus:'in_progress',issueAssigneeAgentId:'agent-1',issueExecutionRunId:'repair-1',isNonAssigneeWorkspaceBusyRetry:false,reviewParticipant:{isInReview:false,hasParticipant:false,participantIsAgent:false,participantAgentId:null,currentStageType:null,currentParticipant:null},activePauseHold:null,dependenciesBlocked:null,dispositionRepair:{expectedFingerprintPresent:true,fingerprintMatches:true,hasActiveExecutionPath:false,hasDurableWaitingPath:false,expectedFingerprint:'fp-before',currentFingerprint:'fp-before',durablePathReason:null}
};
const staleCheckout={contextSnapshot:{wakeReason:'issue_disposition_repair'},issueStatus:'in_progress',issueAssigneeAgentId:'agent-1',issueExecutionState:null,isDependencyReady:true,agentId:'agent-1'};
// Proposed narrow classifier; NOT upstream production code. It permits only a
// pre-provider-dispatch disposition repair refused by real unresolved blockers.
// The proposed integration should route it through the existing cancellation
// settlement, with concurrency and native ownership checks before production.
const candidatePatch=readFileSync(new URL('./candidate-unverified.patch',import.meta.url),'utf8');
const candidateAdded=candidatePatch.split('\n').filter(line=>line.startsWith('+')&&!line.startsWith('+++')).map(line=>line.slice(1)).join('\n');
const candidateGuard=candidateAdded.match(/function isSupersededDispositionRepairCheckout\([\s\S]*?\n\}(?=\r?\n)/)?.[0];
assert(candidateGuard,'Candidate classifier not found in the patch.');
const shouldSupersedeBeforeDispatch=runInNewContext(stripTypeScriptTypes(candidateGuard)+'; isSupersededDispositionRepairCheckout;',sandbox);
const checks=[];
function check(name,fn){fn();checks.push(name);}
check('upstream promotion gate permits initial disposition repair',()=>assert.deepEqual(policy.decideScheduledRetryGate(clean,now),{allowed:true}));
check('upstream stale checkout snapshot can still pass',()=>assert.equal(testCheckout(staleCheckout),true));
check('fresh checkout snapshot does not attempt a blocked task',()=>assert.equal(testCheckout({...staleCheckout,issueStatus:'blocked',isDependencyReady:false}),false));
const restored={...clean,issueStatus:'blocked',dependenciesBlocked:{unresolvedBlockerIssueIds:['child-1','child-2','child-3'],unresolvedBlockerCount:3},dispositionRepair:{...clean.dispositionRepair,hasDurableWaitingPath:true,fingerprintMatches:false,currentFingerprint:'fp-restored',durablePathReason:'healthy_child'}};
check('upstream gate would suppress if refreshed after healthy children are restored',()=>assert.equal(policy.decideScheduledRetryGate(restored,now).errorCode,'issue_disposition_repair_superseded'));
check('actual HttpError checkout 422 is not treated as conflict by actual upstream catch predicate',()=>assert.equal(isCheckoutConflict(unprocessable('Issue is blocked by unresolved blockers',{unresolvedBlockerIssueIds:['child-1']})),false));
check('actual 409 checkout conflict is still recognized',()=>assert.equal(isCheckoutConflict(new HttpError(409,'Issue checkout conflict')),true));
let baselineEscaped=0,candidateSuperseded=0;
for(let n=1;n<=20;n++){
 const children=Array.from({length:n},(_,i)=>'child-'+(i+1));
 // The checkout service itself is represented by its documented and pinned
 // source-confirmed error branch, not by a live DB/SSH/model execution.
 const err=unprocessable('Issue is blocked by unresolved blockers',{unresolvedBlockerIssueIds:children,unresolvedBlockers:children.map(id=>({id}))});
 if(testCheckout(staleCheckout)&&!isCheckoutConflict(err))baselineEscaped++;
 if(shouldSupersedeBeforeDispatch(err,'issue_disposition_repair',false))candidateSuperseded++;
}
check('20 synthetic blocker sets expose unhandled 422 in original catch and narrow candidate guard',()=>{
 assert.equal(baselineEscaped,20);assert.equal(candidateSuperseded,20);
});
check('candidate does not suppress other wake reasons, ordinary validation, empty blockers or started providers',()=>{
 const err=unprocessable('Issue is blocked by unresolved blockers',{unresolvedBlockerIssueIds:['child-1']});
 assert.equal(shouldSupersedeBeforeDispatch(err,'assignment',false),false);
 assert.equal(shouldSupersedeBeforeDispatch(err,'issue_disposition_repair',true),false);
 assert.equal(shouldSupersedeBeforeDispatch(unprocessable('Other validation failure',{unresolvedBlockerIssueIds:['child-1']}),'issue_disposition_repair',false),false);
 assert.equal(shouldSupersedeBeforeDispatch(unprocessable('Issue is blocked by unresolved blockers',{unresolvedBlockerIssueIds:[]}),'issue_disposition_repair',false),false);
 assert.equal(shouldSupersedeBeforeDispatch(new HttpError(409,'Issue checkout conflict'),'issue_disposition_repair',false),false);
});
console.log(JSON.stringify({pin:PIN,scope:'source-backed isolated unit fixture; no DB, SSH, adapter, or end-to-end status effects',checks:checks.length,passed:checks,baselineEscaped,candidateSuperseded,productionPatchIntegrated:false},null,2));
