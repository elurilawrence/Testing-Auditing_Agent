"""Real Chromium DOM fixtures for custom manual-submit auth controls."""
import asyncio,queue,shutil,json
from types import SimpleNamespace
import pytest
from test_core import local_data
from browser import BrowserAudit
from model import Run
from authentication import AuthController,inspect_form
from auth_controls import resolve_control


def fixture(local_data,html,scenario):
    from playwright.async_api import async_playwright
    exe=shutil.which('chromium') or shutil.which('google-chrome')
    if not exe:pytest.skip('System Chromium unavailable')
    async def main():
        async with async_playwright() as pw:
            browser=await pw.chromium.launch(executable_path=exe,headless=True,args=['--no-sandbox'])
            page=await browser.new_page()
            try:
                await page.set_content(html)
                events=[];audit=BrowserAudit(Run({'url':'https://fixture.invalid/login'},events.append),queue.Queue())
                audit.auth=True;controller=AuthController(audit,page);audit.auth_controller=controller
                await scenario(page,controller,events)
            finally:await browser.close()
    asyncio.run(main())


@pytest.mark.parametrize('send,verify',[
 ('<div onclick="send()" style="cursor:pointer"><span>Send OTP</span></div>', '<div tabindex="0" onclick="verify()">Verify OTP &amp; Continue</div>'),
 ('<input type="button" value="Send OTP" onclick="send()">', '<input type="button" value="Submit OTP" onclick="verify()">'),
 ('<div role="button" aria-label="Get OTP" onclick="send()"><span>→</span></div>', '<div role="button" aria-label="Confirm verification code" onclick="verify()">→</div>'),
 ('<span id="send" style="cursor:pointer" class="btn">Send OTP</span>', '<span id="verify" style="cursor:pointer" class="btn">Verify &amp; Continue</span>'),
])
def test_custom_controls_submit_phone_and_code_once(local_data,send,verify):
    html='<header><button onclick="window.wrong++">Login</button></header><main><section role="dialog"><h2>Sign in</h2><label>Mobile number<input type="tel" maxlength="10"></label>'+send+'</section></main>'
    html+='''<script>window.wrong=0;window.sent=0;window.verified=0;
    function send(){window.sent++;document.querySelector('[role=dialog]').innerHTML='<h2>Enter OTP</h2><label>OTP<input autocomplete="one-time-code" maxlength="6"></label>'+'''+json.dumps(verify)+''';const b=document.getElementById('verify');if(b)b.addEventListener('click',verify);}
    function verify(){window.verified++;document.querySelector('[role=dialog]').remove();document.querySelector('main').innerHTML='<h1>Authenticated dashboard</h1><button>Logout</button>'}
    const s=document.getElementById('send');if(s)s.addEventListener('click',send);</script>'''
    async def scenario(page,ctrl,events):
        await ctrl.identity('9876543210');assert ctrl.stage=='otp'
        await ctrl.code('123456');assert ctrl.accepted
        assert await page.evaluate('[window.sent,window.verified,window.wrong]')==[1,1,0]
        assert '9876543210' not in str(events) and '123456' not in str(events)
    fixture(local_data,html,scenario)


def test_delayed_otp_button_enabled_on_blur(local_data):
    html='''<section role="dialog"><h2>Enter OTP</h2><label>OTP<input autocomplete="one-time-code" maxlength="6" onblur="setTimeout(()=>document.querySelector('#verify').removeAttribute('aria-disabled'),700)"></label><div id="verify" role="button" aria-disabled="true" onclick="if(this.getAttribute('aria-disabled')!=='true'){window.clicked++;document.body.innerHTML='<h1>Authenticated dashboard</h1><button>Logout</button>'}">Verify OTP</div></section><script>window.clicked=0</script>'''
    async def scenario(page,ctrl,events):
        await ctrl.code('123456');assert ctrl.accepted
        assert await page.evaluate('window.clicked')==1
    fixture(local_data,html,scenario)


def test_multiple_equivalent_controls_not_guessed(local_data):
    html='''<form><h1>Sign in</h1><label>Phone number<input type="tel"></label><button type="button" onclick="window.clicked++">Send OTP</button><button type="button" onclick="window.clicked++">Send OTP</button><button type="button" onclick="window.clicked++">Delete</button></form><script>window.clicked=0</script>'''
    async def scenario(page,ctrl,events):
        snap=await inspect_form(page);assert snap['identity']
        assert await resolve_control(page,snap['identity'][0],'identity') is None
        assert await page.evaluate('window.clicked')==0
    fixture(local_data,html,scenario)


def test_otp_auto_submit_after_last_key_does_not_click_again(local_data):
    html='''<section><h2>Enter OTP</h2><input autocomplete="one-time-code" maxlength="6" oninput="if(this.value.length===6)verify()"><button onclick="verify()">Verify OTP</button></section><script>window.count=0;function verify(){window.count++;document.body.innerHTML='<h1>Authenticated dashboard</h1><button>Logout</button>'}</script>'''
    async def scenario(page,ctrl,events):
        await ctrl.code('123456');assert ctrl.accepted
        assert await page.evaluate('window.count')==1
    fixture(local_data,html,scenario)


def test_password_custom_control_scoped_to_form(local_data):
    html='''<header><button onclick="window.wrong++">Sign in</button></header><form><h2>Sign in</h2><label>Username<input name="username"></label><label>Password<input type="password" name="password"></label><div role="button" onclick="window.correct++;document.body.innerHTML='<h1>Authenticated dashboard</h1><button>Logout</button>'">Sign in now</div></form><script>window.wrong=0;window.correct=0</script>'''
    async def scenario(page,ctrl,events):
        await ctrl.code('PrivatePassword!','test-user');assert ctrl.accepted
        assert await page.evaluate('[window.correct,window.wrong]')==[1,0]
        assert 'PrivatePassword!' not in str(events)
    fixture(local_data,html,scenario)


def test_background_session_requests_not_mistaken_for_submit(local_data):
    page=SimpleNamespace(url='https://fixture.invalid/login')
    audit=BrowserAudit(Run({'url':page.url}),queue.Queue());audit.auth=True;ctrl=AuthController(audit,page);ctrl.stage='otp';ctrl.begin_attempt();ctrl.submitted_values=['123456'];ctrl.busy=True
    class Req:
        resource_type='fetch';method='POST';frame=SimpleNamespace(page=page);url='https://fixture.invalid/api/session/refresh';post_data='{}'
    q=Req();ctrl.observe_request(q,'user-assisted authentication endpoint');assert not ctrl.identity_request_seen() and not ctrl.auto_submit
    v=Req();v.url='https://fixture.invalid/api/verify-otp';v.post_data='{"otp":"123456"}'
    ctrl.observe_request(v,'user-assisted authentication endpoint');assert ctrl.identity_request_seen() and ctrl.auto_submit
    audit.inflight[q]=page
    snap=dict(needed=False,errors=[],text_length=100,marker=True)
    assert asyncio.run(ctrl.complete(snap))
    audit.inflight[v]=page;assert not asyncio.run(ctrl.complete(snap))
