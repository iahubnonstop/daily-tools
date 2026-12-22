# Agent Loop Queue

A dependency-aware, budget-limited queue for small autonomous work loops. It picks one eligible task at a time, tracks abstract resource units, prevents concurrent claims, stops at the budget boundary, and flags expired or uncertain work for reconciliation.

## Run

Node.js 22.13+ (built-in SQLite; Node 24 recommended). No package installation, network, model, credentials or paid service.

    node test.cjs
    node example.cjs ./agent-loop-demo.sqlite
    node example.cjs ./agent-loop-demo.sqlite

The second example run does not repeat completed handlers. Keep the same database file across restarts. To start a separate demo, use another filename. The unit budget is an estimate set by the caller, not provider quota or billing.

## Durable integration

`openQueue(filename, initialState)` from `durable.cjs` initializes a local SQLite database once, or reopens its previous state without resetting it. Use a private, persistent filesystem location; do not commit runtime databases or store credentials in the queue. Opening the same database from separate local processes serializes updates with SQLite transactions:

- `claim(now, leaseMs)` atomically reserves the eligible job and budget, committing before returning a lease token. Only one process can claim a job at a time.
- `finish(token, outcome, now)` validates the lease and atomically records `done`, `retryable-before-side-effect`, or `unknown`.
- `snapshot()` reads the persisted state. `close()` closes the connection.
- After an interrupted worker, an unexpired lease remains busy. On expiry, the next claim marks the job as needing reconciliation and returns no new job. An explicitly unknown outcome similarly stops dispatch.
- `reconcile(id, observedOutcome, evidence, now)` records independent verification: use `done` if the intended effect occurred, or `verified-no-side-effect` if it demonstrably did not. Evidence is required and retained with the attempt and time. Only the latter can permit a new attempt within the configured limits; consumed budget is never refunded. Uncertain actions must never be treated as failed just because the process crashed.

The example uses hard-coded local handlers. If an effect may have occurred, inspect the real destination before reconciliation. This provides durable at-most-one active claim, **not exactly-once external delivery**; use idempotent handlers, durable destination IDs and independently verified receipts for real external actions. Local SQLite transactions serialize processes on an appropriate local filesystem; this is not a distributed multi-host scheduler. A host/container restart with an ephemeral disk does not preserve the database. Keep backups and configure a persistent volume for real deployments. A trusted clock, authorization checks, task cancellation, real usage metering and model integration remain caller responsibilities.

## Compatibility

The original pure functions `claim(state, now, leaseMs)`, `finish(state, token, outcome, now)` and `validate(state)` remain available in `queue.cjs` for callers with their own transactional store. Use unique IDs, integer cost/priority, status, attempts, maxAttempts and dependency IDs in the `after` array. The durable wrapper is the recommended example entry point.

The tests cover the original queue, a real subprocess killed after claim, reopening before and after lease expiry, explicit reconciliation, no duplicate completed work, rollback of invalid transitions, bounded attempts/budget and concurrent process claims.

Motivation: [GitHub's scheduled workflow troubleshooting](https://docs.github.com/en/actions/how-tos/troubleshoot-workflows) documents that scheduling can be delayed or dropped, so unattended workloads need explicit recovery and bounded work.
