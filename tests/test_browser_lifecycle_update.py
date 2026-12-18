import asyncio, queue
from unittest.mock import Mock, AsyncMock
from test_core import local_data
from browser import BrowserAudit
from browser_lifecycle import target_closed, page_lost
from navigation import Explorer
from single_pass import SinglePass
from model import Run
from functional_report import functional_rows
from playwright._impl._errors import TargetClosedError

ROOT='https://fixture-4200.inc1.devtunnels.ms/'

class Page:
    def __init__(self,url=ROOT):self.url=url;self.closed=False;self.handlers={};self.close=AsyncMock();self.goto=AsyncMock();self.evaluate=AsyncMock(return_value='')
    def is_closed(self):return self.closed
    def on(self,event,handler):self.handlers[event]=handler
    def set_default_timeout(self,timeout):pass


def test_recognizes_closed_target():
    assert target_closed(TargetClosedError('fixture'))
    assert not target_closed(ValueError('unrelated'))
    p=Page();assert not page_lost(p);p.closed=True;assert page_lost(p)


def test_replacement_only_once_and_never_closes_main_or_live_tab(local_data):
    async def go():
        a=BrowserAudit(Run({'url':ROOT}),queue.Queue());old=Page();old.closed=True
        a.page=old;a.browser=Mock();a.browser.is_connected.return_value=True
        new=Page('about:blank');a.context=Mock();a.context.new_page=AsyncMock(return_value=new)
        a.live.page=Page('about:blank')
        assert await a.recover_main_page(old) is new
        await a.handle_popup(new);await a.handle_popup(a.live.page)
        new.close.assert_not_awaited();a.live.page.close.assert_not_awaited()
        assert a.page is new and await a.recover_main_page(new) is None
        a.context.new_page.assert_awaited_once()
        new.handlers['crash']();assert a.lost(new)
    asyncio.run(go())


def test_disconnected_browser_leaves_remaining_queue_intact(local_data):
    async def go():
        a=BrowserAudit(Run({'url':ROOT}),queue.Queue());p=Page();p.closed=True;a.page=p
        a.browser=Mock();a.browser.is_connected.return_value=False
        a.context=Mock();a.context.new_page=AsyncMock()
        a.single_pass=SinglePass(a,{});e=Explorer(a);a.crawler=e
        e.add_url(ROOT+'projects');e.add_url(ROOT+'other')
        await e.explore(p)
        assert a.interrupted and len(e.queue)==3 and len(e.visited)==0
        assert a.run.discovery['browser_interruption']
        assert sum(c['execution_failure'] for c in a.run.checks)==1
        assert not functional_rows(a.run.checks)
        a.context.new_page.assert_not_awaited()
    asyncio.run(go())


def test_close_during_current_page_never_replays_it(local_data):
    async def go():
        a=BrowserAudit(Run({'url':ROOT}),queue.Queue());p=Page();a.page=p
        a.browser=Mock();a.browser.is_connected.return_value=True
        a.context=Mock();new=Page('about:blank');a.context.new_page=AsyncMock(return_value=new)
        a.single_pass=SinglePass(a,{});e=Explorer(a);a.crawler=e;e.add_url(ROOT+'projects')
        calls=[]
        async def restore(page,task):
            calls.append(task.url)
            if page is p:p.closed=True;raise TargetClosedError('fixture')
            # Deliberately stop before checks on the replacement; no duplicate first route.
            a.run.cancel.set();return ''
        e.restore=restore;e.ready=AsyncMock()
        await e.explore(p)
        assert calls==[ROOT,ROOT+'projects']
        assert a.page is new and a.replacement_attempts==1
        assert not functional_rows(a.run.checks)
        assert next(t for t in e.tasks.values() if t.url==ROOT).state=='Blocked'
    asyncio.run(go())


def test_tunnel_closed_error_not_mislabeled_access_problem(local_data):
    a=BrowserAudit(Run({'url':ROOT}),queue.Queue());p=Page();p.goto.side_effect=TargetClosedError('fixture')
    import pytest
    with pytest.raises(TargetClosedError):asyncio.run(a.open_entry(p))
    assert 'tunnel_access' not in a.run.discovery


def test_interrupted_run_never_starts_api_cases(local_data):
    a=BrowserAudit(Run({'url':ROOT}),queue.Queue());s=SinglePass(a,{'functional':[{'id':'X','kind':'api_validation','name':'API','page':'/'}]})
    s.run_case=AsyncMock();asyncio.run(s.finish(allow_api=False));s.run_case.assert_not_awaited()
    assert list(s.entries.values())[0][2]['status']=='Blocked'


def test_actual_chromium_target_close_and_same_context_recovery(local_data):
    import shutil, pytest
    from playwright.async_api import async_playwright
    import os
    exe=os.environ.get('AUDITPILOT_TEST_CHROMIUM') or os.environ.get('AUDITPILOT_CHROMIUM') or shutil.which('chromium') or shutil.which('google-chrome')
    if not exe:pytest.skip('Chromium unavailable')
    async def go():
        async with async_playwright() as pw:
            a=BrowserAudit(Run({'url':ROOT,'headless':True}),queue.Queue())
            a.browser=await pw.chromium.launch(executable_path=exe,headless=True,args=['--no-sandbox'])
            try:
                a.context=await a.browser.new_context();a.context.on('close',lambda *args:setattr(a,'context_ended',True))
                a.live.page=await a.context.new_page();old=await a.new_main_page()
                a.context.on('page',lambda p: None if a.creating_main or p==a.page or p==a.live.page else a.spawn(a.handle_popup(p)))
                await old.set_content('<input placeholder="Search">');await old.close()
                with pytest.raises(TargetClosedError):await old.locator('input').evaluate_all('els => els.length')
                replacement=await a.recover_main_page(old);assert replacement is not None
                await replacement.set_content('<main><h1>Next module</h1></main>')
                await asyncio.sleep(.2)
                assert await replacement.locator('h1').inner_text()=='Next module'
                assert not a.live.page.is_closed()
                await a.context.close();assert a.lost(replacement)
                assert await a.recover_main_page(replacement) is None
            finally:await a.browser.close()
    asyncio.run(go())
