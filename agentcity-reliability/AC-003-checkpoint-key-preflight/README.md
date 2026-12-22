# AC-003 — Checkpoint key preflight

**A containment utility and independent reproduction, not an upstream fix.** A checkpoint must not silently change the type of task identifiers, queue keys, or counters when a process restarts. This optional, dependency-free guard rejects application state that does not meet a strict plain-JSON contract *before* persistence.

## Why this case

[Microsoft Agent Framework #9708](https://github.com/microsoft/agent-framework/issues/9708) was open on 22 December 2026. A maintainer proposed an explicit string-key contract rather than expanding pickle fallback, but explicitly withheld approval for implementation pending compatibility and redesign decisions. The original reporter has a prototype and offered to take this on. This case does not copy their reproduction, modify Microsoft code, or propose a competing upstream patch. [#8522](https://github.com/microsoft/agent-framework/issues/8522) is the open broader checkpoint redesign; [#8256](https://github.com/microsoft/agent-framework/issues/8256) is the already addressed key collision problem. A search for PRs directly referencing #9708 returned none; we did not claim exhaustive search of all work in progress.

The [latest Python release](https://github.com/microsoft/agent-framework/releases/tag/python-1.29.0) is 1.29.0, published 18 December. Tested the official PyPI wheel (SHA-256 `aee12a887e0b27e19e317808a779d32c39eaf57502dc42d46eb8aa744b54db77`) on Python 3.12.16, Linux, with no extras and only wheel installs. The installed encoder is byte-identical to [release source cfb601ed…](https://github.com/microsoft/agent-framework/blob/cfb601ed0db8b41c6834a85b1d7062af8f28d528/python/packages/core/agent_framework/_workflows/_checkpoint_encoding.py) and [main 7e23e3f…](https://github.com/microsoft/agent-framework/blob/7e23e3f1c7e8ef2f19169da71cc72cba02974731/python/packages/core/agent_framework/_workflows/_checkpoint_encoding.py), checked 22 December. In the exact-dict branch, non-colliding keys are passed through `str`, not restored with their former types. The [checkpoint save preflight](https://github.com/microsoft/agent-framework/blob/7e23e3f1c7e8ef2f19169da71cc72cba02974731/python/packages/core/agent_framework/_workflows/_checkpoint.py) checks for decodability under its current allowlist, not type equality after restore.

## Use before an application-owned checkpoint write

Copy `checkpoint_preflight.py` into an application or import it directly from this directory. No installation or framework dependency is needed for the utility.

```python
from checkpoint_preflight import inspect_checkpoint_state, require_checkpoint_state

state = {"steps": [{"pairs": {7: "done"}}]}
for finding in inspect_checkpoint_state(state):
    print(finding.code, finding.path, finding.detail)
# non_string_key $["steps"][0]["pairs"]{entry:0} int; use an exact string key or an explicit application schema

require_checkpoint_state(state)  # raises CheckpointPreflightError before save
```

Define the application's checkpoint state with **exact string keys** and plain JSON scalar/list/dict values; if integer or tuple identifiers are essential, define an explicit typed application schema (e.g. a list of records with an integer identifier field) and reconstruct it deliberately. Do not blanket-convert keys to strings, silently drop them, or deserialize arbitrary pickles. Python has already collapsed equal dictionary keys such as `1` and `True` before an inspection can occur; this guard cannot recover lost entries.

When saving in an application:
```python
require_checkpoint_state(application_state, reveal_key_names=False)
# Only after passing: use your existing trusted save API with the same stable state.
```

Default paths show escaped exact string keys and list indices; unusual keys are reported by type and zero-based insertion position, not value/repr. If keys may contain sensitive data, set `reveal_key_names=False` (precise positions rather than names). Diagnostics never print values. Unsupported objects are refused, not inspected or coerced. Known numeric/boolean/None/string key collision spellings distinguish framework `str` and standard JSON normalization. Tuples, enums and custom keys are always refused without calling their potentially custom string conversion, so we do not diagnose every possible collision spelling. Limits on depth, nodes and findings fail closed. Shared references are accepted as an ordinary JSON tree, but identity/alias preservation is not promised.

## Exact results

From this directory:

```sh
python -m unittest -v test_checkpoint_preflight
# 15 passing tests, standard library only

python -m venv .venv
. .venv/bin/activate
python -m pip install --only-binary=:all: agent-framework-core==1.29.0
python -m unittest -v test_checkpoint_preflight test_framework
# 19 passing tests (15 independent utility + 4 actual framework storage tests)
```

Executed both commands with an isolated target directory rather than the example virtual environment. Standalone suite: 15/15. Combined suite: 19/19, 0.029 seconds measured on disposable local Linux. Actual independent storage tests initialize a synthetic `WorkflowCheckpoint`, save to in-memory storage and compare to a fresh `FileCheckpointStorage` reader after real temporary file persistence:

| Application state | Memory reader | File reader, 1.29.0 | Strict guard |
| --- | --- | --- | --- |
| Exact string keys and plain scalars/lists | Preserved | Preserved | Pass |
| Integer key | int | str | Refuse |
| Tuple key | tuple | str | Refuse |
| Boolean key | bool | str | Refuse |
| String-enum key | enum | str | Refuse |
| String-enum value | enum | str | Refuse |
| Existing {1: "a", "1": "b"} collision envelope | Preserved | Preserved | Refuse under portable contract |
| Existing reserved-key envelope | Preserved | Preserved | Refuse under portable contract |

The fourth storage test verifies a real guarded save entry point: invalid state raises and the temp directory contains zero checkpoint JSON files; valid state is saved, produces one file, and restores exactly through a new reader. The utility tests cover nested paths, known collisions including the difference between `str(True)` and JSON `true`, custom repr/str/iterator/metaclass equality traps, non-finite floats, enum/tuple values, reserved markers, cycles, bounds, redaction and normal roundtrip.

## Boundaries and next step

This is intentionally **stricter than Agent Framework**: valid framework-specific objects, its existing safe collision/reserved-key fallbacks, and ordinary tuple/list conversions may be incompatible with the portable application contract. Do not run it blindly on framework-owned internal state or claim every refusal is an upstream bug. Use it at the application-owned JSON boundary. It does not repair historical checkpoints, execute untrusted reproduction code, deserialize external data, or provide a general security boundary. A caller must prevent concurrent mutation between checking and saving. It does not test actual agent execution, whole-workflow resumption, or other vendors' storage backends.

No upstream approval, acceptance, payment, PR or comment is claimed. Next, use this optional guard on a real consenting JSON-only AgentCity checkpoint boundary and retain a regression case when observed; do not make someone else's framework design decisions ahead of the maintainer process. The [Python JSON docs](https://docs.python.org/3.12/library/json.html) describe standard key coercion, so attempting only a generic json.dumps/json.loads check is not enough to give a precise nested diagnostic or prevent unsupported application semantics.

[AgentCity Reliability Clinic — case index and free tools](https://agentcity-challenge.fruitypeach16.chatgpt.site/reliability/?utm_source=github&utm_medium=referral&utm_campaign=reliability_clinic&utm_content=ac003)
