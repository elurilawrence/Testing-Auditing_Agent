import asyncio,collections,io,json,queue,threading,time
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import pytest
from test_core import local_data,browser_options
from model import Run
from browser import BrowserAudit
from webserver import Worker,Server

class AuthSite(BaseHTTPRequestHandler):
    phones=[];codes=[];logins=[]
    def log_message(self,*args):pass
    def reply(self,status,data):
        self.send_response(status);self.send_header('Content-Type','application/json');self.end_headers();self.wfile.write(json.dumps(data).encode())
    def do_POST(self):
        body=json.loads(self.rfile.read(int(self.headers.get('Content-Length',0))))
        if self.path=='/api/request-otp':
            AuthSite.phones.append(body.get('phone'))
            if body.get('phone')!='9876543210':self.reply(400,{'success':False,'message':'User incorrect'})
            else:self.reply(200,{'success':True,'message':'OTP verification required'})
        elif self.path=='/api/check-code':
            AuthSite.codes.append(body.get('code'))
            if body.get('code')=='222222':self.reply(422,{'errors':{'otp':['OTP expired. Request a new code.']}})
            elif body.get('code')!='123456':self.reply(401,{'message':'Incorrect OTP'})
            else:self.reply(200,{'success':True})
        elif self.path=='/api/login':
            AuthSite.logins.append(body)
            if body.get('username')=='plain':
                self.send_response(401);self.send_header('Content-Type','text/plain');self.end_headers();self.wfile.write(b'Password incorrect');return
            if body.get('username')!='tester':self.reply(200,{'success':False,'message':'User incorrect'})
            elif body.get('password')!='GoodPass!42':self.reply(401,{'error':{'message':'Password incorrect'}})
            else:self.reply(200,{'success':True})
        else:self.reply(404,{'message':'Not found'})
    def do_GET(self):
        if self.path=='/dashboard':content='<main><h1>Protected dashboard</h1><p>Account data ready for testing.</p><button>Logout</button></main>'
        elif self.path in ('/password','/password-dom','/password-locked'):
            content=r'''<main><h1>Sign in</h1><form onsubmit="event.preventDefault();login()"><label>Username<input id="username" name="username" required></label><label>Password<input id="password" type="password" required></label><button type="submit">Continue</button></form><p role="alert" id="error"></p></main><script>async function login(){const r=await fetch('/api/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({username:document.querySelector('#username').value,password:document.querySelector('#password').value})});const d=await r.json();if(d.success)location.href='/dashboard'}</script>'''
            if self.path=='/password-dom':content=content.replace("if(d.success)location.href='/dashboard'","document.querySelector('#error').textContent='Password incorrect'")
            if self.path=='/password-locked':content=content.replace('name="username" required','name="username" required oninput="document.querySelector(\'#password\').disabled=false"').replace('id="password" type="password" required','id="password" type="password" required disabled')
        elif self.path=='/username-next':
            form='<label>Password<input type="password" id="password" required></label><button type="submit">Sign in</button>'
            content='<main><h1>Sign in</h1><form id="form" onsubmit="event.preventDefault();next()"><label>Username<input name="username" id="username" required></label><button>Next</button></form></main><script>let username="";function next(){username=document.querySelector("#username").value;document.querySelector("#form").innerHTML='+json.dumps(form)+';document.querySelector("#form").onsubmit=async e=>{e.preventDefault();const r=await fetch("/api/login",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({username,password:document.querySelector("#password").value})});const d=await r.json();if(d.success)location.href="/dashboard"}}</script>'
        else:
            single=self.path=='/phone-single';auto=self.path=='/phone-auto'
            inputs='<input type="number" inputmode="numeric" aria-label="Verification code" maxlength="6">' if single else ''.join(f'<input type="tel" inputmode="numeric" maxlength="1" aria-label="Digit {i+1}">' for i in range(6))
            content=r'''<main><h1>Phone login</h1><div id="form"><label>Phone number<input type="tel" name="phone" maxlength="10"></label><button onclick="requestCode()">Send OTP</button></div></main><script>
            async function requestCode(){const r=await fetch('/api/request-otp',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({phone:document.querySelector('input').value})});const d=await r.json();if(d.success){await new Promise(r=>setTimeout(r,250));document.querySelector('#form').innerHTML=CODE_FORM;AUTO_SCRIPT}}
            async function verify(){const code=[...document.querySelectorAll('#digits input')].map(e=>e.value).join('');const r=await fetch('/api/check-code',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({code})});const d=await r.json();if(d.success)location.href='/dashboard'}
            </script>'''
            form='<h2>Enter verification code</h2><form onsubmit="event.preventDefault();verify()"><div id="digits">'+inputs+'</div><button type="submit">Verify OTP</button></form>'
            auto_script="document.querySelector('#digits').addEventListener('input',()=>{if([...document.querySelectorAll('#digits input')].every(e=>e.value.length===1))verify()});" if auto else ''
            content=content.replace('CODE_FORM',json.dumps(form)).replace('AUTO_SCRIPT',auto_script)
        html='<html lang="en"><head><title>Sign-in fixture</title><meta name="viewport" content="width=device-width,initial-scale=1"></head><body>'+content+'</body></html>'
        self.send_response(200);self.send_header('Content-Type','text/html');self.end_headers();self.wfile.write(html.encode())

@pytest.fixture
def auth_site():
    AuthSite.phones=[];AuthSite.codes=[];AuthSite.logins=[]
    server=ThreadingHTTPServer(('127.0.0.1',0),AuthSite);threading.Thread(target=server.serve_forever,daemon=True).start()
    yield f'http://127.0.0.1:{server.server_port}'
    server.shutdown();server.server_close()

def assess(url,browser_options,event):
    commands=queue.Queue();events=[];holder={}
    def emit(e):
        events.append(e)
        if e['type']=='auth':event(e,commands,holder['run'])
    r=Run({'url':url,'auth_wait_seconds':14,**browser_options},emit);holder['run']=r
    audit=BrowserAudit(r,commands);audit.viewports=[];asyncio.run(audit.execute())
    return r,events

@pytest.mark.integration
@pytest.mark.parametrize('path',['/phone-split','/phone-single','/phone-auto'])
def test_phone_then_dynamic_otp_reflects_and_rejection_is_reported(local_data,auth_site,browser_options,path):
    steps=set()
    def event(e,q,r):
        if e.get('stage')=='identity' and 'phone' not in steps:
            assert not e['allow_code'];steps.add('phone');q.put({'action':'identity','value':'9876543210'})
        elif e.get('stage')=='otp' and not e.get('busy') and 'bad' not in steps:
            assert AuthSite.phones==['9876543210'];steps.add('bad');q.put({'action':'secret','value':'000000'})
        elif e.get('error')=='Incorrect OTP' and 'continue' not in steps:
            steps.add('continue');q.put({'action':'continue'})
        elif e.get('error')=='Incorrect OTP' and 'good' not in steps:
            assert AuthSite.codes==['000000'];steps.add('good');q.put({'action':'secret','value':'123456'})
    r,events=assess(auth_site+path,browser_options,event)
    assert AuthSite.phones==['9876543210'] and AuthSite.codes==['000000','123456']
    assert any(e.get('error')=='Incorrect OTP' and e.get('failure_kind')=='otp' for e in events)
    assert any(c['category']=='Authentication' and c['status']=='Passed' for c in r.checks)
    for value in ('9876543210','000000','123456'):assert value not in json.dumps(events) and value not in json.dumps(r.result())

@pytest.mark.integration
@pytest.mark.parametrize('path',['/password','/password-locked'])
def test_password_flow_does_not_submit_after_username_and_surfaces_error(local_data,auth_site,browser_options,path):
    steps=set()
    def event(e,q,r):
        if e.get('stage') in ('credentials','identity') and 'identity' not in steps:
            assert e['mode']=='username_password';steps.add('identity');q.put({'action':'identity','value':'tester'})
<<<<<<< HEAD
        elif e.get('stage') in ('credentials','password') and not e.get('busy') and 'identity' in steps and 'bad' not in steps:
=======
        elif 'Username entered.' in e.get('message','') and 'bad' not in steps:
>>>>>>> origin/main
            assert not AuthSite.logins;steps.add('bad');q.put({'action':'secret','value':'BadPass!99'})
        elif e.get('error')=='Password incorrect' and 'continue' not in steps:
            steps.add('continue');q.put({'action':'continue'})
        elif e.get('error')=='Password incorrect' and 'good' not in steps:
            assert len(AuthSite.logins)==1;steps.add('good');q.put({'action':'secret','value':'GoodPass!42'})
    r,events=assess(auth_site+path,browser_options,event)
    assert len(AuthSite.logins)==2
    assert any(e.get('error')=='Password incorrect' for e in events)
    assert any(c['title']=='Authenticated browser continuation' for c in r.checks)
    for value in ('BadPass!99','GoodPass!42','tester'):assert value not in json.dumps(events) and value not in json.dumps(r.result())

@pytest.mark.integration
def test_atomic_credentials_and_http200_rejection(local_data,auth_site,browser_options):
    sent=[]
    def event(e,q,r):
        if not sent:sent.append(True);q.put({'action':'credentials','identity':'unknown-person','value':'GoodPass!42'})
        elif e.get('error')=='User incorrect':r.cancel.set()
    r,events=assess(auth_site+'/password',browser_options,event)
    assert len(AuthSite.logins)==1
    assert any(e.get('error')=='User incorrect' for e in events)
    assert not any(c['status']=='Passed' and c['category']=='Authentication' for c in r.checks)

@pytest.mark.integration
def test_invalid_phone_never_opens_code_step(local_data,auth_site,browser_options):
    sent=[]
    def event(e,q,r):
        if not sent:sent.append(True);q.put({'action':'identity','value':'0000000000'})
        elif e.get('error')=='User incorrect':assert not e['allow_code'];r.cancel.set()
    r,events=assess(auth_site+'/phone-split',browser_options,event)
    assert AuthSite.phones==['0000000000'] and not AuthSite.codes
    assert any(e.get('error')=='User incorrect' for e in events)

@pytest.mark.integration
def test_expired_otp_message_and_no_automatic_resend(local_data,auth_site,browser_options):
    sent=set()
    def event(e,q,r):
        if e.get('stage')=='identity' and 'phone' not in sent:sent.add('phone');q.put({'action':'identity','value':'9876543210'})
        elif e.get('stage')=='otp' and not e.get('busy') and 'code' not in sent:sent.add('code');q.put({'action':'secret','value':'222222'})
        elif e.get('error')=='OTP expired. Request a new code.':r.cancel.set()
    r,events=assess(auth_site+'/phone-split',browser_options,event)
    assert AuthSite.phones==['9876543210'] and AuthSite.codes==['222222']
    assert any(e.get('error')=='OTP expired. Request a new code.' for e in events)

@pytest.mark.integration
def test_otp_auto_submit_is_not_submitted_twice(local_data,auth_site,browser_options):
    sent=set()
    def event(e,q,r):
        if e.get('stage')=='identity' and 'phone' not in sent:sent.add('phone');q.put({'action':'identity','value':'9876543210'})
        elif e.get('stage')=='otp' and not e.get('busy') and 'code' not in sent:sent.add('code');q.put({'action':'secret','value':'123456'})
    r,events=assess(auth_site+'/phone-auto',browser_options,event)
    assert AuthSite.codes==['123456']
    assert any(c['title']=='Authenticated browser continuation' for c in r.checks)

@pytest.mark.integration
def test_code_before_phone_does_not_claim_submission(local_data,auth_site,browser_options):
    sent=[]
    def event(e,q,r):
        if not sent:sent.append(True);q.put({'action':'secret','value':'123456'})
        elif e.get('failure_kind')=='input':r.cancel.set()
    r,events=assess(auth_site+'/phone-split',browser_options,event)
    assert not AuthSite.phones and not AuthSite.codes
    assert any('Submit the phone number first' in e.get('error','') for e in events)

def test_worker_carries_auth_stage_and_error_without_values():
    worker=Worker()
    class Proc:
        stdin=io.StringIO()
        stdout=io.StringIO(json.dumps({'type':'auth','mode':'phone_otp','stage':'otp','error':'Incorrect OTP','message':'Incorrect OTP','allow_code':True,'busy':False})+'\n')
        def wait(self):return 0
    worker.read(Proc())
    state=worker.snapshot()
    assert state['auth_details']['stage']=='otp' and state['auth_details']['error']=='Incorrect OTP'
    assert not state['auth_pending']

@pytest.mark.integration
def test_dom_rejection_is_forwarded_even_when_http_response_is_success(local_data,auth_site,browser_options):
    sent=[]
    def event(e,q,r):
        if not sent:sent.append(True);q.put({'action':'credentials','identity':'tester','value':'GoodPass!42'})
        elif e.get('error')=='Password incorrect':r.cancel.set()
    r,events=assess(auth_site+'/password-dom',browser_options,event)
    assert any(e.get('error')=='Password incorrect' for e in events),[(e.get('stage'),e.get('message'),e.get('error')) for e in events if e['type']=='auth']
    assert not any(c['title']=='Authenticated browser continuation' for c in r.checks)

def test_generic_error_is_not_guessed_and_values_are_hidden(local_data):
    from authentication import AuthController
    class Page:url='https://fixture.invalid/login'
    r=Run({'url':Page.url});controller=AuthController(BrowserAudit(r,queue.Queue()),Page())
    controller.stage='credentials';controller.reject('Invalid credentials')
    assert controller.error=='Invalid credentials' and controller.kind=='credentials'
    controller.masks=['private-user','private-pass'];controller.reject('Password incorrect for private-user: private-pass')
    assert 'private-user' not in controller.error and 'private-pass' not in controller.error
    controller.masks=['user','password']
    assert controller.clean('User incorrect')=='User incorrect'
    assert controller.clean('Password incorrect')=='Password incorrect'
    assert '[hidden]' in controller.clean('Supplied password: password')

def test_worker_prevents_duplicate_pending_submissions():
    worker=Worker()
    class Proc:
        stdin=io.StringIO()
        def poll(self):return None
    worker.proc=Proc();worker.state.update(auth=True)
    worker.command('credentials','example-password','example-user')
    with pytest.raises(ValueError,match='still being checked'):worker.command('continue')
    assert len(worker.proc.stdin.getvalue().splitlines())==1
    assert 'example-password' not in json.dumps(worker.snapshot())

@pytest.mark.integration
def test_plain_text_api_rejection_is_forwarded(local_data,auth_site,browser_options):
    sent=[]
    def event(e,q,r):
        if not sent:sent.append(True);q.put({'action':'credentials','identity':'plain','value':'GoodPass!42'})
        elif e.get('error')=='Password incorrect':r.cancel.set()
    r,events=assess(auth_site+'/password',browser_options,event)
    assert any(e.get('error')=='Password incorrect' for e in events)

@pytest.mark.integration
def test_username_next_then_password_is_a_separate_stage(local_data,auth_site,browser_options):
    sent=set()
    def event(e,q,r):
        if e.get('stage')=='identity' and 'name' not in sent:sent.add('name');q.put({'action':'identity','value':'tester'})
        elif e.get('stage')=='password' and not e.get('busy') and 'pw' not in sent:
            assert not e['allow_identity'] and e['allow_code'];sent.add('pw');q.put({'action':'secret','value':'GoodPass!42'})
    r,events=assess(auth_site+'/username-next',browser_options,event)
    assert len(AuthSite.logins)==1
    assert any(c['title']=='Authenticated browser continuation' for c in r.checks)

def test_unknown_assisted_endpoint_does_not_allow_write_instructions(local_data):
    from authentication import AuthController
    class Page:url='https://fixture.invalid/login'
    page=Page();r=Run({'url':page.url});controller=AuthController(BrowserAudit(r,queue.Queue()),page)
    controller.masks=['supplied-user'];controller.submit_until=time.monotonic()+10
    class Frame:pass
    frame=Frame();frame.page=page
    class Request:
        method='POST';url='https://fixture.invalid/api/command';post_data='{"username":"supplied-user","action":"delete"}'
    request=Request();request.frame=frame
    assert not controller.matches_submit(request)
    request.post_data='{"username":"supplied-user","action":"login"}'
    assert controller.matches_submit(request)

def test_get_authentication_rejection_is_observed(local_data):
    from authentication import AuthController
    class Page:url='https://fixture.invalid/login'
    page=Page();audit=BrowserAudit(Run({'url':page.url}),queue.Queue());audit.auth=True;controller=AuthController(audit,page);controller.stage='otp'
    class Frame:pass
    frame=Frame();frame.page=page
    class Request:
        method='GET';resource_type='fetch';url='https://fixture.invalid/api/verify-otp?code=123456';post_data=None
    request=Request();request.frame=frame
    class Response:
        status=401
        async def body(self):return b'{"message":"Incorrect OTP"}'
    response=Response();response.request=request
    controller.observe_request(request,'authentication navigation or resource')
    asyncio.run(controller.observe_response(response,'application/json'))
    assert controller.api_rejected and controller.api_error=='Incorrect OTP'

@pytest.mark.integration
def test_dashboard_auth_form_changes_stage_and_shows_target_error(local_data,browser_options):
    from playwright.sync_api import sync_playwright,expect
    import os
    class UIWorker(Worker):
        def __init__(self):
            super().__init__();self.commands=[];self.state.update(running=True,auth=True,auth_details={'mode':'phone_otp','stage':'identity','allow_identity':True,'allow_code':False,'identity_caption':'Phone number','identity_action':'Send OTP'})
        def command(self,action,value='',identity=''):
            self.commands.append((action,value,identity));self.state['auth_pending']=False
            self.state['auth_details']={'mode':'phone_otp' if action=='identity' or not identity else 'username_password','stage':'otp' if not identity else 'credentials','allow_identity':bool(identity),'allow_code':True,'code_caption':'OTP' if not identity else 'Password','submit_caption':'Verify OTP' if not identity else 'Sign in','error':'' if action=='identity' else 'Incorrect OTP' if not identity else 'Password incorrect'}
    worker=UIWorker();server=Server(0,worker);threading.Thread(target=server.serve_forever,daemon=True).start()
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(headless=True,executable_path=os.environ['AUDITPILOT_CHROMIUM'],args=browser_options['extra_browser_args'])
            page=browser.new_page(viewport={'width':1440,'height':1000});page.goto(f'http://127.0.0.1:{server.server_port}/')
            expect(page.locator('#identity-row')).to_be_visible();expect(page.locator('#code-row')).to_be_hidden()
            page.locator('#identity').fill('9876543210');page.locator('#send-identity').click()
            expect(page.locator('#code-row')).to_be_visible();expect(page.locator('#code-label')).to_have_text('OTP')
            page.locator('#secret').fill('000000');page.locator('#continue').click()
            expect(page.locator('#auth-error')).to_have_text('Incorrect OTP')
            assert worker.commands[-1]==('secret','000000','') and page.locator('#secret').input_value()==''
            worker.state['auth_details']={'mode':'username_password','stage':'credentials','allow_identity':True,'allow_code':True,'code_caption':'Password','submit_caption':'Sign in'}
            expect(page.locator('#code-label')).to_have_text('Password');expect(page.locator('#identity-row')).to_be_visible()
            assert page.locator('#secret').get_attribute('type')=='password'
            page.locator('#identity').fill('example-user');page.locator('#secret').fill('wrong-password');page.locator('#send-secret').click()
            expect(page.locator('#auth-error')).to_have_text('Password incorrect')
            assert worker.commands[-1]==('credentials','wrong-password','example-user')
            browser.close()
    finally:server.shutdown();server.server_close()
