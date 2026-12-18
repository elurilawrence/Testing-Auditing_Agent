"""Controlled sites exercise real navigation, not mocked discovery results."""
import asyncio,json,queue,threading,time
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
import pytest
from test_core import local_data,browser_options
from model import Run
from browser import BrowserAudit
from navigation import canonical,Explorer,Task
from security import group_passive_alerts
from intelligence import parse_analysis

class NavigationSite(BaseHTTPRequestHandler):
    writes=0
    def log_message(self,*args):pass
    def do_POST(self):
        NavigationSite.writes+=1;self.send_response(200);self.end_headers()
    def do_GET(self):
        if self.path.startswith('/api/') or self.path=='/assets/map.json':
            status=500 if self.path=='/api/fail' else 204 if self.path=='/api/empty' else 200
            body=b'not-json' if self.path=='/api/invalid' else b'{"items":[]}'
            self.send_response(status);self.send_header('Content-Type','application/json');self.end_headers()
            if status!=204:self.wfile.write(body)
            return
        if self.path.startswith('/page/'):
            number=int(self.path.rsplit('/',1)[-1]);nxt=f'<a href="/page/{number+1}">Next page</a>' if number<16 else ''
            content=f'<main><h1>Page {number}</h1><p>Information for page {number}</p>{nxt}<a href="/page/1">Back to first page</a></main>'
        else:
            content=r'''<nav><button onclick="show('Overview')">Overview</button><button aria-expanded="false" onclick="this.setAttribute('aria-expanded','true');document.querySelector('#nested').hidden=false">Reports menu</button><div id="nested" hidden><button onclick="show('Payments')">Payments module</button><button onclick="show('Officers')">Officers module</button></div></nav>
            <main id="content"><h1>Overview</h1><p>Dashboard summary and available modules.</p></main>
            <script>function show(name){document.querySelector('#content').innerHTML='<h1>'+name+'</h1><p>'+name+' details for review.</p>'+(name==='Officers'?'<div role="tablist"><button role="tab" aria-selected="true" onclick="detail(this,\'Active officers\')">Active</button><button role="tab" aria-selected="false" onclick="detail(this,\'Archived officers\')">Archived</button></div><section id="tabdata">Active officers</section>':'');fetch('/api/'+name.toLowerCase())}function detail(button,name){document.querySelectorAll('[role=tab]').forEach(b=>b.setAttribute('aria-selected',String(b===button)));document.querySelector('#tabdata').textContent=name}</script>
            <section class="card"><h2>Investment opportunities</h2><button onclick="location.href='/page/1'">Explore opportunities</button></section>
            <button onclick="fetch('/api/delete',{method:'POST'})">Delete record</button><a href="/delete/1">Delete through link</a>
            <script>fetch('/api/ok');fetch('/api/fail');fetch('/api/invalid');fetch('/api/empty');fetch('/assets/map.json');fetch('/api/write',{method:'POST'}).catch(()=>{});</script>'''
        body=('<!doctype html><html lang="en"><head><title>Navigation fixture</title><meta name="viewport" content="width=device-width,initial-scale=1"></head><body>'+content+'</body></html>').encode()
        self.send_response(200);self.send_header('Content-Type','text/html');self.end_headers();self.wfile.write(body)

@pytest.fixture
def navigation_site():
    NavigationSite.writes=0;server=ThreadingHTTPServer(('127.0.0.1',0),NavigationSite)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    yield f'http://127.0.0.1:{server.server_port}'
    server.shutdown();server.server_close()

@pytest.mark.integration
def test_link_chain_past_old_twelve_page_limit(local_data,navigation_site,browser_options):
    r=Run({'url':navigation_site+'/page/1',**browser_options});audit=BrowserAudit(r,queue.Queue());audit.viewports=[]
    asyncio.run(audit.execute())
    assert r.coverage['pages_checked']==16
    assert r.coverage['pages_pending']==0
    assert len({p['url'] for p in r.pages})==16
    assert NavigationSite.writes==0

@pytest.mark.integration
def test_js_modules_nested_menu_tabs_and_api(local_data,navigation_site,browser_options):
    r=Run({'url':navigation_site+'/','full_audit':True,**browser_options});audit=BrowserAudit(r,queue.Queue());audit.viewports=[]
    asyncio.run(audit.execute())
    names={p['name'] for p in r.pages}
    assert {'Payments module','Officers module','Archived'}<=names
    assert any(p['url'].endswith('/page/16') for p in r.pages)
    assert r.coverage['pages_pending']==0
    assert r.coverage['modules_checked']>=3
    assert r.coverage['duplicates']>0
    assert NavigationSite.writes==0
    assert all('/assets/' not in row['url'] for row in r.api_results)
    assert not any(c['title']=='Unhandled JavaScript exception' for c in r.checks)
    assert any(row['url'].endswith('/api/fail') and row['status']==500 for row in r.api_results)
    assert any(c['title']=='API returned invalid JSON' and c['status']=='Failed' for c in r.checks)
    assert sum(c['title']=='API returned invalid JSON' for c in r.checks)==1
    assert not any(c['title']=='API request completed' and c['module'].endswith('/api/invalid') for c in r.checks)
    assert any(c['title']=='API request completed' and c['module'].endswith('/api/empty') for c in r.checks)
    assert any(c['title']=='API request completed' and c['status']=='Passed' for c in r.checks)
    assert sum(c['title']=='content-security-policy' for c in r.checks)==1
    assert not any(p['url'].endswith('/delete/1') for p in r.pages)

@pytest.mark.integration
def test_page_limit_keeps_remaining_visible(local_data,navigation_site,browser_options):
    r=Run({'url':navigation_site+'/page/1','max_pages':3,**browser_options});audit=BrowserAudit(r,queue.Queue());audit.viewports=[]
    asyncio.run(audit.execute())
    assert r.coverage['pages_checked']==3 and r.coverage['pages_pending']==1
    assert any(p['status']=='Queued' and p['reason'] for p in r.coverage['pages'])
    assert any(c['title']=='Pages still waiting' and c['status']=='Blocked' for c in r.checks)

def test_canonical_routes_keep_spa_fragments_and_drop_tracking():
    assert canonical('https://EXAMPLE.org/a?utm_source=email&x=2#section')=='https://example.org/a?x=2'
    assert canonical('https://example.org/#/dashboard')=='https://example.org/#/dashboard'

def test_passive_header_alert_grouping_and_informational_risk():
    alerts=[{'pluginId':'10021','alert':'X-Content-Type-Options Header Missing','risk':'Low','url':'https://example.org/'+path} for path in ('a.js','b.css','c')]
    alerts.append({'pluginId':'10109','alert':'Modern Web Application','risk':'Informational','url':'https://example.org/'})
    rows=group_passive_alerts(alerts)
    assert len(rows)==2
    header=next(r for r in rows if r['title'].startswith('X-Content'))
    assert header['affected_count']==3 and len(header['urls'])==3
    assert next(r for r in rows if r['title']=='Modern Web Application')['risk']=='Informational'

@pytest.mark.parametrize('content',['```json\n{"modules":["Users"]}\n```','Here is the summary: {"modules":["Users"],"suggested_scenarios":"bad type"}',[{'text':'{"modules":["Users"]}'}]])
def test_model_summary_parser_accepts_wrapped_json(content):
    assert parse_analysis(content)['modules']==['Users']
    assert parse_analysis(content)['suggested_scenarios']==[]

def test_model_summary_parser_rejects_incomplete_summary():
    with pytest.raises(ValueError):parse_analysis('{"modules":[')

def test_screen_size_time_limit_is_reported(local_data):
    r=Run({'url':'https://example.org/','max_scan_seconds':0,'full_audit':True});audit=BrowserAudit(r,queue.Queue());explorer=Explorer(audit)
    explorer.visited=[Task('one','https://example.org/','Overview',state='Checked')]
    class Page:
        async def set_viewport_size(self,size):pass
    asyncio.run(explorer.layouts(Page()))
    assert r.coverage['layout_pages_pending']==1
    assert r.coverage['screen_sizes_checked']==0
    assert any(c['title']=='Screen sizes still waiting' and c['status']=='Blocked' for c in r.checks)

