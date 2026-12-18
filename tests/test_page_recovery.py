import asyncio,collections,queue,threading
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import pytest
from test_core import local_data,browser_options
from model import Run
from browser import BrowserAudit
from navigation import Explorer,Task
from page_recovery import missing_page_reason

ERROR='<main><h1>Opps!!!</h1><p>This page you are looking for could not be found.</p><button>Go back to Home</button></main>'

class RecoverySite(BaseHTTPRequestHandler):
    counts=collections.Counter();cookies=[];writes=0
    def log_message(self,*args):pass
    def do_POST(self):
        RecoverySite.writes+=1;self.send_response(200);self.end_headers()
    def do_GET(self):
        RecoverySite.counts[self.path]+=1;status=200;content='<main><h1>Records</h1><label>Email<input name="email" type="email" required></label><p>Records loaded correctly.</p></main>'
        RecoverySite.cookies.append((self.path,self.headers.get('Cookie','')))
        if self.path in ('/http-once','/soft-once') and RecoverySite.counts[self.path]==1:
            content=ERROR;status=404 if self.path=='/http-once' else 200
        elif self.path in ('/bad-http','/bad-soft'):
            content=ERROR;status=404 if self.path=='/bad-http' else 200
        elif self.path=='/index':content='<main><h1>Home</h1><a href="/bad-http">Broken page</a><a href="/bad-soft">Missing module</a><a href="/good">Good page</a></main>'
        elif self.path=='/api-only':content='<main><h1>Dashboard</h1><p>Valid page, missing API.</p></main><script>fetch("/api/missing")</script>'
        elif self.path=='/api/missing':status=404;content='API endpoint not found'
        elif self.path=='/spa':
            content=r'''<nav><button onclick="openReports()">Reports</button></nav><main id="module"><h1>Overview</h1><p>Welcome to the dashboard.</p></main><script>function openReports(){if(!sessionStorage.getItem('retried')){sessionStorage.setItem('retried','yes');document.querySelector('#module').innerHTML='<h1>Opps!!!</h1><p>This page you are looking for could not be found.</p><button>Go back to Home</button>'}else{document.querySelector('#module').innerHTML='<h1>Reports</h1><label>Email<input type="email" name="email" required></label><p>Reports are ready.</p>'}}</script>'''
        self.send_response(status);self.send_header('Content-Type','text/html')
        if self.path in ('/http-once','/soft-once') and RecoverySite.counts[self.path]==1:self.send_header('Set-Cookie','fixture_session=retained; Path=/; SameSite=Lax')
        self.end_headers();self.wfile.write(('<!doctype html><html lang="en"><head><title>Fixture</title><meta name="viewport" content="width=device-width,initial-scale=1"></head><body>'+content+'</body></html>').encode())

@pytest.fixture
def recovery_site():
    RecoverySite.counts=collections.Counter();RecoverySite.cookies=[];RecoverySite.writes=0
    server=ThreadingHTTPServer(('127.0.0.1',0),RecoverySite);threading.Thread(target=server.serve_forever,daemon=True).start()
    yield f'http://127.0.0.1:{server.server_port}'
    server.shutdown();server.server_close()

@pytest.mark.integration
@pytest.mark.parametrize('path',['/http-once','/soft-once'])
def test_missing_page_refreshes_once_then_runs_checks(local_data,recovery_site,browser_options,path):
    r=Run({'url':recovery_site+path,'full_audit':True,**browser_options});audit=BrowserAudit(r,queue.Queue());audit.viewports=[]
    asyncio.run(audit.execute())
    assert RecoverySite.counts[path]==2
    assert any(route==path and 'fixture_session=retained' in cookie for route,cookie in RecoverySite.cookies)
    assert r.coverage['pages_refreshed']==1 and r.coverage['pages_recovered_after_refresh']==1
    assert r.coverage['pages_checked']==1
    assert any(c['title']=='Page opened after refresh' and c['status']=='Passed' for c in r.checks)
    assert any(c['title']=='Page loaded' and c['status']=='Passed' for c in r.checks)
    assert any(c['category']=='Validation' for c in r.checks)
    assert list((r.path/'evidence').glob('refresh-*-before.png'))
    assert RecoverySite.writes==0

@pytest.mark.integration
def test_permanent_missing_pages_stop_retry_and_continue_queue(local_data,recovery_site,browser_options):
    r=Run({'url':recovery_site+'/index',**browser_options});audit=BrowserAudit(r,queue.Queue());audit.viewports=[]
    asyncio.run(audit.execute())
    assert RecoverySite.counts['/bad-http']==2 and RecoverySite.counts['/bad-soft']==2
    assert r.coverage['pages_checked']==2 and r.coverage['pages_failed']==1 and r.coverage['pages_blocked']==1
    assert r.coverage['pages_refreshed']==2 and r.coverage['pages_recovered_after_refresh']==0
    assert any(p['url'].endswith('/good') for p in r.pages)
    assert not any(c['title']=='Page loaded' and '/bad-' in c['module'] for c in r.checks)
    assert sum(c['title']=='Page still not found after refresh' for c in r.checks)==2
    assert list((r.path/'evidence').glob('refresh-*-after.png'))

@pytest.mark.integration
def test_api_404_does_not_refresh_healthy_page(local_data,recovery_site,browser_options):
    r=Run({'url':recovery_site+'/api-only',**browser_options});audit=BrowserAudit(r,queue.Queue());audit.viewports=[]
    asyncio.run(audit.execute())
    assert RecoverySite.counts['/api-only']==1
    assert r.coverage['pages_refreshed']==0 and r.coverage['pages_checked']==1

@pytest.mark.integration
def test_same_url_module_is_replayed_after_refresh(local_data,recovery_site,browser_options):
    r=Run({'url':recovery_site+'/spa','full_audit':True,**browser_options});audit=BrowserAudit(r,queue.Queue());audit.viewports=[]
    asyncio.run(audit.execute())
    assert r.coverage['pages_refreshed']==1 and r.coverage['pages_recovered_after_refresh']==1
    assert any(p['name']=='Reports' for p in r.pages)
    assert any(c['category']=='Validation' for c in r.checks)
    assert not any(c['title']=='Page still not found after refresh' for c in r.checks)

@pytest.mark.integration
def test_cancel_before_refresh_does_not_send_retry(local_data,recovery_site,browser_options):
    holder={}
    def event(e):
        if e['type']=='progress' and e['phase']=='Refreshing page':holder['run'].cancel.set()
    r=Run({'url':recovery_site+'/bad-http',**browser_options},event);holder['run']=r
    audit=BrowserAudit(r,queue.Queue());audit.viewports=[];asyncio.run(audit.execute())
    assert RecoverySite.counts['/bad-http']==1
    assert r.coverage['pages_checked']==0
    assert r.coverage['pages_refreshed']==0

@pytest.mark.parametrize('screen,status,expected',[
    ({'title':'App','headings':['Welcome'],'text':'Ready'},404,True),
    ({'title':'App','headings':['Welcome'],'text':'Ready'},410,True),
    ({'title':'404 Not Found','headings':[],'text':'Missing'},200,True),
    ({'title':'App','headings':['Opps!!!'],'text':'This page you are looking for could not be found.'},200,True),
    ({'title':'HTTP guide','headings':['404 error handling'],'text':'The server may say: This page you are looking for could not be found.'},200,False),
    ({'title':'Docs','headings':['Search results'],'text':'No results found'},200,False),
])
def test_missing_page_detector_avoids_documentation(screen,status,expected):
    assert bool(missing_page_reason(screen,status)) is expected

def test_post_document_is_not_refreshed(local_data):
    r=Run({'url':'https://example.org/login'});audit=BrowserAudit(r,queue.Queue());explorer=Explorer(audit)
    class Page:
        url='https://example.org/login'
        async def evaluate(self,script):return {'headings':['404'],'text':'Not found'}
        async def reload(self,**kw):raise AssertionError('POST document was resubmitted')
    page=Page();audit.documents[page]={'url':page.url,'method':'POST','status':404}
    async def attempt(page,task,record):await explorer.check_page(page)
    explorer.restore_once=attempt
    with pytest.raises(ValueError,match='safe GET document'):asyncio.run(explorer.restore(page,Task('login',page.url,'Login')))
    assert not explorer.refresh_attempts
