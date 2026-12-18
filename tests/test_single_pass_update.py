import asyncio, collections, datetime as dt, queue
from types import SimpleNamespace
from test_core import local_data
from model import Run
from browser import BrowserAudit
from navigation import Explorer
from single_pass import SinglePass,route_key,concrete
from audit_scope import validate_attestation
from functional_report import functional_rows
from document_flow import DocumentFlow


def test_route_identity_preserves_record_routes_and_query_ids():
    base='https://fixture.invalid/projects'
    assert route_key(base+'?page=2&sort=asc&search=cement')==base
    assert route_key(base+'?id=1')!=route_key(base+'?id=2')
    assert route_key(base+'?page=details')!=base
    assert route_key(base+'?view=details')!=base
    assert route_key(base+'/a')!=route_key(base+'/b')
    assert route_key('https://fixture.invalid/#/projects?page=2')=='https://fixture.invalid/#/projects'
    assert not concrete('/projects/:slug')
    assert concrete('/projects/acc-cement')


def test_registry_rejects_changed_content_and_duplicate_routes(local_data):
    a=BrowserAudit(Run({'url':'https://fixture.invalid/'}),queue.Queue());s=SinglePass(a,{})
    u='https://fixture.invalid/projects'
    assert s.enter(u,'projects|grid','')=='page'
    assert s.enter(u+'?page=2','projects|new rows','')=='duplicate'
    assert s.enter(u,'projects|new data','projects|grid',{'kind':'Card'},True)=='duplicate'
    assert s.enter(u,'projects|history','projects|grid',{'kind':'Tab'},True)=='module'
    assert s.enter(u,'projects|history','projects|grid',{'kind':'Tab'},True)=='duplicate'
    assert s.enter(u+'/a','detail A','')=='page'


def test_unapproved_document_cases_stay_blocked_without_execution(local_data):
    a=BrowserAudit(Run({'url':'https://fixture.invalid/'}),queue.Queue())
    case={'id':'TC-1','name':'Filter','page':'/projects','kind':'controls','steps':[{'action':'assert_text','value':'Projects'}]}
    s=SinglePass(a,{'functional':[case,{**case,'id':'TC-2','name':'duplicate'}]});a.single_pass=s;a.crawler=Explorer(a)
    page=SimpleNamespace(url='https://fixture.invalid/projects',is_closed=lambda:False)
    asyncio.run(s.on_page(page));asyncio.run(s.finish())
    assert len(s.entries)==1 and not s.attempted
    assert list(s.entries.values())[0][2]['status']=='Blocked'
    assert a.run.discovery['single_pass']['duplicate_cases']==1
    assert not a.run.checks


def test_split_origin_observation_is_not_repeated_or_probed_on_frontend(local_data):
    a=BrowserAudit(Run({'url':'http://localhost:64020/'}),queue.Queue())
    r=a.run
    r.api_results=[{'id':'REQ-1','url':'http://localhost:2694/kadapaApi/public/site-content','method':'GET','status':500}]
    c=r.add('API',r.api_results[0]['url'],'Server error response','Normal request succeeds','GET returned HTTP 500.','Failed',evidence=['REQ-1'],page_url='http://localhost:64020/projects')
    plan={'endpoints':[{'method':'GET','path':'/kadapaApi/public/site-content','references':['Document text']},{'method':'GET','path':'/kadapaApi/public/other','references':['Document text']},{'method':'GET','path':'/projects/:slug','references':['Document text']}], 'crud':[],'reference_cases':[]}
    f=DocumentFlow(a,plan)
    async def forbidden(*args,**kwargs):raise AssertionError('unexpected generated request')
    f.request=forbidden
    asyncio.run(f.reads())
    assert len(r.checks)==1 and f.inventory[0]['related_checks']==[c['id']]
    assert [row['status'] for row in f.inventory]==['Failed','Blocked','Blocked']
    assert len(functional_rows(r.checks))==1


def test_in_memory_chromium_single_pass(local_data):
    import os,shutil,pytest
    from playwright.async_api import async_playwright
    executable=os.environ.get('AUDITPILOT_TEST_CHROMIUM') or shutil.which('chromium') or shutil.which('google-chrome')
    if not executable:pytest.skip('Chromium executable unavailable')
    root='https://fixture.invalid/'
    html='''<main><h1>Projects</h1><aside><label>Search projects<input type="search" id="search" oninput="render()"></label></aside><div id="cards"></div><a href="https://fixture.invalid/projects?page=2">Same page</a><a href="https://fixture.invalid/projects?sort=desc">Sort view</a><a href="https://fixture.invalid/next">Next module</a></main><script>function render(){let q=document.querySelector('#search').value.toLowerCase();document.querySelector('#cards').innerHTML=['Cement','Energy'].filter(x=>x.toLowerCase().includes(q)).map(x=>'<article><h3>'+x+'</h3><a href="https://fixture.invalid/next">Details</a></article>').join('')||'<p>No projects found</p>';}render();</script>'''
    async def go():
        async with async_playwright() as pw:
            browser=await pw.chromium.launch(executable_path=executable,headless=True,args=['--no-sandbox'])
            try:
                raw=await browser.new_page();hits=collections.Counter()
                # In-memory document adapter: no HTTP navigation is attempted by the fixture.
                class MemoryPage:
                    url='https://fixture.invalid/projects'
                    def __getattr__(self,name):return getattr(raw,name)
                    async def load(self,url):
                        from urllib.parse import urlsplit
                        self.url=url;path=urlsplit(url).path;hits[path]+=1
                        await raw.set_content(html if path=='/projects' else '<main><h1>Next module</h1><a href="https://fixture.invalid/projects">Projects</a></main>')
                    async def goto(self,*args,**kwargs):raise AssertionError('Unexpected workflow reload')
                page=MemoryPage()
                r=Run({'url':root,'max_pages':10});a=BrowserAudit(r,queue.Queue());a.page=page
                r.active_policy=validate_attestation({'schema':1,'environment':'isolated-testing','origin':root,'expires':(dt.datetime.now(dt.timezone.utc)+dt.timedelta(minutes=20)).isoformat(),'allow':['functional-controls']},root,True)
                case={'id':'TC-1','name':'Projects heading','page':'/projects','kind':'controls','steps':[{'action':'assert_text','value':'Projects'}]}
                a.single_pass=SinglePass(a,{'functional':[case,{**case,'id':'TC-2'}]});a.crawler=Explorer(a)
                async def navigate(p,url,control=None):
                    if route_key(p.url)==route_key(url):return False
                    await p.load(url);a.crawler.active_base=route_key(p.url);a.crawler.active_actions=();return True
                a.crawler.navigate_to=navigate
                await page.load(root+'projects')
                # No repeated full visit, despite multiple links and document fixtures.
                a.crawler.add_url(root+'projects?page=2');a.crawler.add_url(root+'projects?sort=desc')
                await a.crawler.explore(page);await a.single_pass.finish()
                assert hits=={'/projects':1,'/next':1},hits
                assert len(a.crawler.visited)==2
                assert r.coverage['unique_routes_checked']==2
                assert sum(c['title']=='Page loaded' for c in r.checks)==2
                assert len(r.discovery['single_pass']['document_cases'])==1
                assert r.discovery['single_pass']['document_cases'][0]['status']=='Passed',r.discovery['single_pass']
                assert any(c['title']=='Search — no matching records' and c['status']=='Passed' for c in r.checks),r.checks
            finally:await browser.close()
    asyncio.run(go())


def test_hanging_locator_cannot_hold_up_recovery():
    import time,pytest
    from control_recovery import unique_visible,ControlUnavailable
    class Slow:
        async def count(self):await asyncio.sleep(60)
    async def go():
        start=time.monotonic()
        with pytest.raises(ControlUnavailable):await unique_visible([('Exact',Slow())],'Field',timeout=.2)
        assert time.monotonic()-start<1
    asyncio.run(go())
