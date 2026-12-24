import json
from pathlib import Path
import subprocess
import sys
import unittest


class Tests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(Path(__file__).with_name("example.json").read_bytes())

    def check(self, code, raw=None):
        result = subprocess.run(
            [sys.executable, "-I", str(Path(__file__).with_name("diff.py"))],
            input=raw if raw is not None else json.dumps(self.data).encode(),
            capture_output=True, check=False)
        self.assertEqual((result.returncode, result.stderr), (code, b""))
        report = json.loads(result.stdout)
        self.assertEqual(report["status"], ["clear", "review", "invalid"][code])
        self.assertNotIn(b"Verify", result.stdout)
        return report

    def test_example(self):
        rows = self.check(1)["changes"]
        self.assertEqual([(r["id"], r["change"], r["action"]) for r in rows], [
            ("check", "changed", "supersede"), ("export", "missing", "review"),
            ("scope", "changed", "review"), ("write", "missing", "close")])

    def test_unexplained(self):
        self.data["decisions"] = {}
        self.assertEqual([r["action"] for r in self.check(1)["changes"]], ["review"] * 4)

    def test_documented(self):
        self.data["after"].update({k: self.data["before"][k] for k in ("scope", "export")})
        self.assertEqual(len(self.check(0)["changes"]), 2)

    def test_additions(self):
        self.data.update(before={}, decisions={})
        self.assertEqual(self.check(0)["changes"], [])

    def test_stale(self):
        self.data["after"] = self.data["before"]
        self.check(2)

    def test_wrong_action(self):
        self.data["decisions"]["write"]["action"] = "supersede"
        self.check(2)

    def test_empty_reference(self):
        self.data["decisions"]["check"]["evidence"] = " "
        self.check(2)

    def test_duplicate(self):
        self.check(2, b'{"before":{},"before":{},"after":{},"decisions":{}}')

    def test_invalid(self):
        for raw in (b"{}", b"[]", b"\xff", b"{" + b" " * 1048576):
            self.check(2, raw)


if __name__ == "__main__":
    unittest.main()
