import asyncio, queue, json, shutil, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import AsyncMock
import pytest
from test_core import local_data
from browser import BrowserAudit
from model import Run
from navigation import Explorer
from single_pass import SinglePass
from execution_recovery import mark_partial, recover_worker_outputs
from casebook import Case


def test_partial_reports_from_journal(local_data):
    run=Run({'url':'http://localhost:8080/'})
    run.add('Functional','Example','Observed result','Expected','Actual','Passed')
    case=Case(run,'Unfinished case');run.save()
    paths=recover_worker_outputs(run.path,'Controlled worker failure')
    assert 'AuditPilot_Report.pdf' in paths and 'AuditPilot_Report.xlsx' in paths
    result=json.loads((run.path/'results.json').read_text())
    assert 'Interrupted' in result['state']
    assert result['checks'][0]['status']=='Passed'
    assert result['discovery']['executed_cases'][0]['status']=='Blocked'


def test_pause_resumes_and_cancel_unblocks(local_data):
    async def go():
        run=Run({});run.pause.set()
        task=asyncio.create_task(run.wait_if_paused())
        await asyncio.sleep(.05);assert run.paused and not task.done()
        run.pause.clear();assert await task>=0;assert not run.paused
        run.pause.set();task=asyncio.create_task(run.wait_if_paused())
        await asyncio.sleep(.05);run.cancel.set();await task;assert not run.paused
    asyncio.run(go())


def test_full_browser_restart_keeps_queue_and_checks(local_data,monkeypatch):
    from playwright.async_api import async_playwright
    exe=shutil.which('chromium') or shutil.which('google-chrome')
    if not exe:pytest.skip('Chromium unavailable')
    # Network-independent Chromium fixture. Actual browser process is closed and relaunched.
    root='https://auditpilot-stage1-fixture.test/'
    import browser as browser_module
    real_origin=browser_module.origin
    # The container denies browser navigation even on loopback. Exercise the real
    # browser lifecycle with an in-memory document and simulate only its origin.
    monkeypatch.setattr(browser_module,'origin',lambda url:real_origin(root) if url=='about:blank' else real_origin(url))
    class FixtureAudit(BrowserAudit):
        async def open_entry(self,page):
            await page.set_content('<html><body><main><h1>Fixture</h1></main></body></html>')
            return True
    async def go():
        async with async_playwright() as pw:
            audit=FixtureAudit(Run({'url':root,'headless':True,'skip_external_workers':True}),queue.Queue())
            audit._pw=pw;audit._launch_args={'headless':True,'executable_path':exe,'args':['--no-sandbox','--no-proxy-server']}
            page=await audit.launch_session()
            try:
                await audit.open_entry(page)
                await audit.context.add_cookies([{'name':'fixture_session','value':'memory-only','url':root}]);await audit.save_session()
                audit.single_pass=SinglePass(audit,{})
                explorer=Explorer(audit);audit.crawler=explorer
                explorer.add_url(root+'next');audit.run.add('Fixture','Fixture','Done','Expected','Observed','Passed')
                before=len(audit.run.checks);await audit.browser.close()
                new=await audit.recover_main_page(page)
                assert new is not None and audit.browser.is_connected()
                assert len(explorer.queue)==1 and len(audit.run.checks)==before
                assert any(c['name']=='fixture_session' for c in await audit.context.cookies())
                assert await new.locator('h1').inner_text()=='Fixture'
                assert audit.browser_restarts==1
                assert not any('memory-only' in p.read_text(errors='ignore') for p in audit.run.path.glob('*.json'))
            finally:await audit.close_session()
    asyncio.run(go())


def test_watchdog_terminates_stalled_worker(monkeypatch):
    from webserver import Worker
    from unittest.mock import Mock
    import webserver, execution_recovery
    worker=Worker();proc=Mock();proc.poll.return_value=None;worker.proc=proc
    worker._started=0;worker._last_heartbeat=495;worker._last_progress=0
    worker._cancel_at=None;worker._finished_event=False;worker._watchdog_reason=''
    worker.state.update(running=True,phase='Pages & modules')
    monkeypatch.setattr(webserver.time,'monotonic',lambda:500)
    monkeypatch.setattr(webserver.time,'sleep',lambda _:None)
    stop=Mock();monkeypatch.setattr(execution_recovery,'terminate_worker',stop)
    worker.watchdog(proc)
    stop.assert_called_once_with(proc)
    assert 'no execution progress' in worker.state['error']


def test_page_deadline_marks_unfinished_without_replay(local_data):
    from test_browser_lifecycle_update import Page
    async def go():
        root='https://fixture.test/'
        audit=BrowserAudit(Run({'url':root,'page_timeout_seconds':1}),queue.Queue())
        page=Page(root);audit.page=page;audit.single_pass=SinglePass(audit,{})
        explorer=Explorer(audit);audit.crawler=explorer
        async def stalled(*args):await asyncio.sleep(60)
        explorer.restore=stalled
        await asyncio.wait_for(explorer.explore(page),timeout=5)
        assert len(explorer.visited)==0
        assert next(iter(explorer.tasks.values())).state=='Blocked'
        assert (audit.run.path/'execution-checkpoint.json').is_file()
    asyncio.run(go())
