import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { execFileSync } from "node:child_process";
import { stripTypeScriptTypes } from "node:module";
import vm from "node:vm";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";

const repo=resolve(process.argv[2] ?? ".");
const git=(...args)=>execFileSync("git",["-C",repo,...args],{encoding:"utf8"});
const pin="c94dd05254fa0b024998c53c4d7d74feec0ef56c";
assert.equal(git("rev-parse","HEAD").trim(),pin);
const path="server/src/services/heartbeat.ts";
const original=git("show",pin+":"+path);
const patched=readFileSync(resolve(repo,path),"utf8");
assert.match(patched,/class DispositionRepairCheckoutSupersededError/);
for (const p of ["server/src/services/heartbeat/run-control.ts", "server/src/services/heartbeat/agent-status.ts","server/src/services/run-cancellation.ts","server/src/modules/wake-queue/domain/policy.ts","server/src/errors.ts"]) {
 assert.equal(readFileSync(resolve(repo,p),"utf8"),git("show",pin+":"+p));
}
const {HttpError,unprocessable,conflict}=await import(pathToFileURL(resolve(repo,"server/src/errors.ts")));
const {decideReleaseRecovery}=await import(pathToFileURL(resolve(repo,"server/src/modules/wake-queue/domain/policy.ts")));
const slice=(s,a,b)=>{const i=s.indexOf(a),j=s.indexOf(b,i+a.length);assert(i>=0&&j>i,[a,b].join(" -> "));return s.slice(i,j);};
const agent=git("show",pin+":server/src/services/heartbeat/agent-status.ts");
const ctr=git("show",pin+":server/src/services/heartbeat/run-control.ts");
const cancellations=git("show",pin+":server/src/services/run-cancellation.ts");
const settled=slice(agent,"function settledStatus(","function publishStatus(");
const metadata=slice(cancellations,"export function requestedRunCancellation(","const LEGACY_CONTROLLER_LEASE_LOSS_CAUSES").replace("export function","function");
const settleBlock=slice(ctr,"      const cancelled = cancellationOutcome.run;","      return cancelled;");
const run = {id:"run-1",companyId:"company-1",agentId:"agent-1",contextSnapshot:{projectId:"project-1"},wakeupRequestId:"wake-1"};
const error=()=>unprocessable("Issue is blocked by unresolved blockers",{unresolvedBlockerIssueIds:["child-1"]});
async function probe(src, {err=error(), reason="issue_disposition_repair", legacy=false,native=false, ownership=false,alreadyCancelled=false, deferThrows=false}={}){
 const calls=[];const record=(...args)=>calls.push(args);const ctx={
 HttpError, run,runId:run.id,testError:err,context:{wakeReason:reason},legacyAdapterEntered:legacy,nativeDispatchStarted:native,nativeDispatchMayHaveStarted:()=>native,
 checkoutOverlappedPrefetch:{drain:async()=>record("prefetch-drained")},PAPERCLIP_HARNESS_CHECKOUT_KEY:"checkedOut",
 budgets:{markRunAttemptPreLeaseFailed:async(...a)=>record("budget",...a)},readNonEmptyString:v=>v,parseObject:v=>v,
 nativeStartupCleanupScheduled:false,nativeStartupCleanupError:null,NativeStartupCleanupPendingError:class extends Error{},
 nativeOwnershipHeld:ownership,NativeRunnerOwnershipUnverifiedError:class extends Error{},
 getRun:async()=>alreadyCancelled?{status:"cancelled"}:run,markNativeOwnershipUnverified:async()=>record("ownership-held"),
 deferUndeliveredCommentsOfStaleRun:async()=>{record("defer");if(deferThrows)throw Error("fixture");},db:{},logger:{warn:()=>record("warn"),info:()=>record("info"),error:()=>record("error")},
 StaleExecutionContinuationError:class extends Error{},ChatCompletionSupersededError:class extends Error{},AgentDirectoryPreparationDeferral:class extends Error{},
 isWorkspaceBusyDeferral:()=>false,leaveToNextController:async()=>false,executionControl:{controller:{signal:{aborted:alreadyCancelled}}},
 LegacyControllerLeaseLostError:class extends Error{},preserveNativeWorkspaceOnFailure:async()=>record("preserve"),
 runCompletion:{failRunSetup:async({outerErr})=>record("fail",outerErr.name)},legacyPreparationFailedBeforeDispatch:false,runOptions:{},identityRedactor:{},readFailureReportSecrets:()=>{},
 control:null,running:null,activeRunExecutions:new Set([run.id]),adapterExecutionControls:new Set(),runningProcesses:new Set(),legacyControllerBootId:"boot-1",
 abortRunPreparation:()=>record("abort"),readNativeStartupCleanup:()=>false,setWakeupStatus:async(id,status)=>record("wake-status",status),
 appendRunEvent:async(_,v)=>record("event",v.level,v.message),readRunCancellation:v=>v?.cancellation,
 releaseEnvironmentLeasesForRun:async()=>record("release-lease"),releaseIssueExecutionAndPromote:async(_,opts)=>record("release",opts.suppressImmediateRecovery),
 finalizeAgentStatus:async(_,outcome)=>record("agent-status",outcome),timerClaimWasFirstHeartbeat:()=>false,startNextQueuedRunForAgent:async()=>record("next-queued")
 };
 const predicates=slice(src,"function isCheckoutConflictError(","export { extractWakeCommentIds };");
 const inner=slice(src,"        } catch (error) {\n          if (!isCheckoutConflictError(error)) {","        try {\n          issueContext =");
 const outer=slice(src,"    } catch (outerErr) {\n      if (!nativeDispatchMayHaveStarted()) {","    } finally {\n      let legacyCleanupSettled");
 // The DB terminal write is mocked; post-write block is upstream verbatim.
 const program=predicates+settled+metadata+`
 const cancelRunInternal=async(runId,reason,options)=>{
   record("cancel",reason,options.errorCode);
   const cancellationOutcome={updated:!alreadyCancelled,run:{...run,status:"cancelled",controllerBootId:"boot-1",resultJson:{cancellation:requestedRunCancellation({},reason)}}};
   `+settleBlock+`return cancelled;
 };
 (async()=>{try{try{throw testError; `+inner+`\n`+outer+`\n}})();`;
 // The final trailing brace from the outer catch opens finally in source;
 // close the catch block explicitly in fixture.
 ctx.record=record;ctx.alreadyCancelled=alreadyCancelled;
 await vm.runInNewContext(stripTypeScriptTypes(program,{mode:"strip"}),ctx,{timeout:1000});
 const settledStatus=vm.runInNewContext(stripTypeScriptTypes(settled+"\nsettledStatus",{mode:"strip"}));
 return {calls,agent: calls.some(x=>x[0]==="cancel")?settledStatus("cancelled"):calls.some(x=>x[0]==="fail")?settledStatus("failed"):null};
}
const count=(res,label)=>res.calls.filter(x=>x[0]===label).length;
const baseline=await probe(original);
assert.equal(count(baseline,"fail"),1);assert.equal(count(baseline,"cancel"),0);assert.equal(baseline.agent,"error");assert.equal(count(baseline,"budget"),1);
const expected=await probe(patched);
assert.equal(count(expected,"cancel"),1);assert.equal(count(expected,"fail"),0);assert.equal(expected.agent,"idle");assert.equal(count(expected,"budget"),1);
assert.deepEqual(expected.calls.map(x=>x[0]),["prefetch-drained","budget","defer","cancel","abort","wake-status","event","release","agent-status","next-queued"]);
assert.equal(expected.calls.find(x=>x[0]==="budget")[2].triggerKind,"pre_lease_failed");assert.equal(expected.calls.find(x=>x[0]==="release")[1],true);assert.equal(expected.calls.find(x=>x[0]==="event")[1],"info");
assert.equal(expected.calls.find(x=>x[0]==="wake-status")[1],"cancelled");
assert.equal(count(expected,"release-lease"),0); // Active local execution unwinds later.
for (const overrides of [{reason:"issue_assigned"},{legacy:true},{native:true},{err:unprocessable("some other validation",{unresolvedBlockerIssueIds:["child-1"]})},{err:unprocessable("Issue is blocked by unresolved blockers",{unresolvedBlockerIssueIds:[]})}]) {
 const r=await probe(patched,overrides);assert.equal(count(r,"fail"),1);assert.equal(count(r,"cancel"),0);
}
const missing=await probe(patched,{err:unprocessable("Issue is blocked by unresolved blockers",{})});assert.equal(count(missing,"cancel"),0);assert.equal(count(missing,"fail"),1);
const held=await probe(patched,{ownership:true});assert.equal(count(held,"ownership-held"),1);assert.equal(count(held,"cancel"),0);
const already=await probe(patched,{alreadyCancelled:true});assert.equal(count(already,"release"),0);assert.equal(count(already,"next-queued"),0);
const deferFailed=await probe(patched,{deferThrows:true});assert.equal(count(deferFailed,"warn"),1);assert.equal(count(deferFailed,"cancel"),1);
const ordinaryConflict=await probe(patched,{err:conflict("Issue checkout conflict")});assert.equal(ordinaryConflict.calls.length,0);
const facts={suppressImmediateRecovery:true,reviewParticipant:{applies:false,isExecutionReviewParticipantRecoveryRun:false},immediate:{applies:true,isDispositionRepairRetry:true,hasExplicitBlockerPath:true,isWorkspaceValidationFailedRun:false,isConfigurationIncompleteFailedRun:false,automaticRecoveryAlreadyFailed:false},shared:{hasExistingExecutionPath:false,hasPersistedMonitor:false,suppressedByPauseHold:false,isStrandedRecoveryOrigin:false,recoveryAgentPresent:true,recoveryAgentInvokable:true}};
assert.equal(decideReleaseRecovery(facts).kind,"released");
assert.equal(decideReleaseRecovery({...facts,suppressImmediateRecovery:false}).kind,"released"); // Existing safety; not our improvement.
console.log(JSON.stringify({pin,scope:"actual catch blocks + actual cancellation post-write block + actual pure decisions; mocked database terminal write, dependency facts, and side effects; no DB, SSH, provider, or actual re-wake",baseline:baseline.calls,patched:expected.calls,tests:"12 scenarios + 2 release decisions passed",limits:"pre_lease_failed still recorded, active local lease cleanup deferred; no claim of actual database/accounting settlement, exactly-once later wake or integration success"},null,2));
