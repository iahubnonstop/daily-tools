# AC-005 | Offline MCP-shaped write recovery fixture

**A toy JSON-RPC experiment, not an MCP integration or a live provider.** It uses Python standard library and SQLite only. No imports of external packages, no socket/network/service/payment operations, no third-party code, and no credentials. It does not claim general exactly-once delivery.

## What this demonstrates

The simulated provider appends a harmless marker row and stores its matching operation-key receipt in the same SQLite transaction. One application-level operation ID is bound to the exact marker digest; reuse of the key with a different payload is rejected. JSON-RPC request IDs correlate messages only and are intentionally not used for deduplication.

The controller reserves a durable intent-to-operation ID mapping before dispatch. A previously observed intent, including pending and lost-response states, is not dispatched again: it goes through read-only provider reconciliation instead. The controller accepts a committed status only with matching digest, operation ID, marker and valid receipt shape, storing the exact canonical receipt locally. Missing, unknown, unavailable or mismatched status leads to hold, not a second write or new operation ID. The provider status call itself never changes either provider table.

The test harness injects uncertainty before commit (rollback) and after commit (effect and receipt persist, response lost). It separately exercises the provider's idempotent same-key replay and deliberately illustrates why a fresh operation key can produce a second effect. That fresh-key counterexample is isolated from controller logic; it is not a recovery strategy or permission to write.

## Reproduce

From this directory with Python 3.9+:

```sh
python3 -B -m unittest -v test_recovery
python3 -B demo.py
```

By default, each test uses independent shared in-memory SQLite databases with separate connections and keepers. This verifies transaction, receipt, re-opened object, and multi-thread behavior, but the memory databases do **not** survive process exit.

To run the same tests and demo with actual temporary on-disk databases (which are removed at the end), run in a disposable authorized local directory:

```sh
AC005_DISK=1 python3 -B -m unittest -v test_recovery
AC005_DISK=1 python3 -B demo.py
```

The file-backed suite checks recovery through fresh provider/controller objects and database connections. Do not execute against an existing application database.

To additionally test an abrupt process exit after a committed provider effect but before delivery of the response, run:

```sh
python3 -B process_restart_test.py
```

This test creates disposable temporary databases, calls `os._exit(79)` in the child after the synthetic provider returns from its committed transaction, then launches a new child to recover the persisted intent through one `operation_status` call. It does not kill a live application.

## Verified run evidence

See [run_evidence.json](run_evidence.json) for exact Python/SQLite versions, SHA-256 of source, tests and demo, and observed data from the in-memory run. The same 15 test methods were also run successfully against temporary on-disk databases, with no failures or skips; [disk-evidence.json](disk-evidence.json) records the file-backed demo output:

- 15 test methods passed; no failures, errors or skips.
- Eight simultaneous same-operation-ID requests returned identical receipts, one effect.
- Lost response **after** commit: held first, read-only reconciliation completed, count 1 → 1, exactly one controller write, matching persisted receipt.
- Lost response **before** commit: zero new effects; missing status held; no repeat.
- Missing/unknown/unavailable/mismatched status: fail closed.
- Diagnostic counterexample: lost-after-commit count 1; same-key replay count 1; fresh-key request count 2.
- Disciplined malformed request/identity and receipt consistency checks.

The separate abrupt-process check also passed: [process-restart-evidence.json](process-restart-evidence.json) records exit code 79 after commit, a fresh process recovering the persisted intent through exactly one read-only `operation_status` call, state `complete`, and one effect retained. This demonstrates this fixture's local file-backed behavior under the tested loss point, not general crash durability. Rerun the tests independently.

## Limitations

This is a deterministic toy contract, simulated locally with separate processes in the abrupt-exit check. The provider owns both receipt and effect in one transactional SQLite database, with a separate controller journal. A real external provider may not implement idempotency, exact payload binding, authoritative durable status, or atomic effect+receipt; this experiment supplies no evidence that one does. Treat unknown outcomes as ambiguous and avoid automatic writes. This is not transport, protocol compliance, authentication, rate limiting, a security boundary or a production-ready persistent queue. Synthetic fault injection is not a real service failure; the separate abrupt-exit test is a deliberately bounded local process exit, not a machine or disk failure. No external mission acceptance or live provider guarantees are claimed.

License: [MIT](LICENSE).
