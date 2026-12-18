"""Regression for the recorded dashboard repeatedly loading the same URL."""
import asyncio,collections,json,queue,threading,time,urllib.parse
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import pytest
from test_core import local_data,browser_options
from model import Run
from browser import BrowserAudit

class ModuleSite(BaseHTTPRequestHandler):
    documents=collections.Counter();writes=0
    def log_message(self,*args):pass
    def do_POST(self):ModuleSite.writes+=1;self.send_response(200);self.end_headers()
    def do_GET(self):
        if self.path=='/lazy.js':
            time.sleep(.9);self.send_response(200);self.send_header('Content-Type','text/javascript');self.end_headers();self.wfile.write(b"document.querySelector('#content').innerHTML='<h1>Data ready</h1>'");return
        if self.path.startswith('/api/'):
            if self.path.startswith('/api/slow'):time.sleep(.9)
            self.send_response(200);self.send_header('Content-Type','application/json');self.end_headers();self.wfile.write(b'{"ok":true}');return
        ModuleSite.documents[urllib.parse.urlsplit(self.path).path]+=1
        content=r'''<!doctype html><html lang="en"><head><title>Module fixture</title><meta name="viewport" content="width=device-width,initial-scale=1"><style>aside a,aside button{display:block;margin:7px;padding:10px}.wide{max-width:100%}svg{width:18px;height:18px}aside{float:left;width:170px}main{margin-left:180px}</style></head><body>
        <header><button title="User profile" onclick="window.profileClicks=(window.profileClicks||0)+1">Private user</button><button title="Full screen" onclick="window.profileClicks=99">Fullscreen</button></header>
        <aside><a href="/dashboard" title="Dashboard" onclick="route(event,'Dashboard')"><svg><circle r="4" cx="8" cy="8"/></svg></a><a href="/dashboard/alpha" title="Alpha" onclick="route(event,'Alpha')"><svg><circle r="4" cx="8" cy="8"/></svg></a><a href="/dashboard/beta" title="Beta" onclick="route(event,'Beta')"><svg><circle r="4" cx="8" cy="8"/></svg></a><a href="/dashboard/gamma" title="Gamma" onclick="route(event,'Gamma')"><svg><circle r="4" cx="8" cy="8"/></svg></a>
        <button title="Power" onclick="show('Power')"><svg><circle r="4" cx="8" cy="8"/></svg></button><button title="Utilities" aria-expanded="false" onclick="this.setAttribute('aria-expanded','true');document.querySelector('#children').hidden=false"><svg><circle r="4" cx="8" cy="8"/></svg></button><div id="children" hidden><button title="Water" onclick="show('Water')"><svg><circle r="4" cx="8" cy="8"/></svg></button><button data-bs-original-title="Energy" onclick="show('Energy')"><svg><circle r="4" cx="8" cy="8"/></svg></button></div></aside>
        <main id="content"><h1>Dashboard</h1><p>Dashboard data loaded.</p></main>
        <script>window.moduleVisits=[];function route(e,name){e.preventDefault();history.pushState({},'',e.currentTarget.getAttribute('href'));show(name)}function show(name){window.moduleVisits.push(name);document.querySelector('#content').innerHTML='<h1>'+name+'</h1><p>'+name+' content loaded.</p><label>Email<input type="email" name="email" required></label>'+(name==='Power'?'<div role="tablist"><button role="tab" aria-selected="true" onclick="tab(this,\'Overview\')">Overview</button><button role="tab" aria-selected="false" onclick="tab(this,\'History\')">History</button><button role="tab" aria-selected="false" onclick="tab(this,\'Summary\')">Summary</button></div><section id="tabcontent">Overview data</section>':'');fetch('/api/module?name='+name)}function tab(button,name){document.querySelectorAll('[role=tab]').forEach(b=>b.setAttribute('aria-selected',String(b===button)));document.querySelector('#tabcontent').textContent=name+' data';fetch('/api/tab')}</script></body></html>'''
        content=content.replace("function show(name){", "function show(name){if(sessionStorage.getItem('brokenModules')&&['Power','Water'].includes(name)){document.querySelector('#content').innerHTML='<h1>Opps!!!</h1><p>This page you are looking for could not be found.</p>';return}")
        if self.path=='/broken-modules':content=content.replace('<script>','<script>sessionStorage.setItem("brokenModules","yes");',1)
        if self.path=='/resize-app':content=content.replace('<script>','<script>sessionStorage.setItem("resizeApp","yes");',1)
        content=content.replace('</script>','if(sessionStorage.getItem("resizeApp"))addEventListener("resize",()=>location.reload());</script>')
        self.send_response(200);self.send_header('Content-Type','text/html');self.end_headers();self.wfile.write(content.encode())

@pytest.fixture
def module_site():
    ModuleSite.documents=collections.Counter();ModuleSite.writes=0
    server=ThreadingHTTPServer(('127.0.0.1',0),ModuleSite);threading.Thread(target=server.serve_forever,daemon=True).start()
    yield f'http://127.0.0.1:{server.server_port}'
    server.shutdown();server.server_close()

@pytest.mark.integration
def test_modules_complete_inline_without_document_reloads(local_data,module_site,browser_options):
    events=[];r=Run({'full_audit':True,'url':module_site+'/dashboard',**browser_options},events.append)
    audit=BrowserAudit(r,queue.Queue());audit.viewports=[(360,800),(1440,900)]
    # Inspect the live browser once at the end of exploration, before it closes.
    observed={};original_axe=audit.axe
    async def axe(page):
        await original_axe(page)
        observed['profile_clicks']=await page.evaluate('window.profileClicks||0')
    audit.axe=axe;asyncio.run(audit.execute())
    names={p['name'] for p in r.pages}
    assert {'Alpha','Beta','Gamma','Power','Water','Energy','History','Summary'}<=names
    assert ModuleSite.documents=={'/dashboard':1},'SPA menu navigation must not use goto/reload for each module'
    assert ModuleSite.writes==0 and observed['profile_clicks']==0
    assert r.coverage['pages_refreshed']==0
    assert r.coverage['layout_pages_checked']==r.coverage['pages_checked']
    assert r.coverage['layout_pages_pending']==0
    assert r.coverage['screen_sizes_checked']==2*r.coverage['pages_checked']
    for p in r.coverage['pages']:
        if p['status']=='Checked':
            assert p['screen_sizes']=='Done' and p['checks']>0
            checks=[c for c in r.checks if c.get('page_id')==p['id']]
            assert all(c['module_name']==p['name'] for c in checks)
            assert any(c['category']=='Responsive' for c in checks)
            if p['name'] not in ('Starting page','Dashboard'):assert any(c['category']=='Validation' for c in checks)
    # Each new module starts only after the preceding checked module's layout sweep.
    opening=[i for i,e in enumerate(events) if e['type']=='progress' and e['phase']=='Pages & modules']
    for start,end in zip(opening,opening[1:]+[len(events)]):
        check_events=[e['check'] for e in events[start:end] if e['type']=='check']
        if any(c['title']=='Page loaded' for c in check_events):assert sum(c['category']=='Responsive' for c in check_events)>=3

@pytest.mark.integration
@pytest.mark.parametrize('resource',['api','lazy_script'])
def test_module_ready_waits_for_data_without_refresh(local_data,module_site,browser_options,resource):
    from playwright.async_api import async_playwright
    import os
    async def scenario():
        async with async_playwright() as pw:
            browser=await pw.chromium.launch(headless=True,executable_path=os.environ['AUDITPILOT_CHROMIUM'],args=browser_options['extra_browser_args'])
            r=Run({'url':module_site+'/dashboard'});audit=BrowserAudit(r,queue.Queue())
            context=await browser.new_context();await context.route('**/*',audit.route)
            context.on('response',audit.response);context.on('requestfinished',audit.request_finished);context.on('requestfailed',audit.request_failed)
            page=await context.new_page();await page.goto(module_site+'/dashboard')
            from navigation import Explorer
            explorer=Explorer(audit)
            if resource=='api':await page.evaluate("() => {fetch('/api/slow').then(()=>document.querySelector('#content').innerHTML='<h1>Data ready</h1>')}")
            else:await page.evaluate("() => {const s=document.createElement('script');s.src='/lazy.js';document.head.append(s)}")
            await explorer.ready(page)
            assert await page.locator('h1').inner_text()=='Data ready'
            assert ModuleSite.documents=={'/dashboard':1}
            if audit.pending:await asyncio.gather(*list(audit.pending))
            await browser.close()
    asyncio.run(scenario())

@pytest.mark.integration
def test_same_error_url_is_not_refreshed_for_each_module(local_data,module_site,browser_options):
    r=Run({'url':module_site+'/broken-modules',**browser_options});audit=BrowserAudit(r,queue.Queue());audit.viewports=[]
    asyncio.run(audit.execute())
    assert r.coverage['pages_refreshed']==1
    assert sum(ModuleSite.documents.values())==2
    assert {'Power','Water'}<={p['name'] for p in r.coverage['pages'] if p['status']=='Blocked'}
    assert any(p['name']=='Energy' for p in r.pages)

@pytest.mark.integration
def test_target_resize_reload_disables_further_size_sweeps(local_data,module_site,browser_options):
    r=Run({'full_audit':True,'url':module_site+'/resize-app','max_pages':4,**browser_options});audit=BrowserAudit(r,queue.Queue());audit.viewports=[(360,800),(768,900),(1440,900)]
    asyncio.run(audit.execute())
    assert r.coverage['pages_checked']==4
    assert r.coverage['pages_refreshed']==0
    assert 2<=sum(ModuleSite.documents.values())<=3
    assert r.coverage['layout_pages_blocked']==4
    assert any(c['title']=='Screen sizes not repeated' for c in r.checks)
