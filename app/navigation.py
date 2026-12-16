"""Breadth-first, bounded discovery of links and read-only SPA navigation states."""
from __future__ import annotations
import asyncio,dataclasses,hashlib,json,re,time,urllib.parse
from collections import deque,Counter
from model import safe_url
from policy import navigation_allowed,origin,MUTATION
from page_recovery import PAGE_SCREEN,MissingPage,missing_page_reason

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

class Explorer:
    def __init__(self,audit):
        self.audit=audit;self.run=audit.run;self.root=audit.root
        self.queue=deque();self.tasks={};self.states=set();self.global_actions=set();self.visited=[];self.excluded=0;self.action_count=0
        self.page_limit=int(self.run.config.get('max_pages',250));self.time_limit=int(self.run.config.get('max_scan_seconds',2700))
        self.max_tasks=1500;self.max_actions=1000;self.started=time.monotonic();self.reason='';self.menu_checks=set()
        self.layout_checked=0;self.layout_samples=0;self.layout_blocked=0
        self.refresh_attempts=set();self.refresh_recovered=set();self.refresh_findings=set()
        self.refreshed_urls=set();self.active_base='';self.active_actions=();self.url_controls={};self.inline_layouts=set()
        self.layout_states={};self.resize_navigation=False
    def snapshot(self):
        check_counts=Counter(c.get('page_id') for c in self.run.checks if c.get('page_id'))
        rows=[{'id':t.key,'name':t.label,'kind':t.kind,'url':safe_url(t.final_url or t.url),'status':t.state,'reason':t.reason,'from':safe_url(t.parent) if t.parent else '',
            'checks':check_counts[t.key],'screen_sizes':self.layout_states.get(t.key,'Not run')} for t in self.tasks.values()]
        counts={s:sum(t.state==s for t in self.tasks.values()) for s in ('Queued','Checking','Checked','Blocked','Failed','Duplicate')}
        return {'pages_found':sum(t.state!='Duplicate' for t in self.tasks.values()),'pages_checked':len(self.visited),'pages_pending':counts['Queued']+counts['Checking'],
            'pages_blocked':counts['Blocked'],'pages_failed':counts['Failed'],'duplicates':counts['Duplicate'],'excluded_links':self.excluded,
            'modules_checked':sum(t.kind in ('Menu','Tab','Card') for t in self.visited),'navigation_actions':self.action_count,'pages':rows,
            'layout_pages_checked':self.layout_checked,'layout_pages_pending':max(0,len(self.visited)-self.layout_checked-self.layout_blocked),
            'layout_pages_blocked':self.layout_blocked,'screen_sizes_checked':self.layout_samples,'limit_note':self.reason,
            'pages_refreshed':len(self.refresh_attempts),'pages_recovered_after_refresh':len(self.refresh_recovered)}
    def emit(self):
        result=self.snapshot();result.update(self.audit.api_stats());self.run.coverage=result;self.run.event('coverage',coverage=result)
    def allowed(self,url):return navigation_allowed(url,self.root) and not ASSET.search(url)
    def add_url(self,url,label='',kind='Page',parent='',control=None):
        try:url=canonical(url)
        except ValueError:return
        if not self.allowed(url):self.excluded+=1;return
        key=hashlib.sha256(('url:'+url).encode()).hexdigest()[:16]
        if control:self.url_controls[url]=control
        if key in self.tasks:
            if control and not self.tasks[key].control:self.tasks[key].control=control
            return
        if len(self.tasks)>=self.max_tasks:self.reason='Discovered navigation exceeded the safety queue limit.';return
        task=Task(key,url,label[:140] or urllib.parse.urlsplit(url).path or 'Home',kind,parent=parent,control=control)
        self.tasks[key]=task;self.queue.append(task)
    def add_action(self,base,action):
        if UNSAFE_TEXT.search(action['text']) or UTILITY_TEXT.search(action['text']) or action['text'].strip().lower() in ('submit','ok','yes','confirm'):self.excluded+=1;return
        if len(base.actions)>=5:self.excluded+=1;return
        if action.get('global'):
            global_key=(action['selector'],action['text'])
            if global_key in self.global_actions:return
            self.global_actions.add(global_key)
        actions=base.actions+(action,)
        identity=canonical(base.url)+json.dumps([(x['selector'],x['text']) for x in actions])
        key=hashlib.sha256(identity.encode()).hexdigest()[:16]
        if key in self.tasks:return
        if len(self.tasks)>=self.max_tasks:self.reason='Discovered navigation exceeded the safety queue limit.';return
        task=Task(key,base.url,action['label'],action['kind'],actions,parent=base.final_url or base.url,context_heading=base.context_heading)
        self.tasks[key]=task
        if not action.get('global'):self.queue.appendleft(task)
        else:self.queue.append(task)
    async def ready(self,page):
        previous=None;stable=0
        deadline=time.monotonic()+8
        while time.monotonic()<deadline:
            if self.run.cancel.is_set():return
            try:
                sig=await page.evaluate("() => (document.body?.innerText||'').length+'|'+document.querySelectorAll('a,button,[role=tab]').length")
                stable=stable+1 if sig==previous else 0;previous=sig
                if stable>=2 and not self.audit.api_busy(page):return
            except Exception:pass
            await page.wait_for_timeout(180)
    async def menus(self,page):
        opened=set()
        for _ in range(4):
            collected=await page.evaluate(COLLECT);changed=False
            for item in collected['actions']:
                key=(item['selector'],item['text'])
                if key in opened or item.get('expanded')!='false' or UNSAFE_TEXT.search(item['text']):continue
                if item['kind']!='Menu':continue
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
            if not changed:return
    async def find_control(self,page,action):
        # Resolve again after a route/tab change; old nth-child selectors may point elsewhere.
        collected=await page.evaluate(COLLECT)
        candidates=collected['actions']+[x['control'] for x in collected['links'] if x.get('control')]
        matches=[x for x in candidates if (action.get('route_url') and x.get('route_url') and canonical(x['route_url'])==canonical(action['route_url'])) or (not action.get('route_url') and x['text']==action['text'] and (not action.get('label') or x.get('label')==action['label']))]
        matches.sort(key=lambda x:x['selector']!=action['selector'])
        for item in matches:
            locator=page.locator(item['selector']).first
            if await locator.count() and await locator.is_visible():return locator
        if not action.get('route_url'):
            role=action.get('role') or ('button' if action['tag']=='button' else 'link' if action['tag']=='a' else '')
            locator=page.get_by_role(role,name=action['text'],exact=True).first if role else page.get_by_text(action['text'],exact=True).first
            if await locator.count() and await locator.is_visible():return locator
        return None
    async def click(self,page,action):
        locator=await self.find_control(page,action)
        if locator is None:raise ValueError('Navigation control is no longer visible: '+action['text'])
        await locator.click(timeout=5000);self.action_count+=1;await self.ready(page)
<<<<<<< HEAD
        self.run.current_steps.append({'number':len(self.run.current_steps)+1,'action':'Click navigation control','target':action['text'],'expected':'Selected page/module opens','actual':'Click completed; page settled','status':'Passed'})
=======
>>>>>>> origin/main
    @staticmethod
    def action_key(action):return (action.get('selector'),action.get('text'),action.get('route_url'))
    async def navigate_to(self,page,url,control=None):
        if canonical(page.url)==canonical(url):return False
        await self.menus(page)
        control=control or self.url_controls.get(canonical(url))
        if not control:
            links=await page.evaluate(COLLECT)
            control=next((x.get('control') for x in links['links'] if canonical(x['url'])==canonical(url)),None)
        if control and not control.get('target_blank') and await self.find_control(page,control) is not None:
            before=canonical(page.url)
            await self.click(page,control)
            if canonical(page.url)==before and canonical(page.url)!=canonical(url):raise ValueError('Navigation control did not open its route; the current page was kept for review instead of reloaded.')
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
        reason=missing_page_reason(await page.evaluate(PAGE_SCREEN),status)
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
        await self.menus(page)
        before=await page.evaluate(FINGERPRINT)
        before_url=canonical(page.url)
        remaining=task.actions
        if not task.actions:
            await self.navigate_to(page,task.url,task.control)
            self.active_base=canonical(page.url);self.active_actions=()
        elif task.actions[-1].get('global') and await self.find_control(page,task.actions[-1]) is not None:
            remaining=(task.actions[-1],)
        else:
            if canonical(page.url)!=canonical(task.url):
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
            try:
                await self.click(page,action)
            except ValueError as e:
                if not str(e).startswith('Navigation control is no longer visible:'):raise
                await self.ready(page);await self.menus(page)
                await self.click(page,action)
            if not navigation_allowed(page.url,self.root):raise ValueError('Navigation left the allowed website or opened an unsafe action.')
            await self.check_page(page)
            if await self.audit.is_login(page):
                if not await self.audit.authentication(page):raise ValueError('Login was not completed for this module.')
                await self.check_page(page)
            await self.menus(page)
        await self.check_page(page)
        if await self.audit.is_login(page):
            if not await self.audit.authentication(page):raise ValueError('Login was not completed for this page.')
            await self.check_page(page)
        self.active_base=canonical(page.url)
        self.active_actions=task.actions if canonical(page.url)==canonical(task.url) else ()
        after=await page.evaluate(FINGERPRINT)
        if task.actions and record:
            action=task.actions[-1]
            self.run.add('Functional / Navigation',safe_url(page.url),'Page or module opened','The selected navigation control opens its content',f"{action['label']}: "+('page content changed.' if before!=after or canonical(page.url)!=before_url else 'no new content was detected; this may already be the active page.'),'Passed' if before!=after or canonical(page.url)!=before_url else 'Needs Review')
        task.final_url=page.url
        return after
    async def context_heading(self,page):
        return await page.evaluate("() => {const s=document.querySelector('main,[role=main],.main-content,.page-content')||document.body;return (s.querySelector('h1,h2')?.innerText||'').trim().slice(0,160)}")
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
        if timing:self.run.add('Performance',module,'Page loading time','Loading time is measured for the opened document',json.dumps(timing)+'; values are milliseconds, not a load-test result.','Passed')
        await self.audit.constraints(page)
        return not bool(data_error)
    async def explore(self,page):
        self.add_url(page.url,'Starting page');self.emit()
        while self.queue and len(self.visited)<self.page_limit and time.monotonic()-self.started<self.time_limit and self.action_count<self.max_actions and not self.run.cancel.is_set():
            task=self.queue.popleft();task.state='Checking';self.emit()
<<<<<<< HEAD
            self.run.current_module=task.label;self.run.current_page_id=task.key;self.run.current_steps=[]
            self.run.progress('Pages & modules',f'Opening {task.label} · {len(self.visited)} checked, {len(self.queue)} waiting',35)
            try:
                fingerprint=await self.restore(page,task)
                self.run.current_steps.insert(0,{'number':1,'action':'Open discovered module','target':safe_url(page.url),'expected':'Module opens','actual':'Module opened','status':'Passed'})
                guards=getattr(self.audit,'guards',None)
                if guards:
                    from interaction_guards import DIALOGS
                    if await page.locator(DIALOGS).count():
                        await self.audit.analyze(page,'dialog-'+task.key+'-desktop')
                        await self.layout_current(page,task)
                    await guards.recover(page)
=======
            self.run.current_module=task.label;self.run.current_page_id=task.key
            self.run.progress('Pages & modules',f'Opening {task.label} · {len(self.visited)} checked, {len(self.queue)} waiting',35)
            try:
                fingerprint=await self.restore(page,task)
>>>>>>> origin/main
                if self.run.cancel.is_set():task.state='Blocked';task.reason='Scan stopped by user.';break
                identity=canonical(page.url)+'|'+hashlib.sha256((fingerprint or '').encode()).hexdigest()
                if identity in self.states:task.state='Duplicate';task.reason='This page/content was already checked.';self.emit();continue
                self.states.add(identity)
                functional_ok=await self.functional(page,task)
                await self.audit.analyze(page,f'page-{task.key}-desktop')
                await self.audit.axe(page)
                links=await page.evaluate(COLLECT)
                for item in links['links']:self.add_url(item['url'],item['label'],item['kind'],page.url,item.get('control'))
                # For route changes, future navigation starts from the destination URL.
                base=Task(task.key,page.url,task.label,task.kind,task.actions if canonical(page.url)==canonical(task.url) else (),final_url=page.url,context_heading=await self.context_heading(page))
                for action in links['actions']:self.add_action(base,action)
                if functional_ok:await self.layout_current(page,task)
                task.state='Checked' if functional_ok else 'Blocked'
                if functional_ok:
                    self.visited.append(task)
                    self.run.pages.append({'url':safe_url(page.url),'title':await page.title(),'name':task.label,'kind':task.kind,'navigation_steps':len(task.actions)})
                if functional_ok:
                    from functional_reads import ReadChecks
                    try:await ReadChecks(self,page,task).execute()
                    except Exception as e:self.run.add('Functional / Read controls',safe_url(task.final_url or task.url),'Read control exercise incomplete','Read-only probes complete safely',type(e).__name__,'Blocked')
                self.run.discovery['pages_visited']=len(self.visited);self.emit();self.run.save()
            except MissingPage as e:
                task.state='Failed' if e.confirmed else 'Blocked';task.reason='Page still not found after one refresh retry. '+str(e)
                self.emit()
            except Exception as e:
                task.state='Blocked';task.reason=str(e)[:250]
                self.run.add('Navigation',safe_url(task.url),'Could not open page or module','The discovered page/module is accessible',task.label+': '+str(e)[:250],'Blocked');self.emit()
        if self.queue:
            reason='Scan stopped by user.' if self.run.cancel.is_set() else 'Page, time or navigation safety limit reached.'
            self.reason=self.reason or reason
            for task in self.queue:task.reason=reason
            self.run.add('Discovery','Coverage','Pages still waiting','Discovered pages are checked or explicitly accounted for',f'{len(self.queue)} navigation items remain. {reason}','Blocked')
        self.run.discovery.update(pages_visited=len(self.visited),pages_remaining=len(self.queue),page_budget=self.page_limit,discovered_navigation=len(self.tasks),excluded_navigation=self.excluded)
        self.emit()
        self.run.current_module='';self.run.current_page_id=''
    async def layout_current(self,page,task):
        """Finish the current module's screen sizes in place; never revisit its URL."""
        if not self.audit.viewports or task.key in self.inline_layouts:return
        self.inline_layouts.add(task.key)
        if self.resize_navigation:
            self.layout_states[task.key]='Not completed';self.layout_blocked+=1
            self.run.add('Responsive',safe_url(task.final_url or task.url),'Screen sizes not repeated','Screen resizing does not repeatedly reload the target app','An earlier resize caused the target application to navigate/reload. Further screen-size sweeps were held back; other module checks continue.','Blocked')
            return
        self.layout_states[task.key]='Checking'
        self.run.progress('Screen sizes',f'{task.label}: checking screen sizes before the next module',None)
        complete=True
        try:
            sizes=list(self.audit.viewports)
            breakpoints=await page.evaluate(r'''() => {const out=[];for(const s of document.styleSheets){try{for(const r of s.cssRules||[]){if(r.media)for(const m of r.conditionText.matchAll(/(?:min|max)-width:\s*(\d+)px/g))out.push(Number(m[1]))}}catch{}}return [...new Set(out)].filter(w=>w>=320&&w<=2560).slice(0,4)}''')
            sizes.extend((width,900) for base in breakpoints for width in (base-1,base,base+1))
            document=self.audit.documents.get(page,{}).get('sequence')
            for width,height in dict.fromkeys(sizes):
                if self.run.cancel.is_set() or time.monotonic()-self.started>=self.time_limit:complete=False;break
                await page.set_viewport_size({'width':width,'height':height});await self.ready(page)
                if self.audit.documents.get(page,{}).get('sequence')!=document:
                    self.resize_navigation=True
                    self.active_base=canonical(page.url);self.active_actions=()
                    raise ValueError('The target application navigated/reloaded while resizing. Remaining widths were stopped to avoid repeatedly reloading this module.')
                await self.check_page(page)
                await self.audit.analyze(page,f'page-{task.key}-{width}x{height}')
                self.layout_samples+=1
            if complete:self.layout_checked+=1;self.layout_states[task.key]='Done'
            else:self.layout_states[task.key]='Not completed'
        except Exception as e:
            self.layout_blocked+=1
            self.layout_states[task.key]='Not completed'
            self.run.add('Responsive',safe_url(task.final_url or task.url),'Screen-size check incomplete','The current module can be resized without leaving it',str(e)[:350],'Blocked')
        finally:
            if not page.is_closed():
                await page.set_viewport_size({'width':1440,'height':900});await self.ready(page)
        self.emit()
    async def layouts(self,page):
        """Finalize coverage only. Module sweeps already ran inline; no second pass."""
        if not self.audit.viewports:return
        remaining=len(self.visited)-self.layout_checked-self.layout_blocked
        if remaining>0:
            self.run.add('Responsive','Coverage','Screen sizes still waiting','Discovered pages receive screen-size checks or a stated limit',f'{remaining} pages did not complete the screen-size sweep before cancellation or the time limit. No page was revisited or refreshed to repeat the sweep.','Blocked')
        self.emit()
