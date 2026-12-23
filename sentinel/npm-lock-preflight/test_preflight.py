#!/usr/bin/env python3
"""Synthetic metadata tests; no npm execution or network."""
import base64
import contextlib
import copy
import io
import json
import unittest
from unittest.mock import patch
import preflight as p

DIGEST = "sha512-" + base64.b64encode(b"\x08"*64).decode()

def pkg(name, version="1.0.0", **kw):
    d = {"version": version,
         "resolved": f"https://registry.npmjs.org/{name}/-/{name.rsplit('/',1)[-1]}-{version}.tgz",
         "integrity": DIGEST}
    d.update(kw)
    return d

def lock():
    return {"name":"demo", "version":"1.0.0", "lockfileVersion":3, "requires":True,
            "packages":{"":{"name":"demo","version":"1.0.0","dependencies":{"@scope/a":"1.0.0"}},
            "node_modules/@scope/a":pkg("@scope/a", dependencies={"b":"^1.0.0"}),
            "node_modules/b":pkg("b")}}

def check(obj):
    return p.check_bytes(json.dumps(obj).encode())

def codes(report):
    return {i["code"] for i in report["issues"]}

class PreflightTests(unittest.TestCase):
    def test_supported_lock(self):
        r=check(lock())
        self.assertEqual(r["status"],"metadata-checks-passed")
        self.assertEqual(r["packages_examined"],2)
        self.assertEqual(r["finding_count"],0)
    def test_deep_resolution(self):
        d=lock()
        d["packages"]["node_modules/@scope/a/node_modules/b"]=pkg("b")
        del d["packages"]["node_modules/b"]
        self.assertEqual(check(d)["status"],"metadata-checks-passed")
    def test_missing_ancestor(self):
        d=lock()
        d["packages"]["node_modules/nope/node_modules/child"]=pkg("child")
        self.assertIn("dependency-missing",codes(check(d)))
    def test_required_dependency_missing(self):
        d=lock();del d["packages"]["node_modules/b"]
        self.assertIn("dependency-missing",codes(check(d)))
    def test_exact_mismatch(self):
        d=lock();d["packages"][""]["dependencies"]["@scope/a"]="2.0.0"
        self.assertIn("exact-version-mismatch",codes(check(d)))
    def test_optional_absent(self):
        d=lock();d["packages"]["node_modules/b"]["optionalDependencies"]={"maybe":"1.0.0"}
        self.assertEqual(check(d)["status"],"metadata-checks-passed")
    def test_untrusted_urls_not_echoed(self):
        for url in ["http://registry.npmjs.org/b/-/b-1.0.0.tgz",
                    "https://registry.npmjs.org.evil.invalid/b/-/b-1.0.0.tgz",
                    "https://name:MOCK_SECRET@registry.npmjs.org/b/-/b-1.0.0.tgz",
                    "https://registry.npmjs.org/b/-/b-1.0.0.tgz?MOCK_SECRET=foo",
                    "https://registry.npmjs.org/bad/-/bad-1.0.0.tgz",
                    "git+https://example.invalid/repo.git","file:../path"]:
            with self.subTest(url=url):
                d=lock();d["packages"]["node_modules/b"]["resolved"]=url
                r=check(d)
                self.assertIn("source",codes(r))
                self.assertNotIn(url,json.dumps(r))
                self.assertNotIn("MOCK_SECRET",json.dumps(r))
    def test_bad_integrity(self):
        for digest in [None,"sha1-Abc","sha512-no","sha512-"+"A"*86,
                       DIGEST+" "+DIGEST,"sha512-"+"A"*85+"B=="]:
            with self.subTest(digest=digest):
                d=lock();d["packages"]["node_modules/b"]["integrity"]=digest
                self.assertIn("integrity",codes(check(d)))
    def test_install_hook(self):
        d=lock();d["packages"]["node_modules/b"]["hasInstallScript"]=True
        self.assertIn("install-hook",codes(check(d)))
    def test_workspaces_and_link(self):
        d=lock();d["packages"][""]["workspaces"]=["packages/*"]
        d["packages"]["node_modules/b"]["link"]=True
        self.assertIn("unsupported-structure",codes(check(d)))
    def test_nonstandard_path(self):
        d=lock();d["packages"]["packages/private"]=pkg("private")
        r=check(d);self.assertIn("package-path",codes(r))
        self.assertNotIn("packages/private",json.dumps(r))
    def test_bad_specs(self):
        for spec in ["npm:some@1.2.3","git+https://example.invalid/repo","file:../../private","workspace:*","thing4","latest"]:
            d=lock();d["packages"][""]["dependencies"]["@scope/a"]=spec
            self.assertIn("dependency-map",codes(check(d)))
    def test_root_mismatch(self):
        d=lock();d["name"]="something-else"
        self.assertIn("root-mismatch",codes(check(d)))
    def test_strict_json(self):
        for raw in [b'{"a":1,"a":2}',b'{"a":Infinity}',b'\xff',b'{"a":']:
            self.assertIn("invalid-json",codes(p.check_bytes(raw)))
    def test_overflow_float_rejected(self):
        raw = b'{"lockfileVersion":3,"packages":{"":{"x":1e999}}}'
        self.assertIn("invalid-json", codes(p.check_bytes(raw)))
    def test_version_and_limits(self):
        d=lock();d["lockfileVersion"]=2
        self.assertIn("invalid-lock",codes(check(d)))
        d=lock();d["packages"]["node_modules/b"]["version"]="latest"
        self.assertIn("version",codes(check(d)))
        self.assertIn("size-limit",codes(p.check_bytes(b" "* (p.MAX_BYTES+1))))
    def test_cli_status_and_output(self):
        for obj,expected in [(lock(),0), ({"lockfileVersion":2},2)]:
            with patch.object(p,"read_file",return_value=(json.dumps(obj).encode(),None)):
                output=io.StringIO()
                with contextlib.redirect_stdout(output):
                    code=p.main(["fake-lock.json"])
                self.assertEqual(code,expected)
                self.assertIn("status",json.loads(output.getvalue()))
    def test_output_is_bounded(self):
        d=lock()
        for i in range(250):
            d["packages"][f"node_modules/pkg{i}"]={}
        r=check(d)
        self.assertGreater(r["finding_count"],200)
        self.assertEqual(len(r["issues"]),200)
        self.assertEqual(r["findings_omitted"],r["finding_count"]-200)

if __name__ == "__main__":
    unittest.main()
