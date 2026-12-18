"""Focused regressions for public search vs actual authentication and route templates."""
import asyncio,threading,time
from types import SimpleNamespace
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'app'))
from authentication import inspect_form
from navigation import Explorer
from browser_runtime import resolve_browser
from playwright.async_api import async_playwright


def test_auth_detection_with_public_search_and_real_login():
    async def go():
        async with async_playwright() as pw:
            exe,_=resolve_browser(pw.chromium.executable_path)
            browser=await pw.chromium.launch(executable_path=exe,headless=True,args=['--no-sandbox'])
            page=await browser.new_page()
            try:
                for header,content,needed,identities,otps,passwords in [
                    ('<header><button>Login</button></header>','<main><h1>Investment Projects</h1><input type="text" placeholder="Search projects"><select><option>All sectors</option></select></main>',False,0,0,0),
                    ('<header><a>Sign In</a></header>','<main><h1>Projects</h1><input name="sector"><input name="pin" maxlength="6"></main>',False,0,0,0),
                    ('','<main><h1>Sign in</h1><form><label>Username<input name="username"></label><button>Next</button></form></main>',True,1,0,0),
                    ('','<main><h1>Sign in</h1><form><label>Email<input type="email"></label><label>Password<input type="password"></label><button>Continue</button></form></main>',True,1,0,1),
                    ('','<main><h1>Phone login</h1><label>Phone number<input name="phone" type="tel"></label><button>Send OTP</button></main>',True,1,0,0),
                    ('','<main><h2>Enter verification code</h2><form>'+''.join('<input type="tel" maxlength="1" aria-label="Digit">' for _ in range(6))+'<button>Verify OTP</button></form></main>',True,0,6,0),
                ]:
                    await page.set_content(header+content)
                    state=await inspect_form(page)
                    assert (state['needed'],len(state['identity']),len(state['otp']),len(state['password']))==(needed,identities,otps,passwords),state
            finally:await browser.close()
    asyncio.run(go())


def make_explorer():
    run=SimpleNamespace(config={},cancel=threading.Event())
    return Explorer(SimpleNamespace(run=run,root='http://localhost:64020/',api_busy=lambda page:0))


def test_route_templates_not_queued():
    e=make_explorer()
    for path in ('/projects/:slug','/why-kadapa/%3Aslug','/projects/{id}','/projects/%7Bid%7D'):
        e.add_url(e.root.rstrip('/')+path)
    assert not e.queue
    e.add_url(e.root+'projects/acc-cement-expansion');e.add_url(e.root+'projects/acc-cement-expansion')
    assert len(e.queue)==1 and e.excluded==4


def test_ready_evaluation_is_bounded():
    class SlowPage:
        async def evaluate(self,*args):await asyncio.sleep(60)
    async def go():
        e=make_explorer();start=time.monotonic();await e.ready(SlowPage());assert time.monotonic()-start<9.5
    asyncio.run(go())
