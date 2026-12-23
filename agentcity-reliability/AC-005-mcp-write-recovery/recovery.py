#!/usr/bin/env python3
"""Offline synthetic MCP-shaped JSON-RPC write-recovery experiment, not MCP."""
import hashlib
import json
import re
import sqlite3
import time
import uuid
from contextlib import contextmanager, closing

KEY = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}\Z")
MARK = re.compile(r"[a-z][a-z0-9-]{0,31}\Z")

class LostResponse(Exception):
    """Injected transport failure; the client must not infer the outcome."""

def valid_key(s):
    return isinstance(s, str) and KEY.fullmatch(s) is not None

def valid_marker(s):
    return isinstance(s, str) and MARK.fullmatch(s) is not None

def canonical(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)

def fingerprint(marker):
    return hashlib.sha256(canonical({"tool": "append_demo_marker", "marker": marker}).encode()).hexdigest()

def connect(db):
    c = sqlite3.connect(db, timeout=1.0, isolation_level=None, uri=db.startswith("file:"))
    c.execute("PRAGMA busy_timeout=1000")
    c.execute("PRAGMA foreign_keys=ON")
    return c

@contextmanager
def tx(db):
    with closing(connect(db)) as c:
        # Retry ONLY acquisition of the local pre-write transaction lock.
        for n in range(20):
            try:
                c.execute("BEGIN IMMEDIATE")
                break
            except sqlite3.OperationalError as e:
                if n == 19 or "locked" not in str(e).lower():
                    raise
                time.sleep(0.01)
        try:
            yield c
            c.execute("COMMIT")
        except BaseException:
            if c.in_transaction:
                c.execute("ROLLBACK")
            raise

def request(request_id, tool, args):
    return {"jsonrpc":"2.0","id":request_id,"method":"tools/call",
            "params":{"name":tool,"arguments":args}}

def success(request_id, data):
    return {"jsonrpc":"2.0","id":request_id,
            "result":{"structuredContent":data,
                      "content":[{"type":"text","text":canonical(data)}]}}

def failure(request_id, code, message):
    return {"jsonrpc":"2.0","id":request_id,"error":{"code":code,"message":message}}

def parse_rpc(req):
    if not isinstance(req, dict) or set(req) != {"jsonrpc","id","method","params"} or req["jsonrpc"] != "2.0":
        return None
    if not valid_key(req["id"]) or req["method"] != "tools/call":
        return None
    p=req["params"]
    if not isinstance(p, dict) or set(p) != {"name","arguments"} or not isinstance(p["arguments"], dict):
        return None
    tool, a = p["name"], p["arguments"]
    if tool == "append_demo_marker":
        if set(a) != {"operation_id","marker"} or not valid_key(a["operation_id"]) or not valid_marker(a["marker"]):
            return None
    elif tool == "operation_status":
        if set(a) != {"operation_id"} or not valid_key(a["operation_id"]):
            return None
    else:
        return None
    return req["id"], tool, a

class Provider:
    """Synthetic append-only provider. Its only effect is a local SQLite row."""
    def __init__(self, db):
        self.db=db
        with tx(self.db) as c:
            c.execute("""CREATE TABLE IF NOT EXISTS effects (
                  effect_id INTEGER PRIMARY KEY,
                  operation_id TEXT NOT NULL UNIQUE,
                  marker TEXT NOT NULL)""")
            c.execute("""CREATE TABLE IF NOT EXISTS receipts (
                  operation_id TEXT PRIMARY KEY REFERENCES effects(operation_id),
                  digest TEXT NOT NULL, result_json TEXT NOT NULL)""")

    def count(self):
        with closing(connect(self.db)) as c:
            return c.execute("SELECT COUNT(*) FROM effects").fetchone()[0]

    def handle(self, req, fault=None):
        parsed=parse_rpc(req)
        if parsed is None:
            return failure(None,-32600,"Invalid synthetic request")
        rid, tool, a=parsed
        oid=a["operation_id"]
        if tool=="operation_status":
            # Faults set by test harness, never accepted as request arguments.
            if fault=="status_unavailable":
                raise LostResponse("injected read transport loss")
            if fault=="unknown_status":
                return success(rid,{"status":"unknown"})
            if fault=="missing_status":
                return success(rid,{"status":"missing"})
            with closing(connect(self.db)) as c:
                row=c.execute("SELECT digest,result_json FROM receipts WHERE operation_id=?",(oid,)).fetchone()
            if row is None:
                return success(rid,{"status":"missing"})
            return success(rid,{"status":"committed","digest":row[0],"receipt":json.loads(row[1])})
        marker=a["marker"]
        digest=fingerprint(marker)
        # Same operation ID + exact request returns identical persisted tool result.
        with tx(self.db) as c:
            row=c.execute("SELECT digest,result_json FROM receipts WHERE operation_id=?",(oid,)).fetchone()
            if row:
                if row[0] != digest:
                    return failure(rid,-32001,"Operation ID already bound to another request")
                data=json.loads(row[1])
            else:
                cur=c.execute("INSERT INTO effects(operation_id,marker) VALUES(?,?)",(oid,marker))
                data={"operation_id":oid,"effect_id":cur.lastrowid,"marker":marker}
                c.execute("INSERT INTO receipts(operation_id,digest,result_json) VALUES(?,?,?)",
                          (oid,digest,canonical(data)))
                if fault=="before_commit":
                    raise LostResponse("injected loss before commit; transaction rolled back")
        # No write or transaction follows this point.
        if fault=="after_commit":
            raise LostResponse("injected loss after commit; receipt persists")
        return success(rid,data)

def tool_data(response, rid):
    if not isinstance(response,dict) or response.get("id") != rid or response.get("jsonrpc") != "2.0":
        return None
    result=response.get("result")
    if not isinstance(result,dict):
        return None
    data=result.get("structuredContent")
    if not isinstance(data,dict):
        return None
    try:
        # Require text & structured result to agree in this synthetic contract.
        if result.get("content") != [{"type":"text","text":canonical(data)}]:
            return None
    except (TypeError, ValueError):
        return None
    return data

def verified_receipt(data, oid, marker):
    return (isinstance(data,dict) and set(data)=={"operation_id","effect_id","marker"}
            and data["operation_id"]==oid and type(data["effect_id"]) is int and data["effect_id"]>0
            and data["marker"]==marker)

class Controller:
    """Local durable intent journal; ambiguous outcomes never trigger new writes."""
    def __init__(self, db, send):
        self.db=db
        self.send=send
        with tx(db) as c:
            c.execute("""CREATE TABLE IF NOT EXISTS intents (
                      intent TEXT PRIMARY KEY, operation_id TEXT NOT NULL UNIQUE,
                      digest TEXT NOT NULL, marker TEXT NOT NULL, result_json TEXT)""")

    def get(self, intent):
        with closing(connect(self.db)) as c:
            return c.execute("SELECT operation_id,digest,marker,result_json FROM intents WHERE intent=?",(intent,)).fetchone()

    def save_result(self, intent, receipt):
        with tx(self.db) as c:
            row=c.execute("SELECT operation_id,marker,result_json FROM intents WHERE intent=?",(intent,)).fetchone()
            if row is None or not verified_receipt(receipt,row[0],row[1]):
                return {"state":"hold","reason":"receipt mismatch"}
            value=canonical(receipt)
            if row[2] is not None and row[2] != value:
                return {"state":"hold","reason":"conflicting receipt"}
            if row[2] is None:
                c.execute("UPDATE intents SET result_json=? WHERE intent=?",(value,intent))
        return {"state":"complete","receipt":receipt}

    def dispatch(self, intent, marker, fault=None):
        if not valid_key(intent) or not valid_marker(marker):
            raise ValueError("Invalid synthetic intent")
        digest=fingerprint(marker)
        # Intent is durably reserved BEFORE the external-looking provider call.
        with tx(self.db) as c:
            current=c.execute("SELECT operation_id,digest,marker,result_json FROM intents WHERE intent=?",(intent,)).fetchone()
            new=current is None
            if new:
                oid=uuid.uuid4().hex
                c.execute("INSERT INTO intents(intent,operation_id,digest,marker) VALUES(?,?,?,?)",(intent,oid,digest,marker))
            elif current[1]!=digest:
                return {"state":"hold","reason":"intent already bound to another request"}
        if not new:
            # Even a pending or lost-response operation is reconciled read-only.
            # Do not silently repeat a tools/call write or mint a new operation ID.
            return self.reconcile(intent)
        rid=uuid.uuid4().hex
        try:
            response=self.send(request(rid,"append_demo_marker",{"operation_id":oid,"marker":marker}),fault)
        except Exception:  # uncertain callback outcome; no retry or error detail
            return {"state":"hold","reason":"write response uncertain"}
        data=tool_data(response,rid)
        if not verified_receipt(data,oid,marker):
            return {"state":"hold","reason":"write result unverified"}
        return self.save_result(intent,data)

    def reconcile(self, intent, fault=None):
        row=self.get(intent)
        if row is None:
            return {"state":"hold","reason":"local intent missing"}
        oid,digest,marker,_=row
        rid=uuid.uuid4().hex
        try:
            response=self.send(request(rid,"operation_status",{"operation_id":oid}),fault)
        except Exception:  # uncertain callback outcome; no retry or error detail
            return {"state":"hold","reason":"provider status unavailable"}
        data=tool_data(response,rid)
        # Absence/unknown is NOT proof that retrying is safe.
        if not isinstance(data,dict) or data.get("status")!="committed":
            return {"state":"hold","reason":"provider outcome missing or unknown"}
        receipt=data.get("receipt")
        if data.get("digest")!=digest or not verified_receipt(receipt,oid,marker):
            return {"state":"hold","reason":"provider receipt mismatch"}
        # Reconciliation changes our local journal only, not the provider.
        return self.save_result(intent,receipt)
