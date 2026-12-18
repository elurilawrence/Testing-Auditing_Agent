import asyncio, queue, shutil
from types import SimpleNamespace
import pytest
from test_core import local_data
from browser import BrowserAudit
from model import Run
from navigation import Explorer, Task


def test_real_viewports_and_overflow(local_data, monkeypatch):
    from playwright.async_api import async_playwright
    exe=shutil.which('chromium') or shutil.which('google-chrome')
    if not exe: pytest.skip('Chromium unavailable')
    async def scenario():
        async with async_playwright() as pw:
            browser=await pw.chromium.launch(executable_path=exe,headless=True,args=['--no-sandbox'])
            try:
                ctx=await browser.new_context(viewport={'width':1440,'height':900})
                page=await ctx.new_page()
                await page.set_content('''<html><head><meta name="viewport" content="width=device-width,initial-scale=1"><style>body{margin:0}.box{width:100%;height:40px}@media(max-width:600px){.box{width:650px}}</style></head><body><h1>Responsive fixture</h1><div class="box" id="overflow">content</div></body></html>''')
                audit=BrowserAudit(Run({'url':'https://fixture.test/','full_audit':True,'skip_external_workers':True}),queue.Queue())
                audit.browser=browser;audit.context=ctx;audit.page=page
                assert audit.viewports==[(360,800),(390,844),(430,932),(768,1024),(1024,768),(1280,800),(1440,900),(1920,1080)]
                explorer=Explorer(audit)
                task=Task('fixture','about:blank','Responsive fixture',final_url='about:blank')
                explorer.tasks[task.key]=task
                # In-memory fixture is not a network URL; bypass only the URL scope check in this fixture.
                async def check(p):assert p.url=='about:blank'
                explorer.check_page=check
                # Screenshot policy in this environment may block capture. Validate actual layout regardless.
                await explorer.layout_current(page,task)
                assert explorer.layout_counts[task.key]=={'planned':11,'checked':11,'blocked':0}
                assert explorer.layout_samples==11 and explorer.active_viewport is None
                assert page.viewport_size=={'width':1440,'height':900}
                checks=audit.run.checks
                measured=[c for c in checks if c['title']=='Viewport dimensions verified']
                assert len(measured)==11
                assert any('360 × 800' in c['actual'] for c in measured)
                assert any('768 × 1024' in c['actual'] for c in measured)
                assert all(f'{w} × {h}' in ' '.join(c['actual'] for c in measured) for w,h in audit.viewports)
                overflow=[c for c in checks if c['title']=='Horizontal layout overflow']
                assert any('@ 360px' in c['module'] and c['status']=='Failed' for c in overflow)
                assert any('@ 768px' in c['module'] and c['status']=='Passed' for c in overflow)
                from PIL import Image
                for c in measured:
                    for evidence in c['evidence']:
                        with Image.open(audit.run.path/evidence) as im:
                            v=c['test_case']['viewport'];assert im.size==(v['width'],v['height'])
            finally:await browser.close()
    asyncio.run(scenario())


def test_failed_viewport_does_not_stop_following_sizes(local_data,monkeypatch):
    async def scenario():
        run=Run({'url':'https://fixture.test/','full_audit':True});audit=BrowserAudit(run,queue.Queue());audit.viewports=[(360,800),(768,1024),(1440,900)]
        class Page:
            url='https://fixture.test/'
            viewport_size={'width':1440,'height':900}
            def is_closed(self):return False
            async def set_viewport_size(self,size):self.viewport_size=dict(size)
            async def evaluate(self,script):return self.viewport_size if 'innerWidth' in script else []
        page=Page();explorer=Explorer(audit);task=Task('fixture',page.url,'Fixture',final_url=page.url);explorer.tasks[task.key]=task
        audit.lost=lambda p:False
        async def check(p):pass
        explorer.check_page=check
        visited=[]
        async def analyze(p,slug):
            visited.append(p.viewport_size['width'])
            if p.viewport_size['width']==360:raise TimeoutError('fixture timeout')
        audit.analyze=analyze
        await explorer.layout_current(page,task)
        assert visited==[360,768,1440]
        assert explorer.layout_counts[task.key]=={'planned':3,'checked':2,'blocked':1}
        assert explorer.layout_samples==2 and explorer.layout_blocked==1 and explorer.active_viewport is None
        assert page.viewport_size=={'width':1440,'height':900}
        assert any('360 × 800' in c['actual'] and c['status']=='Blocked' for c in run.checks)
    asyncio.run(scenario())
