import asyncio,io,json,queue,shutil,threading
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock
import pytest
from test_core import local_data,browser_options
from test_advanced import fixture_site
from model import Run
from documentation import document_tasks
from webserver import Worker,Server
import browser_runtime
ROOT=Path(__file__).resolve().parents[1]

def test_execution_completion_is_separate_from_verdict(local_data):
    r=Run({})
    for status in ['Passed','Failed','Needs Review','Blocked','Skipped']:r.add('API','fixture',status,'Expected','Actual',status)
    rows=document_tasks({'sections':[{'id':'DOC-001','title':'All API workflows','requirements':['Every business workflow'],'line':1}]},r.checks,True)
    section=rows[0];assert section['kind']=='document_section' and not section['checked'] and section['status']=='Partially checked'
    actual=[t for t in rows if t['kind']=='execution']
    assert [t['status'] for t in actual]==['Completed','Completed','Completed','Blocked','Skipped']
    assert sum(t['checked'] for t in actual)==3
    assert next(t for t in actual if t['outcome']=='Needs Review')['status']=='Completed'


def test_browser_resolution_installed_chrome_fallback(tmp_path,monkeypatch):
    monkeypatch.delenv('AUDITPILOT_CHROMIUM',raising=False);monkeypatch.setattr(browser_runtime,'ROOT',tmp_path/'application');monkeypatch.setattr(browser_runtime.shutil,'which',lambda command:None)
    installed=tmp_path/'programs/Google/Chrome/Application/chrome.exe';installed.parent.mkdir(parents=True);installed.write_bytes(b'fixture executable identity only')
    monkeypatch.setenv('PROGRAMFILES',str(tmp_path/'programs'))
    executable,label=browser_runtime.resolve_browser()
    assert executable==str(installed) and 'isolated' in label


def test_browser_resolution_has_explicit_error_for_bad_override(tmp_path,monkeypatch):
    monkeypatch.setenv('AUDITPILOT_CHROMIUM',str(tmp_path/'missing.exe'))
    with pytest.raises(ValueError,match='BROWSER_PATH_INVALID'):browser_runtime.resolve_browser()


def test_managed_or_cached_browser_resolution(tmp_path,monkeypatch):
    monkeypatch.delenv('AUDITPILOT_CHROMIUM',raising=False);monkeypatch.setattr(browser_runtime,'ROOT',tmp_path)
    managed=tmp_path/'browsers/chrome-win64/chrome.exe';managed.parent.mkdir(parents=True);managed.write_bytes(b'fixture')
    assert browser_runtime.resolve_browser()[0]==str(managed)
    managed.unlink();cache=tmp_path/'cached-chrome';cache.write_bytes(b'fixture')
    assert browser_runtime.resolve_browser(str(cache))[0]==str(cache)


def test_focus_command_is_allowed_without_authentication():
    worker=Worker();worker.state.update(running=True,auth=False)
    worker.proc=SimpleNamespace(stdin=io.StringIO(),poll=lambda:None)
    worker.command('show_browser');assert json.loads(worker.proc.stdin.getvalue())['action']=='show_browser'
    assert not worker.state.get('auth_pending')


def test_live_focus_pump_runs_even_without_progress_tab(local_data):
    from live_view import LiveView
    async def scenario():
        r=Run({'headless':True,'live_browser':False});page=SimpleNamespace(bring_to_front=AsyncMock(),is_closed=lambda:False)
        live=LiveView(SimpleNamespace(run=r,page=page,auth=False,root='http://fixture.local'))
        await live.open();r.browser_focus.set();await asyncio.sleep(.4);await live.close()
        page.bring_to_front.assert_awaited_once();assert not r.browser_focus.is_set()
    asyncio.run(scenario())

@pytest.mark.integration
def test_live_tab_is_separate_from_application_and_no_reload(local_data,browser_options,fixture_site):
    from browser import BrowserAudit
    url,hits=fixture_site;r=Run({'url':url,**browser_options,'full_audit':True,'live_browser':True,'skip_external_workers':True,'max_pages':1})
    audit=BrowserAudit(r,queue.Queue());audit.viewports=[(390,844)];original=audit.analyze;seen=[]
    async def inspect(page,slug):
        result=await original(page,slug)
        assert audit.live.page is not page
        assert audit.live.page.context is page.context
        await audit.live.update()
        assert await audit.live.page.title()=='AuditPilot — Live testing'
        assert int(await audit.live.page.locator('#completed').inner_text())>0
        assert await page.get_by_text('Live testing',exact=False).count()==0
        seen.append(slug);return result
    audit.analyze=inspect
    asyncio.run(audit.execute())
    assert seen and sum(path=='/' for method,path,headers in hits)==1
    assert any(c['status']=='Passed' for c in r.checks)

@pytest.mark.integration
def test_frontend_completed_checks_and_visible_browser_failure(local_data,browser_options):
    from playwright.sync_api import sync_playwright,expect
    import os
    r=Run({})
    for status in ['Passed','Needs Review','Blocked','Skipped']:r.add('API','Users','Fixture '+status,'Expected','Actual',status)
    w=Worker();w.state.update(running=True,checks=r.checks,summary=r.summary(),browser_status={'status':'Failed','message':'BROWSER_NOT_INSTALLED: Run python -m playwright install chromium'},document={'name':'guide.md','sections':[{'id':'DOC-001','title':'All API workflows','requirements':['Every feature'],'line':1}]})
    server=Server(0,w);threading.Thread(target=server.serve_forever,daemon=True).start()
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(headless=True,executable_path=os.environ['AUDITPILOT_CHROMIUM'],args=browser_options['extra_browser_args']);page=browser.new_page(viewport={'width':1512,'height':1000})
            page.goto(f'http://127.0.0.1:{server.server_port}/');expect(page.locator('#browser-info')).to_contain_text('BROWSER_NOT_INSTALLED')
            expect(page.locator('#completed-checks')).to_have_text('2')
            page.locator('.tabs [data-tab=tasks]').click();assert page.locator('#tasks tr').count()==4
            assert page.locator('#tasks').inner_text().count('Completed')==2
            assert not page.locator('#document-requirements').is_visible()
            page.locator('#document-coverage-summary').click();expect(page.locator('#document-requirements')).to_contain_text('full coverage unverified')
            page.set_viewport_size({'width':390,'height':844});assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            browser.close()
    finally:server.shutdown();server.server_close()

def test_engine_exposes_browser_start_failure_without_hiding_completed_work(local_data,fixture_site,monkeypatch):
    from engine import Engine
    events=[];url,hits=fixture_site
    def missing(default_path=None):raise ValueError('BROWSER_NOT_INSTALLED: controlled missing-browser fixture')
    monkeypatch.setattr(browser_runtime,'resolve_browser',missing)
    result=Engine({'url':url,'headless':True,'skip_external_workers':True,'offline':True},events.append).execute()
    failures=[e for e in events if e['type']=='browser_status' and e['status']=='Failed']
    assert failures and 'BROWSER_NOT_INSTALLED' in failures[0]['message']
    assert any(c['category']=='Browser / Execution' and c['status']=='Blocked' and 'BROWSER_NOT_INSTALLED' in c['actual'] for c in result['checks'])
    assert any(c['status']=='Passed' and c['title']=='Testing guide text read' for c in result['checks'])
    assert not hits


def test_worker_startup_diagnostics_are_visible_and_redacted():
    worker=Worker()
    process=SimpleNamespace(stderr=io.StringIO('ModuleNotFoundError: missing runtime\npassword=private-fixture-value\n'))
    worker.read_errors(process)
    fake=SimpleNamespace(stdin=io.StringIO(),stdout=io.StringIO(''),wait=lambda:1)
    worker.read(fake)
    state=worker.snapshot()
    assert 'WORKER_START_OR_RUNTIME_FAILED' in state['error'] and 'ModuleNotFoundError' in state['error']
    assert 'private-fixture-value' not in json.dumps(state)
    assert state['browser_status']['status']=='Failed'
