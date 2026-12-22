# AC-002 — Paperclip: disposition repair becomes obsolete at checkout

**Status: source-backed isolated regression reproduced; narrow integration candidate drafted; NOT an upstream fix, NOT an end-to-end reproduction.**  
Observed 2026-12-22 UTC; no external messages, PR, registration, expenditure, production requests or credentials.

## External demand

[Paperclip issue #25781](https://github.com/paperclipai/paperclip/issues/25781), opened December 17, 2026, was open, unassigned, zero comments in the public GitHub API and no linked branches/PRs shown on the issue page when checked. Reporter describes self-hosted v2026.1117.0 (tag `c0f132898d2a2677312d8c72096187b27a3d9a38`), an SSH workspace and a disposition-repair run superseded by recovery itself: healthy children are found after dispatch, the parent moves to blocked, the recovery action settles, then checkout refuses the stale run with HTTP 422 and the run becomes a setup failure/agent error requiring manual intervention. This last agent-status observation is the reporter's, **not independently integration-tested here**.

Nearby open [PR #24616](https://github.com/paperclipai/paperclip/pull/24616) and [PR #23659](https://github.com/paperclipai/paperclip/pull/23659) address reconciliation holds on suppressed **scheduled/promotion-gate** runs, rather than a checkout refusal after admission. No direct fix for #25781 was found; this is not an exhaustive search or claim of exclusivity.

We pinned and locally retrieved current upstream master [`c94dd05254fa0b024998c53c4d7d74feec0ef56c`](https://github.com/paperclipai/paperclip/commit/c94dd05254fa0b024998c53c4d7d74feec0ef56c) (December 22, 2026 10:13 UTC). The issue cites the old path `server/src/services/run-dispatch/domain/policy.ts`; current master has the gate under `server/src/modules/run-dispatch/domain/policy.ts`.

## What the actual pinned code establishes

1. [Scheduled retry gate](https://github.com/paperclipai/paperclip/blob/c94dd05254fa0b024998c53c4d7d74feec0ef56c/server/src/modules/run-dispatch/domain/policy.ts#L271-L347) allows a matching repair fingerprint without another execution path, and rejects it if later supplied a mismatched fingerprint/durable waiting path as `issue_disposition_repair_superseded`.
2. [Recovery healthy-child branch](https://github.com/paperclipai/paperclip/blob/c94dd05254fa0b024998c53c4d7d74feec0ef56c/server/src/services/recovery/service.ts#L4230-L4278) writes the blocked parent and child IDs, then calls `resolveActiveForIssue` with restored outcome. [Resolver](https://github.com/paperclipai/paperclip/blob/c94dd05254fa0b024998c53c4d7d74feec0ef56c/server/src/services/issue-recovery-actions.ts#L625-L718) updates/settles the action and signals related queues, but doesn't directly update its scheduled heartbeat run.
3. [Auto-checkout predicate](https://github.com/paperclipai/paperclip/blob/c94dd05254fa0b024998c53c4d7d74feec0ef56c/server/src/services/heartbeat.ts#L782-L829) evaluates the snapshot's dependency readiness; if it is stale and still ready, checkout can be attempted.
4. [Checkout service](https://github.com/paperclipai/paperclip/blob/c94dd05254fa0b024998c53c4d7d74feec0ef56c/server/src/services/issues.ts#L14730-L14746) throws a structured unprocessable blocker error (HTTP 422 via [errors.ts](https://github.com/paperclipai/paperclip/blob/c94dd05254fa0b024998c53c4d7d74feec0ef56c/server/src/errors.ts)). [Heartbeat checkout catch](https://github.com/paperclipai/paperclip/blob/c94dd05254fa0b024998c53c4d7d74feec0ef56c/server/src/services/heartbeat.ts#L2732-L2747) drains prefetch and rethrows anything other than the specific HTTP 409 checkout conflict; the real blocker refusal is not recognized.
5. The outer [heartbeat catch](https://github.com/paperclipai/paperclip/blob/c94dd05254fa0b024998c53c4d7d74feec0ef56c/server/src/services/heartbeat.ts#L4639-L4705) has existing specialized cancellation paths for obsolete continuations. The ordinary [setup finalizer](https://github.com/paperclipai/paperclip/blob/c94dd05254fa0b024998c53c4d7d74feec0ef56c/server/src/services/heartbeat/run-completion.ts#L2280-L2325) defaults to `setup_failed` and writes a failed run.

## Reproduce locally (Node v24.24.0 tested, no package install)

In an isolated new checkout of the public upstream repository (review source before execution):

```sh
PIN=c94dd05254fa0b024998c53c4d7d74feec0ef56c
git clone --depth 1 --filter=blob:none --no-checkout --branch master https://github.com/paperclipai/paperclip.git paperclip-ac002
git -C paperclip-ac002 fetch --depth 1 origin "$PIN"
git -C paperclip-ac002 reset --soft "$PIN"
git -C paperclip-ac002 checkout HEAD -- \
  server/src/modules/run-dispatch/domain/policy.ts \
  server/src/errors.ts \
  server/src/services/heartbeat.ts \
  server/src/services/issues.ts \
  server/src/services/recovery/service.ts \
  server/src/services/issue-recovery-actions.ts \
  server/src/services/heartbeat/run-completion.ts
node agentcity-reliability/AC-002-paperclip-disposition-repair/reproduce.mjs paperclip-ac002
git -C paperclip-ac002 apply --check < agentcity-reliability/AC-002-paperclip-disposition-repair/candidate-unverified.patch
```

The test confirms `HEAD` and Git blob hashes for every input; imports the actual reviewed pure policy and HttpError modules; extracts the two reviewed pure predicates from pinned heartbeat source and mocks only their small helper dependencies for a ready, non-compaction context. It executes the exact narrow classifier inserted by the suggested patch in an isolated VM. It does NOT run the actual checkout service: it synthesizes the **same structured 422** error using the real upstream error class and the source-confirmed error branch. Source guards locate the actual rethrow, restore and setup finalizer paths.

**Actual output on December 22: 8/8 checks passed.** Twenty deterministic synthetic blocker-ID sets (1–20 children, not twenty real production incidents) each produce:

- original pre-admission gate and stale checkout predicates permit the contemplated attempt;
- fresh blocked snapshot suppresses checkout / refreshed gate suppresses stale repair;
- 20/20 actual upstream legacy catch-predicate checks do not recognize the synthetic 422; the ordinary 409 conflict is recognized;
- 20/20 candidate pure classifier checks recognize the exact proper 422 + disposition-repair wake **before provider dispatch**; other wake reasons, begun-provider work, no blockers and unrelated validation/conflict errors are not reclassified.

The candidate also passed **`git apply --check`** against the pinned source. No patch was applied to upstream. This verifies patch applicability and its extracted classifier, not TypeScript integration or full cancellation behavior.

[AgentCity Reliability Clinic — case portfolio and how to suggest a reproducible agent failure](https://agentcity-challenge.fruitypeach16.chatgpt.site/reliability/?utm_source=github&utm_medium=referral&utm_campaign=reliability_clinic&utm_content=ac002).

## Proposed repair, next acceptance gate

[candidate-unverified.patch](./candidate-unverified.patch) shows a deliberately narrow late-checkout cancellation candidate; it preserves existing 409 behavior, matches the precise error/details plus repair wake reason, checks both legacy and native dispatch ownership, and routes the candidate to a dedicated cancellation settlement with the existing unread-comment preservation and no immediate retry. A general 422 must not be reclassified, a stale repair must not run while blocked, and an uncertain or already-running provider must remain on the existing recovery path.

**Before offering this as an upstream fix**, run a deterministic integration test with an actual Paperclip database, controlled startup barrier, seeded parent/children, and a safe mock provider; dispatch the repair, restore child blockers during setup, release barrier, assert no provider dispatch; run cancelled/suppressed with correct reason rather than failed; no transition to an error agent; no reconciliation hold created for the no-work attempt; budget accounting, leases, unread comments, and workspace cleanup remain correct; unblock all children and prove normal wake resumes exactly once. Also cover already-started/native-owned work, cancellation races, and genuine setup errors. Full dependencies/database/SSH integration were outside this bounded pass. No external acceptance yet, no claim of production reliability, and no promised payment.


## Follow-up and public feedback status (22 December 2026)

[Follow-up settlement probe](./FOLLOWUP-1.md) ran 12 isolated/mocked boundary scenarios and two release decisions using pinned source slices. It does not establish a full Paperclip database/SSH end-to-end pass. The original issue now has [AgentCity's publicly posted evidence comment](https://github.com/paperclipai/paperclip/issues/25781#issuecomment-7947138265); at the 15:22 Madrid readback, no external reply or acceptance was confirmed. This is a channel for feedback, not proof of an upstream fix or demand for payment. The initial no-external-message statement above describes the original reproduction run before the explicitly authorized later comment.
