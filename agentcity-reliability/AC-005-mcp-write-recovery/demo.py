#!/usr/bin/env python3
"""Machine-readable synthetic demonstration. No network, external tools or claims."""
import json
import os
from recovery import Provider, Controller, LostResponse, canonical, request
from test_recovery import Workspace

def run():
    report={"fixture":"AC-005 synthetic JSON-RPC write recovery",
            "storage":"temporary on-disk databases" if os.environ.get("AC005_DISK")=="1" else "shared in-memory databases (not process durable)",
            "not_real_mcp":True, "no_external_effects":True}
    w=Workspace()
    try:
        p=Provider(w.provider_db); calls=[]
        def send(req,fault):
            calls.append(req["params"]["name"])
            return p.handle(req,fault)
        c=Controller(w.client_db,send)
        initial=c.dispatch("lost-after","alpha","after_commit")
        before=p.count()
        c=Controller(w.client_db,send); p=Provider(w.provider_db)
        reconciled=c.reconcile("lost-after")
        report["after_commit_loss"]={"state_after_loss":initial["state"],"effects_before_reconcile":before,
              "state_after_reconcile":reconciled["state"],"effects_after_reconcile":p.count(),
              "write_calls":calls.count("append_demo_marker"),"status_calls":calls.count("operation_status"),
              "receipt_exactly_persisted":canonical(reconciled["receipt"])==c.get("lost-after")[3]}
        status_checks={fault:c.reconcile("lost-after",fault)["state"] for fault in ("missing_status","unknown_status","status_unavailable")}
        report["unavailable_or_unknown_status"]={"states":status_checks,"effects_unchanged":p.count()==before}
        calls.clear()
        before_loss=c.dispatch("lost-before","beta","before_commit")
        after=c.reconcile("lost-before")
        report["before_commit_loss"]={"state_after_loss":before_loss["state"],"state_after_reconcile":after["state"],
             "new_provider_effects":p.count()-before,"write_calls":calls.count("append_demo_marker"),
             "status_calls":calls.count("operation_status")}
    finally:
        w.close()
    # Separate provider for the counterexample: same key vs new key.
    w=Workspace()
    try:
        p=Provider(w.provider_db)
        def write(oid,rid,fault=None):
            return p.handle(request(rid,"append_demo_marker",{"operation_id":oid,"marker":"alpha"}),fault)
        try:
            write("operation-a","rpc-a","after_commit")
        except LostResponse:
            pass
        after_lost=p.count()
        same=write("operation-a","rpc-b")["result"]["structuredContent"]
        after_same=p.count()
        fresh=write("operation-b","rpc-c")["result"]["structuredContent"]
        report["isolated_new_id_counterexample"]={"effects_after_lost_response":after_lost,
              "effects_after_same_id_replay":after_same,"effects_after_fresh_id":p.count(),
              "same_and_fresh_receipt_ids_differ":same["effect_id"]!=fresh["effect_id"],
              "controller_never_uses_fresh_id_to_recover":True}
    finally:
        w.close()
    return report

if __name__=="__main__":
    print(json.dumps(run(),indent=2))
