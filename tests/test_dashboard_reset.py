"""Reset only dashboard state; preserve historical reports and active work."""
import http.cookiejar, json, re, threading, urllib.error, urllib.request
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'app'))
from model import Run
from webserver import Worker, Server


def saved_run(monkeypatch,tmp_path):
    monkeypatch.setenv('AUDITPILOT_DATA',str(tmp_path))
    run=Run({});run.add('API','Fixture','Read record','200','200','Passed');run.save()
    return run.path.resolve()


def test_reset_keeps_saved_run_and_allows_explicit_restore(monkeypatch,tmp_path):
    folder=saved_run(monkeypatch,tmp_path);before=(folder/'results.json').read_bytes()
    worker=Worker();assert worker.restore_latest()
    worker.state.update(logs=[{'message':'old'}],coverage={'pages_checked':1},api_results=[{'id':'old'}],error='old error')
    assert worker.reset_dashboard()
    state=worker.snapshot()
    assert state['phase']=='Ready to test' and state['percent']==0
    for field in ('checks','logs','api_results','files','functional_issues'):assert state[field]==[]
    assert state['summary']=={} and state['coverage']=={} and state['error']=='' and not state['report']['ready']
    assert not state.get('run_id') and not state.get('restored')
    assert worker.report_folder(folder.name)==folder
    assert (folder/'results.json').read_bytes()==before
    assert worker.restore_latest() and len(worker.snapshot()['checks'])==1


def test_active_run_and_report_recovery_are_not_reset():
    for field in ('running','report_retrying'):
        worker=Worker();worker.state.update({field:True,'phase':'Busy','checks':[{'id':'existing'}]})
        original=worker.state.copy();assert not worker.reset_dashboard();assert worker.state==original
    class LiveProcess:
        def poll(self):return None
    worker=Worker();worker.proc=LiveProcess();assert not worker.reset_dashboard()


def test_http_startup_reset_and_restore_require_authorization(monkeypatch,tmp_path):
    folder=saved_run(monkeypatch,tmp_path)
    server=Server(0);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    base='http://127.0.0.1:'+str(server.server_port)
    client=urllib.request.build_opener(urllib.request.ProxyHandler({}),urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    try:
        with client.open(base+'/') as response:page=response.read().decode()
        key=re.search(r'name="csrf" content="([^"]+)"',page).group(1)
        assert 'id="restore-saved"' in page
        def post(path,token=key):
            req=urllib.request.Request(base+path,data=b'{}',headers={'Content-Type':'application/json','X-AuditPilot-Key':token})
            with client.open(req) as response:return json.load(response)
        def state():
            with client.open(base+'/api/state') as response:return json.load(response)
        assert state()['checks']==[] # No automatic restoration on server startup.
        assert post('/api/dashboard/restore')=={'restored':True}
        assert len(state()['checks'])==1
        # Mere GET/poll does not clear a just-completed run.
        assert len(state()['checks'])==1
        try:post('/api/dashboard/reset','wrong')
        except urllib.error.HTTPError as exc:assert exc.code==403
        else:raise AssertionError('Reset accepted without valid CSRF key')
        assert len(state()['checks'])==1
        assert post('/api/dashboard/reset')=={'reset':True}
        assert state()['checks']==[] and state()['percent']==0
        assert (folder/'results.json').exists()
        server.worker.state['running']=True
        assert post('/api/dashboard/reset')=={'reset':False}
        assert state()['running']
    finally:
        server.shutdown();server.server_close();thread.join(timeout=2)
