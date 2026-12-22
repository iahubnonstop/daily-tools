"""Loss-aware checkpoint preflight for a strict, plain-JSON state contract.

Only inspects caller-owned in-memory state: never writes a checkpoint,
serializes an object, calls application-defined str/repr, or decodes pickle.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import json
import math
from typing import Any

_RESERVED = frozenset({"__pickled__", "__type__"})


@dataclass(frozen=True)
class Finding:
    code: str
    path: str
    detail: str


class CheckpointPreflightError(ValueError):
    def __init__(self, findings: tuple[Finding, ...]) -> None:
        self.findings = findings
        super().__init__("Checkpoint plain-JSON preflight refused: " + "; ".join(
            f"{f.code} at {f.path} ({f.detail})" for f in findings
        ))


def _kind(obj: object) -> str:
    t = type(obj)
    for k in (str, bool, int, float, tuple, list, dict, type(None)):
        if t is k:
            return k.__name__
    if issubclass(t, Enum):
        return "enum"
    return "custom/non-JSON"


def _known_spellings(key: object) -> tuple[str | None, str | None]:
    """Known (framework str(), stdlib JSON) spellings; never custom methods."""
    t = type(key)
    if t is str:
        return key, key
    if t is bool:
        return ("True", "true") if key else ("False", "false")
    if t is int or (t is float and math.isfinite(key)):
        try:
            return str(key), json.dumps(key, allow_nan=False)
        except (ValueError, OverflowError):
            return None, None
    if key is None:
        return "None", "null"
    # Tuples, enums, custom keys and nonfinite numbers are rejected independently.
    # Do not speculate about their spellings or execute a user-defined __str__.
    return None, None


def inspect_checkpoint_state(
    state: Any, *, max_depth: int = 64, max_nodes: int = 10_000,
    max_findings: int = 100, reveal_key_names: bool = True,
) -> tuple[Finding, ...]:
    """Inspect state intended for a no-loss plain-JSON checkpoint.

    Paths: $["escaped key"][list-index]{entry:index} (zero-based insertion order).
    Non-string keys are never displayed; entry indices identify their position.
    Use reveal_key_names=False when dictionary keys themselves are sensitive.

    Rejects unsupported values/subclasses, non-string keys, known collisions,
    reserved envelope names, cycles and nonfinite floats. Does not inspect custom
    objects, mappings or arbitrary properties; makes no pickle-safety promise.
    """
    for label, n, upper in (
        ("max_depth", max_depth, 128),
        ("max_nodes", max_nodes, 1_000_000),
        ("max_findings", max_findings, 1_000),
    ):
        if type(n) is not int or not 1 <= n <= upper:
            raise ValueError(f"{label} must be an integer from 1 to {upper}")
    if type(reveal_key_names) is not bool:
        raise ValueError("reveal_key_names must be bool")
    issues: list[Finding] = []
    active: set[int] = set()
    nodes = 0
    stopped = False

    def add(code: str, path: str, detail: str) -> None:
        nonlocal stopped
        if stopped:
            return
        if len(issues) >= max_findings:
            issues.append(Finding("finding_limit", "$", "inspection stopped; additional findings may exist"))
            stopped = True
        else:
            issues.append(Finding(code, path, detail))

    def entry_path(path: str, key: object, ordinal: int) -> str:
        if type(key) is str and reveal_key_names and len(key) <= 120:
            return path + "[" + json.dumps(key, ensure_ascii=True) + "]"
        return path + f"{{entry:{ordinal}}}"

    def visit(value: Any, path: str, depth: int) -> None:
        nonlocal nodes, stopped
        if stopped:
            return
        nodes += 1
        if nodes > max_nodes:
            add("node_limit", path, "inspection stopped; node budget exceeded")
            stopped = True
            return
        if depth > max_depth:
            add("depth_limit", path, "maximum depth exceeded")
            return
        t = type(value)
        if t is str or t is int or t is bool or value is None:
            if t is int and _known_spellings(value)[0] is None:
                add("integer_encoding_limit", path, "integer cannot be serialized within Python's digit limit")
            return
        if t is float:
            if not math.isfinite(value):
                add("nonfinite_float", path, "not a strict JSON number")
            return
        if t is not dict and t is not list and t is not tuple:
            add("unsupported_value", path, _kind(value) + " is not an exact JSON-native type")
            return
        if t is tuple:
            add("tuple_value", path, "tuple would become a list in plain JSON")
        ident = id(value)
        if ident in active:
            add("cycle", path, "container is already on the current ancestry path")
            return
        active.add(ident)
        try:
            if t is dict:
                framework: dict[str, int] = {}
                plain_json: dict[str, int] = {}
                for ordinal, (key, child) in enumerate(value.items()):
                    if stopped:
                        break
                    loc = entry_path(path, key, ordinal)
                    key_loc = path + f"{{entry:{ordinal}}}"
                    if type(key) is not str:
                        add("non_string_key", key_loc, _kind(key) + "; use an exact string key or an explicit application schema")
                    elif key in _RESERVED:
                        add("reserved_key", loc, "checkpoint envelope marker; not permitted by strict portable contract")
                    fw, js = _known_spellings(key)
                    for canonical, seen, policy in (
                        (fw, framework, "framework_str"),
                        (js, plain_json, "json"),
                    ):
                        if canonical is None:
                            continue
                        earlier = seen.get(canonical)
                        if earlier is not None:
                            add("key_collision", key_loc, f"{policy}: entry {earlier} and entry {ordinal} normalize to the same key")
                        else:
                            seen[canonical] = ordinal
                    visit(child, loc, depth + 1)
            else:
                for idx, child in enumerate(value):
                    if stopped:
                        break
                    visit(child, path + f"[{idx}]", depth + 1)
        finally:
            active.remove(ident)

    visit(state, "$", 0)
    return tuple(issues)


def require_checkpoint_state(state: Any, **options: Any) -> None:
    """Fail before any persistence call; do not mutate or sanitize state."""
    problems = inspect_checkpoint_state(state, **options)
    if problems:
        raise CheckpointPreflightError(problems)
