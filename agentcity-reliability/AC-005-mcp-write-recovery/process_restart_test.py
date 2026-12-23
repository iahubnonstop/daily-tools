#!/usr/bin/env python3
"""Synthetic process-exit check. No real endpoint, package installation or external effect."""
import json, os, subprocess, sys, tempfile
from pathlib import Path
from recovery import Provider, Controller

def child(mode, provider_db, client_db):
    p=Provider(provider_db)
    calls=[]
    def send(req,fault):
        calls.append(req['params']['name'])
        result=p.handle(req,fault)
        if mode=='crash' and req['params']['name']=='append_demo_marker':
            # SQLite provider commit finished, but caller will never see its response.
            os._exit(79)
        return result
    c=Controller(client_db,send)
    if mode=='crash':
        c.dispatch('crash-intent','alpha')
        raise AssertionError('Expected abrupt process exit')
    assert p.count()==1
    assert c.get('crash-intent')[3] is None
    res=c.dispatch('crash-intent','alpha')
    assert res['state']=='complete' and calls==['operation_status'] and p.count()==1
    assert c.get('crash-intent')[3] is not None
    print(json.dumps({'persisted_intent_recovered':True,'provider_effects':p.count(),'recovery_calls':calls,'result_state':res['state']}))

if __name__=='__main__':
    if len(sys.argv)>1:
        child(*sys.argv[1:]);sys.exit(0)
    with tempfile.TemporaryDirectory(prefix='ac005-process-') as tmp:
        args=[str(Path(tmp)/'provider.sqlite'),str(Path(tmp)/'client.sqlite')]
        runner=[sys.executable,'-B',str(Path(__file__).resolve())]
        crashed=subprocess.run(runner+['crash']+args,capture_output=True,text=True,timeout=10)
        assert crashed.returncode==79,crashed.returncode
        resumed=subprocess.run(runner+['resume']+args,capture_output=True,text=True,timeout=10,check=True)
        print(json.dumps({'crash_exit':crashed.returncode,'resume':json.loads(resumed.stdout),'synthetic_jsonrpc_not_live_mcp':True},indent=2))
