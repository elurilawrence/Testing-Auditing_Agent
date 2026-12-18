"""Human-assisted sign-in state machine. No retries or credential values in events."""
from __future__ import annotations
import asyncio,json,queue,re,time,urllib.parse
from policy import AUTH_PATH,MUTATION,origin
from page_reads import WRITE_WORDS
from model import safe_url
from auth_controls import resolve_control

REJECTION=re.compile(r'incorrect|invalid|wrong|expired|not registered|not found|does not exist|authentication failed|login failed|sign.?in failed|access denied|too many|rate limit',re.I)
LOGIN_PATH=re.compile(r'login|signin|sign-in|authenticate|/otp(?:/|$)|verify.?code',re.I)

async def _inspect_form(page):
    fields=await page.locator('input,textarea,[contenteditable=true][role=textbox]').evaluate_all(r'''els => els.map((e,index)=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);const vis=n=>{const q=n.getBoundingClientRect(),v=getComputedStyle(n);return q.width&&q.height&&v.visibility!=='hidden'&&v.display!=='none'};const cue=/^(?:(?:investor|user|admin|phone|mobile|email|account)\s+)?(?:sign[ -]?in|log[ -]?in|login|send otp|verify otp|get otp|generate otp|request otp|enter (?:your |the )?(?:verification code|otp|mobile number|phone number)|verify (?:your |the )?code)(?:\s+(?:with|using|to)\b.*)?[.!]?$/i;let authContext=false;for(let n=e.parentElement,depth=0;n&&n!==document.body&&depth<6;n=n.parentElement,depth++){if(n.matches('header,nav,aside,main,[role=navigation],[role=main]')){if(!n.matches('main,[role=main]'))break;}const controls=[...n.querySelectorAll('h1,h2,h3,legend,button,input[type=submit],input[type=button],[role=button],[onclick],[ng-click],[tabindex],[class*=btn],[class*=button]')].filter(x=>vis(x)&&(!x.closest('header,nav,aside')||x.closest('form,[role=dialog]')));if(controls.some(x=>cue.test((x.innerText||x.value||x.getAttribute('aria-label')||'').trim()))){authContext=true;break;}if(n.matches('[role=dialog]'))break;}if(!authContext && e.type==='tel'){
 const group=e.closest('form')||e.closest('label')||e;
 const heading=group.previousElementSibling;
 authContext=!!(heading && heading.matches('h1,h2,h3') && vis(heading) && cue.test(heading.innerText.trim()));
}return {index,authContext,visible:r.width>0&&r.height>0&&s.display!=='none'&&s.visibility!=='hidden',disabled:e.disabled||e.readOnly||!!e.closest('[aria-disabled=true],[inert]'),type:e.isContentEditable?'contenteditable':(e.type||'text').toLowerCase(),hint:[e.name,e.id,e.placeholder,e.getAttribute('aria-label'),e.getAttribute('aria-labelledby')?.split(/\s+/).map(id=>document.getElementById(id)?.innerText||'').join(' '),...[...(e.labels||[])].map(l=>l.innerText)].filter(Boolean).join(' ').slice(0,250),auto:e.autocomplete||'',numeric:e.inputMode==='numeric'||e.type==='number',max:e.maxLength||-1,otp:!!e.closest('ng-otp-input,input-otp,[class*=otp],[class*=verification-code]')||/otp/i.test(e.getRootNode().host?.tagName||''),validation:e.willValidate&&!e.validity.valid?e.validationMessage:''}})''')
    view=await page.evaluate(r'''() => {const visible=e=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);return r.width&&r.height&&s.display!=='none'&&s.visibility!=='hidden'};const texts=[...document.querySelectorAll('[role=alert],.alert-danger,.error-message,.error,.invalid-feedback,mat-error,.mat-mdc-form-field-error,.toast,.toast-error,[aria-live=assertive],.swal2-html-container,p,small')].filter(visible).map(e=>(e.innerText||'').replace(/\s+/g,' ').trim()).filter(t=>t&&t.length<350);return {text:(document.body?.innerText||'').slice(0,5000),errors:[...new Set(texts)].slice(0,40),marker:!![...document.querySelectorAll('a,button,[role=button]')].filter(visible).find(e=>/^(?:log out|logout|sign out)$/i.test((e.innerText||e.getAttribute('aria-label')||'').trim()))}}''')
    path_auth=bool(LOGIN_PATH.search(urllib.parse.urlsplit(page.url).path+urllib.parse.urlsplit(page.url).fragment))
    usable=[f for f in fields if f['visible'] and not f['disabled'] and f['type'] not in ('hidden','checkbox','radio','submit','button','file')]
    cue=bool(re.search(r'otp|one.?time|verification code|verify (?:your )?code|enter (?:the )?code',view['text'],re.I))
    otp=[];password=[];identity=[]
    for f in usable:
        hint=f['hint'];phone_hint=bool(re.search(r'phone|mobile|telephone|\bcontact\b',hint,re.I) or f['auto'].startswith('tel'))
        phone=phone_hint or (f['type']=='tel' and f['max'] not in range(1,9))
        excluded=bool(re.search(r'country|dial.?code|postal|zip|captcha|coupon|promo|\b(?:search|filter|sort|query)\b',hint,re.I)) or f['type']=='search'
        strong=f['auto']=='one-time-code' or f['otp'] or bool(re.search(r'otp|verification|one.?time|(?:^|\b)(?:code|pin)(?:\b|$)',hint,re.I))
        split=f['max']==1 and cue and (f.get('authContext') or path_auth)
        numeric=cue and (f.get('authContext') or path_auth) and (f['numeric'] or f['type']=='tel') and 4<=f['max']<=8 and not phone and not re.search('password',hint,re.I)
        if not excluded and (f['auto']=='one-time-code' or (not phone_hint and ((strong and (f.get('authContext') or path_auth or f['otp'] or bool(re.search(r'otp|verification|one.?time',hint,re.I)))) or split or numeric))):otp.append(f)
        elif f['type']=='password':password.append(f)
        elif f['type'] in ('text','email','tel','number') and not excluded and (f.get('authContext') or path_auth):identity.append(f)
    phone=any(f['type']=='tel' or f['auto'].startswith('tel') or re.search(r'phone|mobile|telephone|\bcontact\b',f['hint'],re.I) for f in identity)
    context=path_auth or any(f.get('authContext') for f in identity)
    errors=[t for t in view['errors'] if REJECTION.search(t) and (context or otp or password or re.search(r'credentials|password|otp|user incorrect|user not found|access denied|authentication|sign.?in',t,re.I))]
    needed=bool(otp or password or (context and identity) or path_auth)
    if view['marker'] and not otp and not password:needed=False;errors=[]
    missing=not usable and bool(re.search(r'page.*(?:not found|could not be found)|\b404\b',view['text'],re.I))
    return {'identity':identity,'otp':otp,'password':password,'phone':phone,'needed':needed,'errors':errors,'text_length':len(view['text'].strip()),'marker':view['marker'],'otp_cue':cue,'missing':missing}

async def inspect_form(page):
    for attempt in range(5):
        try:return await asyncio.wait_for(_inspect_form(page),timeout=5)
        except Exception as error:
            from browser_lifecycle import target_closed
            if target_closed(error) or page.is_closed() or attempt==4:raise
            await asyncio.sleep(.1)

class AuthController:
    def __init__(self,audit,page):
        self.audit=audit;self.run=audit.run;self.page=page
        self.mode='unknown';self.stage='manual';self.notice='';self.error='';self.kind='';self.busy=False
        self.masks=[];self.last_identity='';self.last_publish=None;self.accepted=False
        self.attempt=0;self.submit_until=0;self.requests={};self.api_error='';self.api_rejected=False;self.auto_submit=False;self.attempt_start_url=''
        self.failure_records=set();self.baseline_errors=set();self.signature='';self.submitted_values=[];self.submit_requests={}
    def clean(self,text):
        text=re.sub(r'<[^>]+>',' ',str(text))
        for value in sorted(set(self.masks),key=len,reverse=True):
            if not value:continue
            if value.lower() in {'user','username','password','otp','code','admin','invalid','incorrect','wrong'}:
                # Keep generic labels such as "User incorrect" intact; redact an
                # explicit quoted/key-value echo of an identically named input.
                text=re.sub(r'([\'\"])'+re.escape(value)+r'\1',r'\1[hidden]\1',text,flags=re.I)
                text=re.sub(r'([:=]\s*)'+re.escape(value)+r'(?!\w)',r'\1[hidden]',text,flags=re.I)
            else:text=re.sub(r'(?<!\w)'+re.escape(value)+r'(?!\w)','[hidden]',text,flags=re.I)
        text=re.sub(r'\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b','[hidden email]',text)
        text=re.sub(r'(?<!\w)\+?\d[\d ()-]{7,}\d(?!\w)','[hidden number]',text)
        text=re.sub(r'\b\d{4,8}\b','[hidden code]',text)
        return ' '.join(text.split())[:350]
    def mask_payload(self,value):
        if isinstance(value,dict):
            for key,item in value.items():
                if re.search(r'password|passwd|otp|code|pin|mobile|phone|username|email',str(key),re.I) and isinstance(item,(str,int)):self.masks.append(str(item))
                elif re.search(r'password|passwd|otp|code|pin|mobile|phone|username|email',str(key),re.I) and isinstance(item,list):self.masks.extend(str(v) for v in item if isinstance(v,(str,int)))
                elif isinstance(item,(dict,list)):self.mask_payload(item)
        elif isinstance(value,list):
            for item in value[:50]:self.mask_payload(item)
    def matches_submit(self,q):
        if time.monotonic()>self.submit_until or q.method!='POST':return False
        try:
            if q.frame.page!=self.page or MUTATION.search(urllib.parse.unquote(q.url)):return False
            raw=q.post_data or ''
            if raw and len(raw)<65536:
                try:payload=json.loads(raw)
                except ValueError:payload=urllib.parse.parse_qs(raw)
                def writes(value):
                    if isinstance(value,dict):
                        for key,item in value.items():
                            if str(key).lower() in ('action','operation','op','command','cmd','_method') and WRITE_WORDS.search(str(item)):return True
                            if writes(item):return True
                    if isinstance(value,list):return any(writes(x) for x in value)
                    return False
                if writes(payload):return False
            return bool(raw and len(raw)<65536 and any(v and len(v)>=3 and (v in raw or urllib.parse.quote_plus(v) in raw) for v in (self.submitted_values or self.masks)))
        except Exception:return False
    def observe_request(self,q,reason):
        if not self.audit.auth or q.resource_type not in ('fetch','xhr','document'):return
        try:
            if q.frame.page!=self.page:return
            relevant=reason in ('user-assisted authentication endpoint','authentication navigation or resource') or self.matches_submit(q)
            if not relevant:return
            # A background session poll must not clear a previous rejection.
            submission=self.submission_request(q)
            if not submission:return
            # A new manually submitted browser attempt clears the previous rejection.
            if not self.busy and (self.error or not self.attempt):self.begin_attempt()
            self.requests[q]=self.attempt
            raw=q.post_data or (urllib.parse.urlsplit(q.url).query if q.method=='GET' else '')
            if raw and len(raw)<65536:
                try:self.mask_payload(json.loads(raw))
                except ValueError:self.mask_payload(urllib.parse.parse_qs(raw))
            if submission:
                self.submit_requests[q]=self.attempt
                if self.stage=='otp':self.auto_submit=True
        except Exception:pass
    async def observe_response(self,res,content_type):
        q=res.request
        if self.requests.get(q)!=self.attempt:return
        data=None
        if 'json' in content_type or 'text/plain' in content_type:
            try:
                body=await asyncio.wait_for(res.body(),timeout=3)
                if 'json' in content_type and len(body)<=262144:data=json.loads(body)
                elif 'text/plain' in content_type and len(body)<=4096:data=body.decode('utf-8',errors='replace')
            except Exception:pass
        if self.requests.get(q)!=self.attempt:return
        def message(value,field_errors=False):
            if isinstance(value,str):return value
            if isinstance(value,list):return next((message(v,field_errors) for v in value[:5] if message(v,field_errors)),'')
            if isinstance(value,dict):
                for key in ('message','error_description','detail','description','error','errors','msg'):
                    if key in value:
                        found=message(value[key],key in ('error','errors'))
                        if found:return found
                for key,item in value.items():
                    if key not in ('data','token','access_token','refresh_token') and (field_errors or (key not in ('password','otp') and isinstance(item,(dict,list)))):
                        found=message(item,field_errors)
                        if found:return found
            return ''
        text=message(data);logical=False
        if isinstance(data,dict):
            logical=any(data.get(k) is False for k in ('success','ok','status','authenticated')) or str(data.get('status','')).lower() in ('error','failed','failure','invalid') or bool(data.get('errors'))
        positive=isinstance(data,dict) and (any(data.get(k) is True for k in ('success','ok','status','authenticated')) or str(data.get('status','')).lower()=='success')
        rejected=res.status>=400 or logical or bool(text and not positive and re.search(r'incorrect|invalid|wrong|expired|not registered|not found|does not exist|failed|denied|too many|rate limit',text,re.I))
        if rejected:
            self.api_error=self.clean(text) if text else ('Sign-in request was rejected (HTTP '+str(res.status)+'). The application did not provide a readable reason.')
            self.api_rejected=True
    def configure(self,snapshot):
        previous=(self.mode,self.stage)
        if snapshot['otp']:
            self.mode='password_otp' if self.mode in ('username_password','password_otp') else 'phone_otp';self.stage='otp'
        elif snapshot['password']:
            self.mode='username_password';self.stage='credentials' if snapshot['identity'] else 'password'
        elif snapshot['identity']:
            self.mode='phone_otp' if snapshot['phone'] or snapshot['otp_cue'] else 'username_password';self.stage='identity'
        else:self.stage='manual'
        if previous!=(self.mode,self.stage):self.notice=''
    def publish(self,snapshot,force=False):
        self.configure(snapshot)
        defaults={'identity':'Enter your phone number and request OTP.' if self.mode=='phone_otp' else 'Enter your username to continue.','credentials':'Enter username and password, then sign in.','password':'Enter your password, then sign in.','otp':'Enter the code after it arrives, then verify.','manual':'Complete sign-in in the testing browser, then continue.'}
        multiple=len(snapshot['password'])>1
        busy_message='Requesting OTP…' if self.stage=='identity' and self.mode=='phone_otp' else 'Checking the sign-in response…'
        event={'mode':self.mode,'stage':self.stage,'busy':self.busy,'message':self.error or (busy_message if self.busy else self.notice or defaults[self.stage]),
            'error':self.error,'failure_kind':self.kind,'allow_identity':bool(snapshot['identity']),'allow_code':bool(snapshot['otp'] or snapshot['password']) and not multiple,
            'identity_caption':'Phone number' if snapshot['phone'] else 'Username / email',
            'code_caption':'OTP' if self.stage=='otp' else 'Password',
            'identity_action':'Send OTP' if self.mode=='phone_otp' else 'Enter username' if snapshot['password'] else 'Next',
            'submit_caption':'Verify OTP' if self.stage=='otp' else 'Sign in'}
        if multiple:event['message']='Multiple password fields were detected. Complete this step in the testing browser.'
        signature=json.dumps(event,sort_keys=True)
        if force or signature!=self.last_publish:self.last_publish=signature;self.run.event('auth',**event)
    def begin_attempt(self):
        self.attempt+=1;self.submitted_values=[];self.submit_until=time.monotonic()+10;self.api_error='';self.api_rejected=False;self.auto_submit=False;self.error='';self.kind='';self.attempt_start_url=self.page.url
    def reject(self,text):
        self.error=self.clean(text);self.busy=False
        self.kind='otp' if self.stage=='otp' else 'password' if re.search(r'password',self.error,re.I) else 'user' if re.search(r'user|phone|mobile|email',self.error,re.I) else 'credentials'
        key=(self.attempt,self.error)
        if key not in self.failure_records:
            self.failure_records.add(key)
            self.run.add('Authentication',safe_url(self.page.url),'Sign-in attempt rejected','The sign-in outcome is shown without starting protected tests',self.error,'Skipped',severity='Informational',confidence='Observed application rejection; not an application defect')
    async def fill(self,field,value,otp=False):
        locator=self.page.locator('input,textarea,[contenteditable=true][role=textbox]').nth(field['index'])
        await locator.fill('',timeout=4000)
        if otp:
            try:await locator.press_sequentially(value,delay=35,timeout=5000)
            except Exception:
                if self.identity_request_seen() or self.api_rejected:return
                snap=await inspect_form(self.page)
                if not snap['otp']:return
                raise
        else:await locator.fill(value,timeout=4000)
        if otp and (self.identity_request_seen() or self.api_rejected):return
        if otp:
            snap=await inspect_form(self.page)
            if not snap['otp']:return
        if await locator.is_visible():
            current=await locator.input_value() if field['type']!='contenteditable' else await locator.inner_text()
            if current!=value:raise ValueError('The target field did not accept the supplied value.')
    async def phone_field(self,field,value):
        # Real keystrokes trigger keyup/keydown handlers used by masked Angular,
        # React and legacy inputs. Blur commits forms using change/blur validation.
        locator=self.page.locator('input,textarea,[contenteditable=true][role=textbox]').nth(field['index'])
        await locator.fill('',timeout=4000)
        try:await locator.press_sequentially(value,delay=25,timeout=8000)
        except Exception:
            if not self.identity_request_seen():raise
        snap=await inspect_form(self.page)
        if self.identity_request_seen() or snap['otp'] or not snap['identity']:return locator
        if await locator.is_visible():
            current=await locator.input_value()
            digits=lambda text:re.sub(r'[^0-9]','',text)
            if current!=value and (not digits(value) or digits(current)!=digits(value)):
                raise ValueError('The phone field did not accept the full number. Check the required number format or country code.')
            await locator.blur(timeout=4000)
        return locator
    def submission_request(self,q):
        """Ignore background session polls and preflights when detecting auto-submit."""
        try:
            method=q.method.upper();parsed=urllib.parse.urlsplit(q.url);path=parsed.path
            if method not in ('POST','GET'):return False
            raw=q.post_data or parsed.query or ''
            if raw and len(raw)<65536 and any(v and (v in raw or urllib.parse.quote_plus(v) in raw) for v in self.submitted_values):return True
            if method=='GET' and not parsed.query:return False
            if self.stage=='identity':pattern=r'otp|request.?code|send.?code|verify.?phone|verify.?mobile|(?:login|signin|sign-in)'
            elif self.stage=='otp':pattern=r'otp|verify.?code|verify.?otp|login|signin|sign-in'
            else:pattern=r'login|signin|sign-in|authenticate'
            return bool(re.search(pattern,path,re.I))
        except Exception:return False
    def identity_request_seen(self):
        return any(attempt==self.attempt for attempt in self.submit_requests.values())
    async def submit_control(self,field,stage):
        # Wait for framework validation/debounce to enable the real control.
        # The same scoped resolver is used for phone, password and OTP forms.
        deadline=time.monotonic()+6
        while time.monotonic()<deadline and not self.run.cancel.is_set():
            if self.identity_request_seen() or self.api_rejected:return None
            snap=await inspect_form(self.page)
            fields=snap['identity'] if stage=='identity' else snap['otp'] if stage=='otp' else snap['password']
            if not fields or (stage=='identity' and (snap['otp'] or snap['password'])):return None
            if await self.complete(snap):return None
            # Re-resolve the field after framework rerenders. Avoid stale nth indexes.
            active=next((f for f in fields if f['hint']==field['hint'] and f['type']==field['type']),fields[0] if len(fields)==1 or stage=='otp' else None)
            if active is None:return None
            button=await resolve_control(self.page,active,stage)
            if button is not None:return button
            await asyncio.sleep(.2)
        return None
    async def identity_button(self,field):
        return await self.submit_control(field,'identity')
    async def complete(self,snapshot):
        path=urllib.parse.urlsplit(self.page.url)
        # Unrelated background polls must not block a visibly signed-in page.
        pending=any(p==self.page and (q in self.submit_requests or getattr(q,'resource_type','')=='document') for q,p in getattr(self.audit,'inflight',{}).items())
        ready=not pending if snapshot['marker'] else not self.audit.api_busy(self.page)
        return not self.api_rejected and not snapshot['needed'] and not snapshot['errors'] and snapshot['text_length']>10 and (not LOGIN_PATH.search(path.path+path.fragment) or snapshot['marker']) and ready
    async def outcome(self,before_stage):
        stable=0;deadline=time.monotonic()+(20 if before_stage=='identity' else 8)
        while time.monotonic()<deadline and not self.run.cancel.is_set():
            snapshot=await inspect_form(self.page)
            if self.api_rejected:self.reject(self.api_error);self.publish(snapshot,True);return
            if await self.complete(snapshot):
                stable+=1
                if stable>=2:self.accepted=True;self.busy=False;return
            else:stable=0
            if before_stage in ('identity','credentials') and snapshot['otp']:
                self.busy=False;self.notice='OTP requested. Enter the received code.';self.publish(snapshot,True);return
            if before_stage=='identity' and snapshot['password']:
                self.busy=False;self.notice='Enter your password to finish sign-in.';self.publish(snapshot,True);return
            fresh=[m for m in snapshot['errors'] if m not in self.baseline_errors]
            if fresh:self.reject(fresh[0]);self.publish(snapshot,True);return
            await asyncio.sleep(.2)
        self.busy=False;self.notice='The application has not confirmed sign-in yet. Check the testing browser; no automatic resubmission was made.'
        self.publish(await inspect_form(self.page),True)
    async def identity(self,value):
        snapshot=await inspect_form(self.page);self.configure(snapshot)
        value=value.strip()
        if not value:raise ValueError('Enter the phone number or username first.')
        if not snapshot['identity']:raise ValueError('The username/phone field is not available in the current step.')
        phone=snapshot['phone']
        def rank(f):
            hint=f['hint']
            if phone:return 3 if re.search(r'phone|mobile|telephone|\bcontact\b',hint,re.I) or f['auto'].startswith('tel') else 2 if f['type']=='tel' else 0
            return 2 if re.search(r'user|email',hint,re.I) else 0
        field=max(snapshot['identity'],key=rank)
        self.masks.append(value);self.last_identity=value
        if snapshot['password']:
            await self.fill(field,value)
            self.notice='Username entered. Enter the password before signing in.';self.error='';self.kind='';self.publish(await inspect_form(self.page),True);return
        if snapshot['otp']:
            self.notice='The code-entry step is ready. Enter the received OTP; it will not be resent automatically.';self.publish(snapshot,True);return
        self.baseline_errors=set(snapshot['errors']);self.begin_attempt();self.submitted_values=[value];self.busy=True;self.publish(snapshot,True)
        try:
            if phone:await self.phone_field(field,value)
            else:await self.fill(field,value)
            # A target may auto-submit on the final digit or blur. Do not send
            # another request if that attempt has already reached the network.
            await asyncio.sleep(.45)
            snapshot=await inspect_form(self.page)
            if self.identity_request_seen() or self.api_rejected or snapshot['otp'] or snapshot['password'] or not snapshot['identity']:
                await self.outcome('identity');return
            button=await self.identity_button(field)
            snapshot=await inspect_form(self.page)
            if self.identity_request_seen() or self.api_rejected or snapshot['otp'] or snapshot['password'] or not snapshot['identity']:
                if button is not None:await button.dispose()
                await self.outcome('identity');return
            if button is None:
                validation=next((f['validation'] for f in snapshot['identity'] if f.get('validation')), '')
                if validation:raise ValueError('The application rejected the number format: '+validation)
                raise ValueError('No enabled, unambiguous phone/username submit button was found. Check the testing browser for the required format or additional fields.')
            # Refresh the bounded authorization window just before the one click.
            self.submit_until=time.monotonic()+10
            try:await button.click(timeout=5000)
            finally:await button.dispose()
            await self.outcome('identity')
        finally:self.busy=False
    async def code(self,value,identity=''):
        snapshot=await inspect_form(self.page);self.configure(snapshot)
        if identity:
            self.masks.append(identity);self.last_identity=identity
            if not snapshot['identity']:raise ValueError('The username field is not available in this step.')
            await self.fill(snapshot['identity'][0],identity)
            snapshot=await inspect_form(self.page);self.configure(snapshot)
        fields=snapshot['otp'] or snapshot['password']
        if not fields or any(f['disabled'] for f in fields):raise ValueError('The OTP/password field is not ready. Submit the phone number first and wait for the code-entry step.')
        if not snapshot['otp'] and len(fields)!=1:raise ValueError('Multiple password fields were detected. Complete this step in the testing browser.')
        otp=bool(snapshot['otp']);value=value.strip() if otp else value
        if not value:raise ValueError('Enter the OTP first.' if otp else 'Enter the password first.')
        if snapshot['identity'] and not otp:
            current=self.page.locator('input,textarea,[contenteditable=true][role=textbox]').nth(snapshot['identity'][0]['index'])
            if not await current.input_value():
                if self.last_identity:await self.fill(snapshot['identity'][0],self.last_identity)
                else:raise ValueError('Enter the username before signing in.')
        if otp and len(fields)>1 and len(value)!=len(fields):raise ValueError('Enter the complete '+str(len(fields))+'-character OTP.')
        if otp and len(fields)==1 and fields[0]['max']>0 and len(value)>fields[0]['max']:raise ValueError('The OTP exceeds the length accepted by the target field.')
        self.masks.append(value);self.baseline_errors=set(snapshot['errors']);self.begin_attempt();self.submitted_values=[value]+([self.last_identity] if not otp and self.last_identity else []);self.busy=True;self.publish(snapshot,True)
        stage='otp' if otp else 'credentials'
        try:
            if otp and len(fields)>1:
                # Clear stale digits before typing; preserve the widget's native keyboard events.
                for field in fields:await self.page.locator('input,textarea,[contenteditable=true][role=textbox]').nth(field['index']).fill('',timeout=4000)
                for field,char in zip(fields,value):
                    if self.identity_request_seen() or self.api_rejected:break
                    await self.fill(field,char,True)
            else:await self.fill(fields[0],value,otp)
            after=await inspect_form(self.page)
            if self.identity_request_seen() or self.api_rejected or await self.complete(after) or (otp and not after['otp']) or (not otp and after['otp']):
                await self.outcome(stage);return
            # Commit Angular/React/custom fields that validate on blur.
            current=after['otp'] if otp else after['password']
            if current:
                locator=self.page.locator('input,textarea,[contenteditable=true][role=textbox]').nth(current[-1]['index'])
                await locator.blur(timeout=4000)
            await asyncio.sleep(.45)
            after=await inspect_form(self.page)
            if self.identity_request_seen() or self.api_rejected or await self.complete(after) or (otp and not after['otp']) or (not otp and after['otp']):
                await self.outcome(stage);return
            button=await self.submit_control(fields[-1],stage)
            after=await inspect_form(self.page)
            if self.identity_request_seen() or self.api_rejected or await self.complete(after) or (otp and not after['otp']) or (not otp and after['otp']):
                if button is not None:await button.dispose()
                await self.outcome(stage);return
            if button is None:raise ValueError('The value was entered, but no enabled, unambiguous verification/sign-in control was found. Complete this step in the testing browser.')
            self.submit_until=time.monotonic()+10
            try:await button.click(timeout=5000)
            finally:await button.dispose()
            await self.outcome(stage)
        finally:self.busy=False
    async def show_browser(self):
        try:
            from browser_visibility import set_window
            await set_window(self.page,'normal')
            await self.page.bring_to_front()
            if __import__('os').name=='nt':
                # Foreground only windows owned by this worker's browser process tree.
                import ctypes,psutil
                pids={p.pid for p in psutil.Process().children(recursive=True)}
                user=ctypes.windll.user32
                user.EnumWindows.argtypes=[ctypes.WINFUNCTYPE(ctypes.c_int,ctypes.c_void_p,ctypes.c_void_p),ctypes.c_void_p]
                user.IsWindowVisible.argtypes=[ctypes.c_void_p];user.ShowWindow.argtypes=[ctypes.c_void_p,ctypes.c_int];user.SetForegroundWindow.argtypes=[ctypes.c_void_p]
                user.GetWindowThreadProcessId.argtypes=[ctypes.c_void_p,ctypes.POINTER(ctypes.c_ulong)]
                @ctypes.WINFUNCTYPE(ctypes.c_int,ctypes.c_void_p,ctypes.c_void_p)
                def foreground(hwnd,_):
                    pid=ctypes.c_ulong();user.GetWindowThreadProcessId(hwnd,ctypes.byref(pid))
                    if pid.value in pids and user.IsWindowVisible(hwnd):user.ShowWindow(hwnd,9);user.SetForegroundWindow(hwnd);return False
                    return True
                user.EnumWindows(foreground,None)
            self.notice='Testing browser tab opened. Complete sign-in there, then continue here.'
        except Exception:
            self.notice='Use the testing Chrome window from the taskbar. Windows may restrict automatic foreground focus.'

    async def execute(self):
        self.audit.auth=True;self.audit.auth_urls.add(self.page.url)
        if self.run.config.get('show_browser',False):await self.show_browser()
        try:self.audit.auth_urls.update(await self.page.locator('form').evaluate_all('(forms)=>forms.map(f=>f.action).filter(Boolean)'))
        except Exception:pass
        self.run.progress('Authentication','Waiting for the current sign-in step; other Chrome windows have a separate session',30)
        self.publish(await inspect_form(self.page),True)
        deadline=time.monotonic()+int(self.run.config.get('auth_wait_seconds',900));stable=0
        try:
            while time.monotonic()<deadline and not self.run.cancel.is_set():
                consent=getattr(self.audit,'consent',None)
                if consent:await consent.recover(self.page)
                snapshot=await inspect_form(self.page)
                if self.api_rejected:self.reject(self.api_error)
                elif snapshot['errors']:self.reject(snapshot['errors'][0])
                if self.accepted or await self.complete(snapshot):
                    stable+=1
                    if self.accepted or stable>=2:
                        self.run.add('Authentication',safe_url(self.page.url),'Authenticated browser continuation','Sign-in completes before protected checks start','The login view is no longer detected and the destination is available. This does not prove every role permission.','Passed')
                        return True
                else:stable=0
                self.publish(snapshot)
                try:cmd=self.audit.commands.get_nowait()
                except queue.Empty:await asyncio.sleep(.2);continue
                action=cmd.get('action');value=str(cmd.get('value',''))
                try:
                    if action=='show_browser':
                        await self.show_browser();continue
                    if action=='skip_login':
                        self.run.add('Authentication',safe_url(self.page.url),'Login not provided','A signed-in session is available','Sign-in was skipped; protected modules remain untested.','Blocked');return False
                    if action=='identity':await self.identity(value)
                    elif action in ('secret','credentials'):await self.code(value,str(cmd.get('identity','')))
                    elif action=='continue':
                        if value:await self.code(value,str(cmd.get('identity','')))
                        elif not await self.complete(snapshot):self.notice=self.error or 'Sign-in is not complete. Enter the current required value or finish in the testing browser; no request was resubmitted.';self.publish(snapshot,True)
                except Exception as e:
                    self.busy=False
                    self.error=self.clean(str(e)) if isinstance(e,ValueError) else 'The value could not be entered/submitted in the current target field. Complete this step in the testing browser.'
                    self.kind='input';self.publish(await inspect_form(self.page),True)
                finally:
                    self.busy=False
                    if not self.accepted and not self.page.is_closed():self.publish(await inspect_form(self.page),True)
            self.run.add('Authentication','Login','Authentication continuation','A usable signed-in session is available','Sign-in timed out or the scan was stopped. Protected modules remain untested.','Blocked');return False
        finally:
            self.audit.auth=False;self.run.event('auth_done');self.masks.clear();self.submitted_values.clear();self.last_identity=''
            # Discard stale button clicks and credential commands from this completed attempt.
            while True:
                try:self.audit.commands.get_nowait()
                except queue.Empty:break
