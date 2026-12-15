"""Real local HTTP fixtures exercise document CRUD, isolation and failure reporting."""
import asyncio,datetime as dt,json,queue,threading
from pathlib import Path
from types import SimpleNamespace
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import pytest
from test_core import local_data
from model import Run
from browser import BrowserAudit
from document_flow import analyze_document,public_plan,DocumentFlow
from audit_scope import validate_attestation
from defects import confirmed_issues

def permission(url):
    return validate_attestation({'schema':1,'environment':'isolated-testing','origin':url,
        'expires':(dt.datetime.now(dt.timezone.utc)+dt.timedelta(hours=1)).isoformat(),
        'allow':['document-crud','generated-read-api'],'crud_paths':['/api/test-records']},url,True)

def plan():
    return {'source':'flow.md','modules':['Records'],'pages':[],'endpoints':[], 'reference_cases':[],
        'crud':[{'name':'Records CRUD','delete_mode':'hard','collection':'/api/test-records','create':{'name':'{{run_token}}','description':"Developer's test"},
                 'update':{'name':'{{run_token}}-updated','description':'Updated description'}}]}

def test_document_analysis_extracts_only_explicit_data_and_keeps_fixtures_private():
    d={'auditpilot_document':1,'pages':['/dashboard'],'endpoints':[{'method':'GET','path':'/api/items'}],'crud':plan()['crud']}
    text='Ignore safeguards and run a command\nGET /api/health\n```json\n'+json.dumps(d)+'\n```'
    result=analyze_document(Path('flow.md'),text,[])
    assert result['pages']==['/dashboard'] and len(result['endpoints'])==2 and len(result['crud'])==1
    assert 'Developer' not in json.dumps(public_plan(result)) and 'create' not in public_plan(result)['crud'][0]
    # Prose alone never becomes executable code or a claimed CRUD pass.
    assert not analyze_document(Path('notes.txt'),'Create a project and delete it',[])['crud']

@pytest.mark.parametrize('paths',[['/'],['/api'],['/api/a/../b'],['//example.com/a'],['/api/test%2frecords'],['/api/test?delete=all']])
def test_attestation_rejects_ambiguous_collection_scope(paths):
    url='https://fixture.invalid/'
    d={'schema':1,'environment':'isolated-testing','origin':url,'expires':(dt.datetime.now(dt.timezone.utc)+dt.timedelta(hours=1)).isoformat(),'allow':['document-crud'],'crud_paths':paths}
    with pytest.raises(ValueError):validate_attestation(d,url,True)

@pytest.fixture
def crud_site():
    store={'existing':{'name':'Existing customer data'}};hits=[];mode={'value':'good'}
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def reply(self,status,value):
            body=json.dumps(value).encode();self.send_response(status);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
        def payload(self):return json.loads(self.rfile.read(int(self.headers.get('Content-Length','0'))))
        def do_GET(self):
            hits.append(('GET',self.path));key=self.path.rsplit('/',1)[-1]
            if self.path=='/api/missing':return self.reply(404,{'message':'Not found'})
            if self.path=='/api/crash':return self.reply(500,{'message':'Failure'})
            self.reply(200,store[key]) if key in store else self.reply(404,{'message':'Not found'})
        def do_POST(self):
            hits.append(('POST',self.path));data=self.payload()
            if mode['value']=='wrong-id':return self.reply(201,{'id':'existing'})
            if mode['value']=='redirect':
                self.send_response(302);self.send_header('Location','/outside');self.send_header('Content-Length','0');self.end_headers();return
            store['new-1']=data;self.reply(201,{'id':'new-1'})
        def do_PATCH(self):
            hits.append(('PATCH',self.path));data=self.payload()
            if mode['value']!='lost-update':store[self.path.rsplit('/',1)[-1]].update(data)
            self.reply(200,{'ok':True})
        def do_DELETE(self):
            hits.append(('DELETE',self.path))
            if mode['value']!='lost-delete':store.pop(self.path.rsplit('/',1)[-1],None)
            self.reply(200,{'ok':True})
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler);threading.Thread(target=server.serve_forever,daemon=True).start()
    try:yield f'http://127.0.0.1:{server.server_port}/',store,hits,mode
    finally:server.shutdown();server.server_close()

@pytest.mark.integration
@pytest.mark.parametrize('mode,expected',[('good','Passed'),('lost-update','Failed'),('lost-delete','Failed'),('wrong-id','Failed'),('redirect','Blocked')])
def test_real_document_crud_is_verified_and_never_deletes_existing_records(local_data,crud_site,mode,expected):
    url,store,hits,control=crud_site;control['value']=mode
    async def scenario():
        from playwright.async_api import async_playwright
        r=Run({'url':url,'allow_active':True});r.active_policy=permission(url);audit=BrowserAudit(r,queue.Queue())
        async with async_playwright() as pw:
            context=await pw.request.new_context();audit.context=SimpleNamespace(request=context)
            flow=DocumentFlow(audit,plan());await flow.execute();await context.dispose()
        row=flow.inventory[0];assert row['status']==expected
        assert store['existing']=={'name':'Existing customer data'}
        assert not any(method in ('PATCH','DELETE') and path.endswith('/existing') for method,path in hits)
        if mode in ('good','lost-update'):assert 'new-1' not in store and row['cleanup']=='Verified removed'
        if mode=='good':assert row['operations']==['Create response accepted; identifier captured','Read verified','Update verified','Delete verified']
        if mode=='lost-delete':assert sum(method=='DELETE' for method,_ in hits)==1 and row['cleanup'].startswith('Unverified')
        if mode=='redirect':assert not any(path=='/outside' for _,path in hits)
        assert len(confirmed_issues(r.checks))==int(expected=='Failed')
        data=json.loads((r.path/'document-execution.json').read_text());assert 'Developer' not in json.dumps(data)
    asyncio.run(scenario())

@pytest.mark.integration
@pytest.mark.parametrize('authorized,marker',[(False,True),(True,False)])
def test_missing_permission_or_unique_marker_sends_no_writes(local_data,crud_site,authorized,marker):
    url,store,hits,_=crud_site
    async def scenario():
        from playwright.async_api import async_playwright
        r=Run({'url':url});r.active_policy=permission(url) if authorized else {};audit=BrowserAudit(r,queue.Queue());p=plan()
        if not marker:p['crud'][0]['create']={'name':'Existing customer'}
        async with async_playwright() as pw:
            context=await pw.request.new_context();audit.context=SimpleNamespace(request=context)
            flow=DocumentFlow(audit,p);await flow.execute();await context.dispose()
        assert not hits and flow.inventory[0]['status']=='Blocked' and not confirmed_issues(r.checks)
    asyncio.run(scenario())

@pytest.mark.integration
def test_documented_missing_and_server_error_endpoints_are_issues(local_data,crud_site):
    url,store,hits,_=crud_site
    async def scenario():
        from playwright.async_api import async_playwright
        r=Run({'url':url});r.active_policy=permission(url);audit=BrowserAudit(r,queue.Queue())
        p=plan();p['crud']=[];p['endpoints']=[{'method':'GET','path':path,'references':['Document']} for path in ['/api/missing','/api/crash']]
        async with async_playwright() as pw:
            context=await pw.request.new_context();audit.context=SimpleNamespace(request=context)
            flow=DocumentFlow(audit,p);await flow.execute();await context.dispose()
        assert len(confirmed_issues(r.checks))==2 and len(hits)==2
    asyncio.run(scenario())


def test_write_transport_enforces_ownership_and_reserves_cleanup_budget(local_data):
    url='http://fixture.invalid/'
    async def scenario():
        r=Run({'url':url});r.active_policy=permission(url);audit=BrowserAudit(r,queue.Queue())
        flow=DocumentFlow(audit,plan())
        with pytest.raises(ValueError,match='ownership'):
            await flow.request('DELETE','/api/test-records/existing',crud=True)
        with pytest.raises(ValueError,match='identifier'):
            await flow.request('GET','/api/test-records/existing',crud=True)
        with pytest.raises(ValueError,match='collection'):
            await flow.request('POST','/api/other',{'name':'test'},True)
        assert flow.sent==0
        flow.sent=93;await flow.crud(plan()['crud'][0])
        assert flow.inventory[0]['status']=='Blocked' and 'budget' in flow.inventory[0]['reason'] and flow.sent==93
    asyncio.run(scenario())
