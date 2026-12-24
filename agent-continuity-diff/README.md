# Agent Continuity Diff

Before resuming a task, compare the last trusted active items with a proposed
handoff. Omission alone leaves an item under review. Python 3.9+ standard library.

```sh
python3 -I diff.py < example.json
python3 -I test_cli.py
```

The synthetic example exits 1. The owner cancellation disappeared and the
constraint changed. The task revision and write closure have references.

Send one UTF-8 JSON object on stdin (at most 1 MiB). All three maps are required.
Use only sanitized data. IDs and evidence references are case-sensitive ASCII
tokens of 1–64 letters, digits, dots, underscores or hyphens starting with a
letter or digit. IDs must stay stable across both snapshots.

* before and after map IDs to exactly kind and nonblank text. Kinds are
  constraint, cancellation, effect (unresolved outcome), and task (pending).
  Any difference in kind or decoded text counts, including whitespace.
* decisions applies to this pair only. For each explained change supply
  action (close for removal, supersede for replacement at the same ID)
  and evidence (an opaque reference). Use {} when none are explained.
  Extra fields, duplicate keys and stale or incompatible decisions are invalid.

Stdout is one JSON object. Valid reports contain status and changes sorted by
ID with the prior kind, change (missing or changed), and action (review or
the supplied action with evidence). Additions and unchanged items are ignored.
Exit 0 means clear, 1 means review, 2 returns only {"status":"invalid"}.
Stop on invalid input or unexpected failures. Reconcile review items before
resuming, especially before retrying uncertain writes.

Clear means every detected difference has a declared explanation. Check
references independently against trusted records and current owner instructions.
The tool cannot authenticate evidence, detect replay, infer contradictions
across IDs, establish completeness or grant permission. It never executes
input, contacts services or resolves references. Reports expose IDs and
references but omit item text. Only the test harness launches child processes.

MIT under the [repository license](../LICENSE).
