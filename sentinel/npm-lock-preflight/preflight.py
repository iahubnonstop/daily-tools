#!/usr/bin/env python3
"""Sentinel: offline, conservative npm lockfile-v3 intake metadata review."""
import argparse
import base64
import hashlib
import json
import math
import os
import re
import stat
import sys

MAX_BYTES = 2 * 1024 * 1024
MAX_PACKAGES = 5000
MAX_EDGES = 50000
PART = r"[a-z0-9][a-z0-9._~-]{0,213}"
NAME = re.compile(rf"(?:@{PART}/)?{PART}\Z")
VERSION = re.compile(r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?\Z")
SRI = re.compile(r"sha512-([A-Za-z0-9+/]{86}==)\Z")
EXACT = re.compile(VERSION.pattern)
# Recognize only simple npm version ranges (not validate their semantics).
RANGE_ATOM = re.compile(r"(?:[<>]=?|[=~^])?v?(?:[0-9]+|[xX*])(?:\.(?:[0-9]+|[xX*])){0,2}(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?\Z")
ADVICE = {
    "invalid-json": "Provide unique-key UTF-8 JSON with finite values.",
    "invalid-lock": "Use a lockfileVersion 3 npm package-lock.json with a root package record.",
    "size-limit": "Review this input in a separately bounded process; it exceeds the prototype's limit.",
    "nonregular-file": "Provide an explicit regular local file, not a link, directory or device.",
    "file-read": "Check access to an explicit local lockfile.",
    "record-shape": "Review this package record and regenerate the lock through a trusted process.",
    "package-path": "Review unexpected package paths, aliases or workspaces manually.",
    "root-mismatch": "Compare root name/version with top-level metadata before resolving the lock.",
    "unsupported-structure": "Review link, workspace, bundled or legacy dependency structures separately.",
    "version": "Review missing or non-exact package version metadata.",
    "source": "Require an independently trusted, canonical HTTPS npm registry tarball URL; review alternative sources.",
    "integrity": "Require a canonical SHA-512 SRI value; independently hash the downloaded archive before execution.",
    "install-hook": "Review package lifecycle scripts directly. In an isolated install, disable scripts.",
    "dependency-map": "Review invalid or unsupported dependency names, source specifications and ranges.",
    "dependency-missing": "Review an unresolved required dependency or missing ancestor package record.",
    "exact-version-mismatch": "Compare the recorded required exact version with its resolved package record.",
}

class InvalidJSON(ValueError):
    pass

def unique_object(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise InvalidJSON("duplicate")
        out[key] = value
    return out

def reject_constant(_):
    raise InvalidJSON("nonfinite")

def finite_float(value):
    number = float(value)
    if not math.isfinite(number):
        raise InvalidJSON("nonfinite")
    return number

def issue(code, index=None, field=None):
    item = {"code": code, "advice": ADVICE[code]}
    if index is not None:
        item["record_index"] = index
    if field is not None:
        item["field"] = field
    return item

def result(issues, count=0, digest=None):
    # No package names, paths, source URLs, raw specs or integrity values echoed.
    data = {"schema": "sentinel-lock-preflight/1", "status": "review-required" if issues else "metadata-checks-passed",
            "packages_examined": count, "finding_count": len(issues), "findings_omitted": max(0, len(issues) - 200), "issues": issues[:200],
            "limits": "Offline metadata only; not vulnerability scanning, archive verification, package behavior review or permission to execute."}
    if digest is not None:
        data["input_sha256"] = digest
    return data

def path_parts(path):
    if not isinstance(path, str) or len(path) > 1024:
        return None
    elements = path.split("/")
    names = []
    i = 0
    while i < len(elements):
        if elements[i] != "node_modules" or i + 1 >= len(elements):
            return None
        i += 1
        name = elements[i]
        if name.startswith("@"):
            i += 1
            if i >= len(elements):
                return None
            name += "/" + elements[i]
        if not NAME.fullmatch(name):
            return None
        names.append(name)
        i += 1
    return names or None

def key_for(names):
    return "/".join("node_modules/" + n for n in names)

def lookup(packages, names, dependency):
    # Try child tree then successive ancestor node_modules directories.
    for depth in range(len(names), -1, -1):
        key = key_for(names[:depth] + [dependency])
        if key in packages:
            return packages[key]
    return None

def canonical_sri(value):
    if not isinstance(value, str):
        return False
    m = SRI.fullmatch(value)
    if not m:
        return False
    try:
        raw = base64.b64decode(m.group(1), validate=True)
        return len(raw) == 64 and base64.b64encode(raw).decode() == m.group(1)
    except ValueError:
        return False

def simple_range(spec):
    if not isinstance(spec, str) or not spec or len(spec) > 256:
        return False
    # Only a conservative subset of npm semver syntax. Each alternative must
    # contain atom(s), or an explicit two-endpoint hyphen range.
    for alternative in spec.split("||"):
        tokens = alternative.split()
        if len(tokens) == 3 and tokens[1] == "-":
            tokens = [tokens[0], tokens[2]]
        if not tokens or not all(RANGE_ATOM.fullmatch(token) for token in tokens):
            return False
    return True

def check_bytes(raw):
    if len(raw) > MAX_BYTES:
        return result([issue("size-limit")])
    digest = hashlib.sha256(raw).hexdigest()
    try:
        lock = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object, parse_constant=reject_constant, parse_float=finite_float)
    except (UnicodeError, ValueError, RecursionError):
        return result([issue("invalid-json")], digest=digest)
    if not isinstance(lock, dict) or type(lock.get("lockfileVersion")) is not int or lock["lockfileVersion"] != 3:
        return result([issue("invalid-lock")], digest=digest)
    packages = lock.get("packages")
    if not isinstance(packages, dict) or not isinstance(packages.get(""), dict):
        return result([issue("invalid-lock")], digest=digest)
    if len(packages) - 1 > MAX_PACKAGES:
        return result([issue("size-limit")], digest=digest)
    issues = []
    root = packages[""]
    # v2 legacy dependency projection or workspace metadata is not interpreted.
    if "dependencies" in lock or "workspaces" in root or "workspaces" in lock:
        issues.append(issue("unsupported-structure", 0))
    for k in ("name", "version"):
        if k in lock and lock[k] != root.get(k):
            issues.append(issue("root-mismatch", 0, k))
    edge_count = 0
    total = 0
    # 0 is root; other indices follow original JSON order, excluding root.
    items = [("", root)] + [(k, v) for k, v in packages.items() if k != ""]
    for index, (path, rec) in enumerate(items):
        if index:
            total += 1
        if not isinstance(rec, dict):
            issues.append(issue("record-shape", index))
            continue
        names = path_parts(path) if path else []
        if names is None:
            issues.append(issue("package-path", index))
            continue
        if index and len(names) > 1 and key_for(names[:-1]) not in packages:
            issues.append(issue("dependency-missing", index, "ancestor"))
        if any(rec.get(flag) is not False and rec.get(flag) is not None for flag in ("link", "inBundle", "bundled")) or any(k in rec for k in ("bundleDependencies", "bundledDependencies", "workspaces")):
            issues.append(issue("unsupported-structure", index))
        if "hasInstallScript" in rec and rec["hasInstallScript"] is not False:
            issues.append(issue("install-hook", index))
        if index:
            name = names[-1]
            if "name" in rec and rec["name"] != name:
                issues.append(issue("package-path", index, "name"))
            version = rec.get("version")
            good_version = isinstance(version, str) and len(version) <= 128 and bool(VERSION.fullmatch(version))
            if not good_version:
                issues.append(issue("version", index))
            # Exact string comparison rejects alternate hosts, userinfo, query,
            # redirect-looking or escaped paths, and upstream name mismatch.
            expected = f"https://registry.npmjs.org/{name}/-/{name.rsplit('/',1)[-1]}-{version}.tgz" if good_version else None
            if expected is None or rec.get("resolved") != expected:
                issues.append(issue("source", index))
            if not canonical_sri(rec.get("integrity")):
                issues.append(issue("integrity", index))
        optional = rec.get("optionalDependencies", {})
        for field in ("dependencies", "devDependencies", "optionalDependencies", "peerDependencies"):
            if field not in rec:
                continue
            mapping = rec[field]
            if not isinstance(mapping, dict):
                issues.append(issue("dependency-map", index, field))
                continue
            edge_count += len(mapping)
            if edge_count > MAX_EDGES:
                return result([issue("size-limit")], total, digest)
            for dep, spec in mapping.items():
                if not NAME.fullmatch(dep) or not simple_range(spec):
                    issues.append(issue("dependency-map", index, field))
                    continue
                required = field == "dependencies" or (index == 0 and field == "devDependencies")
                if isinstance(optional, dict) and dep in optional:
                    required = False
                target = lookup(packages, names, dep)
                if required and target is None:
                    issues.append(issue("dependency-missing", index, field))
                elif required and EXACT.fullmatch(spec) and isinstance(target, dict) and target.get("version") != spec:
                    issues.append(issue("exact-version-mismatch", index, field))
    return result(issues, total, digest)

def read_file(path):
    # On POSIX, do not follow a final-component symlink; nonblocking avoids FIFO hangs.
    try:
        if not stat.S_ISREG(os.lstat(path).st_mode):
            return None, "nonregular-file"
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0))
        with os.fdopen(fd, "rb") as f:
            s = os.fstat(f.fileno())
            if not stat.S_ISREG(s.st_mode):
                return None, "nonregular-file"
            if s.st_size > MAX_BYTES:
                return None, "size-limit"
            raw = f.read(MAX_BYTES + 1)
        return raw, None
    except (OSError, ValueError):
        return None, "file-read"

def main(argv=None):
    parser = argparse.ArgumentParser(description="Review one explicit npm lockfile locally, without network or execution.")
    parser.add_argument("lockfile", metavar="LOCKFILE", help="explicit local package-lock.json")
    args = parser.parse_args(argv)
    raw, error = read_file(args.lockfile)
    report = result([issue(error)]) if error else check_bytes(raw)
    print(json.dumps(report, indent=2))
    return 2 if report["status"] == "review-required" else 0

if __name__ == "__main__":
    sys.exit(main())
