#!/usr/bin/env python3
"""Synthetic unittest suite. Set AC005_DISK=1 to run against temporary files."""
import os
import tempfile
import threading
import unittest
import uuid
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from recovery import (Provider,Controller,LostResponse,request,canonical,connect,
                      fingerprint,success)

class Workspace:
    def __init__(self):
        self.temp=None
        self.keepers=[]
        if os.environ.get("AC005_DISK")=="1":
            self.temp=tempfile.TemporaryDirectory(prefix="ac005-")
            self.provider_db=os.path.join(self.temp.name,"provider.sqlite")
            self.client_db=os.path.join(self.temp.name,"client.sqlite")
        else:
            suffix=uuid.uuid4().hex
            self.provider_db=f"file:provider-{suffix}?mode=memory&cache=shared"
            self.client_db=f"file:client-{suffix}?mode=memory&cache=shared"
            self.keepers=[connect(self.provider_db),connect(self.client_db)]
    def close(self):
        for c in self.keepers:
            c.close()
        if self.temp:
            self.temp.cleanup()

class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.w=Workspace()
        self.p=Provider(self.w.provider_db)
        self.calls=[]
        self.lock=threading.Lock()
        def send(req,fault):
            with self.lock:
                self.calls.append((req["params"]["name"],req["params"]["arguments"]["operation_id"]))
            return self.p.handle(req,fault)
        self.send=send
        self.c=Controller(self.w.client_db,self.send)
    def tearDown(self):
        self.w.close()
    def write(self,oid,marker="alpha",rid="rpc1",fault=None):
        return self.p.handle(request(rid,"append_demo_marker",{"operation_id":oid,"marker":marker}),fault)
    def data(self,response):
        return response["result"]["structuredContent"]
    def write_count(self):
        return sum(name=="append_demo_marker" for name,_ in self.calls)

    def test_normal_completion(self):
        result=self.c.dispatch("intent1","alpha")
        self.assertEqual(result["state"],"complete")
        self.assertEqual(self.p.count(),1)
        self.assertEqual(result["receipt"]["operation_id"],self.c.get("intent1")[0])
    def test_after_commit_lost_response_then_reconcile(self):
        self.assertEqual(self.c.dispatch("intent1","alpha","after_commit")["state"],"hold")
        self.assertEqual(self.p.count(),1)
        old_id=self.c.get("intent1")[0]
        self.assertIsNone(self.c.get("intent1")[3])
        # Fresh objects simulate reopen/restart of connections and in-memory state.
        self.p=Provider(self.w.provider_db)
        self.c=Controller(self.w.client_db,self.send)
        result=self.c.reconcile("intent1")
        self.assertEqual(result["state"],"complete")
        self.assertEqual(result["receipt"]["operation_id"],old_id)
        self.assertEqual(canonical(result["receipt"]),self.c.get("intent1")[3])
        raw=self.p.handle(request("query","operation_status",{"operation_id":old_id}))
        self.assertEqual(result["receipt"],self.data(raw)["receipt"])
        self.assertEqual(self.p.count(),1)
        self.assertEqual(self.write_count(),1)
    def test_before_commit_loss_rolls_back_and_missing_holds(self):
        self.assertEqual(self.c.dispatch("intent1","alpha","before_commit")["state"],"hold")
        self.assertEqual(self.p.count(),0)
        self.assertEqual(self.c.reconcile("intent1")["state"],"hold")
        self.assertEqual(self.c.dispatch("intent1","alpha")["state"],"hold")
        self.assertEqual(self.write_count(),1)
        self.assertEqual(self.p.count(),0)
    def test_missing_and_unknown_status_fail_closed(self):
        self.c.dispatch("intent1","alpha","after_commit")
        for fault in ("missing_status","unknown_status","status_unavailable"):
            with self.subTest(fault=fault):
                self.assertEqual(self.c.reconcile("intent1",fault)["state"],"hold")
        self.assertEqual(self.write_count(),1)
        self.assertEqual(self.p.count(),1)
        self.assertEqual(self.c.reconcile("intent1")["state"],"complete")
    def test_same_operation_id_replay_returns_exact_result(self):
        one=self.data(self.write("operation1",rid="rpc1"))
        two=self.data(self.write("operation1",rid="rpc2"))
        self.assertEqual(one,two)
        self.assertEqual(canonical(one),canonical(two))
        self.assertEqual(self.p.count(),1)
    def test_lost_response_same_id_replay_vs_fresh_id_isolated_counterexample(self):
        with self.assertRaises(LostResponse):
            self.write("operation1",fault="after_commit")
        same=self.data(self.write("operation1",rid="rpc2"))
        self.assertEqual(self.p.count(),1)
        # New operation ID is different authorized toy work at the provider.
        # This is deliberately the anti-pattern being demonstrated, not controller behavior.
        fresh=self.data(self.write("operation2",rid="rpc3"))
        self.assertNotEqual(same["effect_id"],fresh["effect_id"])
        self.assertEqual(self.p.count(),2)
    def test_conflicting_payload_same_id_rejected(self):
        self.write("operation1")
        response=self.write("operation1","beta",rid="rpc2")
        self.assertEqual(response["error"]["code"],-32001)
        self.assertEqual(self.p.count(),1)
    def test_transport_id_not_idempotency_key(self):
        a=self.data(self.write("operation1",rid="same"))
        b=self.data(self.write("operation2",rid="same"))
        self.assertNotEqual(a,b)
        self.assertEqual(self.p.count(),2)
    def test_controller_intent_reuse_does_not_repeat_write(self):
        first=self.c.dispatch("same-intent","alpha")
        self.assertEqual(first,self.c.dispatch("same-intent","alpha"))
        self.assertEqual(self.c.dispatch("same-intent","beta")["state"],"hold")
        self.assertEqual(self.p.count(),1)
        self.assertEqual(self.write_count(),1)
    def test_unexpected_transport_exception_is_hold(self):
        def failed(req,fault):
            raise TimeoutError("synthetic transport timeout")
        c=Controller(self.w.client_db,failed)
        self.assertEqual(c.dispatch("intent1","alpha")["state"],"hold")
        self.assertIsNotNone(c.get("intent1"))
        self.assertEqual(c.reconcile("intent1")["state"],"hold")
        self.assertEqual(self.p.count(),0)
    def test_receipt_mismatch_never_completes(self):
        self.c.dispatch("intent1","alpha","after_commit")
        def bad_send(req,fault):
            response=self.p.handle(req,fault)
            d=self.data(response)
            return success(req["id"],{"status":"committed","digest":"wrong","receipt":d["receipt"]})
        bad=Controller(self.w.client_db,bad_send)
        self.assertEqual(bad.reconcile("intent1")["state"],"hold")
        self.assertIsNone(bad.get("intent1")[3])
        self.assertEqual(self.p.count(),1)
    def test_invalid_request_no_effect(self):
        for req in [None,{},request("rpc1","append_demo_marker",{"operation_id":"../bad","marker":"alpha"}),
                    request("rpc1","append_demo_marker",{"operation_id":"operation1","marker":"alpha","fault":"after_commit"}),
                    request("rpc1","operation_status",{"operation_id":"operation1","marker":"alpha"})]:
            self.assertIn("error",self.p.handle(req))
        self.assertEqual(self.p.count(),0)
    def test_concurrent_same_provider_id(self):
        count=8
        barrier=threading.Barrier(count)
        def run(i):
            barrier.wait(timeout=3)
            return self.data(self.write("concurrent1",rid=f"rpc{i}"))
        with ThreadPoolExecutor(max_workers=count) as ex:
            results=list(ex.map(run,range(count)))
        self.assertTrue(all(x==results[0] for x in results))
        self.assertEqual(self.p.count(),1)
    def test_missing_local_intent_no_provider_call(self):
        self.assertEqual(self.c.reconcile("no-such-intent")["state"],"hold")
        self.assertEqual(self.calls,[])
    def test_status_is_provider_read_only(self):
        self.write("op1")
        with closing(connect(self.w.provider_db)) as c:
            before=c.execute("SELECT * FROM effects").fetchall(),c.execute("SELECT * FROM receipts").fetchall()
        self.p.handle(request("rpc1","operation_status",{"operation_id":"op1"}))
        self.p.handle(request("rpc2","operation_status",{"operation_id":"none"}))
        with closing(connect(self.w.provider_db)) as c:
            after=c.execute("SELECT * FROM effects").fetchall(),c.execute("SELECT * FROM receipts").fetchall()
        self.assertEqual(before,after)

if __name__=="__main__":
    unittest.main()
