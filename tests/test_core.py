import asyncio, hashlib, json, os, queue, sqlite3, sys, threading
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path

import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'app'))
from model import Run,redact,safe_url,now
from policy import navigation_allowed,request_policy,validate_url
from discovery import inspect_source,inspect_sqlite,make_plan
from browser import BrowserAudit
from engine import Engine
from reports import generate_reports
from recovery import recover

@pytest.fixture
def local_data(tmp_path,monkeypatch):
    monkeypatch.setenv('AUDITPILOT_DATA',str(tmp_path/'data'));return tmp_path

def test_scope_and_encoded_mutations():
    root='http://localhost:4200/'
    assert navigation_allowed(root+'dashboard',root)
    assert not navigation_allowed(root+'%64elete/17',root)
    assert not navigation_allowed('http://localhost:4300/dashboard',root)
    assert not navigation_allowed(root+'logout',root)

@pytest.mark.parametrize('method,url,auth,allowed',[
    ('GET','http://test.local/dashboard',False,True),
    ('POST','http://test.local/getReports',False,False),
    ('DELETE','http://test.local/records/1',False,False),
    ('GET','http://test.local/delete/1',False,False),
    ('POST','http://test.local/login',True,True),
    ('POST','http://test.local/api/write',True,False),
    ('DELETE','http://test.local/records/1',True,False),
    ('GET','http://test.local/api?action=delete',False,False),
    ('POST','http://test.local/auth/payment/transfer',True,False),
])
def test_request_policy(method,url,auth,allowed):
    assert request_policy(method,url,'fetch','http://test.local/',auth)[0] is allowed

def test_credential_urls_rejected():
    with pytest.raises(ValueError):validate_url('https://user:password@example.com/')
    with pytest.raises(ValueError):validate_url('file:///secret.txt')

def test_redaction():
    value=redact({'password':'do-not-leak','nested':{'otp':'123456'},'url':'https://bob:secret@example.org/a?token=abcdef&name=private'})
    text=json.dumps(value)
    for secret in ['do-not-leak','123456','abcdef','private','bob:secret']:assert secret not in text
    assert 'example.org/a' in text

def test_source_is_never_executed(local_data):
    src=local_data/'project';src.mkdir()
    sentinel=local_data/'must-not-exist'
    (src/'danger.py').write_text(f"from pathlib import Path\nPath({str(sentinel)!r}).write_text('executed')\nPASSWORD='RealSecret987654'\n")
    (src/'package-lock.json').write_text(json.dumps({'packages':{'node_modules/react':{'version':'18.2.0'}}}))
    (src/'routes.ts').write_text("import '@angular/core'; const x={path:'dashboard'}; const rule={maxLength:30};")
    r=Run({'source':str(src)})
    inspect_source(r);make_plan(r)
    assert not sentinel.exists();assert 'Angular' in r.stack;assert 'dashboard' in r.routes
    assert r.packages==[{'ecosystem':'npm','name':'react','version':'18.2.0'}]
    assert 'RealSecret987654' not in json.dumps(r.result())
    plan=json.loads((r.path/'test-plan.json').read_text())
    assert any(c.get('candidates')==[29,30,31] for c in plan)

def test_sqlite_read_only(local_data):
    dbfile=local_data/'fixture.sqlite';db=sqlite3.connect(dbfile);db.execute('CREATE TABLE sample(id INTEGER PRIMARY KEY,value TEXT)');db.execute("INSERT INTO sample(value) VALUES('original')");db.commit();db.close()
    before=hashlib.sha256(dbfile.read_bytes()).hexdigest()
    r=Run({'source':str(local_data)});inspect_sqlite(r)
    assert hashlib.sha256(dbfile.read_bytes()).hexdigest()==before
    assert any(c['title']=='SQLite integrity' and c['status']=='Passed' for c in r.checks)

def test_reports_and_recovery(local_data):
    r=Run({'url':'https://example.org'});r.add('API','test','Server error','No 500','Observed 500','Failed',severity='High');r.finished='2026-12-11T10:00:00+00:00';r.save()
    generate_reports(r.result(),r.path)
    assert (r.path/'AuditPilot_Report.pdf').read_bytes().startswith(b'%PDF')
    from docx import Document
    doc=Document(r.path/'AuditPilot_Report.docx')
    assert any('Server error' in c.text for t in doc.tables for row in t.rows for c in row.cells)
    r.add('Coverage','Hidden','Unreachable workflow','Access available','No access','Blocked')
    restored=recover(r.path)
    assert restored['summary']['Blocked']==1

class Fixture(BaseHTTPRequestHandler):
    writes=0
    def log_message(self,*args):pass
    def do_GET(self):
        if self.path=='/api/fail':
            self.send_response(500);self.send_header('Content-Type','application/json');self.end_headers();self.wfile.write(b'{"error":"fixture failure"}');return
        if self.path=='/missing.png':self.send_error(404);return
        if self.path.startswith('/delete'):
            Fixture.writes+=1;self.send_response(200);self.end_headers();return
        if self.path=='/login':
            content='''<html><head><meta name="viewport" content="width=device-width,initial-scale=1"></head><body><h1>Sign in</h1><label>Mobile<input type="tel" name="mobile"></label><button onclick="document.querySelector('#otp').hidden=false">Send OTP</button><div id="otp" hidden><label>OTP<input name="otp" autocomplete="one-time-code" maxlength="6"></label><button onclick="location.href='/dashboard'">Verify OTP</button></div></body></html>'''
        else:
            content='''<!doctype html><html lang="en"><head><title>QA Fixture</title><meta name="viewport" content="width=device-width, initial-scale=1"><style>.wide{width:1600px}@media(max-width:768px){.wide{width:1200px}}</style></head><body><main><h1>Fixture dashboard</h1><div class="wide">Overflow fixture</div><label>Email<input type="email" name="email" required></label><label>Age<input type="number" name="age" min="18" max="30"></label><img src="/missing.png" alt="Missing fixture"><a href="/delete/1">Delete</a></main><script>fetch('/api/fail');fetch('/api/write',{method:'POST'}).catch(()=>{});</script></body></html>'''
        self.send_response(200);self.send_header('Content-Type','text/html');self.end_headers();self.wfile.write(content.encode())
    def do_POST(self):
        Fixture.writes+=1;self.send_response(200);self.end_headers()

@pytest.fixture
def site():
    Fixture.writes=0;server=ThreadingHTTPServer(('127.0.0.1',0),Fixture);threading.Thread(target=server.serve_forever,daemon=True).start()
    yield 'http://127.0.0.1:'+str(server.server_port)
    server.shutdown();server.server_close()

@pytest.fixture
def browser_options(monkeypatch):
    configured=os.environ.get('AUDITPILOT_TEST_CHROMIUM') or os.environ.get('AUDITPILOT_CHROMIUM')
    if not configured:
        found=list((Path(__file__).resolve().parents[1]/'browsers').glob('**/chrome.exe'))
        if found:configured=str(found[0])
    if not configured:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:configured=pw.chromium.executable_path
    if not Path(configured).is_file():pytest.skip('Install the managed browser using setup_tools.py or playwright install chromium.')
    monkeypatch.setenv('AUDITPILOT_CHROMIUM',configured)
    extras=['--no-zygote','--single-process','--disable-gpu'] if os.environ.get('AUDITPILOT_TEST_SINGLE_PROCESS')=='1' else []
    return {'headless':True,'extra_browser_args':extras}

@pytest.mark.integration
def test_browser_observes_and_never_mutates(local_data,monkeypatch,site,browser_options):
    r=Run({'url':site+'/',**browser_options});b=BrowserAudit(r,queue.Queue());b.viewports=[(360,800),(1440,900)]
    asyncio.run(b.execute());r.finished=now();r.state='Completed controlled browser fixture';r.save();generate_reports(r.result(),r.path)
    assert Fixture.writes==0
    assert any(c['status']=='Failed' and c['title']=='Server error response' for c in r.checks)
<<<<<<< HEAD
    assert any(c['category']=='Responsive' and c['status']=='Failed' and c['confidence'].startswith('Confirmed') for c in r.checks)
=======
    assert any(c['category']=='Responsive' and c['status']=='Needs Review' for c in r.checks)
>>>>>>> origin/main
    assert any(c['category']=='Validation' and c['status']=='Passed' for c in r.checks)
    assert any(c['status']=='Blocked' and 'Request blocked' in c['title'] for c in r.checks)
    assert list((r.path/'evidence').glob('*.png'))
    assert all(req['duration_ms']>=0 for req in r.requests)
    # Keep a reproducible sample bundle for review.
    sample=Path(__file__).resolve().parents[1]/'release'/'Sample_Assessment'
    import shutil
    shutil.copytree(r.path,sample,dirs_exist_ok=True)

@pytest.mark.integration
def test_login_otp_then_dashboard(local_data,monkeypatch,site,browser_options):
    commands=queue.Queue()
    supplied=[False]
    def emit(e):
        if e['type']=='auth' and not supplied[0]:
            supplied[0]=True
            commands.put({'action':'identity','value':'private-user-998877'})
            commands.put({'action':'secret','value':'908172'})
            commands.put({'action':'continue'})
    r=Run({'url':site+'/login',**browser_options},emit);b=BrowserAudit(r,commands);b.viewports=[]
    asyncio.run(b.execute())
    assert supplied[0]
    assert any(c['category']=='Authentication' and c['status']=='Passed' for c in r.checks)
    assert 'private-user-998877' not in json.dumps(r.result())
    assert '908172' not in json.dumps(r.result())
    assert Fixture.writes==0

def test_cancel_still_produces_reports(local_data):
    engine=Engine({'source':str(local_data),'skip_external_workers':True,'offline':True});engine.run.cancel.set();result=engine.execute()
    assert result['state'].startswith('Cancelled')
    assert (engine.run.path/'AuditPilot_Report.pdf').exists()

def test_api_contract_assertions_and_reference_block(local_data):
    r=Run({'url':'https://example.org/'});b=BrowserAudit(r,queue.Queue())
    schema={'openapi':'3.1.0','paths':{
        '/api/item':{'get':{'responses':{'200':{'content':{'application/json':{'schema':{'type':'object','required':['total'],'properties':{'total':{'type':'number'}}}}}}}}},
        '/api/ref':{'get':{'responses':{'200':{'content':{'application/json':{'schema':{'$ref':'https://external.invalid/schema'}}}}}}}}}
    b.schemas=[('source',schema)]
    b.responses=[('GET','https://example.org/api/item',200,'application/json',{'total':'wrong type'}),('GET','https://example.org/api/ref',200,'application/json',{})]
    asyncio.run(b.schemas_check())
    assert any(c['title']=='Observed response schema' and c['status']=='Failed' for c in r.checks)
    assert any('references' in c['title'] and c['status']=='Blocked' for c in r.checks)

def test_dependency_advisory_is_not_exploit_proof(local_data,monkeypatch):
    import security
    monkeypatch.setattr(security,'json_request',lambda *a,**k:{'results':[{'vulns':[{'id':'GHSA-TEST-ONLY'}]}]})
    r=Run({'source':str(local_data)});r.packages=[{'ecosystem':'npm','name':'fixture','version':'1.0.0'}]
    security.dependencies(r)
    findings=[c for c in r.checks if c['title']=='Known vulnerability advisory match']
    assert len(findings)==1 and findings[0]['status']=='Needs Review'
    assert 'not established' in findings[0]['actual']

