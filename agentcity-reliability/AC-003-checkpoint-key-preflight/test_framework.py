"""Independent storage-boundary fixture, only data created here is decoded."""
import enum
import importlib.metadata
import tempfile
from pathlib import Path
import unittest

from checkpoint_preflight import require_checkpoint_state, CheckpointPreflightError

from agent_framework import WorkflowCheckpoint, FileCheckpointStorage, InMemoryCheckpointStorage

class Stage(str, enum.Enum):
    READY = "ready"

class Tests(unittest.IsolatedAsyncioTestCase):
    async def both(self, state):
        self.assertEqual(importlib.metadata.version("agent-framework-core"), "1.29.0")
        cp = WorkflowCheckpoint(workflow_name="ac003-local-fixture", graph_signature_hash="fixture", state=state)
        memory = InMemoryCheckpointStorage()
        k = await memory.save(cp)
        a = (await memory.load(k)).state
        with tempfile.TemporaryDirectory() as d:
            writer = FileCheckpointStorage(d)
            k2 = await writer.save(cp)
            # New storage instance, actual durable file read; not an agent or a workflow execution.
            b = (await FileCheckpointStorage(d).load(k2)).state
        return a, b

    async def test_exact_string_keys_control(self):
        state = {"counters": {"1": 4}, "list": [True, None]}
        require_checkpoint_state(state)
        a,b = await self.both(state)
        self.assertEqual(a,b)
        self.assertEqual(b,state)

    async def test_int_tuple_bool_enum_nested_drift(self):
        state = {"nested": [{"ints": {7: "a"}, "tuples": {(2, 3): "b"},
                             "bools": {False: "c"}, "enums": {Stage.READY: "d"},
                             "phase": Stage.READY}]}
        a,b = await self.both(state)
        x,y=a["nested"][0],b["nested"][0]
        self.assertIs(type(next(iter(x["ints"]))),int)
        self.assertIs(type(next(iter(y["ints"]))),str)
        self.assertIs(type(next(iter(x["tuples"]))),tuple)
        self.assertIs(type(next(iter(y["tuples"]))),str)
        self.assertIs(type(next(iter(x["bools"]))),bool)
        self.assertIs(type(next(iter(y["bools"]))),str)
        self.assertIs(type(next(iter(x["enums"]))),Stage)
        self.assertIs(type(next(iter(y["enums"]))),str)
        self.assertIs(type(x["phase"]),Stage)
        self.assertIs(type(y["phase"]),str)
        print("storage drift:", [(k,type(next(iter(x[k]))).__name__,type(next(iter(y[k]))).__name__) for k in ("ints","tuples","bools","enums")],
              "enum value:",type(x["phase"]).__name__,type(y["phase"]).__name__)
        with self.assertRaises(CheckpointPreflightError):
            require_checkpoint_state(state)

    async def test_preflight_guards_actual_save_entry_point(self):
        with tempfile.TemporaryDirectory() as d:
            storage = FileCheckpointStorage(d)
            bad = {"outer": [{2: "value"}]}
            with self.assertRaises(CheckpointPreflightError):
                require_checkpoint_state(bad)
                await storage.save(WorkflowCheckpoint(workflow_name="guarded", graph_signature_hash="fixture", state=bad))
            self.assertEqual(list(Path(d).rglob("*.json")), [])
            good = {"outer": [{"2": "value"}]}
            require_checkpoint_state(good)
            cid = await storage.save(WorkflowCheckpoint(workflow_name="guarded", graph_signature_hash="fixture", state=good))
            self.assertEqual((await FileCheckpointStorage(d).load(cid)).state, good)
            self.assertEqual(len(list(Path(d).rglob("*.json"))), 1)

    async def test_existing_collision_and_reserved_envelopes(self):
        # The framework already preserves these self-generated built-in mappings,
        # via its existing envelope. Our strict portable contract rejects them;
        # that is a conservative choice, not a new upstream defect.
        state={"collision":{1:"a","1":"b"},"reserved":{"__type__":"literal"}}
        a,b = await self.both(state)
        self.assertEqual(a,b)
        self.assertEqual(b,state)
        self.assertIs(type(next(iter(b["collision"]))),int)
        with self.assertRaises(CheckpointPreflightError):
            require_checkpoint_state(state)

if __name__ == "__main__":
    unittest.main()
