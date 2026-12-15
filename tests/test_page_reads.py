import asyncio,json,queue,threading
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import pytest
from test_core import local_data,browser_options
from model import Run
from browser import BrowserAudit
from engine import Engine
from policy import request_policy

@pytest.mark.parametrize('endpoint,body,content_type,caller,expected',[
 ('/api/getDashboard',{'districtId':4},'application/json','http://test.local/dashboard',True),
 ('/api/dashboard/get',{'districtId':4},'application/json','http://test.local/dashboard',True),
 ('/nodeapp/gettopbarmodules',{},'application/json','http://test.local/dashboard',True),
 ('/api/dashboard/summary',{'filters':{'year':2026}},'application/json','http://test.local/dashboard',True),
 ('/api/getReports',{'action':'read'},'application/json','http://test.local/dashboard',True),
 ('/api/getReports',{'action':'delete'},'application/json','http://test.local/dashboard',False),
 ('/api/getReports',{'nested':{'operation':'update'}},'application/json','http://test.local/dashboard',False),
 ('/api/getOrCreateUser',{},'application/json','http://test.local/dashboard',False),
 ('/api/getReports',{'_method':'DELETE'},'application/json','http://test.local/dashboard',False),
 ('/api/getReports',{'sql':'DELETE FROM records'},'application/json','http://test.local/dashboard',False),
 ('/api/getReports',{'query':'mutation { erase }'},'application/json','http://test.local/dashboard',False),
 ('/api/getReports',{'query':{'$where':'untrusted'}},'application/json','http://test.local/dashboard',False),
 ('/api/getReports',{},'application/json','http://external.invalid/dashboard',False),
 ('/api/getReports',{},'multipart/form-data','http://test.local/dashboard',False),
 ('/api/write',{},'application/json','http://test.local/dashboard',False),
 ('/api/execute',{},'application/json','http://test.local/dashboard',False),
 ('/api/getReports',{'filters':['pending']},'application/json','',False),
])
def test_constrained_page_read_policy(endpoint,body,content_type,caller,expected):
    assert request_policy('POST','http://test.local'+endpoint,'fetch','http://test.local/',page_url=caller,content_type=content_type,post_data=json.dumps(body))[0] is expected

def test_post_read_scope_and_body_limits():
    kw={'page_url':'https://example.org/dashboard','content_type':'application/json','post_data':'{}'}
    assert not request_policy('POST','https://external.invalid/getData','fetch','https://example.org/',**kw)[0]
    assert request_policy('POST','https://external.invalid/getData','fetch','https://example.org/',**kw,trusted_api_origins={('https','external.invalid',443)})[0]
    assert not request_policy('POST','https://other.invalid/getData','fetch','https://example.org/',**kw,trusted_api_origins={('https','external.invalid',443)})[0]
    assert not request_policy('POST','https://example.org/getData','document','https://example.org/',**kw)[0]
    assert not request_policy('POST','https://example.org/getData','fetch','https://example.org/',**{**kw,'post_data':'not json'})[0]
    assert not request_policy('POST','https://example.org/getData','fetch','https://example.org/',**{**kw,'post_data':'x'*70000})[0]
    assert request_policy('POST','https://api.example.org/getData','xhr','https://example.org/',**kw)[0]
    assert not request_policy('POST','http://example.org/getData','xhr','https://example.org/',**kw)[0]
    assert not request_policy('POST','https://example.org/getData?action=delete','xhr','https://example.org/',**kw)[0]
    assert request_policy('POST','https://example.org/getData','xhr','https://example.org/',**{**kw,'content_type':'application/x-www-form-urlencoded','post_data':'action=read&district=4'})[0]
    assert not request_policy('POST','https://example.org/getData','xhr','https://example.org/',**{**kw,'content_type':'application/x-www-form-urlencoded','post_data':'payload=%7B%22action%22%3A%22delete%22%7D'})[0]

def test_api_origin_is_learned_only_from_observed_authentication(local_data):
    r=Run({'url':'https://example.org/'});audit=BrowserAudit(r,queue.Queue());audit.spawn=lambda coroutine:coroutine.close()
    class Request:
        url='https://backend.example.net/login';resource_type='fetch'
    class Response:
        request=Request();status=200
    response=Response();audit.response(response);assert not audit.trusted_api_origins
    audit.auth_requests.add(response.request);response.status=401;audit.response(response);assert not audit.trusted_api_origins
    response.status=200;audit.response(response);assert audit.trusted_api_origins=={('https','backend.example.net',443)}

class DashboardSite(BaseHTTPRequestHandler):
    reads=0;writes=0
    def log_message(self,*args):pass
    def do_POST(self):
        length=int(self.headers.get('Content-Length',0));self.rfile.read(length)
        if self.path=='/auth/login':
            self.send_response(200);self.send_header('Set-Cookie','fixture_session=present; Path=/; HttpOnly');self.send_header('Content-Type','application/json');self.end_headers();self.wfile.write(b'{"ok":true}');return
        if self.path=='/api/getDashboard':
            DashboardSite.reads+=1
            self.send_response(200 if 'fixture_session=present' in self.headers.get('Cookie','') else 401);self.send_header('Content-Type','application/json');self.end_headers();self.wfile.write(b'{"total":42}');return
        DashboardSite.writes+=1;self.send_response(200);self.end_headers()
    def do_GET(self):
        if self.path=='/login':
            content='''<main><h1>Sign in</h1><label>Email<input type="email" name="email"></label><label>Password<input type="password"></label><button onclick="fetch('/auth/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({username:document.querySelector('input').value,password:document.querySelector('input[type=password]').value})}).then(()=>location.href='/dashboard')">Login</button></main>'''
        elif self.path in ('/dashboard','/blocked'):
            endpoint='/api/getDashboard' if self.path=='/dashboard' else '/api/unknown'
            content='''<main><h1>Investments</h1><section id="data"><h2>Loading dashboard</h2></section><a href="/other">Other module</a></main><script>fetch('''+json.dumps(endpoint)+''',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({districtId:4})}).then(r=>{if(!r.ok)throw Error('Data unavailable');return r.json()}).then(d=>document.querySelector('#data').innerHTML='<h2>Dashboard ready</h2><p>Total: '+d.total+'</p>').catch(()=>document.querySelector('#data').innerHTML='<h2>Dashboard unavailable</h2><p>Unable to load dashboard data. Please try again.</p>');fetch('/api/updateRecord',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({value:'private-body-value'})}).catch(()=>{});</script>'''
        else:content='<main><h1>Other module</h1><p>Module loaded.</p></main>'
        html='<html lang="en"><head><title>Fixture</title><meta name="viewport" content="width=device-width,initial-scale=1"></head><body>'+content+'</body></html>'
        self.send_response(200);self.send_header('Content-Type','text/html');self.end_headers();self.wfile.write(html.encode())

@pytest.fixture
def dashboard_site():
    DashboardSite.reads=0;DashboardSite.writes=0
    server=ThreadingHTTPServer(('127.0.0.1',0),DashboardSite);threading.Thread(target=server.serve_forever,daemon=True).start()
    yield f'http://127.0.0.1:{server.server_port}'
    server.shutdown();server.server_close()

@pytest.mark.integration
def test_login_then_post_dashboard_data_loads(local_data,dashboard_site,browser_options):
    commands=queue.Queue();supplied=[]
    def event(e):
        if e['type']=='auth' and not supplied:
            supplied.append(True);commands.put({'action':'identity','value':'fixture@example.org'});commands.put({'action':'secret','value':'fixture-password'});commands.put({'action':'continue'})
    r=Run({'url':dashboard_site+'/login',**browser_options},event);audit=BrowserAudit(r,commands);audit.viewports=[]
    asyncio.run(audit.execute())
    assert DashboardSite.reads>=1 and DashboardSite.writes==0
    assert any(row['method']=='POST' and row['status']==200 and row['url'].endswith('/getDashboard') for row in r.api_results)
    assert r.coverage['pages_checked']==2
    assert not any(c['title']=='Page data unavailable' for c in r.checks)
    assert any(c['title']=='Dashboard data request allowed' for c in r.checks)
    assert any(block['url'].endswith('/updateRecord') for block in r.network_blocks)
    assert 'private-body-value' not in json.dumps(r.result()) and 'fixture-password' not in json.dumps(r.result())

@pytest.mark.integration
def test_unknown_post_is_diagnosed_and_never_counted_as_loaded(local_data,dashboard_site,browser_options):
    engine=Engine({'url':dashboard_site+'/blocked',**browser_options,'skip_external_workers':True,'offline':True})
    result=engine.execute()
    assert DashboardSite.writes==0
    assert any(c['title']=='Page data unavailable' and c['status']=='Blocked' for c in result['checks'])
    assert not any(c['title']=='Page loaded' and c['module'].endswith('/blocked') for c in result['checks'])
    assert any(p['url'].endswith('/other') for p in result['pages'])
    blocks=json.loads((engine.run.path/'blocked-requests.json').read_text())
    assert any(b['url'].endswith('/api/unknown') for b in blocks)
    assert all('post_data' not in b and 'headers' not in b for b in blocks)
    assert (engine.run.path/'AuditPilot_Report.pdf').exists()
