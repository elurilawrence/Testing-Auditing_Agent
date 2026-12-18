import asyncio, json, os, queue
import pytest
from test_core import local_data, browser_options
from test_cloud_ai import cfg, VALID
from ai_manager import cloud_analysis, ProviderError
from browser import BrowserAudit
from model import Run, atomic_json
from navigation import Explorer
from scenario_planner import publish, propose
from webserver import Worker


def test_no_speculative_writes_or_unknown_rules():
    assert propose(['arbitrary action'],{})=={'open'}
    assert propose(['search','search'],{'tables':1})=={'open','table','search'}


def test_ai_reuses_one_advisory_and_preserves_verdict(local_data):
    run=Run({'include_ai_suggestions':True})
    run.current_page_id='p'
    check=run.add('API','Internal','Private label','HTTP 200','HTTP 500','Failed')
    calls=[]
    def complete(provider,*args):
        calls.append(provider)
        assert 'Private label' not in args[-1]
        if len(calls)==1:
            raise ProviderError('HTTP 429')
        return VALID
    config=cfg()
    config.update(AUDITPILOT_AI_FALLBACK='true',AUDITPILOT_AI_MAX_REQUESTS='2')
    cloud_analysis(run,config,completion=complete)
    publish(run)
    plan=json.loads((run.path/'scenario-plan.json').read_text(encoding='utf8'))
    assert len(calls)==2 and len(set(calls))==2
    assert plan['ai_suggestions'][0]['module_ids']==['p']
    assert plan['ai_suggestions'][0]['evidence_ids']==[check['id']]
    assert check['status']=='Failed'
    run.config['include_ai_suggestions']=False
    assert publish(run)['suggestions']==0
    worker=Worker()
    worker.folder=run.path
    assert 'scenario-plan.json' in worker.snapshot()['files']


def test_engine_exports_source_boundaries(local_data):
    from engine import Engine
    folder=local_data/'fixture'
    folder.mkdir()
    (folder/'index.html').write_text('<input maxlength="10">')
    engine=Engine(dict(source=str(folder),offline=True,skip_external_workers=True))
    engine.execute()
    path=engine.run.path
    plan=json.loads((path/'scenario-plan.json').read_text(encoding='utf8'))
    assert plan['source_plan']==json.loads((path/'test-plan.json').read_text(encoding='utf8'))
    assert plan['source_plan'] and not plan['ai_suggestions']


@pytest.mark.integration
def test_live_planning_is_read_only(local_data,browser_options):
    async def exercise():
        from playwright.async_api import async_playwright
        url='https://fixture.invalid/'
        run=Run({'url':url})
        explorer=Explorer(BrowserAudit(run,queue.Queue()))
        root=explorer.add_url(url)
        dest=explorer.add_url(url+'items')
        graph=explorer.app_map
        graph.entry_id=root
        graph.connect(root,dest,'Link')
        graph.connect(dest,root,'Link')
        graph.login.add(dest)
        async with async_playwright() as pw:
            browser=await pw.chromium.launch(headless=True,executable_path=os.environ['AUDITPILOT_CHROMIUM'])
            page=await browser.new_page()
            await page.set_content("""<form><input required maxlength="10" value="private123">
                <input type="search"><input type="file"><button>Create item</button></form>
                <button>Edit item</button><button>Delete item</button><button>Filter</button>
                <button>Next page</button><a download href="#">Export</a>
                <table><tr><th aria-sort="none">Name</th></tr></table>
                <script>window.clicks=0;document.onclick=()=>window.clicks++</script>""")
            for _ in range(2):
                await graph.observe(page,dest)
            assert await page.evaluate('window.clicks')==0
            await browser.close()
        graph.export(explorer)
        publish(run)
        raw=(run.path/'scenario-plan.json').read_text(encoding='utf8')
        plan=json.loads(raw)
        assert 'private123' not in raw and plan['advisory_only']
        cases=[c for c in plan['cases'] if c['module_id']==dest]
        assert len(cases)==len(set(c['id'] for c in cases))
        assert {'role','workflow','positive','negative','boundary','required','business_rule',
                'create','update','delete','table','search','filter','sort','pagination','upload',
                'download'} <= {c['scenario'] for c in cases}
        assert all(c['status']=='Planned' and c['expected'] for c in cases)
        assert plan['route_parent']=={root:None,dest:root}
    asyncio.run(exercise())

