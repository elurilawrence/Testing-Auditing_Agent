import asyncio,datetime as dt,hashlib,json,os,queue,shutil,sys,threading,urllib.parse
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from types import SimpleNamespace
import pytest
from test_core import local_data,browser_options
from audit_scope import validate_attestation,permits,ScopedSession,allowed_read
from api_worker import execute,external_ref
from scanner_runtime import worker
from advanced import consolidate,rule_file,parse_nuclei
from model import Run
ROOT=Path(__file__).resolve().parents[1]

def permission(url,allow=None):return {'origin':url,'expires':(dt.datetime.now(dt.timezone.utc)+dt.timedelta(minutes=20)).isoformat(),'allow':allow or ['generated-read-api','bounded-load','discovery','nuclei-read-checks']}

def schema():return {'openapi':'3.0.3','info':{'title':'Fixture','version':'1'},'paths':{
 '/api/items':{'get':{'parameters':[{'name':'n','in':'query','required':True,'schema':{'type':'integer','minimum':1,'maximum':3}}],'responses':{'200':{'description':'ok','content':{'application/json':{'schema':{'type':'object','required':['items'],'properties':{'items':{'type':'array'}}}}}},'400':{'description':'bad input'}}}},
 '/api/bad':{'get':{'responses':{'200':{'description':'ok'}}}},
 '/api/delete':{'get':{'responses':{'200':{'description':'must never call'}}}},
 '/api/items-write':{'post':{'responses':{'200':{'description':'must never call'}}}}}}

@pytest.fixture
def fixture_site():
    hits=[]
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def do_GET(self):
            path=urllib.parse.urlsplit(self.path).path;hits.append((self.command,path,dict(self.headers)))
            status=200;ctype='application/json';data={}
            if path=='/.well-known/auditpilot.json':data={'schema':1,'environment':'isolated-testing',**permission(base,['generated-read-api'])}
            elif path=='/':
                ctype='text/html';data='<html lang="en"><head><title>Local fixture</title><meta name="viewport" content="width=device-width"></head><body><main><h1>Users</h1><p>Local controlled audit fixture.</p></main><script>fetch("/openapi.json");fetch("/api/items?n=1",{headers:{Authorization:"Bearer fixture-private-value"}});</script></body></html>'
            elif path=='/.env':ctype='text/plain';data='APP_KEY=fixture-configuration-value\nDB_PASSWORD=fixture-private-key\n'
            elif path=='/openapi.json':data=schema()
            elif path=='/api/items':
                value=urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).get('n',[''])[0]
                status=200 if value in ['1','2','3'] else 400;data={'items':[]} if status==200 else {'message':'Invalid input'}
            elif path=='/api/bad':status=500;data={'message':'Fixture failure; body not exported'}
            elif path=='/redirect':self.send_response(302);self.send_header('Location','http://127.0.0.1:1/outside');self.end_headers();return
            else:status=404;data={'message':'Missing fixture page'}
            body=data.encode() if isinstance(data,str) else json.dumps(data).encode();self.send_response(status);self.send_header('Content-Type',ctype);self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
        def do_POST(self):hits.append((self.command,self.path,{}));self.send_response(500);self.end_headers()
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler);base=f'http://127.0.0.1:{server.server_port}';thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    try:yield base,hits
    finally:server.shutdown();server.server_close();thread.join(timeout=2)

@pytest.mark.parametrize('change',[{'environment':'production'},{'origin':'http://other.invalid'},{'expires':'2020-01-01T00:00:00Z'},{'expires':'9999-01-01T00:00:00Z'},{'allow':'all'}])
def test_active_attestation_rejects_wrong_or_expired(change):
    target='http://localhost:4200';doc={'schema':1,'environment':'isolated-testing',**permission(target),**change}
    with pytest.raises(ValueError):validate_attestation(doc,target,True)

def test_active_checks_need_user_authorization():
    target='http://localhost:4200';doc={'schema':1,'environment':'isolated-testing',**permission(target)}
    with pytest.raises(ValueError):validate_attestation(doc,target,False)
    result=validate_attestation(doc,target,True);assert permits(result,target,'generated-read-api')
    assert not permits(result,'http://localhost:4300','generated-read-api')
    assert not allowed_read('DELETE',target+'/api/users',target)
    assert not allowed_read('GET',target+'/%64elete/1',target)


def test_scoped_session_blocks_redirect_scope_write_and_budget(fixture_site):
    url,hits=fixture_site;s=ScopedSession(url,permission(url),'generated-read-api',maximum=2,rps=1000,auth={'authorization':'Bearer fixture-private-value'})
    try:
        assert s.get(url+'/redirect').status_code==302
        response=s.get(url+'/api/items?n=1');assert response.status_code==200 and response.audit_elapsed_ms>=0
        assert hits[-1][2]['Authorization']=='Bearer fixture-private-value'
        with pytest.raises(ValueError):s.get(url+'/api/items?n=1')
        with pytest.raises(ValueError):s.get('http://127.0.0.1:1/outside')
        with pytest.raises(ValueError):s.request('POST',url+'/api/items')
        assert len(hits)==2
    finally:s.close()


def test_schemathesis_sends_real_cases_detects_failure_never_writes(fixture_site):
    url,hits=fixture_site;result=execute({'target':url,'permission':permission(url),'schemas':[schema()],'auth':{'authorization':'Bearer fixture-private-value'}})
    assert result['requests']>0,result
    assert any(t['status']=='Failed' and t['path']=='/api/bad' for t in result['tests']),result
    assert any(t['mode']=='negative' for t in result['tests'] if 'mode' in t)
    assert all(method=='GET' and path not in ('/api/delete','/api/items-write') for method,path,headers in hits)
    assert all(h['Authorization']=='Bearer fixture-private-value' for m,p,h in hits)
    assert 'fixture-private-value' not in json.dumps(result) and 'Fixture failure; body' not in json.dumps(result)


def test_schema_external_refs_and_external_servers_never_fetch(fixture_site):
    url,hits=fixture_site;s=schema();s['paths']['/api/items']['get']['responses']['200']['$ref']='http://127.0.0.1:1/evil'
    assert external_ref(s)
    result=execute({'target':url,'permission':permission(url),'schemas':[s]});assert result['requests']==0 and not hits
    s=schema();s['servers']=[{'url':'http://127.0.0.1:1'}]
    result=execute({'target':url,'permission':permission(url),'schemas':[s]});assert result['requests']==0 and not hits


def test_read_bridge_requires_private_header_and_never_follows_redirect(fixture_site):
    import requests
    from read_bridge import ReadBridge
    url,hits=fixture_site
    with ReadBridge(url,permission(url),'discovery') as bridge:
        assert requests.get(bridge.url+'/api/items?n=1').status_code==403
        headers={'X-AuditPilot-Bridge':bridge.key}
        assert requests.get(bridge.url+'/api/items?n=1',headers=headers).status_code==200
        assert requests.get(bridge.url+'/redirect',headers=headers).status_code==409
        assert requests.post(bridge.url+'/api/items',headers=headers).status_code==405
    assert len(hits)==2


def test_findings_dedup_keeps_sources_and_review_status(local_data):
    r=Run({});a=r.add('Security / Source','app.js','HTML sink','Safe flow','Pattern','Needs Review',classification='CWE-79',evidence=['app.js:4'])
    r.add('Security / Opengrep','app.js','Rule html','Safe flow','Pattern','Needs Review',classification='79',evidence=['app.js:4'])
    r.add('Security / Source','app.js','Other line','Safe flow','Pattern','Needs Review',classification='CWE-79',evidence=['app.js:8'])
    findings=consolidate(r.checks);assert len(findings)==2 and len(findings[0]['related_checks'])==2 and findings[0]['status']=='Needs Review'


def test_curated_rules_hashes_and_nuclei_body_privacy(local_data):
    for name in ['opengrep-rules.yaml','discovery-paths.txt','nuclei/env-exposure.yaml']:assert rule_file(name).is_file()
    r=Run({});text=json.dumps({'template-id':'auditpilot-env-exposure','matched-at':'http://127.0.0.1:123/.env','info':{'name':'Environment exposure','severity':'high','classification':{'cwe-id':['CWE-200']}},'response':'PASSWORD=fixture-secret-value','extracted-results':['fixture-secret-value']})
    assert parse_nuclei(r,text,'https://fixture.invalid')==1
    assert 'fixture-secret-value' not in json.dumps(r.result())

@pytest.mark.integration
def test_locust_real_bounded_probe(fixture_site,local_data):
    url,hits=fixture_site;r=Run({});result=worker('load_worker.py',{'target':url,'endpoint':url+'/api/items?n=1','permission':permission(url)},r,20)
    assert not result.get('blocked'),result
    assert 0<result['requests']<=12 and result['users']==2
    assert len(hits)<=12 and result['median_ms']<500

@pytest.mark.integration
def test_browser_staging_api_pipeline_does_not_leak_session(local_data,browser_options,fixture_site):
    from browser import BrowserAudit
    url,hits=fixture_site;r=Run({'url':url,'allow_active':True,**browser_options,'full_audit':True,'max_pages':1})
    audit=BrowserAudit(r,queue.Queue());audit.viewports=[(390,844)]
    asyncio.run(audit.execute())
    assert r.active_policy and r.generated_api.get('requests',0)>0,r.tool_runs
    assert any(c['category']=='API / Generated' and c['status']=='Failed' for c in r.checks)
    assert 'fixture-private-value' not in json.dumps(r.result())

@pytest.mark.integration
@pytest.mark.skipif(not (ROOT/'runtime/node_modules/pixelmatch').exists(),reason='Run setup_advanced.py for managed Node packages')
def test_pixelmatch_requires_explicit_baseline_and_compares(local_data,monkeypatch):
    import visual
    from PIL import Image
    r=Run({'url':'http://fixture.local'});shot=r.path/'evidence/page.png';Image.new('RGB',(20,20),'white').save(shot)
    monkeypatch.setattr(visual,'node',lambda:Path(shutil.which('node')))
    visual.compare(r,shot,'http://fixture.local','stable',20,20)
    assert not any(c['category']=='Visual / Pixelmatch' for c in r.checks)
    assert visual.approve(r.path)==1
    Image.new('RGB',(20,20),'black').save(shot)
    visual.compare(r,shot,'http://fixture.local','stable',20,20)
    assert any(c['category']=='Visual / Pixelmatch' and c['status']=='Needs Review' for c in r.checks)

@pytest.mark.integration
@pytest.mark.skipif(not (ROOT/'runtime/node_modules/retire').exists(),reason='Run setup_advanced.py for managed Node packages')
def test_real_retire_scans_local_javascript(local_data,monkeypatch):
    import advanced
    monkeypatch.setattr(advanced,'node',lambda:Path(shutil.which('node')))
    source=local_data/'js';source.mkdir();(source/'jquery.js').write_text('/*! jQuery v1.9.0 jquery.com */\n')
    r=Run({});advanced.retire(r,source)
    assert r.tool_runs['Retire.js']['status']=='Completed',r.tool_runs
    assert any('jQuery' in c['title'] or 'jquery' in c['title'] for c in r.checks),r.checks

NATIVE=Path(os.environ.get('AUDITPILOT_NATIVE_TEST_TOOLS',str(ROOT/'.native-test-tools')))
@pytest.mark.integration
@pytest.mark.skipif(not (NATIVE/'opengrep/opengrep').exists(),reason='Native validation executable not installed')
def test_real_opengrep_reads_snapshot_with_local_rules(local_data,monkeypatch):
    import advanced
    source=local_data/'mixed';source.mkdir();(source/'app.js').write_text('function render(value) { document.body.innerHTML = value; eval(value); }')
    monkeypatch.setattr(advanced,'tool',lambda name:NATIVE/name/name)
    r=Run({'source':str(source)});advanced.opengrep(r)
    assert r.tool_runs['Opengrep']['status'] in ('Completed','Partial'),r.tool_runs
    assert any(c['category']=='Security / Opengrep' and 'Static rule' in c['title'] for c in r.checks),r.checks

@pytest.mark.integration
@pytest.mark.skipif(not all((NATIVE/n/n).exists() for n in ('nuclei','katana','ffuf')),reason='Native scanner validation executables not installed')
def test_real_network_scanners_use_bounded_private_bridge(local_data,fixture_site,monkeypatch):
    import advanced
    url,hits=fixture_site;monkeypatch.setattr(advanced,'tool',lambda name:NATIVE/name/name)
    r=Run({'url':url});r.active_policy=permission(url);found=advanced.network_scanners(r)
    assert all(r.tool_runs[name]['status']=='Completed' for name in ('Katana','ffuf','Nuclei')),json.dumps(r.tool_runs,indent=2)
    assert all(u.startswith(url) for u in found)
    assert all(method=='GET' and path not in ('/api/delete','/api/items-write') for method,path,headers in hits)
    assert len(hits)<=180
    assert any(c['category']=='Security / Nuclei' and 'Environment configuration' in c['title'] for c in r.checks),r.checks
    assert 'fixture-private-key' not in json.dumps(r.result()) and 'fixture-configuration-value' not in json.dumps(r.result())

@pytest.mark.integration
@pytest.mark.skipif(not (ROOT/'runtime/node_modules/lighthouse').exists(),reason='Run setup_advanced.py for Node packages')
def test_lighthouse_snapshots_current_browser_without_reload(local_data,browser_options,fixture_site,monkeypatch):
    import browser_addons
    from browser import BrowserAudit
    monkeypatch.setattr(browser_addons,'node',lambda:Path(shutil.which('node')))
    url,hits=fixture_site;r=Run({'url':url,**browser_options,'full_audit':True,'max_pages':1})
    audit=BrowserAudit(r,queue.Queue());audit.viewports=[(390,844)];asyncio.run(audit.execute())
    assert r.tool_runs['Lighthouse']['status']=='Completed',r.tool_runs
    assert r.lighthouse['mode']=='snapshot' and r.lighthouse.get('audits')
    assert sum(path=='/' for method,path,headers in hits)==1


def test_defectdojo_export_never_claims_verified_exploit(local_data):
    from advanced import defectdojo
    r=Run({});r.add('Security / Source','app.js','Potential HTML issue','Safe flow','Pattern only','Needs Review',classification='CWE-79')
    r.consolidated_findings=consolidate(r.checks);data=defectdojo(r.result())
    assert data['findings'][0]['verified'] is False and data['findings'][0]['cwe']==79
    assert all(k in data['findings'][0] for k in ['title','severity','description'])

def test_network_arguments_disable_updates_cloud_and_project_config(local_data,fixture_site,monkeypatch):
    import advanced
    url,hits=fixture_site;calls=[]
    monkeypatch.setattr(advanced,'tool',lambda name:Path('/managed')/name)
    def fake(args,*pos,**kwargs):
        values=[str(a) for a in args];calls.append((values,kwargs))
        if values[0].endswith('ffuf'):Path(values[values.index('-o')+1]).write_text('{"results":[]}')
        return ''
    monkeypatch.setattr(advanced,'invoke',fake)
    run=Run({'url':url});run.active_policy=permission(url);advanced.network_scanners(run)
    assert not hits
    katana=next(args for args,opts in calls if args[0].endswith('katana'));assert '-duc' in katana and '-config' in katana
    nuclei,opts=next((args,opts) for args,opts in calls if args[0].endswith('nuclei'))
    assert all(value in nuclei for value in ['-duc','-ni','-dr','-dashboard=false','-config'])
    assert opts['env']['DISABLE_NUCLEI_TEMPLATES_PUBLIC_DOWNLOAD']=='true'


def test_no_undeclared_default_api_requests(fixture_site):
    url,hits=fixture_site
    result=execute({'target':url,'permission':permission(url),'schemas':[schema()]})
    assert result['requests']==len(hits)
