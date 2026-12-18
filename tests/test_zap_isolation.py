import asyncio,json,queue,threading,time
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from types import SimpleNamespace
from unittest.mock import Mock
import pytest
from test_core import local_data,browser_options
from model import Run
from security import Zap
from passive_capture import PassiveCapture
from browser import BrowserAudit
from engine import Engine


def test_sanitized_har_drops_credentials_bodies_and_out_of_scope_records():
    c=PassiveCapture('http://fixture.invalid/')
    c.observe('http://fixture.invalid/api/data?otp=987654','POST',200,
        {'Authorization':'Bearer PRIVATE','Set-Cookie':'session=PRIVATE','X-API-Key':'PRIVATE','Content-Type':'application/json',
         'Content-Security-Policy':"script-src 'nonce-PRIVATE'; report-uri /log?key=PRIVATE",'X-Frame-Options':'DENY'},'xhr')
    c.observe('http://outside.invalid/api','GET',200,{},'xhr')
    text=json.dumps(c.har());assert 'PRIVATE' not in text and '987654' not in text
    entry=c.har()['log']['entries'][0];assert len(c.entries)==1
    assert entry['request']['headers']==[] and 'postData' not in entry['request']
    assert entry['response']['content']['text']=='' and entry['response']['cookies']==[]
    assert {'name':'x-frame-options','value':'DENY'} in entry['response']['headers']


def test_capture_budget_is_explicit():
    c=PassiveCapture('http://fixture.invalid/',maximum=1)
    for _ in range(2):c.observe('http://fixture.invalid/','GET',200,{},'document')
    assert len(c.entries)==1 and c.limited


def test_offline_import_never_replays_and_removes_temporary_har(local_data):
    r=Run({'url':'http://fixture.invalid/'});z=Zap(r);z.ready=True
    (r.path/'private-zap').mkdir();c=PassiveCapture(r.config['url']);c.observe(r.config['url'],'GET',200,{},'document')
    calls=[]
    def api(component,kind,name,**args):
        calls.append((component,kind,name,args))
        assert args['sendRequests']=='false'
        assert len(json.loads(Path(args['filePath']).read_text())['log']['entries'])==1
        return {'Result':'OK'}
    z.call=api;assert z.import_capture(c) and z.imported==1
    assert calls[0][:3]==('exim','action','importHar')
    assert (r.path/'private-zap/captured-headers.har').exists()
    z.stop();assert not (r.path/'private-zap').exists()


def test_missing_import_addon_is_scanner_gap_not_application_failure(local_data):
    r=Run({'url':'http://fixture.invalid/'});z=Zap(r);z.ready=True
    (r.path/'private-zap').mkdir();c=PassiveCapture(r.config['url']);c.observe(r.config['url'],'GET',200,{},'document')
    z.call=lambda *a,**kw:{'code':'bad_action'}
    assert not z.import_capture(c)
    assert r.checks[-1]['status']=='Blocked' and 'setup_tools.py --zap-passive-import' in r.checks[-1]['actual']
    from defects import confirmed_issues
    assert not confirmed_issues(r.checks)


def test_local_api_ignores_environment_proxy_and_has_stage_deadline(local_data,monkeypatch):
    hits=[]
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*a):pass
        def do_GET(self):
            hits.append((self.path,self.headers.get('X-ZAP-API-Key')));body=b'{"version":"fixture"}'
            self.send_response(200);self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler);threading.Thread(target=server.serve_forever,daemon=True).start()
    try:
        monkeypatch.setenv('HTTP_PROXY','http://127.0.0.1:1');monkeypatch.setenv('http_proxy','http://127.0.0.1:1');monkeypatch.setenv('NO_PROXY','')
        z=Zap(Run({}));z.port=server.server_port
        assert z.call('core','view','version')['version']=='fixture' and hits[0][1]==z.key
        z.deadline=time.monotonic()-1
        with pytest.raises(TimeoutError):z.call('core','view','version')
        assert len(hits)==1
    finally:server.shutdown();server.server_close()


@pytest.mark.integration
def test_dead_legacy_proxy_does_not_block_browser_or_change_session(local_data,browser_options):
    from playwright.async_api import async_playwright
    hits=[]
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*a):pass
        def do_GET(self):
            hits.append(self.path);body=b'<html lang="en"><head><title>Direct dashboard</title><meta name="viewport" content="width=device-width"></head><body><main><h1>Dashboard</h1><p>Direct browser traffic</p></main></body></html>'
            self.send_response(200);self.send_header('Content-Type','text/html');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler);threading.Thread(target=server.serve_forever,daemon=True).start()
    try:
        url=f'http://127.0.0.1:{server.server_port}/';r=Run({'url':url,**browser_options,'max_pages':1,'skip_external_workers':True})
        c=PassiveCapture(url);a=BrowserAudit(r,queue.Queue(),zap_proxy='http://127.0.0.1:1',passive_capture=c);a.viewports=[]
        asyncio.run(a.execute())
        assert '/' in hits and r.coverage['pages_checked']==1 and c.entries
        assert a.proxy is None and not any('ERR_PROXY' in x['actual'] for x in r.checks)
    finally:server.shutdown();server.server_close()


def test_scanner_starts_after_browser_and_failure_still_publishes_pdf(local_data,monkeypatch):
    sequence=[]
    async def browser(self):
        sequence.append('browser');assert self.proxy is None
        self.passive_capture.observe(self.root,'GET',200,{},'document')
    monkeypatch.setattr(BrowserAudit,'execute',browser)
    def start(self):
        sequence.append('zap');self.run.add('Security / ZAP','Runtime','Offline startup','Scanner works','Scanner stalled','Blocked');return False
    monkeypatch.setattr(Zap,'start',start)
    monkeypatch.setattr(Zap,'stop',lambda self:None)
    monkeypatch.setattr('security.Zap.collect',lambda self:pytest.fail('Do not collect from failed scanner'))
    r=Engine({'url':'http://fixture.invalid/','offline':True,'full_audit':True}).execute()
    assert sequence==['browser','zap']
    from model import data_root
    assert (data_root()/'runs'/r['run_id']/'AuditPilot_Report.pdf').is_file()


def test_importer_setup_upgrades_existing_install_marker(local_data,monkeypatch):
    import importlib.util,zipfile
    root=Path(__file__).resolve().parents[1]
    spec=importlib.util.spec_from_file_location('zap_setup_fixture',root/'setup_tools.py');setup=importlib.util.module_from_spec(spec);spec.loader.exec_module(setup)
    fake=local_data/'installer';(fake/'tools').mkdir(parents=True);(fake/'tools/.installed-zap.zip').write_text('previous install')
    archive=local_data/'zap.zip'
    with zipfile.ZipFile(archive,'w') as z:
        z.writestr('ZAP/plugin/exim-release-0.22.0.zap',b'fixture')
        z.writestr('ZAP/plugin/unrelated-release.zap',b'not selected')
    monkeypatch.setattr(setup,'ROOT',fake);monkeypatch.setattr(setup,'release_asset',lambda *a:'https://official.invalid/zap.zip')
    monkeypatch.setattr(setup,'download',lambda *a:archive)
    setup.install_passive_import()
    assert list((fake/'tools/zap').glob('**/exim-*.zap'))
    assert not list((fake/'tools/zap').glob('**/unrelated-*.zap'))


def test_stalled_local_scanner_api_has_short_read_timeout(local_data):
    release=threading.Event()
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*a):pass
        def do_GET(self):
            self.send_response(200);self.send_header('Content-Length','500');self.end_headers();release.wait(5)
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler);threading.Thread(target=server.serve_forever,daemon=True).start()
    try:
        z=Zap(Run({}));z.port=server.server_port;z.deadline=time.monotonic()+10
        start=time.monotonic()
        with pytest.raises((TimeoutError,OSError)):z.call('pscan','view','recordsToScan')
        assert time.monotonic()-start<3
    finally:release.set();server.shutdown();server.server_close()


def test_collection_covers_target_origin_and_marks_header_only_scope(local_data):
    r=Run({'url':'http://fixture.invalid/admin/dashboard'});z=Zap(r);z.ready=True;z.imported=1;calls=[]
    def api(component,kind,name,**args):
        calls.append((component,name,args))
        if name=='recordsToScan':return {'recordsToScan':'0'}
        return {'alerts':[]}
    z.call=api;z.collect()
    assert next(a for c,n,a in calls if n=='alerts')['baseurl']=='http://fixture.invalid/'
    assert r.checks[-1]['title']=='Offline header scan completed'
    assert 'No bodies/cookies scanned and no requests replayed' in r.checks[-1]['actual']
    r.cancel.set();z.collect();assert r.checks[-1]['status']=='Blocked'
