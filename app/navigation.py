"""Breadth-first, bounded discovery of links and read-only SPA navigation states."""
from __future__ import annotations
import asyncio,dataclasses,hashlib,json,re,time,urllib.parse
from collections import deque,Counter
from model import safe_url
from application_map import ApplicationMap
from policy import navigation_allowed,origin,MUTATION
from page_recovery import PAGE_SCREEN,MissingPage,missing_page_reason
from single_pass import route_key, MODULE_SIGNATURE

ASSET=re.compile(r'\.(?:js|css|map|png|jpe?g|webp|gif|svg|ico|woff2?|ttf|mp4|webm|mp3|pdf|docx?|xlsx?|zip|csv)(?:$|[?#])',re.I)
UNSAFE_TEXT=re.compile(r'\b(?:delete|remove|destroy|save|submit|purchase|payment|pay|checkout|transfer|send|resend|invite|approve|reject|publish|upload|book|cancel|logout|log out|sign out|unsubscribe|reset password|add new|create new|edit|assign)\b',re.I)
UTILITY_TEXT=re.compile(r'\b(?:profile|avatar|my account|user account|user menu|full\s*screen|notifications?|dark mode|light mode|change theme|change language)\b',re.I)

def canonical(url):
    p=urllib.parse.urlsplit(url)
    pairs=[(k,v) for k,v in urllib.parse.parse_qsl(p.query,keep_blank_values=True) if not re.match(r'utm_|fbclid|gclid|_t$|timestamp$|cachebuster$',k,re.I)]
    return urllib.parse.urlunsplit((p.scheme.lower(),p.netloc.lower(),p.path or '/',urllib.parse.urlencode(sorted(pairs)),p.fragment if p.fragment.startswith(('/','!/')) else ''))

COLLECT=r'''() => {
 const visible=e=>{const s=getComputedStyle(e),r=e.getBoundingClientRect();return s.display!=='none'&&s.visibility!=='hidden'&&r.width>0&&r.height>0};
 const text=e=>(e.getAttribute('aria-label')||e.getAttribute('title')||e.getAttribute('data-bs-original-title')||e.getAttribute('data-original-title')||e.getAttribute('mattooltip')||e.getAttribute('ngbtooltip')||e.getAttribute('data-tooltip')||e.innerText||e.querySelector('img')?.alt||e.querySelector('svg title')?.textContent||'').replace(/\s+/g,' ').trim().slice(0,130);
 const path=e=>{const parts=[];for(let p=e;p&&p!==document.body&&parts.length<9;p=p.parentElement){let n=p.tagName.toLowerCase();if(p.id&&/^[a-zA-Z][\w-]{0,60}$/.test(p.id)&&!/^mat-|^cdk-|\d{5}/.test(p.id)){parts.unshift('#'+CSS.escape(p.id));return parts.join(' > ')}const siblings=p.parentElement?[...p.parentElement.children].filter(x=>x.tagName===p.tagName):[];parts.unshift(n+(siblings.length>1?':nth-of-type('+(siblings.indexOf(p)+1)+')':''))}return 'body > '+parts.join(' > ')};
 const links=[],actions=[],seen=new Set();
 const candidates=[...new Set([...document.querySelectorAll('a,button,[role=button],[role=link],[role=menuitem],[role=tab],[routerlink],[ng-reflect-router-link],[data-route],[data-href],[onclick],[tabindex],[class*=cursor-pointer],[class*=clickable],[class*=nav-link],[class*=menu-item],summary'),...document.querySelectorAll('nav li,aside li,[class*=sidebar] li,[class*=sidenav] li,[class*=side-menu] li,app-sidebar li')])];
 for(const e of candidates.slice(0,1000)){
  let raw=e.getAttribute('href')||e.getAttribute('routerlink')||e.getAttribute('ng-reflect-router-link')||e.getAttribute('data-route')||e.getAttribute('data-href');
  const menu=!!e.closest('nav,aside,[role=navigation],[role=menubar],[class*=sidebar],[class*=sidenav],[class*=nav-menu],[class*=side-menu],app-sidebar');
  const name=text(e)||((raw&&!raw.startsWith('#'))?raw.split(/[/?#]/).filter(Boolean).pop()?.replace(/[-_]/g,' '):'');
  const control={selector:path(e),text:name,tag:e.tagName.toLowerCase(),role:e.getAttribute('role')||'',global:menu,label:name,kind:menu?'Menu':'Link',target_blank:e.getAttribute('target')==='_blank'};
  if(raw&&!/^(?:javascript:|mailto:|tel:|data:|blob:)/i.test(raw)&&raw!=='#')try{const url=new URL(raw,location.href).href;links.push({url,label:name,kind:menu?'Menu':'Link',control:{...control,route_url:url}})}catch{}
  const inline=e.getAttribute('onclick')||'';const literal=inline.match(/(?:location(?:\.href)?\s*=|(?:window\.)?open\s*\()\s*['"]([^'"]+)['"]/);
  if(literal)try{const url=new URL(literal[1],location.href).href;links.push({url,label:name,kind:menu?'Menu':'Link',control:{...control,route_url:url,target_blank:control.target_blank||/(?:window\.)?open\s*\(/.test(inline)}})}catch{}
  if(!visible(e)||e.disabled||e.getAttribute('aria-disabled')==='true')continue;
  if(!name||name.length>120)continue;
  if(e.closest('[class*=profile],[class*=avatar],[class*=user-menu],[class*=account-menu]'))continue;
  if(/\b(?:profile|avatar|my account|user account|full\s*screen|notifications?|dark mode|light mode|change theme|change language)\b/i.test(name))continue;
  const tab=e.getAttribute('role')==='tab';
  const isForm=!!e.closest('form,[role=dialog]');
  const expand=e.getAttribute('aria-expanded')==='false'||e.tagName==='SUMMARY'||e.hasAttribute('aria-haspopup');
  if(tab&&(e.getAttribute('aria-selected')==='true'||e.classList.contains('active')))continue;
  if(menu&&!tab&&e.getAttribute('aria-expanded')==='true')continue;
  if(isForm&&!tab)continue;
  const cta=/^(?:explore|view|read more|learn more|see all|see more|discover|browse|open|details|get started|start your|start exploring|know more|continue to)\b/i.test(name);
  const header=!!e.closest('header');
  if(header&&!menu&&!tab&&!/^(?:menu|open menu|navigation|toggle navigation)$/i.test(name))continue;
  const anchorNoRoute=e.tagName==='A'&&(!raw||raw==='#'||/^javascript:/i.test(raw));
  if(!(tab||menu||expand||cta||anchorNoRoute))continue;
  if(raw&&raw!=='#'&&!/^javascript:/i.test(raw))continue; // a direct route is already queued as a link
  if(literal)continue;
  if(e.tagName==='LI'&&e.querySelector('a,button,[role=menuitem],[role=button]'))continue;
  const selector=path(e);if(seen.has(selector))continue;seen.add(selector);
  const card=e.closest('article,[class*=card],section');
  const heading=card?.querySelector('h1,h2,h3,h4,[class*=title]')?.textContent?.replace(/\s+/g,' ').trim().slice(0,80)||'';
  actions.push({...control,selector,kind:tab?'Tab':menu?'Menu':expand?'Menu':cta?'Card':'Button',global:menu&&!tab,label:cta&&heading?heading+' — '+name:name,expanded:e.getAttribute('aria-expanded')});
 }
 return {links:links.slice(0,800),actions:actions.slice(0,100)};
}'''

FINGERPRINT=r'''() => {
 const visible=e=>{const s=getComputedStyle(e),r=e.getBoundingClientRect();return s.display!=='none'&&s.visibility!=='hidden'&&r.width>0&&r.height>0};
 const scope=document.querySelector('main,[role=main],.main-content,.page-content')||document.body;
 const heading=[...scope.querySelectorAll('h1,h2,h3,thead,[role=tab][aria-selected=true]')].filter(visible).map(e=>e.innerText).join('|');
 const active=[...document.querySelectorAll('[role=tab][aria-selected=true],[aria-current=page]')].filter(visible).map(e=>e.innerText).join('|');
 const fields=[...scope.querySelectorAll('input,select,textarea')].map(e=>e.type+':'+(e.name||e.getAttribute('aria-label')||'')).join('|');
 const body=(scope.innerText||'').replace(/\b\d[\d.,:/ -]*\b/g,'#').replace(/\s+/g,' ').trim().slice(0,1800);
 return heading+'|'+active+'|'+fields+'|'+body;
}'''

@dataclasses.dataclass
class Task:
    key:str
    url:str
    label:str
    kind:str='Page'
    actions:tuple=()
    parent:str=''
    state:str='Queued'
    reason:str=''
    final_url:str=''
    control:dict|None=None
    context_heading:str=''

# Do not rely on text length alone. A script can replace a table with
# another of the same size, or start an API request between samples.
READINESS = r"""() => {
 const body=document.body;
 const busy=Array.from(document.querySelectorAll('[aria-busy="true"],[role="progressbar"]:not([aria-valuenow])')).some(e=>e.getClientRects().length && getComputedStyle(e).visibility!=='hidden');
 const scripted=!!document.querySelector('script,iframe,meta[http-equiv="refresh" i],body[onload],svg[onload]');
 const text=(body?.innerText||'').trim();
 const count=document.querySelectorAll('a,button,input,select,textarea,tr,[role=tab]').length;
 return {static:!scripted && document.readyState==='complete' && !!body && (text.length>0 || count>0),
         busy, signature:[performance.timeOrigin,location.href,text.length,text.slice(0,128),text.slice(-128),count]};
}"""


async def wait_ready(audit,page,*,entry=False):
    """Bounded stability check. Keep the bootstrap window for scripted login pages."""
    consent=getattr(audit,'consent',None)
    if consent:await consent.recover(page)
    start=time.monotonic()
    deadline=start+(1.2 if entry else 8)
    previous=None
    stable_since=None
    while time.monotonic()<deadline and not audit.run.cancel.is_set():
        try:
            remaining=max(.01,deadline-time.monotonic())
            sample=await asyncio.wait_for(page.evaluate(READINESS),min(2,remaining))
            now=time.monotonic()
            if sample['busy'] or audit.api_busy(page):
                stable_since=None
            elif stable_since is None or previous!=sample['signature']:
                stable_since=now
            elif now-stable_since >= (.075 if sample['static'] else 1.2 if entry else .35):
                if consent:await consent.recover(page)
                return
            previous=sample['signature']
            interval=.08 if sample['static'] else .18
        except Exception as error:
            from browser_lifecycle import target_closed
            if target_closed(error) or getattr(page,'is_closed',lambda:False)():raise
            stable_since=None
            interval=.18
        await asyncio.sleep(min(interval,max(0,deadline-time.monotonic())))

    if consent:await consent.recover(page)


class Explorer:
    def __init__(self,audit):
        self.audit=audit;self.run=audit.run;self.root=audit.root
        self.queue=deque();self.tasks={};self.states=set();self.global_actions={};self.visited=[];self.excluded=0;self.action_count=0
        self.page_limit=int(self.run.config.get('max_pages',250));self.time_limit=int(self.run.config.get('max_scan_seconds',2700))
        self.max_tasks=1500;self.max_actions=1000;self.started=time.monotonic();self.reason='';self.menu_checks=set()
        self.layout_checked=0;self.layout_samples=0;self.layout_blocked=0
        self.refresh_attempts=set();self.refresh_recovered=set();self.refresh_findings=set()
        self.refreshed_urls=set();self.active_base='';self.active_actions=();self.url_controls={};self.inline_layouts=set()
        self.layout_states={};self.resize_navigation=False
        self.layout_counts={};self.layout_details={};self.active_viewport=None
        self.single_pass=getattr(audit,"single_pass",None);self.menu_pages=set();self.auth_declined=False;self.semantic_actions={};self.app_map=ApplicationMap()
    def snapshot(self):
        check_counts=Counter(c.get('page_id') for c in self.run.checks if c.get('page_id'))
        rows=[{'id':t.key,'name':t.label,'kind':t.kind,'url':safe_url(t.final_url or t.url),'status':t.state,'reason':t.reason,'from':safe_url(t.parent) if t.parent else '',
            'checks':check_counts[t.key],'screen_sizes':self.layout_states.get(t.key,'Not run'),
            'screen_size_counts':self.layout_counts.get(t.key,{}),'viewport_details':self.layout_details.get(t.key,[])} for t in self.tasks.values()]
        counts={s:sum(t.state==s for t in self.tasks.values()) for s in ('Queued','Checking','Checked','Blocked','Failed','Duplicate')}
        return {'pages_found':sum(t.state!='Duplicate' for t in self.tasks.values()),'pages_checked':len(self.visited),'pages_pending':counts['Queued']+counts['Checking'],
            'pages_blocked':counts['Blocked'],'pages_failed':counts['Failed'],'duplicates':counts['Duplicate'],'excluded_links':self.excluded,
            'modules_checked':sum(t.kind in ('Menu','Tab','Card') for t in self.visited),'navigation_actions':self.action_count,'pages':rows,
            'layout_pages_checked':self.layout_checked,'layout_pages_pending':sum(self.layout_states.get(t.key) not in ('Done','Not completed') for t in self.visited) if self.audit.viewports else 0,
            'layout_pages_blocked':self.layout_blocked,'screen_sizes_checked':self.layout_samples,'active_viewport':self.active_viewport,'limit_note':self.reason,
            'partial_pages':sum(t.state=='Checked' and bool(t.reason) for t in self.visited),
            'pages_refreshed':len(self.refresh_attempts),'pages_recovered_after_refresh':len(self.refresh_recovered),
            'unique_routes_attempted':len(self.single_pass.routes) if self.single_pass else len({route_key(t.final_url or t.url) for t in self.visited}),
            'unique_routes_checked':len({route_key(t.final_url or t.url) for t in self.visited}),
            'unique_routes_discovered':len({route_key(t.final_url or t.url) for t in self.tasks.values() if not t.actions or t.state=='Checked'})}
    def emit(self):
        result=self.snapshot();result.update(self.audit.api_stats());self.run.coverage=result;self.run.event('coverage',coverage=result)
    def allowed(self,url):return navigation_allowed(url,self.root) and not ASSET.search(url)
    def add_url(self,url,label='',kind='Page',parent='',control=None):
        try:url=canonical(url)
        except ValueError:return
        if not self.allowed(url):self.excluded+=1;return
        # Route patterns in a document are not executable URLs. Discover concrete links instead.
        path=urllib.parse.unquote(urllib.parse.urlsplit(url).path)
        if re.search(r'(?:^|/):[A-Za-z_][\w-]*(?:/|$)|\{[^/]+\}',path):
            self.excluded+=1;return
        key=hashlib.sha256(('url:'+(route_key(url) if self.single_pass else url)).encode()).hexdigest()[:16]
        if self.single_pass and route_key(url) in self.single_pass.routes and key not in self.tasks:return
        if control:self.url_controls[url]=control
        if key in self.tasks:
            if control and not self.tasks[key].control:self.tasks[key].control=control
            return key
        if len(self.tasks)>=self.max_tasks:self.reason='Discovered navigation exceeded the safety queue limit.';return
        task=Task(key,url,label[:140] or urllib.parse.urlsplit(url).path or 'Home',kind,parent=parent,control=control)
        self.tasks[key]=task;self.queue.append(task)
        return key
    def add_action(self,base,action):
        if UNSAFE_TEXT.search(action['text']) or UTILITY_TEXT.search(action['text']) or action['text'].strip().lower() in ('submit','ok','yes','confirm'):self.excluded+=1;return
        if len(base.actions)>=5 or any(self.action_key(a)==self.action_key(action) for a in base.actions):self.excluded+=1;return
        if self.single_pass:
            # Menu expanders were already opened in-place for discovery; don't queue them again.
            if action.get('kind')=='Menu' and action.get('expanded') is not None:return
            semantic=(route_key(base.url),base.context_heading if not action.get('global') else '',action.get('kind'),action.get('label') or action.get('text'),action.get('role'))
            if semantic in self.semantic_actions:return self.semantic_actions[semantic]
        if action.get('global'):
            global_key=(action['selector'],action['text'])
            if global_key in self.global_actions:return self.global_actions[global_key]
        actions=base.actions+(action,)
        identity=canonical(base.url)+json.dumps([(x['selector'],x['text']) for x in actions])
        key=hashlib.sha256(identity.encode()).hexdigest()[:16]
        if key in self.tasks:return key
        if len(self.tasks)>=self.max_tasks:self.reason='Discovered navigation exceeded the safety queue limit.';return
        task=Task(key,base.url,action['label'],action['kind'],actions,parent=base.final_url or base.url,context_heading=base.context_heading)
        self.tasks[key]=task
        # Breadth-first: a single page's controls cannot starve the other routes.
        self.queue.append(task)
        if self.single_pass:self.semantic_actions[semantic]=key
        if action.get('global'):self.global_actions[global_key]=key
        return key

    def record_links(self, task, url, links):
        for item in links:
            target=self.add_url(item['url'],item['label'],item['kind'],url,item.get('control'))
            self.app_map.connect(task.key,target,item['kind'])

    async def ready(self,page):
        await wait_ready(self.audit,page)
    async def menus(self,page):
        opened=set()
        page_key=route_key(page.url)
        if self.single_pass and page_key in self.menu_pages:return
        if self.single_pass:self.menu_pages.add(page_key)
        for _ in range(4):
            collected=await asyncio.wait_for(page.evaluate(COLLECT),timeout=5);changed=False
            for item in collected['actions']:
                key=(item['selector'],item['text'])
                if key in opened or item.get('expanded')!='false' or UNSAFE_TEXT.search(item['text']):continue
                if item['kind']!='Menu' or (not getattr(self.audit,'full_audit',True) and not item.get('global') and not re.search(r'^(?:menu|open menu|navigation|toggle navigation)$',item['text'],re.I)):continue
                opened.add(key)
                try:
                    button=page.locator(item['selector']).first
                    if not await button.is_visible():continue
                    await button.click(timeout=1500);await page.wait_for_timeout(100);changed=True
                    check_key=(canonical(page.url),item['selector'],item['text'])
                    if check_key not in self.menu_checks:
                        self.menu_checks.add(check_key)
                        self.run.add('Functional / Navigation',safe_url(page.url),'Menu opened','The menu opens when clicked',item['text']+' was opened to discover its pages.','Passed')
                except Exception:pass
                if len(opened)>=16:return
            if not changed:return collected
    async def find_control(self,page,action):
        # Resolve again after a route/tab change; old nth-child selectors may point elsewhere.
        collected=await asyncio.wait_for(page.evaluate(COLLECT),timeout=5)
        candidates=collected['actions']+[x['control'] for x in collected['links'] if x.get('control')]
        matches=[x for x in candidates if (action.get('route_url') and x.get('route_url') and canonical(x['route_url'])==canonical(action['route_url'])) or (not action.get('route_url') and x['text']==action['text'] and (not action.get('label') or x.get('label')==action['label']))]
        matches.sort(key=lambda x:x['selector']!=action['selector'])
        visible=[]
        for item in matches:
            locator=page.locator(item['selector'])
            if await locator.count()==1 and await locator.is_visible():
                if item['selector']==action['selector']:return locator
                visible.append(locator)
        if len(visible)==1:return visible[0]
        if len(visible)>1:return None
        if not action.get('route_url'):
            role=action.get('role') or ('button' if action['tag']=='button' else 'link' if action['tag']=='a' else '')
            locator=page.get_by_role(role,name=action['text'],exact=True) if role else page.get_by_text(action['text'],exact=True)
            if await locator.count()==1 and await locator.is_visible():return locator
        return None
    async def click(self,page,action):
        locator=await self.find_control(page,action)
        if locator is None:raise ValueError('Navigation control is no longer visible: '+action['text'])
        await locator.click(timeout=5000);self.action_count+=1;await self.ready(page)
        self.run.current_steps.append({'number':len(self.run.current_steps)+1,'action':'Click navigation control','target':action['text'],'expected':'Selected page/module opens','actual':'Click completed; page settled','status':'Passed'})
    @staticmethod
    def action_key(action):return (action.get('selector'),action.get('text'),action.get('route_url'))
    async def navigate_to(self,page,url,control=None):
        if (route_key(page.url)==route_key(url) if self.single_pass else canonical(page.url)==canonical(url)):return False
        await asyncio.wait_for(self.menus(page),timeout=20)
        control=control or self.url_controls.get(canonical(url))
        if not control:
            links=await asyncio.wait_for(page.evaluate(COLLECT),timeout=5)
            control=next((x.get('control') for x in links['links'] if canonical(x['url'])==canonical(url)),None)
        if control and not control.get('target_blank') and await self.find_control(page,control) is not None:
            before=canonical(page.url)
            try:await self.click(page,control)
            except Exception:
                if not self.single_pass or canonical(page.url)!=before:raise
                self.run.progress('Navigation recovery','Opening the known safe route after a navigation-control timeout.',None)
                await page.goto(url,wait_until='domcontentloaded',timeout=25000);await self.ready(page)
            if canonical(page.url)==before and canonical(page.url)!=canonical(url):
                if not self.single_pass:raise ValueError('Navigation control did not open its route; the current page was kept for review instead of reloaded.')
                await page.goto(url,wait_until='domcontentloaded',timeout=25000);await self.ready(page)
        else:
            await page.goto(url,wait_until='domcontentloaded',timeout=25000);await self.ready(page)
        self.active_base=canonical(page.url);self.active_actions=()
        return True
    async def check_page(self,page):
        if not navigation_allowed(page.url,self.root):raise ValueError('Page left the allowed website or opened an unsafe route.')
        document=self.audit.documents.get(page,{})
        # A previous document's 404 must not be attributed to a different SPA route.
        doc_url=urllib.parse.urldefrag(document.get('url',''))[0]
        current=urllib.parse.urldefrag(page.url)[0]
        status=document.get('status') if doc_url==current else None
        reason=missing_page_reason(await asyncio.wait_for(page.evaluate(PAGE_SCREEN),timeout=5),status)
        if reason:raise MissingPage(reason,status)
    async def restore(self,page,task,record=True):
        try:return await self.restore_once(page,task,record)
        except MissingPage as original:
            task.final_url=page.url
            if self.run.cancel.is_set():raise ValueError('Scan stopped before the refresh retry.')
            if task.key not in self.refresh_attempts and canonical(page.url) not in self.refreshed_urls:
                document=self.audit.documents.get(page,{})
                if document.get('method')!='GET':
                    raise ValueError('Missing page detected. Refresh was not attempted because a safe GET document could not be verified; form/login submissions are never resubmitted.')
                if time.monotonic()-self.started>=self.time_limit:raise ValueError('Missing page detected; scan time limit prevented a refresh retry.')
                evidence=await self.audit.screenshot(page,'refresh-'+task.key+'-before')
                self.run.add('Navigation',safe_url(page.url),'Page showed not found before refresh','A discovered page opens its requested content',str(original)+' One automatic refresh and navigation retry will be attempted. The first observation is retained.','Needs Review',severity='Low',confidence='Confirmed HTTP status' if original.confirmed else 'Probable page-error screen',evidence=[evidence] if evidence else [])
                self.run.progress('Refreshing page',f'{task.label}: page not found. Refreshing once, then checking again.',None)
                if self.run.cancel.is_set():raise ValueError('Scan stopped before the refresh retry.')
                try:
                    remaining=self.time_limit-(time.monotonic()-self.started)
                    if remaining<=0:raise ValueError('Scan time limit reached before the refresh retry.')
                    timeout=max(1,min(25000,int(remaining*1000)))
                    self.refresh_attempts.add(task.key)
                    self.refreshed_urls.add(canonical(page.url))
                    await page.reload(wait_until='domcontentloaded',timeout=timeout)
                    self.active_base=canonical(page.url);self.active_actions=()
                    await self.ready(page)
                    if self.run.cancel.is_set():raise ValueError('Scan stopped during the refresh retry.')
                    # Replay safe menu/tab actions: a reload can reset same-URL SPA state.
                    result=await self.restore_once(page,task,record)
                except MissingPage as final:
                    task.final_url=page.url
                    await self.report_missing(page,task,final)
                    raise
                self.refresh_recovered.add(task.key)
                self.run.add('Navigation',safe_url(page.url),'Page opened after refresh','Refresh is followed by a new attempt to open the requested page/module','The missing-page screen is no longer detected. Available page, API and layout checks now run on the retried content; the original observation remains in the report.','Passed',severity='Informational')
                self.emit()
                return result
            await self.report_missing(page,task,original)
            raise
    async def report_missing(self,page,task,error):
        if task.key in self.refresh_findings:return
        self.refresh_findings.add(task.key)
        evidence=await self.audit.screenshot(page,'refresh-'+task.key+'-after')
        self.run.add('Navigation',safe_url(page.url),'Page still not found after refresh','The requested page is available after one automatic retry',str(error)+' The refresh allowance for this page/module has been used. Normal checks on this error screen are not counted as a successful page test; remaining queued pages continue.','Failed' if error.confirmed else 'Needs Review',severity='Medium',confidence='Confirmed HTTP status' if error.confirmed else 'Probable page-error screen',evidence=[evidence] if evidence else [],remediation='Check the URL, application route, access requirements and server fallback for client-side routes. Reproduce the missing-page screen before changing routing.')
    async def restore_once(self,page,task,record=True):
        await self.ready(page)
        if task.actions:await asyncio.wait_for(self.menus(page),timeout=20)
        before=None
        if task.actions and record and not self.single_pass:
            before=await asyncio.wait_for(page.evaluate(FINGERPRINT),timeout=5)
        before_url=canonical(page.url)
        remaining=task.actions
        if not task.actions:
            await self.navigate_to(page,task.url,task.control)
            self.active_base=canonical(page.url);self.active_actions=()
        elif task.actions[-1].get('global') and await self.find_control(page,task.actions[-1]) is not None:
            remaining=(task.actions[-1],)
        else:
            if (route_key(page.url)!=route_key(task.url) if self.single_pass else canonical(page.url)!=canonical(task.url)):
                await self.navigate_to(page,task.url);self.active_base=canonical(page.url);self.active_actions=()
            heading=await self.context_heading(page)
            active=self.active_actions if self.active_base==canonical(task.url) else ()
            common=0
            for old,new in zip(active,task.actions):
                if self.action_key(old)!=self.action_key(new):break
                common+=1
            if len(task.actions)==1 and task.actions[0].get('kind')=='Tab' and heading==task.context_heading and await self.find_control(page,task.actions[0]) is not None:remaining=task.actions
            elif common==len(active):remaining=task.actions[common:]
            elif common==len(active)-1==len(task.actions)-1 and active[-1].get('kind')=='Tab' and task.actions[-1].get('kind')=='Tab':remaining=task.actions[common:]
            else:
                # Re-select a known parent menu/tab instead of reloading the document.
                start=None
                for i,a in reversed(list(enumerate(task.actions[:-1]))):
                    if (a.get('global') or a.get('kind')=='Tab') and await self.find_control(page,a) is not None:start=i;break
                if start is None:
                    if len(task.actions)==1 and heading==task.context_heading and await self.find_control(page,task.actions[0]) is not None:remaining=task.actions
                    else:raise ValueError('Source module is no longer active; could not restore it with visible navigation. No same-URL reload was performed.')
                else:remaining=task.actions[start:]
        for action in remaining:
            if self.run.cancel.is_set():return
            if self.single_pass:
                self.action_before_url=page.url;self.action_before_signature=await asyncio.wait_for(page.evaluate(MODULE_SIGNATURE),timeout=5)
            try:
                await self.click(page,action)
            except ValueError as e:
                if not str(e).startswith('Navigation control is no longer visible:'):raise
                await self.ready(page)
                self.menu_pages.discard(route_key(page.url))
                await self.menus(page)
                await self.click(page,action)
            if not navigation_allowed(page.url,self.root):raise ValueError('Navigation left the allowed website or opened an unsafe action.')
            await self.check_page(page)
            if await self.audit.is_login(page):
                self.app_map.login.add(task.key)
                if self.auth_declined or not await self.audit.authentication(page):
                    self.auth_declined=True;raise ValueError('Login was not completed for this module.')
                await self.check_page(page)
            await self.menus(page)
        await self.check_page(page)
        if await self.audit.is_login(page):
            explicit_login=self.single_pass and not task.actions and route_key(page.url)==route_key(task.url) and bool(re.search(r'/(?:login|log-in|signin|sign-in|register|registration|auth)(?:/|$)',urllib.parse.urlsplit(page.url).path,re.I))
            if not explicit_login:
                self.app_map.login.add(task.key)
                if self.auth_declined or not await self.audit.authentication(page):
                    self.auth_declined=True;raise ValueError('Login was not completed for this page.')
                await self.check_page(page)
        self.active_base=canonical(page.url)
        self.active_actions=task.actions if canonical(page.url)==canonical(task.url) else ()
        # Single-pass identity is sampled once, after dialog recovery.
        after=None if self.single_pass else await asyncio.wait_for(page.evaluate(FINGERPRINT),timeout=5)
        if task.actions and record and not self.single_pass:
            action=task.actions[-1]
            self.run.add('Functional / Navigation',safe_url(page.url),'Page or module opened','The selected navigation control opens its content',f"{action['label']}: "+('page content changed.' if before!=after or canonical(page.url)!=before_url else 'no new content was detected; this may already be the active page.'),'Passed' if before!=after or canonical(page.url)!=before_url else 'Needs Review')
        task.final_url=page.url
        if self.single_pass and not task.actions and route_key(page.url)!=route_key(task.url):
            target=self.add_url(page.url,'Redirect destination','Page',task.url)
            self.app_map.connect(task.key,target,'Redirect')
            raise ValueError('Requested route redirected to a different page; destination queued separately.')
        return after
    async def context_heading(self,page):
        return await asyncio.wait_for(page.evaluate("() => {const s=document.querySelector('main,[role=main],.main-content,.page-content')||document.body;return (s.querySelector('h1,h2')?.innerText||'').trim().slice(0,160)}"),timeout=5)
    async def functional(self,page,task):
        info=await page.evaluate("""() => ({title:document.title,bodyLength:(document.body?.innerText||'').trim().length,headings:[...document.querySelectorAll('h1,h2')].map(e=>e.innerText).slice(0,5),tables:[...document.querySelectorAll('table')].slice(0,8).map(t=>({headers:t.querySelectorAll('th').length,rows:t.querySelectorAll('tbody tr').length})),dropdowns:[...document.querySelectorAll('select')].slice(0,15).map(e=>({name:e.getAttribute('aria-label')||e.name||e.id||'Dropdown',options:e.options.length,disabled:e.disabled})),loading:[...document.querySelectorAll('[aria-busy=true]')].length})""")
        module=safe_url(page.url)
        data_error=await page.evaluate(r'''() => {const nodes=[...document.querySelectorAll('h1,h2,h3,h4,h5,h6,p,[role=alert],[class*=error]')];for(const e of nodes){const r=e.getBoundingClientRect(),s=getComputedStyle(e);const t=(e.innerText||'').replace(/\s+/g,' ').trim();if(r.width&&r.height&&s.visibility!=='hidden'&&t.length<260&&/^(?:dashboard unavailable|unable to load dashboard data|failed to load dashboard data|could not load dashboard data|unable to load (?:page|module) data)(?:[.!\s]|$)/i.test(t))return t}return ''}''')
        if data_error:
            blocks=[b for b in self.run.network_blocks if canonical(b['page'])==canonical(safe_url(page.url)) and b['type'] in ('fetch','xhr')]
            reason=' AuditPilot held back '+str(len(blocks))+' request(s) on this page; inspect the API calls tab / blocked-requests.json.' if blocks else ' Inspect API status/network errors; login in a separate Chrome window does not sign in this testing browser.'
            self.run.add('Functional / Page',module,'Page data unavailable','The opened page displays its application data',data_error+reason,'Blocked' if blocks else 'Needs Review',severity='Medium',evidence=['blocked-requests.json'] if blocks else [])
            task.reason='The page displayed unavailable dashboard/module data. '+reason.strip()
        else:
            self.run.add('Functional / Page',module,'Page loaded','The page opens and displays content',f"{task.label}: page opened. Title: {info['title'] or 'not set'}." if info['bodyLength']>5 else 'The page opened but almost no content was visible.','Passed' if info['bodyLength']>5 else 'Needs Review')
        for dropdown in info['dropdowns']:
            self.run.add('Functional / Forms',module,'Dropdown options','The dropdown has options available',f"{dropdown['name']}: {dropdown['options']} options"+(' (disabled).' if dropdown['disabled'] else '.'),'Skipped' if dropdown['disabled'] else 'Passed' if dropdown['options'] else 'Needs Review')
        for i,table in enumerate(info['tables']):
            self.run.add('Functional / Tables',module,'Table displayed','The table is available for review',f"Table {i+1}: {table['headers']} column headings and {table['rows']} visible rows. Data correctness needs an independent expected result.",'Passed')
        if info['loading']:self.run.add('Functional / Page',module,'Loading indicator still visible','Page loading finishes',f"{info['loading']} busy regions remained after the page settled. Check whether data finished loading.",'Needs Review',severity='Low')
        timing=await page.evaluate("() => {const n=performance.getEntriesByType('navigation')[0];return n?{pageReadyMs:Math.round(n.domContentLoadedEventEnd),firstByteMs:Math.round(n.responseStart-n.requestStart)}:null}")
        if timing and getattr(self.audit,"full_audit",True):self.run.add('Performance',module,'Page loading time','Loading time is measured for the opened document',json.dumps(timing)+'; values are milliseconds, not a load-test result.','Passed')
        if not self.single_pass or getattr(self.audit,"full_audit",True):await self.audit.constraints(page)
        return not bool(data_error)
    def browser_lost(self,page):
        # Real audit supplies crash/context state; fixture adapters may only expose page closure.
        check=getattr(self.audit,'lost',None)
        return check(page) if check else bool(getattr(page,"is_closed",lambda:False)())
    async def explore(self,page):
        try:
            await self._explore(page)
        finally:
            self.app_map.export(self)

    async def _explore(self,page):
        self.app_map.entry_login=bool(getattr(self.audit,'auth_urls',()))
        self.app_map.entry_id=self.add_url(page.url,'Starting page')
        if self.single_pass:
            key=route_key(page.url)
            for t in list(self.queue):
                if not t.actions and route_key(t.url)==key:
                    self.queue.remove(t);self.queue.appendleft(t);break
        self.emit()
        while self.queue and len(self.visited)<self.page_limit and time.monotonic()-self.started<self.time_limit and self.action_count<self.max_actions and not self.run.cancel.is_set():
            if hasattr(self.run,'wait_if_paused'):
                paused=await self.run.wait_if_paused()
                self.started+=paused
                if self.run.cancel.is_set():break
            if self.browser_lost(page):
                replacement=await self.audit.recover_main_page(page) if hasattr(self.audit,'recover_main_page') else None
                if replacement is None:
                    self.reason='Testing browser closed or crashed. Remaining pages were not executed.'
                    if hasattr(self.audit,'mark_interrupted'):self.audit.mark_interrupted(self.reason)
                    break
                page=replacement;self.active_base='';self.active_actions=();self.menu_pages.clear()
            task=self.queue.popleft()
            if self.single_pass and not task.actions and route_key(task.url) in self.single_pass.routes:
                task.state='Duplicate';task.reason='Route already tested; no repeat navigation.';self.emit();continue
            page_started=time.perf_counter()
            task.state='Checking';self.emit()
            self.run.current_module=task.label;self.run.current_page_id=task.key;self.run.current_steps=[]
            self.run.progress('Pages & modules',f'Opening {task.label} · {len(self.visited)} checked, {len(self.queue)} waiting',35)
            try:
                # Playwright evaluate and some context operations have no native timeout.
                # Bound the whole page pass, not just navigation or click calls.
                page_budget=max(1,min(int(self.run.config.get('page_timeout_seconds',1200)),self.time_limit-(time.monotonic()-self.started)))
                async with asyncio.timeout(page_budget):
                    self.action_before_url="";self.action_before_signature=""
                    if page.url=='about:blank':
                        # A replacement tab starts blank; only navigate to a known in-scope queued route.
                        if not navigation_allowed(task.url,self.root):raise ValueError('Recovery route outside approved scope.')
                        await page.goto(task.url,wait_until='domcontentloaded',timeout=25000)
                        await self.ready(page)
                    # Navigation itself is bounded except for the existing explicit login flow.
                    fingerprint=await self.restore(page,task)
                    self.run.current_steps.insert(0,{'number':1,'action':'Open discovered module','target':safe_url(page.url),'expected':'Module opens','actual':'Module opened','status':'Passed'})
                    guards=getattr(self.audit,'guards',None)
                    if guards:
                        from interaction_guards import DIALOGS
                        if await page.locator(DIALOGS).count():
                            if getattr(self.audit,'full_audit',True):
                                await asyncio.wait_for(self.audit.analyze(page,'dialog-'+task.key+'-desktop'),timeout=30)
                        await asyncio.wait_for(guards.recover(page),timeout=10)
                    if self.run.cancel.is_set():task.state='Blocked';task.reason='Scan stopped by user.';break
                    if self.single_pass:
                        signature=await asyncio.wait_for(page.evaluate(MODULE_SIGNATURE),timeout=5)
                        state=self.single_pass.enter(page.url,signature,self.action_before_signature,task.actions[-1] if task.actions else None,bool(self.action_before_url) and route_key(self.action_before_url)==route_key(page.url))
                        if state=='duplicate':task.state='Duplicate';task.reason='Route or navigation state already exercised; no repeated functional checks.';self.emit();continue
                    else:
                        identity=canonical(page.url)+'|'+hashlib.sha256((fingerprint or '').encode()).hexdigest()
                        if identity in self.states:task.state='Duplicate';task.reason='This page/content was already checked.';self.emit();continue
                        self.states.add(identity)
                    await self.app_map.observe(page,task.key)
                    # A slow form, menu, document workflow or API must not starve responsive checks.
                    if getattr(self.audit,'full_audit',True) and not self.run.cancel.is_set():
                        await self.layout_current(page,task)
                    if self.run.cancel.is_set():task.state='Blocked';task.reason='Stopped during screen-size checks.';break
                    if self.browser_lost(page):
                        from browser_lifecycle import BrowserInterrupted
                        raise BrowserInterrupted('Testing tab lost during screen-size checks.')
                    if canonical(page.url)!=canonical(task.final_url):
                        raise ValueError('Page navigated during screen-size checks; remaining checks cannot be attributed to this page.')
                    self.run.progress('Functional controls',f'{task.label}: checking page content and validation',None)
                    try:functional_ok=await asyncio.wait_for(self.functional(page,task),timeout=20)
                    except Exception as e:
                        from browser_lifecycle import target_closed
                        if target_closed(e) or self.browser_lost(page):raise
                        functional_ok=False;task.reason='Basic functional probe incomplete: '+type(e).__name__
                        self.run.add('Functional / Page',safe_url(task.final_url or task.url),'Basic page probe incomplete','Page content checks complete',task.reason,'Blocked')
                    self.run.progress('Discovery',f'{task.label}: collecting navigation links and menus',None)
                    try:links=await asyncio.wait_for(self.menus(page),timeout=20)
                    except Exception as e:
                        from browser_lifecycle import target_closed
                        if target_closed(e) or self.browser_lost(page):raise
                        self.run.add('Discovery',safe_url(page.url),'Menu discovery incomplete','Navigation controls are collected','Menu probe did not complete ('+type(e).__name__+'); direct link collection will continue.','Blocked')
                        links=None
                    if links is None:
                        links=await asyncio.wait_for(page.evaluate(COLLECT),timeout=8)
                    self.record_links(task,page.url,links['links'])
                    # For route changes, future navigation starts from the destination URL.
                    base=Task(task.key,page.url,task.label,task.kind,task.actions if canonical(page.url)==canonical(task.url) else (),final_url=page.url,context_heading=await self.context_heading(page))
                    for action in links['actions']:
                        target=self.add_action(base,action)
                        self.app_map.connect(task.key,target,action['kind'])
                    if self.single_pass:
                        # Complete local tab/module actions before moving to the next route.
                        # Stable partition in one pass. Avoid removing each entry from the middle.
                        current=route_key(page.url)
                        local,other=deque(),deque()
                        for candidate in self.queue:
                            bucket=local if candidate.actions and route_key(candidate.url)==current else other
                            bucket.append(candidate)
                        local.extend(other)
                        self.queue=local
                    task.state='Checking' if functional_ok else 'Blocked'
                    page_record={'url':safe_url(page.url),'title':await page.title(),'name':task.label,'kind':task.kind,'navigation_steps':len(task.actions)}
                    if functional_ok:
                        from functional_reads import ReadChecks
                        from functional_discovery import discover
                        for label,operation,seconds in (
                            ('Search, filters and pagination',lambda:ReadChecks(self,page,task).execute(),65),
                            ('Visible field and control discovery',lambda:discover(self,page,task),30),
                        ):
                            if self.run.cancel.is_set() or page.is_closed() or route_key(page.url)!=route_key(task.final_url):
                                task.reason='Some page checks were not reached because the browser state changed or the run stopped.';break
                            self.run.progress('Functional controls',f'{task.label}: {label}',None)
                            try:await asyncio.wait_for(operation(),timeout=seconds)
                            except Exception as e:
                                from browser_lifecycle import target_closed
                                if target_closed(e) or self.browser_lost(page):raise
                                reason=f'{label} exceeded its {seconds}-second budget.' if isinstance(e,TimeoutError) else f'{label} could not complete ({type(e).__name__}).'
                                task.reason=reason
                                self.run.add('Functional / Read controls',safe_url(task.final_url or task.url),'Read control exercise incomplete','Read-only probes complete safely',reason+' Remaining independent checks continue when the page is still safe.','Blocked',execution_failure=True,execution_reason='Timing or transport')
                    if functional_ok and not self.run.cancel.is_set() and not page.is_closed() and route_key(page.url)==route_key(task.final_url):
                        await self.app_map.observe(page,task.key)
                        # A late link still passes through the original scope and queue limits.
                        try:
                            late=await asyncio.wait_for(page.evaluate(COLLECT),timeout=2)
                        except Exception:
                            self.app_map.failures+=1
                        else:
                            known={item['url'] for item in links['links']}
                            self.record_links(task,page.url,[item for item in late['links'] if item['url'] not in known])
                        if self.single_pass and not self.run.cancel.is_set() and route_key(page.url)==route_key(task.final_url):
                            await self.single_pass.on_page(page)
                            ledger=[r for _,_,r in self.single_pass.entries.values() if r['key'] in self.single_pass.by_route.get(route_key(task.final_url),[])]
                            if any(r['status'] in ('Blocked','Waiting','Running','Needs Review') for r in ledger):task.reason=task.reason or 'Some document cases remain blocked or need verification; see single-pass.json.'
                    if getattr(self.audit,'full_audit',True) and not self.run.cancel.is_set():
                        for label,operation,seconds in (
                            ('Desktop evidence',lambda:self.audit.analyze(page,f'page-{task.key}-desktop'),30),
                            ('Accessibility',lambda:self.audit.axe(page),25),
                        ):
                            if self.run.cancel.is_set() or page.is_closed() or canonical(page.url)!=canonical(task.final_url):break
                            self.run.progress('Optional audit',f'{task.label}: {label}',None)
                            try:await asyncio.wait_for(operation(),timeout=seconds)
                            except Exception as e:self.run.add('Quality / Coverage',safe_url(task.final_url or task.url),label+' incomplete','Optional audit completes',type(e).__name__+'; functional results retained.','Blocked')
                    if self.browser_lost(page):
                        from browser_lifecycle import BrowserInterrupted
                        raise BrowserInterrupted("Testing tab lost before the page pass finished.")
                    if functional_ok:
                        if self.run.cancel.is_set():task.state='Blocked';task.reason='Stopped before the page pass finished.'
                        else:
                            task.state='Checked';self.visited.append(task);self.run.pages.append(page_record)
                    self.run.discovery['pages_visited']=len(self.visited)
            except MissingPage as e:
                task.state='Failed' if e.confirmed else 'Blocked';task.reason='Page still not found after one refresh retry. '+str(e)
                self.emit()
            except Exception as e:
                from browser_lifecycle import target_closed, BrowserInterrupted
                if target_closed(e) or isinstance(e,BrowserInterrupted) or self.browser_lost(page):
                    task.state='Blocked';task.reason='Testing tab closed or crashed during this page; no interrupted operation was replayed.'
                    self.run.add('Browser / Execution',safe_url(task.url),'Page execution interrupted','Testing tab remains available',task.reason,'Blocked',execution_failure=True,execution_reason='Timing or transport')
                    self.emit()
                    if not self.browser_lost(page):
                        self.reason=task.reason
                        if hasattr(self.audit,'mark_interrupted'):self.audit.mark_interrupted(task.reason)
                        break
                    continue
                task.state='Blocked';task.reason='Page execution deadline exceeded; uncertain operations were not replayed.' if isinstance(e,TimeoutError) else str(e)[:250]
                self.run.add('Navigation',safe_url(task.url),'Could not open page or module','The discovered page/module is accessible',task.label+': '+task.reason,'Blocked',execution_failure=isinstance(e,TimeoutError),execution_reason='Timing or transport' if isinstance(e,TimeoutError) else '');self.emit()
            finally:
                self.run.performance.page(task,page_started)
                # Snapshot after every terminal page outcome, including timeouts and duplicates.
                if task.state=='Checking':task.state='Blocked';task.reason='Page pass interrupted before verification.'
                self.emit();self.run.save()
                from model import atomic_json,redact,now
                atomic_json(self.run.path/'execution-checkpoint.json',redact({'saved_at':now(),'completed_page_ids':[t.key for t in self.visited],'remaining_page_ids':[t.key for t in self.queue],'coverage':self.run.coverage}))
                if hasattr(self.audit,'save_session') and not self.run.cancel.is_set() and not self.browser_lost(page):await self.audit.save_session()
        if self.queue:
            reason='Scan stopped by user.' if self.run.cancel.is_set() else self.reason or 'Page, time or navigation safety limit reached.'
            self.reason=self.reason or reason
            for task in self.queue:task.reason=reason
            self.run.add('Discovery','Coverage','Pages still waiting','Discovered pages are checked or explicitly accounted for',f'{len(self.queue)} navigation items remain. {reason}','Blocked')
        self.run.discovery.update(pages_visited=len(self.visited),pages_remaining=len(self.queue),page_budget=self.page_limit,discovered_navigation=len(self.tasks),excluded_navigation=self.excluded)
        self.emit()
        self.run.current_module='';self.run.current_page_id=''
    async def layout_current(self,page,task):
        """Probe each viewport independently, in-place, before slow functional workflows."""
        if not self.audit.viewports or task.key in self.inline_layouts:return
        self.inline_layouts.add(task.key)
        counts={'planned':len(self.audit.viewports),'checked':0,'blocked':0}
        self.layout_counts[task.key]=counts
        details=[{'width':w,'height':h,'status':'Not run','reason':'Viewport not reached.'} for w,h in self.audit.viewports]
        self.layout_details[task.key]=details
        if self.resize_navigation:
            self.layout_states[task.key]='Not completed';self.layout_blocked+=1
            counts['blocked']=counts['planned']
            for item in details:item.update(status='Blocked',reason='Previous resize caused navigation; sweep withheld.')
            self.run.add('Responsive',safe_url(task.final_url or task.url),'Screen sizes not repeated','Screen resizing does not repeatedly reload the target app','An earlier resize caused the target application to navigate/reload. Further screen-size sweeps were held back; other module checks continue.','Blocked')
            self.emit();return
        self.layout_states[task.key]='Checking'
        self.run.progress('Screen sizes',f'{task.label}: checking screen sizes before functional workflows',None)
        original=dict(page.viewport_size or {'width':1440,'height':900})
        document=self.audit.documents.get(page,{}).get('sequence')
        original_url=canonical(page.url)
        sizes=list(self.audit.viewports)
        def same_document():
            return canonical(page.url)==original_url and self.audit.documents.get(page,{}).get('sequence')==document
        try:
            # CSS breakpoint discovery is optional; it must never suppress the standard sizes.
            try:
                breakpoints=await asyncio.wait_for(page.evaluate(r'''() => {const out=[];for(const s of document.styleSheets){try{for(const r of s.cssRules||[]){if(r.media)for(const m of r.conditionText.matchAll(/(?:min|max)-width:\s*(\d+)px/g))out.push(Number(m[1]))}}catch{}}return [...new Set(out)].filter(w=>w>=320&&w<=2560).slice(0,4)}'''),timeout=3)
                sizes.extend((width,900) for base in breakpoints for width in (base-1,base,base+1))
            except Exception as e:
                from browser_lifecycle import target_closed
                if target_closed(e) or self.browser_lost(page):raise
            sizes=list(dict.fromkeys(sizes));counts['planned']=len(sizes)
            details[:]=[{'width':w,'height':h,'status':'Not run','reason':'Viewport not reached.'} for w,h in sizes]
            for item in details:
                width,height=item['width'],item['height']
                remaining=self.time_limit-(time.monotonic()-self.started)
                if self.run.cancel.is_set() or remaining<=0:break
                if not same_document():
                    self.resize_navigation=True;break
                self.active_viewport={'page_id':task.key,'page':task.label,'width':width,'height':height,'index':counts['checked']+counts['blocked']+1,'total':len(sizes)}
                self.run.current_viewport={'width':width,'height':height}
                item.update(status='Checking',reason='Viewport inspection in progress.')
                self.run.progress('Screen sizes',f'{task.label}: checking {width} × {height} ({self.active_viewport["index"]}/{len(sizes)})',None)
                self.emit()
                try:
                    # Per-viewport deadline instead of a single 90-second limit for all sizes.
                    async with asyncio.timeout(min(30,remaining)):
                        await page.set_viewport_size({'width':width,'height':height})
                        # Let resize handlers/layout/transition frames run. Do not wait on unrelated
                        # perpetual background XHR, carousels or rotating page text for every size.
                        await asyncio.sleep(.55)
                        if not same_document():raise ValueError('The target application navigated/reloaded while resizing.')
                        measured=await asyncio.wait_for(page.evaluate('() => ({width:innerWidth,height:innerHeight})'),timeout=3)
                        if measured!={'width':width,'height':height}:raise ValueError(f'Viewport not applied: requested {width}x{height}; measured {measured}.')
                        await self.check_page(page)
                        await self.audit.analyze(page,f'page-{task.key}-{width}x{height}-viewport')
                        if not same_document():raise ValueError('The target application navigated/reloaded while checking this size.')
                    counts['checked']+=1;self.layout_samples+=1
                    item.update(status='Checked',reason='Viewport applied and inspected; see recorded outcomes.')
                except Exception as e:
                    from browser_lifecycle import target_closed
                    if target_closed(e) or self.browser_lost(page):raise
                    counts['blocked']+=1
                    item.update(status='Blocked',reason=str(e)[:250] or type(e).__name__)
                    self.run.add('Responsive',safe_url(task.final_url or task.url),'Screen-size check incomplete','The requested viewport is applied and inspected',f'{width} × {height}: '+(str(e)[:250] or type(e).__name__), 'Blocked')
                    if not same_document():
                        self.resize_navigation=True;self.active_base=canonical(page.url);self.active_actions=();break
                finally:
                    self.emit()
        finally:
            # Count unattempted sizes too, without treating them as passed or executed.
            counts['blocked']=counts['planned']-counts['checked']
            for item in details:
                if item['status'] in ('Not run','Checking'):item.update(status='Blocked',reason='Stopped, interrupted, navigation changed or scan budget reached before this viewport was verified.')
            if counts['checked']==counts['planned']:
                self.layout_checked+=1;self.layout_states[task.key]='Done'
            else:
                self.layout_blocked+=1;self.layout_states[task.key]='Not completed'
                self.run.add('Responsive',safe_url(task.final_url or task.url),'Screen-size sweep incomplete','All planned screen sizes are inspected',f"{counts['checked']} of {counts['planned']} checked; {counts['blocked']} not completed. Remaining checks were not reported as passed.",'Blocked')
            self.active_viewport=None
            if not self.browser_lost(page):
                try:
                    await asyncio.wait_for(page.set_viewport_size(original),timeout=5)
                    await asyncio.sleep(.35)
                    if not same_document():
                        self.resize_navigation=True;self.active_base=canonical(page.url);self.active_actions=()
                except Exception as e:
                    self.run.add('Responsive',safe_url(task.final_url or task.url),'Desktop viewport restoration incomplete','Original viewport is restored before functional testing',str(e)[:250] or type(e).__name__,'Blocked')
                    # Do not perform functional controls at an unverified viewport.
                    self.emit();self.run.save()
                    raise
            self.run.current_viewport=original
            self.emit()
            self.run.save()
    async def layouts(self,page):
        """Finalize coverage only. Module sweeps already ran inline; no second pass."""
        if not self.audit.viewports:return
        remaining=sum(self.layout_states.get(t.key) not in ('Done','Not completed') for t in self.visited)
        if remaining>0:
            self.run.add('Responsive','Coverage','Screen sizes still waiting','Discovered pages receive screen-size checks or a stated limit',f'{remaining} pages did not complete the screen-size sweep before cancellation or the time limit. No page was revisited or refreshed to repeat the sweep.','Blocked')
        self.emit()
