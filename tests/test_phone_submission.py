"""Regression tests for dashboard phone submission, including real DOM events."""
import asyncio,io,queue,os
import pytest
from test_core import local_data,browser_options
from authentication import AuthController,inspect_form
from browser import BrowserAudit
from model import Run
from webserver import Worker

@pytest.mark.integration
@pytest.mark.parametrize('button',['Generate OTP','Submit','Proceed','Send verification code'])
def test_phone_keyboard_blur_and_submit(local_data,browser_options,button):
    async def run():
        from playwright.async_api import async_playwright
        async with async_playwright() as pw:
            browser=await pw.chromium.launch(executable_path=os.environ['AUDITPILOT_CHROMIUM'],headless=True,args=['--no-sandbox'])
            page=await browser.new_page()
            try:
                await page.set_content('''<h1>Login</h1><form class="otp-login" onsubmit="event.preventDefault();submitPhone()"><label>Phone number<input id="phone" type="tel" maxlength="10" pattern="[0-9]{10}" onkeyup="window.keys=this.value.length" onblur="document.querySelector('button').disabled=window.keys!==10"></label><button disabled>'''+button+'''</button></form><script>window.keys=0;window.submits=0;function submitPhone(){window.submits++;window.number=document.querySelector('#phone').value;document.querySelector('form').innerHTML='<label>OTP <input type="tel" autocomplete="one-time-code"></label><button>Verify OTP</button>'}</script>''')
                audit=BrowserAudit(Run({'url':'http://fixture.invalid/login'}),queue.Queue());audit.auth=True
                ctrl=AuthController(audit,page);audit.auth_controller=ctrl
                before=await inspect_form(page);assert before['phone'] and not before['otp']
                await ctrl.identity('9876543210')
                after=await inspect_form(page)
                assert after['otp'] and ctrl.stage=='otp' and not ctrl.busy
                assert await page.evaluate('window.submits')==1
                assert await page.evaluate('window.number')=='9876543210'
            finally:await browser.close()
    asyncio.run(run())

@pytest.mark.integration
def test_phone_auto_submit_not_clicked_twice(local_data,browser_options):
    async def run():
        from playwright.async_api import async_playwright
        async with async_playwright() as pw:
            browser=await pw.chromium.launch(executable_path=os.environ['AUDITPILOT_CHROMIUM'],headless=True,args=['--no-sandbox']);page=await browser.new_page()
            try:
                await page.set_content('''<h1>Login</h1><label>Mobile number<input type="tel" oninput="if(this.value.length===10)submitPhone()"></label><button onclick="submitPhone()">Send OTP</button><script>window.submits=0;function submitPhone(){window.submits++;document.querySelector('label').innerHTML='<label>OTP<input type="tel" autocomplete="one-time-code"></label>'}</script>''')
                audit=BrowserAudit(Run({'url':'http://fixture.invalid/login'}),queue.Queue());audit.auth=True;ctrl=AuthController(audit,page)
                await ctrl.identity('9876543210');assert await page.evaluate('window.submits')==1;assert ctrl.stage=='otp'
            finally:await browser.close()
    asyncio.run(run())

@pytest.mark.integration
def test_otp_tel_field_with_no_maxlength_still_detected(local_data,browser_options):
    async def run():
        from playwright.async_api import async_playwright
        async with async_playwright() as pw:
            browser=await pw.chromium.launch(executable_path=os.environ['AUDITPILOT_CHROMIUM'],headless=True,args=['--no-sandbox']);page=await browser.new_page()
            try:
                await page.set_content('<h1>Enter verification code</h1><input type="tel" aria-label="Verification code"><button>Verify OTP</button>')
                snap=await inspect_form(page);assert snap['otp'] and not snap['identity']
            finally:await browser.close()
    asyncio.run(run())

def test_worker_failed_write_unlocks_dashboard():
    w=Worker()
    class Proc:
        stdin=io.StringIO()
        def poll(self):return None
    w.proc=Proc();w.proc.stdin.close();w.state.update(auth=True)
    with pytest.raises(ValueError,match='could not receive'):w.command('identity','9876543210')
    assert not w.state['auth_pending']

@pytest.mark.integration
def test_phone_then_otp_with_dashboard_commands(local_data,browser_options):
    async def run():
        from playwright.async_api import async_playwright
        async with async_playwright() as pw:
            browser=await pw.chromium.launch(executable_path=os.environ['AUDITPILOT_CHROMIUM'],headless=True,args=['--no-sandbox']);page=await browser.new_page()
            try:
                await page.set_content('''<h1>Login</h1><form class="otp-login" onsubmit="event.preventDefault();phone()"><label>Mobile number<input type="tel" maxlength="10" required></label><button>Generate OTP</button></form><script>window.phoneCount=0;window.codeCount=0;function phone(){window.phoneCount++;document.querySelector('form').innerHTML='<label>OTP <input autocomplete="one-time-code" maxlength="6"></label><button>Verify OTP</button>';document.querySelector('form').onsubmit=e=>{e.preventDefault();window.codeCount++;window.code=document.querySelector('input').value;document.body.innerHTML='<h1>Protected dashboard</h1><p>Account details available</p><button>Logout</button>'}}</script>''')
                events=[];audit=BrowserAudit(Run({'url':'http://fixture.invalid/login','auth_wait_seconds':10},events.append),queue.Queue());ctrl=AuthController(audit,page)
                audit.auth=True;audit.auth_controller=ctrl
                await ctrl.identity('9876543210');assert ctrl.stage=='otp'
                await ctrl.code('123456');assert ctrl.accepted
                assert await page.evaluate('[window.phoneCount,window.codeCount,window.code]')==[1,1,'123456']
                assert '9876543210' not in str(events) and '123456' not in str(events)
            finally:await browser.close()
    asyncio.run(run())
