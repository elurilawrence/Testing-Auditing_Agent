import asyncio,datetime as dt,json,os,queue,sqlite3,threading,time
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import pytest
from test_core import local_data,browser_options
from model import Run
from browser import BrowserAudit
from audit_scope import validate_attestation
from ui_workflows import UIWorkflows
from interaction_guards import InteractionGuards
from defects import confirmed_issues
from casebook import Case

HTML='''<!doctype html><title>Records</title><main><h1>Records</h1><button onclick="document.querySelector('form').hidden=false;editId=null">Add</button><form hidden><label>Name<input name="name" required></label><label>Description<input name="description"></label><button>Save</button></form><table><tbody></tbody></table><dialog><p>Record details</p><button aria-label="Close details" onclick="if(!window.brokenClose)this.closest('dialog').close()">x</button><button onclick="this.closest('dialog').close()">Close</button></dialog><button onclick="document.querySelector('dialog').showModal()">Details</button><button onclick="window.print()">Print</button></main>
<script>let editId=null;const form=document.querySelector('form');async function load(){const r=await fetch('/api/records');const rows=await r.json();document.querySelector('tbody').replaceChildren();for(const v of rows){let tr=document.createElement('tr');let td=document.createElement('td');td.textContent=v.name;tr.append(td);const edit=document.createElement('button');edit.textContent='Edit';edit.onclick=()=>{editId=v.id;form.hidden=false;form.elements.name.value=v.name;form.elements.description.value=v.description};const del=document.createElement('button');del.textContent='Delete';del.onclick=async()=>{if(confirm('Delete?')){await fetch('/api/records/'+v.id,{method:'DELETE'});load()}};tr.append(edit,del);document.querySelector('tbody').append(tr)}}form.onsubmit=async e=>{e.preventDefault();let value={name:form.elements.name.value,description:form.elements.description.value};await fetch('/api/records'+(editId?'/'+editId:''),{method:editId?'PATCH':'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(value)});form.hidden=true;load()};load();</script>'''

@pytest.fixture
def ui_site(tmp_path):
    file=tmp_path/'target.sqlite';db=sqlite3.connect(file);db.execute('CREATE TABLE records(id INTEGER PRIMARY KEY,name TEXT,description TEXT,d_in INTEGER DEFAULT 0)');db.execute("INSERT INTO records(name,description) VALUES('Existing customer','Do not touch')");db.commit();db.close();hits=[];control={'mode':'good'}
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def reply(self,status,value,ctype='application/json'):
            body=(json.dumps(value) if ctype=='application/json' else value).encode();self.send_response(status);self.send_header('Content-Type',ctype);self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
        def do_GET(self):
            if self.path=='/records':return self.reply(200,HTML,'text/html')
            with sqlite3.connect(file) as db:
                db.row_factory=sqlite3.Row
                if self.path=='/api/records':
                    if control['mode']=='slow-list':time.sleep(.35)
                    return self.reply(200,[dict(x) for x in db.execute('SELECT * FROM records WHERE d_in=0')])
                row=db.execute('SELECT * FROM records WHERE id=?',(self.path.rsplit('/',1)[-1],)).fetchone()
                self.reply(200,dict(row)) if row else self.reply(404,{})
        def do_POST(self):
            data=json.loads(self.rfile.read(int(self.headers['Content-Length'])));hits.append(('POST',self.path,data))
            with sqlite3.connect(file) as db:cur=db.execute('INSERT INTO records(name,description) VALUES(?,?)',(data['name'],data['description']));ident=cur.lastrowid
            self.reply(201,{'id':ident})
        def do_PATCH(self):
            data=json.loads(self.rfile.read(int(self.headers['Content-Length'])));hits.append(('PATCH',self.path,data))
            with sqlite3.connect(file) as db:
                if control['mode']!='lost-update':db.execute('UPDATE records SET name=?,description=? WHERE id=?',(data['name'],data['description'],self.path.rsplit('/',1)[-1]))
            self.reply(200,{})
        def do_DELETE(self):
            hits.append(('DELETE',self.path,None))
            with sqlite3.connect(file) as db:
                if control['mode']=='hard-delete':db.execute('DELETE FROM records WHERE id=?',(self.path.rsplit('/',1)[-1],))
                elif control['mode']!='bad-flag':db.execute('UPDATE records SET d_in=1 WHERE id=?',(self.path.rsplit('/',1)[-1],))
            self.reply(200,{})
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler);threading.Thread(target=server.serve_forever,daemon=True).start()
    try:yield f'http://127.0.0.1:{server.server_port}',file,hits,control
    finally:server.shutdown();server.server_close()

def permission(url):return validate_attestation({'schema':1,'environment':'isolated-testing','origin':url,'expires':(dt.datetime.now(dt.timezone.utc)+dt.timedelta(hours=1)).isoformat(),'allow':['document-crud'],'crud_paths':['/api/records']},url,True)

@pytest.mark.integration
@pytest.mark.parametrize('mode,expected',[('good','Passed'),('automatic','Passed'),('slow-list','Passed'),('lost-update','Failed'),('bad-flag','Failed'),('hard-delete','Failed')])
def test_actual_ui_data_entry_persists_and_verifies_soft_delete(local_data,browser_options,ui_site,monkeypatch,mode,expected):
    url,file,hits,control=ui_site;control['mode']=mode
    cfg=local_data/'db.private.json';cfg.write_text(json.dumps({'environment':'isolated-testing','read_only':True,'driver':'sqlite','database':str(file),'allow_tables':['records']}));monkeypatch.setenv('AUDITPILOT_DB_CONFIG',str(cfg))
    async def scenario():
        from playwright.async_api import async_playwright
        r=Run({'url':url+'/records','test_role':'QA fixture'});r.active_policy=permission(url);audit=BrowserAudit(r,queue.Queue())
        async with async_playwright() as pw:
            audit.browser=await pw.chromium.launch(headless=True,executable_path=os.environ['AUDITPILOT_CHROMIUM'],args=browser_options['extra_browser_args'])
            audit.context=await audit.browser.new_context();audit.guards=InteractionGuards(audit);await audit.guards.install();await audit.context.route('**/*',audit.route)
            audit.context.on('dialog',lambda d:audit.spawn(audit.guards.native_dialog(d)))
            audit.page=await audit.context.new_page()
            from navigation import Explorer
            audit.crawler=Explorer(audit)
            plan={'ui_crud':[{'name':'Records data-entry lifecycle','page':'/records','collection':'/api/records','db_table':'records','create':{'name':'{{run_token}}','description':'Synthetic fixture'},'update':{'name':'{{run_token}} updated','description':'Changed fixture'}}]}
            if mode=='automatic':
                plan['ui_crud'][0].pop('create');plan['ui_crud'][0].pop('update')
            await UIWorkflows(audit,plan).execute();await audit.browser.close()
        case=r.discovery['executed_cases'][0]
        assert case['status']==expected,case
        with sqlite3.connect(file) as db:
            assert db.execute('SELECT name,description,d_in FROM records WHERE id=1').fetchone()==('Existing customer','Do not touch',0)
            if mode=='good':assert db.execute('SELECT d_in FROM records WHERE id=?',(case['record']['id'],)).fetchone()==(1,)
        assert ('POST','/api/records') in [(m,p) for m,p,_ in hits]
        assert ('PATCH','/api/records/2') in [(m,p) for m,p,_ in hits]
        assert not any(p.endswith('/1') for m,p,_ in hits)
        assert any(s['action']=='Enter field' for s in case['steps'])
        if expected=='Failed':
            issues=confirmed_issues(r.checks);assert len(issues)==1
            from fallback_pdf import generate
            from pypdf import PdfReader
            pdf=generate(r.result(),r.path);text='\n'.join(p.extract_text() for p in PdfReader(pdf).pages)
            report=' '.join(text.split())
            assert 'Executed Test Case' in report and case['id'] in report
            assert 'Synthetic fixture' in report and 'Enter field' in report
            assert 'PATCH /api/records/2' in report and 'Expected:' in report
        return r
    asyncio.run(scenario())

@pytest.mark.integration
def test_print_is_intercepted_and_broken_x_recovers_with_close(local_data,browser_options,ui_site):
    url,*_=ui_site
    async def scenario():
        from playwright.async_api import async_playwright
        r=Run({'url':url+'/records'});a=BrowserAudit(r,queue.Queue())
        async with async_playwright() as pw:
            browser=await pw.chromium.launch(headless=True,executable_path=os.environ['AUDITPILOT_CHROMIUM'],args=browser_options['extra_browser_args']);a.context=await browser.new_context();a.guards=InteractionGuards(a);await a.guards.install();a.page=await a.context.new_page();await a.page.goto(url+'/records')
            await a.page.get_by_role('button',name='Print',exact=True).click();await a.page.get_by_role('button',name='Details',exact=True).click();await a.page.evaluate('window.brokenClose=true')
            await a.guards.recover(a.page)
            assert not await a.page.locator('dialog').is_visible()
            assert await a.page.evaluate('window.__auditpilotPrintRequests')==1
            assert len(confirmed_issues(r.checks))==1
            assert confirmed_issues(r.checks)[0]['layer']=='Frontend'
            await browser.close()
    asyncio.run(scenario())

def test_dedup_retains_complete_distinct_cases_and_secret_redaction(local_data):
    r=Run({'url':'https://fixture.invalid'});
    for width in (360,390):
        c=Case(r,'Test modal',r.config['url'],inputs={'name':'Synthetic record','password':'DoNotExpose'})
        c.step('Enter name','name','Synthetic record',expected='Value visible',actual='Entered')
        c.step('Click close',expected='Dialog hidden',actual='Dialog visible',status='Failed');c.finish('Failed')
        r.add('Functional / Modal','Records','Close fails','Dialog hidden','Dialog stays visible','Failed',severity='Medium',test_case=c.data)
    issues=confirmed_issues(r.checks);assert len(issues)==1 and issues[0]['occurrences']==2 and len(issues[0]['failed_cases'])==2
    assert 'DoNotExpose' not in json.dumps(r.result())

def test_read_only_db_scope_and_soft_flag(local_data):
    from db_verifier import DatabaseVerifier
    file=local_data/'db.sqlite';db=sqlite3.connect(file);db.execute('CREATE TABLE records(id INTEGER,d_in INTEGER)');db.execute('INSERT INTO records VALUES(7,1)');db.commit();db.close()
    config=local_data/'db.json';config.write_text(json.dumps({'environment':'isolated-testing','read_only':True,'driver':'sqlite','database':str(file),'allow_tables':['records']}));v=DatabaseVerifier(config)
    assert v.read('records',7)=={'d_in':1}
    with pytest.raises(ValueError):v.read('records;DELETE',7)
    with pytest.raises(ValueError):v.read('other_table',7)

def test_regression_compares_only_executed_checks_with_established_role(local_data):
    from regression import compare
    a=Run({'url':'https://fixture.invalid','test_role':'QA'});a.add('API','/records','Read record','HTTP 200','HTTP 200','Passed');compare(a)
    b=Run({'url':'https://fixture.invalid','test_role':'QA'});c=b.add('API','/records','Read record','HTTP 200','HTTP 500','Failed',severity='Medium');compare(b)
    assert c['regression_status']=='Regressed'
    unscoped=Run({'url':'https://fixture.invalid'});c=unscoped.add('API','/records','Read record','HTTP 200','HTTP 500','Failed',severity='Medium');compare(unscoped);assert c['regression_status']=='No comparable baseline'

def test_write_gate_is_payload_bound_one_shot_and_cannot_mutate_other_records(local_data):
    from ui_workflows import WriteGate
    from types import SimpleNamespace
    r=Run({'url':'https://fixture.invalid'});r.active_policy=permission(r.config['url']);page=SimpleNamespace(main_frame=object());a=SimpleNamespace(run=r,root=r.config['url'],page=page);gate=WriteGate(a)
    frame=SimpleNamespace(page=page)
    # Main-frame identity is checked as well as the originating page.
    page.main_frame=frame
    q=SimpleNamespace(frame=frame,url=a.root+'/api/records/2',method='PATCH',post_data=json.dumps({'name':'owned marker'}))
    gate.arm('PATCH','/api/records/2',{'name':'owned marker'})
    q.url=a.root+'/api/records/1';assert not gate.allows(q)
    q.url=a.root+'/api/records/2';q.post_data='{"name":"other value"}';assert not gate.allows(q)
    q.post_data='{"name":"owned marker"}';assert gate.allows(q);assert not gate.allows(q)
    gate.arm('DELETE','/api/records/2');q.method='DELETE';q.url='https://outside.invalid/api/records/2';assert not gate.allows(q)

def test_ollama_is_optional_local_only_and_never_creates_a_defect(local_data,monkeypatch):
    import urllib.request
    from intelligence import ollama_analysis
    monkeypatch.setenv('AUDITPILOT_OLLAMA_MODEL','local-fixture')
    seen=[]
    class Response:
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def read(self,limit):return json.dumps({'message':{'content':json.dumps({'modules':['Records'],'suggested_scenarios':[{'title':'Check records'}],'possible_causes':[]})}}).encode()
    class Opener:
        def open(self,req,timeout):seen.append((req.full_url,timeout));return Response()
    monkeypatch.setattr(urllib.request,'build_opener',lambda *args:Opener())
    r=Run({'url':'https://fixture.invalid'});ollama_analysis(r)
    assert seen==[('http://127.0.0.1:11434/api/chat',15)]
    assert not confirmed_issues(r.checks) and (r.path/'ai-analysis.json').is_file()


def test_automatic_data_respects_basic_constraints_and_refuses_unknown_business_fields():
    from ui_workflows import generated_values
    fields=[{'key':'name','type':'text','tag':'INPUT','minLength':5,'maxLength':30},{'key':'count','type':'number','min':'2','max':'4'},{'key':'kind','type':'select-one','options':['safe-existing-option']}]
    values=generated_values(fields,'AP123456');assert values['name'].startswith('AP123456') and values['count']==4 and values['kind']=='safe-existing-option'
    with pytest.raises(ValueError):generated_values([{'key':'mobile','type':'tel'}],'AP123456')
    with pytest.raises(ValueError):generated_values([{'key':'name','type':'text','pattern':'complex','maxLength':30}],'AP123456')
    with pytest.raises(ValueError):generated_values([{'key':'name','type':'text','maxLength':3}],'AP123456')

def test_same_http_request_with_api_and_workflow_findings_is_one_occurrence(local_data):
    r=Run({'url':'http://fixture.invalid/records'})
    c=r.add('API','/api/records','Server error response','No server error','POST returned HTTP 500','Failed',severity='Medium',issue_key='http|POST|/api/records|500',request_id='REQ-1')
    case=Case(r,'Create record',r.config['url'],inputs={'name':'Synthetic record'})
    case.step('Enter name','name','Synthetic record',expected='Value entered',actual='Entered')
    case.step('Submit form',expected='HTTP 201',actual='HTTP 500',status='Failed')
    case.check('Functional / UI CRUD','Workflow request returned a server error','HTTP 201','HTTP 500','Failed',layer='API / Integration',issue_key='http|POST|/api/records|500',request_id='REQ-1')
    rows=confirmed_issues(r.checks);assert len(rows)==1 and rows[0]['occurrences']==1 and len(rows[0]['failed_cases'])==2
