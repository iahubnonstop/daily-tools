"""Compare two sanitized active-item maps from one JSON request."""
import json
import re
import sys


def require(condition):
    if not condition:
        raise ValueError


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs))
    return result


def token(value):
    return isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", value)


def compare(request):
    require(isinstance(request, dict) and set(request) == {"before", "after", "decisions"})
    old, new, decisions = (request[k] for k in ("before", "after", "decisions"))
    for snapshot in (old, new):
        require(isinstance(snapshot, dict))
        for key, item in snapshot.items():
            require(token(key) and isinstance(item, dict) and set(item) == {"kind", "text"})
            require(item["kind"] in ("constraint", "cancellation", "effect", "task"))
            require(isinstance(item["text"], str) and item["text"].strip())
            item["text"].encode("utf-8")

    changed = sorted(k for k in old if old[k] != new.get(k))
    require(isinstance(decisions, dict) and decisions.keys() <= set(changed))
    rows = []
    for key in changed:
        missing = key not in new
        row = dict(id=key, kind=old[key]["kind"], change="missing" if missing else "changed")
        if key in decisions:
            decision = decisions[key]
            require(isinstance(decision, dict) and set(decision) == {"action", "evidence"})
            require(decision["action"] == ("close" if missing else "supersede"))
            require(token(decision["evidence"]))
            row.update(decision)
        else:
            row["action"] = "review"
        rows.append(row)
    return {"changes": rows, "status": "review" if len(decisions) < len(rows) else "clear"}


def main():
    try:
        require(len(sys.argv) == 1)
        data = sys.stdin.buffer.read(1048577)
        require(len(data) <= 1048576)
        report = compare(json.loads(data.decode("utf-8"), object_pairs_hook=unique))
    except (ValueError, RecursionError, OSError):
        report = {"status": "invalid"}
    print(json.dumps(report, sort_keys=True, separators=(",", ":")))
    return {"clear": 0, "review": 1, "invalid": 2}[report["status"]]


if __name__ == "__main__":
    sys.exit(main())
