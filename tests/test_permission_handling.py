import asyncio, queue, shutil
import pytest
from unittest.mock import AsyncMock
from test_core import local_data
from model import Run
from browser import BrowserAudit
from permission_handling import CookieConsent, configure_permissions, TEST_LOCATION, PERMISSIONS, MEDIA_ARGS, same_target


def test_permissions_only_for_target_origin(local_data):
    async def go():
        audit=BrowserAudit(Run({'url':'https://fixture.test:8443/path?private=1'}),queue.Queue())
        audit.context=AsyncMock()
        await configure_permissions(audit)
        audit.context.grant_permissions.assert_awaited_once_with(PERMISSIONS,origin='https://fixture.test:8443')
        audit.context.set_geolocation.assert_awaited_once_with(TEST_LOCATION)
        assert same_target('https://fixture.test:8443/dashboard',audit.root)
        assert not same_target('https://outside.test/',audit.root)
        assert not same_target('https://fixture.test/',audit.root)
        assert '--use-fake-ui-for-media-stream' not in MEDIA_ARGS
    asyncio.run(go())


def test_native_grants(local_data):
    from playwright.async_api import async_playwright
    exe=shutil.which('chromium') or shutil.which('google-chrome')
    if not exe:pytest.skip('Chromium unavailable')
    root='https://fixture.test/'
    async def go():
        async with async_playwright() as pw:
            audit=BrowserAudit(Run({'url':root,'headless':True}),queue.Queue())
            browser=await pw.chromium.launch(executable_path=exe,headless=True,args=['--no-sandbox']+MEDIA_ARGS)
            try:
                audit.context=await browser.new_context()
                await configure_permissions(audit)
                # Intercept the synthetic HTTPS origin: no external requests.
                await audit.context.route('**/*',lambda route:route.fulfill(status=200,content_type='text/html',body='<html><body></body></html>'))
                page=await audit.context.new_page()
                try:await page.goto(root,timeout=5000)
                except Exception as error:
                    if "ERR_BLOCKED_BY_ADMINISTRATOR" in str(error):pytest.skip("Browser navigation blocked by environment policy")
                    raise
                assert await page.evaluate("async()=> (await navigator.permissions.query({name:'geolocation'})).state")=='granted'
                assert await page.evaluate("async()=> (await navigator.permissions.query({name:'microphone'})).state")=='granted'
                assert await page.evaluate("async()=>{const p=await new Promise((r,j)=>navigator.geolocation.getCurrentPosition(r,j,{timeout:2000}));return [p.coords.latitude,p.coords.longitude]}")==[0,0]
                assert await page.evaluate("async()=>{const s=await navigator.mediaDevices.getUserMedia({audio:true,video:true});const n=s.getTracks().length;s.getTracks().forEach(t=>t.stop());return n}")==2
                await page.goto('https://external.test/',timeout=5000)
                assert await page.evaluate("async()=> (await navigator.permissions.query({name:'geolocation'})).state")!='granted'
            finally:await browser.close()
    asyncio.run(go())


def test_cookie_consent_and_late_overlay(local_data,monkeypatch):
    from playwright.async_api import async_playwright
    import permission_handling as permissions
    exe=shutil.which('chromium') or shutil.which('google-chrome')
    if not exe:pytest.skip('Chromium unavailable')
    # Browser navigation is prohibited in some test environments. Test real DOM
    # interactions in an in-memory document; origin matching is tested separately.
    monkeypatch.setattr(permissions,'same_target',lambda url,root:url=='about:blank')
    async def go():
        async with async_playwright() as pw:
            audit=BrowserAudit(Run({'url':'https://fixture.test/','headless':True}),queue.Queue())
            browser=await pw.chromium.launch(executable_path=exe,headless=True,args=['--no-sandbox'])
            try:
                audit.context=await browser.new_context()
                page=await audit.context.new_page()
                consent=CookieConsent(audit);await consent.install(page)
                await page.set_content('''<div id="cookie-banner" role="dialog">We use cookies for this website. <button onclick="window.choice='all';this.parentElement.remove()">Accept all</button><button onclick="window.choice='once';this.parentElement.remove()">Allow this time</button></div>''')
                assert await consent.recover(page)
                assert await page.evaluate('window.choice')=='once'
                await page.set_content('''<div id="cookie-notice">We use cookies. <button onclick="window.choice='all';this.parentElement.remove()">Accept all</button><button onclick="window.choice='necessary';this.parentElement.remove()">Only necessary cookies</button></div>''')
                assert await consent.recover(page)
                assert await page.evaluate('window.choice')=='necessary'
                await page.set_content('''<button id="target" onclick="window.clicked=true">Test action</button><div id="cookie-consent" style="position:fixed;inset:0;background:white">We use cookies. <button onclick="this.parentElement.remove()">Accept cookies</button></div>''')
                await page.locator('#target').click(timeout=6000)
                assert await page.evaluate('window.clicked')
                await page.set_content('''<div role="dialog">Delete record?<button onclick="window.unsafe=true">Accept</button></div><button id="elsewhere">Allow this time</button>''')
                assert not await consent.recover(page)
                assert not await page.evaluate('!!window.unsafe')
                monkeypatch.setattr(permissions,'same_target',lambda url,root:False)
                await page.set_content('''<div id="cookie-banner">We use cookies. <button onclick="window.unsafe=true">Accept all</button></div>''')
                assert not await consent.recover(page)
                assert not await page.evaluate('!!window.unsafe')
            finally:await browser.close()
    asyncio.run(go())
