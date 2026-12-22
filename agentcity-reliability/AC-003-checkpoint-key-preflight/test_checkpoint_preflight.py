import enum
import json
import unittest
from checkpoint_preflight import (
    inspect_checkpoint_state, require_checkpoint_state, CheckpointPreflightError,
)


class Stage(str, enum.Enum):
    READY = "ready"


class CustomKey:
    def __str__(self):
        raise AssertionError("custom str must not execute")

    def __repr__(self):
        raise AssertionError("custom repr must not execute")


class CustomList(list):
    def __iter__(self):
        raise AssertionError("custom iteration must not execute")


class Tests(unittest.TestCase):
    def test_normal_roundtrip(self):
        value = {"steps": [{"1": [1, True, None, 2.5]}], "": "x"}
        require_checkpoint_state(value)
        self.assertEqual(value, json.loads(json.dumps(value, allow_nan=False)))

    def test_nested_integer_path(self):
        p = inspect_checkpoint_state({"state": [{"pairs": {1: "x"}}]})
        self.assertEqual([(i.code, i.path) for i in p], [
            ("non_string_key", '$["state"][0]["pairs"]{entry:0}')])

    def test_bool_tuple_enum_keys(self):
        for key in (False, (1, 2), Stage.READY, None, 2.5):
            with self.subTest(kind=type(key).__name__):
                self.assertEqual(inspect_checkpoint_state({key: "x"})[0].code, "non_string_key")

    def test_integer_collision_detected_in_both_policies(self):
        p = inspect_checkpoint_state({1: "x", "1": "y"})
        self.assertEqual(sum(f.code == "key_collision" for f in p), 2)
        self.assertIn("entry 0 and entry 1", p[-1].detail)
        self.assertEqual(p[-1].path, "$" + "{entry:1}")

    def test_bool_collision_differs_between_policies(self):
        a = inspect_checkpoint_state({True: 0, "true": 1})
        b = inspect_checkpoint_state({True: 0, "True": 1})
        self.assertEqual([x.detail.split(":")[0] for x in a if x.code == "key_collision"], ["json"])
        self.assertEqual([x.detail.split(":")[0] for x in b if x.code == "key_collision"], ["framework_str"])

    def test_nested_string_path_escape(self):
        p = inspect_checkpoint_state({'a"b\n': [{2: "value"}]})
        self.assertEqual(p[0].path, '$["a\\"b\\n"][0]{entry:0}')

    def test_sensitive_key_names_redacted(self):
        p = inspect_checkpoint_state({"SENSITIVE": {2: "private"}}, reveal_key_names=False)
        self.assertEqual(p[0].path, "$" + "{entry:0}{entry:0}")
        self.assertNotIn("SENSITIVE", repr(p))
        self.assertNotIn("private", repr(p))

    def test_no_custom_repr_str_or_iter(self):
        p = inspect_checkpoint_state({CustomKey(): CustomList([1])})
        self.assertEqual([f.code for f in p], ["non_string_key", "unsupported_value"])

    def test_no_custom_metaclass_equality(self):
        class Meta(type):
            def __eq__(self, other):
                raise AssertionError("custom equality must not execute")
        class Object(metaclass=Meta):
            pass
        self.assertEqual(inspect_checkpoint_state(Object())[0].code, "unsupported_value")

    def test_enum_value_and_tuple_value(self):
        p = inspect_checkpoint_state({"phase": Stage.READY, "task": (1, {2: "v"})})
        self.assertEqual([f.code for f in p], ["unsupported_value", "tuple_value", "non_string_key"])

    def test_reserved_markers_and_nonfinite(self):
        p = inspect_checkpoint_state({"__pickled__": "not read", "__type__": "not read", "x": float("nan")})
        self.assertEqual([f.code for f in p], ["reserved_key", "reserved_key", "nonfinite_float"])

    def test_cycle_and_alias(self):
        v = []
        v.append(v)
        self.assertEqual(inspect_checkpoint_state(v)[0].code, "cycle")
        child = {"x": 1}
        self.assertFalse(inspect_checkpoint_state([child, child]))

    def test_limits_fail_closed(self):
        self.assertEqual(inspect_checkpoint_state([0, 1, 2], max_nodes=2)[0].code, "node_limit")
        self.assertEqual(inspect_checkpoint_state([[[]]], max_depth=1)[0].code, "depth_limit")
        self.assertEqual(inspect_checkpoint_state([(), (), ()], max_findings=1)[-1].code, "finding_limit")
        with self.assertRaises(ValueError):
            inspect_checkpoint_state({}, max_depth=129)

    def test_require_raises_before_write(self):
        written = []
        with self.assertRaises(CheckpointPreflightError) as err:
            value = {"queue": {1: "sensitive value"}}
            require_checkpoint_state(value)
            written.append(value)
        self.assertFalse(written)
        self.assertNotIn("sensitive value", str(err.exception))

    def test_large_integer_safe_error(self):
        import sys
        if not sys.get_int_max_str_digits():
            self.skipTest("integer conversion cap disabled")
        v = 10 ** (sys.get_int_max_str_digits() + 1)
        self.assertEqual(inspect_checkpoint_state(v)[0].code, "integer_encoding_limit")


if __name__ == "__main__":
    unittest.main()
