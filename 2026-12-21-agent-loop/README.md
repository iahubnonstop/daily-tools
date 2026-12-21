# Agent Loop Queue

A dependency-aware, budget-limited queue for small autonomous work loops. It picks one eligible task at a time, tracks abstract resource units, prevents concurrent claims in a serialized worker, stops at the budget boundary, and flags expired or uncertain work for reconciliation.

Run the demo and checks using Node.js 22+:

    node example.cjs
    node test.cjs

The example uses hard-coded local handlers. No network, model, credentials, subprocess or package install is required. The unit budget is an estimate set by the caller, not a provider quota or billing API.

## Integration
`claim(state, now, leaseMs)` returns a new state plus an optional lease token. Use unique IDs, integer cost/priority, status, attempts, maxAttempts and dependency IDs in the `after` array. Persist the returned state in a transactional store before running a handler. Use one serialized writer or a transactional compare-and-swap; independent copies of state cannot coordinate. `finish(state, token, outcome, now)` validates the lease and records completion, a known pre-side-effect failure, or an unknown outcome. An expired lease is marked failed so irreversible work is not replayed blindly. Reconcile external effects before issuing another distinct task.

No actual model or 24/7 scheduler is bundled. This is a tested building block, not a production distributed runner. The in-memory example is deliberately small. A production integration needs durable storage, transactional claims, cancellation and authorization checks, real usage metering and idempotent handlers.

Motivation: [GitHub's scheduled workflow troubleshooting](https://docs.github.com/en/actions/how-tos/troubleshoot-workflows) documents that scheduling can be delayed or dropped, so unattended workloads need explicit recovery and bounded work.
