from __future__ import annotations
import asyncio, hashlib, json, os, re, time, urllib.parse
from collections import deque
from pathlib import Path
from model import atomic_json, redact, safe_url
from policy import origin, navigation_allowed, request_policy, validate_url
from navigation import Explorer,canonical
from authentication import AuthController,inspect_form

ROOT=Path(__file__).resolve().parent.parent
DOM_ANALYSIS=r'''() => {
 const visible=e=>{const s=getComputedStyle(e),r=e.getBoundingClientRect();return s.display!=='none'&&s.visibility!=='hidden'&&Number(s.opacity)!==0&&r.width>0&&r.height>0};
 const label=e=>(e.getAttribute('aria-label')||e.getAttribute('name')||e.id||e.tagName).slice(0,100);
 const scrollingAncestor=e=>{for(let p=e.parentElement;p;p=p.parentElement){if(/auto|scroll/.test(getComputedStyle(p).overflowX))return true}return false};
 const els=[...document.querySelectorAll('body *')].filter(visible).slice(0,2500);
 const overflow=els.filter(e=>{const r=e.getBoundingClientRect();return (r.right>innerWidth+3||r.left< -3)&&!scrollingAncestor(e)&&getComputedStyle(e).position!=='fixed'}).slice(0,15).map(label);
 const controls=els.filter(e=>e.matches('button,input:not([type=hidden]),select,textarea,[role=button]')).slice(0,150);
 const overlap=[];
 for(let i=0;i<controls.length;i++)for(let j=i+1;j<controls.length;j++){
  const a=controls[i],b=controls[j];if(a.contains(b)||b.contains(a))continue;
  const x=a.getBoundingClientRect(),y=b.getBoundingClientRect();const area=Math.max(0,Math.min(x.right,y.right)-Math.max(x.left,y.left))*Math.max(0,Math.min(x.bottom,y.bottom)-Math.max(x.top,y.top));
  if(area>40&&area/Math.min(x.width*x.height,y.width*y.height)>.45&&overlap.length<10)overlap.push([label(a),label(b)]);
 }
 const images=[...document.images].filter(e=>visible(e)&&e.complete&&e.naturalWidth===0).slice(0,20).map(e=>({name:e.alt||label(e),src:e.currentSrc||e.src}));
 const fields=[...document.querySelectorAll('input,textarea,select')].filter(visible).slice(0,40).map(e=>({tag:e.tagName,type:e.type||'',name:label(e),required:e.required,min:e.getAttribute('min'),max:e.getAttribute('max'),minLength:e.getAttribute('minlength'),maxLength:e.getAttribute('maxlength'),pattern:!!e.getAttribute('pattern'),hasLabel:!!(e.labels&&e.labels.length)||!!e.getAttribute('aria-label')||!!e.getAttribute('aria-labelledby')}));
 return {title:document.title,bodyTextLength:(document.body?.innerText||'').trim().length,bodyChildren:document.body?.children.length||0,viewport:!!document.querySelector('meta[name=viewport]'),pageWidth:document.documentElement.scrollWidth,width:innerWidth,overflow,overlap,images,fields,links:[...document.querySelectorAll('a[href]')].map(a=>a.href).filter(Boolean).slice(0,400),constraints:fields.filter(e=>e.required||e.min!==null||e.max!==null||e.minLength!==null||e.maxLength!==null)};
}'''

class BrowserAudit:
<<<<<<< HEAD
    def __init__(self,run,commands,zap_proxy=None,passive_capture=None):
        self.run=run;self.commands=commands;self.proxy=None;self.passive_capture=passive_capture;self.auth=False;self.browser=None
        self.blocked=set();self.blocked_requests_count=0;self.observed=set();self.responses=[];self.schemas=[];self.pending=set();self.root=run.config.get('url','')
        self.errors=set();self.auth_urls=set();self.records={};self.request_context={};self.viewports=[(360,800),(390,844),(430,932),(768,1024),(1024,768),(1280,800),(1440,900),(1920,1080)]
=======
    def __init__(self,run,commands,zap_proxy=None):
        self.run=run;self.commands=commands;self.proxy=zap_proxy;self.auth=False;self.browser=None
        self.blocked=set();self.blocked_requests_count=0;self.observed=set();self.responses=[];self.schemas=[];self.pending=set();self.root=run.config.get('url','')
        self.errors=set();self.auth_urls=set();self.records={};self.viewports=[(360,800),(390,844),(430,932),(768,1024),(1024,768),(1280,800),(1440,900),(1920,1080)]
>>>>>>> origin/main
        self.capture_done=set();self.context=None;self.quality_pages=set()
        self.crawler=None;self.page=None;self.request_sequence=0;self.documents={};self.page_read_operations=set()
        self.auth_requests=set();self.trusted_api_origins=set()
        self.inflight={};self.document_sequence=0;self.auth_controller=None
        from browser_addons import BrowserTools
        self.addons=BrowserTools(self)
        from live_view import LiveView
        self.live=LiveView(self)
    def api_busy(self,page):return sum(p==page for p in self.inflight.values())
    def is_api(self,url,kind):
        p=urllib.parse.urlsplit(url);path=p.path.lower()
        return kind in ('fetch','xhr') and not re.search(r'\.(?:js|css|map|png|jpe?g|gif|webp|svg|woff2?|mp4|webm)$',path) and not re.search(r'/(?:assets|static|cesium)/',path)
    def api_stats(self):
        rows=self.run.api_results
        return {'api_calls':len(rows),'api_endpoints':len({(r['method'],r['url']) for r in rows}),
            'api_errors':sum(int(r.get('status') or 0)>=400 for r in rows),'requests_blocked':len(self.blocked),'post_read_endpoints':len(self.page_read_operations)}
    async def handle_popup(self,page):
        if page==self.page or self.auth:return
        try:
            await page.wait_for_load_state('domcontentloaded',timeout=5000)
            if self.crawler:self.crawler.add_url(page.url,'Page opened in a new tab','Link',self.page.url)
        except Exception:pass
        finally:
            try:await page.close()
            except Exception:pass
    async def route(self,route):
        q=route.request
        try:page_url=q.frame.url
        except Exception:page_url=''
        # No cookies, authorization headers or body values are written to results.
        headers=q.headers
        self.addons.observe_headers(q,headers)
<<<<<<< HEAD
        try:body=q.post_data if q.method in ('POST','PUT','PATCH','DELETE') else None
        except (UnicodeError,ValueError):body='[unsupported binary body]'
        assisted=bool(self.auth_controller and self.auth_controller.matches_submit(q))
        allowed,reason=request_policy(q.method,q.url,q.resource_type,self.root,self.auth,q.url in self.auth_urls or assisted,page_url=page_url,content_type=headers.get('content-type',''),post_data=body,trusted_api_origins=self.trusted_api_origins)
        gate=getattr(self,'write_gate',None)
        if not allowed and gate and gate.allows(q):allowed=True;reason='one-shot owned UI CRUD operation'
        if allowed:
            self.request_context[q]={'page':safe_url(q.url if q.resource_type=='document' else page_url),'module':self.run.current_module}
=======
        try:body=q.post_data if q.method=='POST' else None
        except (UnicodeError,ValueError):body='[unsupported binary body]'
        assisted=bool(self.auth_controller and self.auth_controller.matches_submit(q))
        allowed,reason=request_policy(q.method,q.url,q.resource_type,self.root,self.auth,q.url in self.auth_urls or assisted,page_url=page_url,content_type=headers.get('content-type',''),post_data=body,trusted_api_origins=self.trusted_api_origins)
        if allowed:
>>>>>>> origin/main
            if self.auth_controller:self.auth_controller.observe_request(q,reason)
            if q.method=='POST' and reason=='user-assisted authentication endpoint':self.auth_requests.add(q)
            if self.is_api(q.url,q.resource_type) or q.resource_type in ('script','stylesheet','document'):
                try:self.inflight[q]=q.frame.page
                except Exception:pass
            if q.method=='POST' and reason.startswith('ordinary target-page'):
                key=(q.method,q.url)
                if key not in self.page_read_operations:
                    self.page_read_operations.add(key)
                    self.run.add('API / Coverage',safe_url(q.url),'Dashboard data request allowed','Ordinary page data reads can run without enabling unknown writes',reason+'. Only the page-generated request is forwarded; no additional test POST is generated.','Skipped',confidence='Inferred read intent; not a safety proof')
            try:await route.continue_()
            except Exception:self.inflight.pop(q,None)
        else:
            self.blocked_requests_count+=1
            key=(q.method,q.url);self.blocked.add(key)
            if key not in self.observed:
                self.observed.add(key)
                block={'method':q.method,'url':safe_url(q.url),'type':q.resource_type,'page':safe_url(page_url),'reason':reason}
                self.run.network_blocks.append(block);self.run.event('network_block',request=block)
                self.run.add('Safety / Coverage',safe_url(q.url),'Request blocked by observation policy','Unknown or suspicious write operations are held back',f'{q.method}: {reason}. A dependent page may show unavailable data. See API calls / blocked-requests.json for this request.','Blocked',evidence=['blocked-requests.json'])
            try:await route.abort('blockedbyclient')
            except Exception:pass
    def spawn(self,coro):
        task=asyncio.create_task(coro);self.pending.add(task);task.add_done_callback(self.pending.discard)
    def response(self,res):
        # Record main-document headers immediately; body inspection is asynchronous.
        try:
            q=res.request
            if q in self.auth_requests and 200<=res.status<400:self.trusted_api_origins.add(origin(q.url))
            if q.resource_type=='document' and q.frame.parent_frame is None:
                self.document_sequence+=1
                self.documents[q.frame.page]={'url':q.url,'status':res.status,'method':q.method,'sequence':self.document_sequence}
        except Exception:pass
        self.spawn(self.inspect_response(res))
    async def inspect_response(self,res):
        q=res.request;key=(q.method,q.url,res.status)
        try:
            timing=q.timing;ms=max(0,timing.get('responseEnd',0))
            self.request_sequence+=1
<<<<<<< HEAD
            item={'id':f'REQ-{self.request_sequence}','url':safe_url(q.url),'method':q.method,'status':res.status,'type':q.resource_type,'duration_ms':round(ms,2),'page':self.request_context.get(q,{}).get('page') or (safe_url(q.frame.url) if q.frame else '')}
=======
            item={'id':f'REQ-{self.request_sequence}','url':safe_url(q.url),'method':q.method,'status':res.status,'type':q.resource_type,'duration_ms':round(ms,2),'page':safe_url(q.frame.url) if q.frame else ''}
>>>>>>> origin/main
            self.records[q]=item
            if len(self.run.requests)<5000:self.run.requests.append(item)
            api=self.is_api(q.url,q.resource_type);item['is_api']=api
            if api:
                self.run.api_results.append(item)
                self.run.event('api',request=item)
            p=urllib.parse.urlsplit(q.url)
            # API bodies are used transiently for schema checks and never stored as evidence.
            headers=await res.all_headers();ct=headers.get('content-type','')
<<<<<<< HEAD
            if self.passive_capture:self.passive_capture.observe(q.url,q.method,res.status,headers,q.resource_type)
=======
>>>>>>> origin/main
            suite=getattr(self.run,'quality',None)
            if suite and origin(q.url)==origin(self.root):suite.response(q.url,res.status,headers,is_api=api,is_image=q.resource_type=='image',is_document=q.resource_type=='document' and q.frame.parent_frame is None)
            if self.auth_controller:await self.auth_controller.observe_response(res,ct)
            await self.addons.script(res,ct)
            if 'text/event-stream' in ct:self.inflight.pop(q,None)
            if ('json' in ct and origin(q.url)==origin(self.root) and q.method!='HEAD' and res.status not in (204,205,304)):
                body=await res.body()
                if len(body)<2*1024*1024:
                    try:
                        data=json.loads(body)
                        if suite and api:suite.response(q.url,res.status,headers,data=data)
                        if isinstance(data,dict) and ('openapi' in data or 'swagger' in data):self.schemas.append((q.url,data))
                        if len(self.responses)<200:self.responses.append((q.method,q.url,res.status,ct,data))
                    except (ValueError,UnicodeError):
                        if api and res.status<400 and key not in self.observed:
                            self.observed.add(key)
                            self.run.add('API',safe_url(q.url),'API returned invalid JSON','A response labeled JSON can be read as JSON',f'{q.method} returned HTTP {res.status}, but its JSON body could not be parsed. Body values were not saved.','Failed',severity='Medium',page_url=item['page'],evidence=[item['id']],steps_to_reproduce=f"Open {item['page']}; inspect the {q.method} request to {safe_url(q.url)}.")
<<<<<<< HEAD
            if key in self.observed and res.status<500:return
=======
            if key in self.observed:return
>>>>>>> origin/main
            if api and res.status<400:
                self.observed.add(key)
                self.run.add('API',safe_url(q.url),'API request completed','The normal page request receives a successful response',f'{q.method} returned HTTP {res.status}. This checks request success; business data rules need an API specification or expected values.','Passed')
            if res.status>=500:
                self.observed.add(key)
<<<<<<< HEAD
                self.run.add('API' if api else 'Runtime',safe_url(q.url),'Server error response','Observed normal requests do not return server errors',f'{q.method} returned HTTP {res.status}. Response content omitted.','Failed',severity='High' if q.resource_type=='document' else 'Medium',module_name=self.request_context.get(q,{}).get('module',self.run.current_module),page_url=item['page'],request_id=item['id'],issue_key='http|'+q.method+'|'+safe_url(q.url)+'|'+str(res.status),evidence=[item['id']],steps_to_reproduce=f"Open {item['page']}; inspect the {q.method} request to {safe_url(q.url)}.")
=======
                self.run.add('API' if api else 'Runtime',safe_url(q.url),'Server error response','Observed normal requests do not return server errors',f'{q.method} returned HTTP {res.status}. Response content omitted.','Failed',severity='High' if q.resource_type=='document' else 'Medium',page_url=item['page'],evidence=[item['id']],steps_to_reproduce=f"Open {item['page']}; inspect the {q.method} request to {safe_url(q.url)}.")
>>>>>>> origin/main
            elif res.status>=400:
                self.observed.add(key)
                status='Needs Review' if q.resource_type in ('fetch','xhr') or res.status in (401,403,429) else 'Failed'
                hint=' Login/session may be missing or expired. Complete login inside the AuditPilot testing browser; other Chrome windows use a separate session.' if res.status==401 else ' The current account may lack permission, or the server rejected the request.' if res.status==403 else ' Authentication/validation errors may be expected; application intent requires review.'
                self.run.add('API' if api else 'Assets',safe_url(q.url),'HTTP error observation','Response status matches the intended operation',f'{q.method} returned HTTP {res.status}.'+hint,'Needs Review' if self.auth else status,severity='Low')
            if q.resource_type=='document' and origin(q.url)==origin(self.root):
                headers=await res.all_headers()
                for header,fix in [('content-security-policy','Define a policy appropriate to the application.'),('x-content-type-options','Set X-Content-Type-Options: nosniff.'),('referrer-policy','Set an appropriate Referrer-Policy.')]:
                    hkey=('header',origin(q.url),header)
                    if hkey not in self.observed:
                        self.observed.add(hkey);present=bool(headers.get(header))
                        self.run.add('Security / Headers',safe_url(q.url),header,'Applicable browser security header is configured','Header present' if present else 'Header not observed; applicability and application context require review.','Passed' if present else 'Needs Review',severity='Informational' if present else 'Low',remediation=fix)
                cors=headers.get('access-control-allow-origin','')
                if cors=='*' and headers.get('access-control-allow-credentials','').lower()=='true':
                    self.run.add('Security / CORS',safe_url(q.url),'Inconsistent credentialed CORS configuration','Credentialed CORS uses a specific trusted origin','Wildcard origin and allow-credentials were both observed. Browsers reject this combination; data exposure is not demonstrated.','Needs Review',severity='Low',remediation='Use a validated allowlist with specific origins when credentials are required.')
        except Exception:pass
    def request_failed(self,q):
        self.inflight.pop(q,None)
        if (q.method,q.url) in self.blocked:return
        error=q.failure or 'Network failure';key=('network',q.url,error)
        if key in self.observed:return
        self.observed.add(key)
        self.run.add('Network',safe_url(q.url),'Request did not complete','Observed request completes',str(error),'Skipped' if 'ABORTED' in str(error) else 'Needs Review',severity='Low')
    def request_finished(self,q):
        self.inflight.pop(q,None)
        item=self.records.get(q)
        if item is not None:
            item['duration_ms']=round(max(0,q.timing.get('responseEnd',0)),2)
            if item.get('is_api'):self.run.event('api',request=item)
    def page_error(self,error):
        text=str(error);url=safe_url(self.page.url if self.page else self.root);key=(url,text[:300])
        if key not in self.errors:
<<<<<<< HEAD
            self.errors.add(key);self.run.add('Runtime',url,'Unhandled JavaScript exception','No unhandled browser exception',text,'Failed',severity='Medium',page_url=url,evidence=['runtime-events.json'],issue_key='js|'+url+'|'+text[:300])
=======
            self.errors.add(key);self.run.add('Runtime',url,'Unhandled JavaScript exception','No unhandled browser exception',text,'Failed',severity='Medium',page_url=url)
>>>>>>> origin/main
    def console_message(self,message):
        suite=getattr(self.run,'quality',None)
        try:url=message.page.url if message.page else self.page.url
        except Exception:url=self.root
        sensitive=bool(re.search(r'otp|password|bearer|secret|token|aadha+a?r',message.text,re.I))
        if suite:suite.console(url,message.type,sensitive)
<<<<<<< HEAD
        if message.type in ('error','warning'):
            related=[r['id'] for r in self.run.api_results if r.get('page')==safe_url(url) and int(r.get('status') or 0)>=400][-5:]
            events=self.run.discovery.setdefault('runtime_events',[])
            events.append({'page':safe_url(url),'module':self.run.current_module,'type':message.type,'message':'Message withheld for privacy' if sensitive or suite else message.text[:500],'related_requests':related,'action':self.run.current_steps[-1] if self.run.current_steps else None})
            atomic_json(self.run.path/'runtime-events.json',events)
=======
>>>>>>> origin/main
        if message.type=='error' and 'Failed to load resource' not in message.text:
            # A console log is not an uncaught exception. Keep it as review unless a separate observable failure proves the defect.
            text='Message withheld for privacy.' if sensitive or suite else message.text[:500]
            key=(safe_url(url),'console',text)
            if key not in self.errors:
                self.errors.add(key);self.run.add('Runtime',safe_url(url),'Browser console error','No unexpected console errors',text,'Needs Review',severity='Medium',confidence='Unverified console observation')
    async def quality_probe(self,page):
        data=await page.evaluate((ROOT/'resources/quality-dom.js').read_text(encoding='utf-8'))
        suite=getattr(self.run,'quality',None)
        for image in data.get('images',[]):
            image['bytes']=image.get('bytes') or (suite.resource_sizes.get(image.get('url',''),0) if suite else 0)
            image.pop('url',None)
        return data
    async def is_login(self,page):
        try:
            state=await inspect_form(page)
            return state['needed'] and not state['missing'] and self.documents.get(page,{}).get('status') not in (404,410)
        except Exception:return False
    async def authentication(self,page):
        if not await self.is_login(page):return True
        controller=AuthController(self,page);self.auth_controller=controller
        try:return await controller.execute()
        finally:self.auth_controller=None;self.auth=False
    async def screenshot(self,page,slug,quality_data=None):
        try:
            path=self.run.path/'evidence'/(slug+'.png')
            masks=[page.locator('input,textarea,[data-private],[data-sensitive]')]
            if getattr(self.run,'quality',None):
                data=quality_data if quality_data is not None else await self.quality_probe(page)
                masks.extend(page.locator(selector) for selector in data.get('privacy_selectors',[]))
            # Best-effort masks for sampled visible email/Aadhaar candidates; other displayed data may remain.
            await page.screenshot(path=str(path),full_page=True,animations='disabled',caret='initial',timeout=15000,
                mask=masks)
            return 'evidence/'+path.name
        except Exception:return ''
    async def analyze(self,page,slug):
<<<<<<< HEAD
        self.run.current_viewport=dict(page.viewport_size or {})
=======
>>>>>>> origin/main
        info=await page.evaluate(DOM_ANALYSIS)
        suite=getattr(self.run,'quality',None);quality_data=None
        if suite:
            try:quality_data=await self.quality_probe(page)
            except Exception as e:
                self.run.add('Quality / Coverage',safe_url(page.url),'Fixed page probes unavailable','Read-only page probes can run',f'{type(e).__name__}: page probe could not run; fixed rows remain present and unverified.','Blocked')
        shot=await self.screenshot(page,slug,quality_data)
        if suite and quality_data is not None and slug.endswith('-desktop') and slug not in self.quality_pages:
            self.quality_pages.add(slug)
            suite.page(safe_url(page.url),quality_data,[shot] if shot else [])
        if shot and not self.run.config.get('skip_external_workers'):
            from visual import compare
            size=page.viewport_size or {}
<<<<<<< HEAD
            self.run.current_viewport=dict(size)
=======
>>>>>>> origin/main
            await asyncio.to_thread(compare,self.run,self.run.path/shot,page.url,slug,size.get('width',0),size.get('height',0))
        ev=[shot] if shot else []
        width=info['width'];module=f'{safe_url(page.url)} @ {width}px'
        if not info['viewport']:self.run.add('Responsive',module,'Viewport declaration','Mobile viewport is declared','No meta viewport declaration observed.','Needs Review',severity='Low',evidence=ev)
<<<<<<< HEAD
        bad=info['pageWidth']>width+3;confirmed_overflow=False
        if bad and info['overflow']:
            samples=[info]
            for _ in range(2):
                await page.wait_for_timeout(180);samples.append(await page.evaluate(DOM_ANALYSIS))
            confirmed_overflow=all(x['width']==width and x['pageWidth']>width+3 and x['overflow']==info['overflow'] for x in samples)
        self.run.add('Responsive',module,'Horizontal layout overflow','Document fits the viewport without unintended horizontal scrolling',f"Viewport {width}px; content {info['pageWidth']}px. Candidates: {', '.join(info['overflow']) or 'none'}.",'Failed' if confirmed_overflow else 'Needs Review' if bad else 'Passed',severity='Medium' if bad else 'Informational',confidence='Confirmed across three settled samples' if confirmed_overflow else 'Probable' if bad else 'Confirmed',evidence=ev,issue_key='overflow|'+safe_url(page.url)+'|'+','.join(sorted(info['overflow'])),page_url=safe_url(page.url),steps_to_reproduce=f'Open {safe_url(page.url)} at {width}px viewport width. Inspect document-level horizontal scrolling and the recorded overflowing elements.')
=======
        bad=info['pageWidth']>width+3
        self.run.add('Responsive',module,'Horizontal layout overflow','Document fits the viewport without unintended horizontal scrolling',f"Viewport {width}px; content {info['pageWidth']}px. Candidates: {', '.join(info['overflow']) or 'none'}.",'Needs Review' if bad else 'Passed',severity='Medium' if bad else 'Informational',confidence='Probable' if bad else 'Confirmed',evidence=ev,remediation='Review wide elements, minimum widths, tables and intentional scroll containers.')
>>>>>>> origin/main
        if info['overlap']:self.run.add('UI',module,'Overlapping interactive controls','Interactive controls are reachable without unintended overlap',json.dumps(info['overlap'])+'; intentional overlays may be valid.','Needs Review',severity='Medium',confidence='Probable',evidence=ev)
        for image in info['images']:self.run.add('Assets',module,'Broken rendered image','Visible images load',f"Image {image['name']} failed to decode/load: {safe_url(image['src'])}",'Failed',severity='Low',evidence=ev)
        if info['bodyTextLength']<5 and info['bodyChildren']<3:
            self.run.add('UI',module,'Possibly blank page','The visited page renders its expected content','Very little rendered content detected; application intent or blocked requests may explain this.','Needs Review',severity='Medium',confidence='Probable',evidence=ev)
        for field in info['fields']:
            if not field['hasLabel'] and field['type'] not in ('submit','button','hidden'):
                key=('label',page.url,field['name'])
                if key not in self.observed:
                    self.observed.add(key);self.run.add('Accessibility',module,'Form control accessible label','Inputs have an associated or accessible label',f"Control {field['name']} has no detected label. Placeholder text alone is insufficient.",'Needs Review',severity='Low',evidence=ev)
        return info
    async def constraints(self,page):
        # Detached native controls: never dispatch app events or submit business forms.
        checks=await page.evaluate(r"""() => {
          const visible=e=>!!e.getClientRects().length&&getComputedStyle(e).visibility!=='hidden';
          return [...document.querySelectorAll('input,select,textarea')].filter(e=>visible(e)&&!e.disabled&&!e.readOnly&&!['hidden','password','file','submit','button','reset','radio'].includes(e.type)).slice(0,60).flatMap(e=>{
            const f=e.cloneNode(true);f.removeAttribute('id');f.removeAttribute('form');f.removeAttribute('name');const out=[];
            const name=(e.getAttribute('aria-label')||e.name||e.id||e.type).slice(0,80);
            const probe=(kind,prop,expect)=>out.push({name,kind,invalid:f.validity[prop],expect});
            if(e.required){if(e.type==='checkbox')f.checked=false;else if(e.tagName==='SELECT'){const o=[...f.options].find(o=>o.value==='');if(o)f.value='';else return out;}else f.value='';probe('required','valueMissing','An empty required field is rejected');}
            if(e.type==='email'){f.value='invalid-email';probe('email','typeMismatch','An invalid email format is rejected');}
            if(e.type==='url'){f.value='not-a-url';probe('URL','typeMismatch','An invalid URL format is rejected');}
            if(['number','range'].includes(e.type)&&e.type==='number'){
              if(e.min!==''&&Number.isFinite(Number(e.min))){f.value=String(Number(e.min)-1);probe('minimum','rangeUnderflow','Below-minimum value is rejected');}
              if(e.max!==''&&Number.isFinite(Number(e.max))){f.value=String(Number(e.max)+1);probe('maximum','rangeOverflow','Above-maximum value is rejected');}
            }
            // Native pattern oracle: only record an example the browser actually rejects.
            if(e.pattern){for(const candidate of ['!','xxx','123',' ']){f.value=candidate;if(f.validity.patternMismatch){probe('pattern','patternMismatch','A value outside the declared pattern is rejected');break;}}}
            return out;
          });
        }""")
        for c in checks:
            self.run.add('Validation',safe_url(page.url),f"Field {c['kind']} rule: {c['name']}",c['expect'],f"A copy of the field {'rejected the invalid value as expected' if c['invalid'] else 'did not reject the invalid value'}. Browser-native rule only; no live form submission or server-side assertion.",'Passed' if c['invalid'] else 'Needs Review',expectation_source='The field rules declared in the page HTML')
    async def expand_navigation(self,page):
        """Only explicitly identified menu expanders; arbitrary buttons are never explored."""
        selectors='button[aria-expanded=false][aria-controls],button[aria-label="Menu" i],button[aria-label="Open menu" i],button[aria-label="Toggle navigation" i]'
        controls=page.locator(selectors)
        for i in range(min(await controls.count(),6)):
            button=controls.nth(i)
            try:
                if not await button.is_visible():continue
                name=(await button.get_attribute('aria-label') or await button.inner_text()).strip()[:100]
                if not re.search(r'menu|navigation|sidebar',name,re.I):continue
                previous=await button.get_attribute('aria-expanded')
                await button.click(timeout=2000);await page.wait_for_timeout(150)
                after=await button.get_attribute('aria-expanded')
                self.run.add('Functional / Navigation',safe_url(page.url),'Navigation menu interaction','An identified navigation menu responds to activation',f'Menu {name}: aria-expanded {previous} → {after}. Visual content remains subject to layout review.','Passed' if previous!=after and after is not None else 'Needs Review')
            except Exception:
                self.run.add('Functional / Navigation',safe_url(page.url),'Navigation menu interaction','Identified menu is actionable','Menu could not be activated within its time budget.','Needs Review')
    async def axe(self,page):
        script=ROOT/'tools'/'axe.min.js'
        if not script.exists():
            self.run.add('Accessibility','Runtime','axe-core scan','Bundled axe-core is available','axe-core component absent; label/layout checks still run.','Blocked');return
        try:
            await page.add_script_tag(path=str(script))
            result=await page.evaluate("async () => {const r=await axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21aa']}});return {passes:r.passes.length,incomplete:r.incomplete.length,violations:r.violations.map(v=>({id:v.id,impact:v.impact,help:v.help,helpUrl:v.helpUrl,nodes:v.nodes.map(n=>n.target).slice(0,8)}))}}")
            for v in result['violations'][:30]:self.run.add('Accessibility',safe_url(page.url),v['help'],'Applicable automated accessibility rules pass',f"axe {v['id']}; affected selectors {json.dumps(v['nodes'])}",'Failed',severity='Medium' if v['impact'] in ('critical','serious') else 'Low',page_url=safe_url(page.url),evidence=[v['helpUrl']],steps_to_reproduce='Open '+safe_url(page.url)+'; run the accessibility rule '+v['id']+' and inspect the affected selectors.',remediation='Follow the linked rule guidance and verify with keyboard/screen-reader testing.')
            self.run.add('Accessibility',safe_url(page.url),'Automated accessibility scan','Applicable automated rules are evaluated',f"{result['passes']} rules passed; {len(result['violations'])} violations; {result['incomplete']} incomplete rule assessments. This is not a full accessibility certification.",'Passed' if not result['incomplete'] else 'Needs Review')
        except Exception as e:self.run.add('Accessibility',safe_url(page.url),'Automated accessibility scan','axe-core completes',type(e).__name__+'; scan could not finish.','Blocked')
    async def schemas_check(self):
        if not self.schemas:
            self.run.add('API / Contract','API','API contract discovery','OpenAPI contract is available in source or observed traffic','No valid OpenAPI contract discovered. Traffic status/timing checks still ran; response semantics are unverified.','Blocked');return
        try:import jsonschema
        except ImportError:return
        validated=set()
        for spec_url,schema in self.schemas:
            for method,url,status,ct,data in self.responses:
                path=urllib.parse.urlsplit(url).path
                for template,ops in schema.get('paths',{}).items():
                    regex='^'+re.sub(r'\{[^}]+\}',r'[^/]+',template)+'$'
                    if not re.search(regex,path) and not re.search(regex,path[path.find(template.split('{')[0]):]):continue
                    op=ops.get(method.lower())
                    if not op:continue
                    response=op.get('responses',{}).get(str(status)) or op.get('responses',{}).get(str(status)[0]+'XX') or op.get('responses',{}).get('default')
                    if not response:continue
                    candidate=response.get('content',{}).get(ct.split(';')[0],{}).get('schema') or response.get('schema')
                    key=(method,safe_url(url),status)
                    if not candidate or key in validated:continue
                    validated.add(key)
                    if '$ref' in json.dumps(candidate):
                        self.run.add('API / Contract',safe_url(url),'Response contract with references','Contract references are safely resolved','Referenced schema validation is not supported by this build; external references are not fetched.','Blocked');continue
                    try:
                        validator=jsonschema.Draft202012Validator(candidate);errors=list(validator.iter_errors(data))
                        self.run.add('API / Contract',safe_url(url),'Observed response schema','Response matches the declared schema','Response matches declared inline schema' if not errors else f'{len(errors)} schema mismatches; values omitted. Paths: '+', '.join('/'.join(map(str,e.path)) for e in errors[:6]),'Passed' if not errors else 'Failed',severity='Medium' if errors else 'Informational',expectation_source='Discovered OpenAPI contract; inline JSON Schema constraints')
                    except Exception:self.run.add('API / Contract',safe_url(url),'Response schema validator','Contract is supported','Schema dialect/construct could not be validated safely.','Blocked')
        if not validated:self.run.add('API / Contract','Coverage','Contract operation coverage','Observed operations can be matched to a supported schema','Contract found, but no observed operation matched a supported inline response schema. Unexercised endpoints remain untested.','Blocked')
    def load_source_schemas(self):
        source=self.run.config.get('source')
        if not source:return
        from discovery import bounded_files
        for p in bounded_files(source,15000):
            if p.suffix in ('.json','.yaml','.yml') and re.search(r'openapi|swagger',p.name,re.I) and p.stat().st_size<2*1024*1024:
                try:
                    if p.suffix=='.json':d=json.loads(p.read_text(encoding='utf-8'))
                    else:
                        import yaml
                        d=yaml.safe_load(p.read_text(encoding='utf-8'))
                    if isinstance(d,dict) and ('openapi' in d or 'swagger' in d):self.schemas.append((str(p),d))
                except Exception:pass
    async def execute(self):
        from playwright.async_api import async_playwright
        self.load_source_schemas();validate_url(self.root)
        async with async_playwright() as pw:
            args={'headless':self.run.config.get('headless',False),'args':['--disable-extensions','--disable-background-networking']}
            if os.name=='nt':args['chromium_sandbox']=True
            args['args']+=self.run.config.get('extra_browser_args',[])[:8]+self.addons.chrome_args()
<<<<<<< HEAD
            if not args['headless'] and not self.run.config.get('show_browser',False):args['args'].append('--start-minimized')
=======
>>>>>>> origin/main
            from browser_runtime import resolve_browser
            exe,label=resolve_browser(pw.chromium.executable_path)
            args['executable_path']=exe
            self.run.event('browser_status',status='Opening',message='Opening '+label+' in a separate testing profile.')
<<<<<<< HEAD
            self.run.progress('Browser','Starting a separate testing session. View testing flow opens its Chrome window when needed.',25)
            # Isolated testing browser bypasses scanner and system proxy settings.
            args['args'].append('--no-proxy-server')
            self.browser=await pw.chromium.launch(**args)
            self.run.tool_versions['Chromium']=self.browser.version
            self.context=await self.browser.new_context(viewport={'width':1440,'height':900},ignore_https_errors=bool(self.proxy),service_workers='block',accept_downloads=False)
            from interaction_guards import InteractionGuards
            self.guards=InteractionGuards(self);await self.guards.install()
            await self.context.route('**/*',self.route)
            await self.live.open()
            page=await self.context.new_page();self.page=page;page.set_default_timeout(8000)
            from browser_visibility import background
            await background(self,page)
            if self.run.config.get('show_browser',False):await page.bring_to_front()
            self.run.event('browser_status',status='Open',message='Testing session is running. View testing flow opens the same Chrome session; login remains available here.')
=======
            self.run.progress('Browser','Opening visible testing Chrome. No normal Chrome profile/session is attached.',25)
            if self.proxy:args['proxy']={'server':self.proxy}
            self.browser=await pw.chromium.launch(**args)
            self.run.tool_versions['Chromium']=self.browser.version
            self.context=await self.browser.new_context(viewport={'width':1440,'height':900},ignore_https_errors=bool(self.proxy),service_workers='block',accept_downloads=False)
            await self.context.route('**/*',self.route)
            await self.live.open()
            page=await self.context.new_page();self.page=page;page.set_default_timeout(8000)
            await page.bring_to_front()
            self.run.event('browser_status',status='Open',message='Testing Chrome is open. Use its application tab and AuditPilot Live testing tab to watch progress.')
>>>>>>> origin/main
            self.context.on('response',self.response);self.context.on('requestfailed',self.request_failed);self.context.on('requestfinished',self.request_finished)
            page.on('pageerror',self.page_error)
            page.on('console',self.console_message)
            self.context.on('page',lambda p:self.spawn(self.handle_popup(p)))
<<<<<<< HEAD
            self.context.on('dialog',lambda d:self.spawn(self.guards.native_dialog(d)))
=======
            self.context.on('dialog',lambda d:self.spawn(d.dismiss()))
>>>>>>> origin/main
            try:
                await page.goto(self.root,wait_until='domcontentloaded',timeout=35000)
                await page.wait_for_timeout(1200)
                self.auth=False
                if not await self.authentication(page):return
                # An application may redirect from / to a canonical same-origin dashboard.
                if origin(page.url)!=origin(self.root):
                    self.run.add('Discovery','Redirect','Target origin changed','Automated exploration stays within the supplied target origin','Login redirected to a different origin; automatic crawling stops to preserve scope.','Blocked');return
                self.crawler=Explorer(self)
<<<<<<< HEAD
                plan=getattr(self.run,'document_plan',None)
                if plan:
                    for path in plan['pages']:
                        url=urllib.parse.urljoin(self.root,path)
                        self.crawler.add_url(url,'Document page '+path,'Page',self.root)
                if self.run.config.get('skip_external_workers') and self.run.config.get('allow_active'):
                    await self.addons.eligibility()
=======
>>>>>>> origin/main
                if not self.run.config.get('skip_external_workers'):
                    for discovered in await self.addons.discovery():self.crawler.add_url(discovered,'Scanner-discovered path','Link',self.root)
                await self.crawler.explore(page)
                await self.crawler.layouts(page)
<<<<<<< HEAD
                from ui_workflows import UIWorkflows
                await UIWorkflows(self,plan or {}).execute()
                if plan:
                    from document_flow import DocumentFlow
                    await DocumentFlow(self,plan).execute()
=======
>>>>>>> origin/main
                cookies=await self.context.cookies()
                for c in cookies:
                    if re.search(r'session|auth|jwt|token',c['name'],re.I):
                        missing=[x for x in ('secure','httpOnly') if not c.get(x)]
                        if missing:self.run.add('Security / Session',c['name'],'Authentication-like cookie flags','Session-like cookies have appropriate protections','Missing flags: '+', '.join(missing)+'. Cookie purpose requires confirmation; value omitted.','Needs Review',severity='Medium',confidence='Probable')
                if self.pending:await asyncio.wait(list(self.pending),timeout=12)
                if self.crawler:self.crawler.emit()
                await self.schemas_check()
                await self.addons.after(page)
                if self.run.requests:
                    apis=[r for r in self.run.requests if r.get('is_api')]
                    self.run.add('API','Observed traffic','API traffic inventory','Observed requests are recorded with status and timing',f'{len(apis)} fetch/XHR responses observed. Successful transport alone does not prove correct business data.','Passed')
                    slow=[r for r in apis if r['duration_ms']>2000]
                    for r in slow[:15]:self.run.add('Performance',r['url'],'Slow API observation','Observed timing is reported for review',f"{r['method']} response observed at {r['duration_ms']} ms. 2000 ms is a review threshold, not an agreed SLA.",'Needs Review',severity='Low',confidence='Observation')
            finally:
<<<<<<< HEAD
                self.run.current_module='';self.run.current_page_id='';self.run.current_steps=[];self.run.current_viewport={}
=======
                self.run.current_module='';self.run.current_page_id=''
>>>>>>> origin/main
                for task in list(self.pending):
                    if not task.done():task.cancel()
                self.addons.close()
                await self.live.close()
                await self.context.close();await self.browser.close()
                self.run.event('browser_status',status='Closed',message='Browser stage ended. Review completed checks and any startup/coverage failures below.')
                # Never persist authentication cookies, tokens, localStorage or raw API bodies.
