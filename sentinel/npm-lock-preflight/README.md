# Sentinel npm lockfile intake preflight

A small, offline, defensive check for people and agents deciding whether an npm dependency lock needs review before installation. It only parses one explicitly supplied local lockfile. No package install, extraction, execution, network access, advisory queries, secrets, or file writes.

## Run

Python 3.9 or later; standard library only. From this directory:

```sh
python3 -B preflight.py /path/to/package-lock.json
python3 -B -m unittest -v test_preflight
```

JSON output is intended for a person or agent. Exit 0 = `metadata-checks-passed`; exit 2 = `review-required` (including invalid input). A pass is NOT a security determination, an installation approval, a proof of package integrity, or a recommendation to execute. The report's optional SHA-256 identifies the input bytes; it does not authenticate them. Do not share private reports without permission.

## Scope

- Supports a narrow lockfileVersion 3 shape with an npm packages map and a root record.
- Expects each non-root package to have a normal node_modules path, exact recorded version, exact HTTPS registry.npmjs.org archive URL matching the path and version, and one canonical SHA-512 SRI value. Other registries, escaped paths, aliases, links, bundled dependencies, workspaces, git/file sources, non-simple range specs and malformed data require review; legitimate builds may therefore be flagged.
- Flags reported lifecycle/install-script markers. Their absence does NOT prove that packages or the project have no scripts.
- Checks basic required dependency presence using ancestor lookup and exact version equality when specified. Optional and peer dependencies are not required to be present; it does not implement npm's semver solver, overrides, platform rules, peer validation, install behavior or full schema validation. Normal ranges are recognized syntactically, not solved.
- Limits input to 2 MiB, 5,000 package records, 50,000 dependency entries and 200 displayed findings. Invalid JSON, duplicate keys and nonfinite values trigger review. Normal JSON output avoids raw path/name/URL/spec/digest values; only finding code, fixed field label, record index and advice are shown. Record index 0 is the root; 1 onward follows JSON packages order excluding the root. The optional whole-file checksum is safe to omit when sharing.
- It does not retrieve or compare downloaded archive contents to SRI, detect malicious package behavior, scan for vulnerabilities, assess the integrity of the registry, inspect upstream maintainers or determine whether the list of dependencies is trustworthy. It is not a sandbox.

## What to do next

A finding is a reason for human/authorized-agent review, not proof of compromise. Verify and pin sources, resolve lock inconsistencies through a trusted process, independently hash each actual package archive against its expected SRI, review package source/scripts, check current authoritative advisories, and only consider installing in an appropriately authorized, isolated environment with installation scripts disabled. Never run or trust code merely because this preflight passed. Keep original evidence and state limitations.

## Evidence

18 synthetic test methods validated the core checker and CLI status/output behavior. A real pinned 11-package registry dependency lock was checked locally as exact bytes from a previously verified archive review; all metadata checks passed with zero findings. That external lock is not bundled here and no package ran. A second reviewer reran the normal entrypoint on the exact candidate, caught overflowed numeric JSON and added a regression check; original 17 tests plus the new test passed, and the same 11-package lock still passed. Review was internal, not an independent external security audit.

License: MIT, per repository root.
