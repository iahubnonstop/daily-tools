# AC-002 follow-up: cancellation routing, not end-to-end integration

Tested December 22, 2026 with Node v24.24.0 against upstream Paperclip commit `c94dd05254fa0b024998c53c4d7d74feec0ef56c`. Downloaded the exact candidate patch from the published AC-002 history, applied it on a disposable checkout, and executed the new [settlement-probe.mjs](./settlement-probe.mjs). No dependency installation, provider API, SSH access, credential access, or upstream communication.

## Reproduce

From the case directory (absolute paths recommended):

```sh
git clone https://github.com/paperclipai/paperclip.git /tmp/ac002-paperclip
git -C /tmp/ac002-paperclip checkout --detach c94dd05254fa0b024998c53c4d7d74feec0ef56c
git -C /tmp/ac002-paperclip apply --check "$PWD/candidate-unverified.patch"
git -C /tmp/ac002-paperclip apply "$PWD/candidate-unverified.patch"
node settlement-probe.mjs /tmp/ac002-paperclip
git -C /tmp/ac002-paperclip diff --check
```

The probe directly executes slices of the original and patched checkout/outer catch blocks, the original run-control post-write cancellation block, actual cancellation metadata and agent status rules, and the original wake queue's pure release-recovery policy. It mocks the actual database terminal write and effects. All 12 scenarios and two release-policy assertions passed; exit code 0; diff check passed.

| Observed call or policy | Original catch | Patched catch |
| --- | --- | --- |
| Read-only prefetch drain | called | called |
| Budget pre-lease failure attempt marker | called | called |
| Preserve for failure; failRunSetup | called | not called |
| Attempt to preserve undelivered comments | not called | called |
| Cancel with issue_disposition_repair_superseded | not called | called |
| Mock successful terminal write: wake status | not exercised | cancelled |
| Expected cancellation lifecycle event | not exercised | info |
| Release with suppressImmediateRecovery | not exercised | true |
| Agent status pure policy given outcome | error | idle |
| Next queued run scheduler invocation | not exercised | called once |

Other wake reasons, started legacy/native providers, generic validation, and missing/empty blocker IDs retain the failure route. Held native ownership retains its dedicated route. A mocked no-op second terminal write does not repeat settlement effects. Comment-defer failure is logged and cancellation continues. Ordinary 409 conflict is preserved. Active local execution leaves lease cleanup to unwinding. The pure wake release-recovery policy returns released for a disposition repair even without the new suppression flag: this is existing upstream safety, not a new improvement.

## Limits

This is **not** a passed database-backed integration test. The complete workspace requires pinned pnpm 9.15.4 (local installed 11.25.0), many packages, and a PostgreSQL test runtime absent locally; we chose the dependency-free bounded test instead. Actual run-control provider ownership, DB transition, budget metrics and reconciliation hold, comment persistence, environment release, and exactly-one dependency-resolution wake are **not verified** here. Taking the cancellation path still calls the pre-lease failure marker; the existing budget source excludes that outcome from several normal attempted-run counters, but no SQL was executed. A local cancellation routing probe cannot establish correctness of the real concurrent write or eliminate the need for the seeded DB/barrier fixture.

Next: local integration with an actual repair run admitted, then healthy-child dependency restore while checkout is paused; assert terminal state and resource/hold cleanup, then settle blockers and observe exactly one normal wake, with real DB rows and a fake provider. No upstream submission or acceptance is claimed.
