"""Run-local page and document-case ledger. Never use live body text as a page identity."""
from __future__ import annotations
import asyncio, hashlib, json, re, urllib.parse
from model import atomic_json, safe_url, redact
from policy import navigation_allowed
from audit_scope import permits

# Only well-known presentation parameters; unknown query parameters may identify a record.
VIEW_PARAMS={'page','pagenumber','pageindex','pagesize','limit','offset','sort','sortby','sortorder','order','search','q','filter','view','layout','perpage','rowsperpage'}
PARAMETER=re.compile(r'(?:^|/):[A-Za-z_][\w-]*(?:/|$)|\{[^/]+\}|<[^/]+>')

def view_parameter(k,v):
    name=k.lower().replace('_','').replace('-','')
    if name in ('page','pagenumber','pageindex','pagesize','limit','offset','perpage','rowsperpage'):return bool(re.fullmatch(r'\d+',v))
    if name in ('view','layout'):return v.lower() in ('grid','list','table','card','cards','tiles')
    return name in VIEW_PARAMS

def route_key(url):
    from navigation import canonical
    p=urllib.parse.urlsplit(canonical(url))
    pairs=[(k,v) for k,v in urllib.parse.parse_qsl(p.query,keep_blank_values=True) if not view_parameter(k,v)]
    # Preserve hash-router paths and their meaningful parameters.
    fragment=p.fragment
    if fragment.startswith(('/','!/')) and '?' in fragment:
        path,query=fragment.split('?',1)
        fp=[(k,v) for k,v in urllib.parse.parse_qsl(query,keep_blank_values=True) if not view_parameter(k,v)]
        fragment=path+('?' + urllib.parse.urlencode(sorted(fp)) if fp else '')
    return urllib.parse.urlunsplit((p.scheme,p.netloc,p.path,urllib.parse.urlencode(sorted(pairs)),fragment))

def concrete(path):
    if not isinstance(path,str) or not path.startswith('/') or path.startswith('//') or '\\' in path:return False
    p=urllib.parse.urlsplit(path)
    return not PARAMETER.search(urllib.parse.unquote(p.path)) and not PARAMETER.search(urllib.parse.unquote(p.fragment.split('?')[0]))

def ledger_url(url):
    p=urllib.parse.urlsplit(safe_url(url));fragment=p.fragment.split('?')[0]
    return urllib.parse.urlunsplit((p.scheme,p.netloc,p.path,p.query,fragment))

def case_key(kind,item):
    # Ignore descriptive names and IDs: duplicated identical executable fixtures need only one execution.
    value={k:v for k,v in item.items() if k not in ('id','name','description','title')}
    return hashlib.sha256((kind+'|'+json.dumps(value,sort_keys=True,ensure_ascii=False)).encode()).hexdigest()[:24]

# Structural identity for same-URL modules only. Values, counts, rows, dates and body text are excluded.
MODULE_SIGNATURE=r'''() => {const scope=document.querySelector('main,[role=main],.main-content,.page-content')||document.body;const vis=e=>!!e.getClientRects().length&&getComputedStyle(e).visibility!=='hidden';const norm=t=>(t||'').replace(/\s+/g,' ').trim().slice(0,160);return JSON.stringify({heading:[...scope.querySelectorAll('h1,h2')].filter(vis).slice(0,2).map(e=>norm(e.innerText)),active:[...scope.querySelectorAll('[role=tab][aria-selected=true],[role=tabpanel]:not([hidden])')].filter(vis).map(e=>e.getAttribute('aria-label')||e.id||(e.getAttribute('role')==='tab'?norm(e.innerText):'')),});}'''

class SinglePass:
    def __init__(self,audit,plan):
        self.audit=audit;self.run=audit.run;self.plan=plan or {};self.routes=set();self.modules=set();self.entries={};self.by_route={};self.page_urls={};self.api_cases=[];self.attempted=set()
        self.run.discovery['single_pass']={'routes':[],'document_cases':[],'duplicate_cases':0,'revision':'single-pass-20261216'}
        for kind in ('functional','ui_crud'):
            for item in self.plan.get(kind,[]):
                if not isinstance(item,dict):continue
                key=case_key(kind,item)
                if key in self.entries:
                    self.run.discovery['single_pass']['duplicate_cases']+=1;continue
                path=item.get('page','');row={'key':key,'id':str(item.get('id','')),'name':str(item.get('name',kind)),'kind':kind,'page':ledger_url(path),'status':'Waiting','reason':''}
                self.entries[key]=(kind,item,row)
                if kind=='functional' and item.get('kind')=='api_validation':self.api_cases.append(key);continue
                if not concrete(path):row.update(status='Blocked',reason='Concrete browser page binding missing.');continue
                url=urllib.parse.urljoin(audit.root,path)
                if not navigation_allowed(url,audit.root):row.update(status='Blocked',reason='Page outside navigation scope.');continue
                self.by_route.setdefault(route_key(url),[]).append(key);self.page_urls.setdefault(route_key(url),url)
        self.publish()
    def publish(self):
        data=self.run.discovery['single_pass'];data['routes']=sorted(ledger_url(u) for u in self.routes);data['document_cases']=[row for _,_,row in self.entries.values()]
        atomic_json(self.run.path/'single-pass.json',redact(data))
        self.run.event('single_pass_cases',cases=redact(data['document_cases']))
    def pending_routes(self):return list(self.page_urls.values())
    def enter(self,url,signature,before_signature,action=None,same_route=False):
        route=route_key(url);key=(route,signature)
        if route not in self.routes:
            self.routes.add(route);self.modules.add(key);self.publish();return 'page'
        # Only explicit navigation to distinct same-route modules can add a submodule.
        # Ordinary filters, repeated menus and changing data do not create new pages.
        if same_route and action and action.get('kind') in ('Tab','Menu') and signature!=before_signature and key not in self.modules:
            self.modules.add(key);return 'module'
        return 'duplicate'
    async def run_case(self,key):
        if key in self.attempted:return
        kind,item,row=self.entries[key]
        if row['status']!='Waiting' or self.run.cancel.is_set():return
        crawler=getattr(self.audit,'crawler',None)
        import time
        remaining=(crawler.started+crawler.time_limit-time.monotonic()) if crawler else 2700
        if remaining<=0:row.update(status='Blocked',reason='Overall scan coverage time limit reached.');self.publish();return
        cap='document-crud' if kind=='ui_crud' else 'functional-controls'
        if not permits(self.run.active_policy,self.audit.root,cap):
            row.update(status='Blocked',reason='Required isolated-environment authorization is missing or expired.');self.publish();return
        self.attempted.add(key);row['status']='Running';self.publish()
        self.run.progress('Document functional cases',row['name'],None)
        before=len(self.run.discovery.get('executed_cases',[]))
        try:
            if kind=='ui_crud':
                from ui_workflows import UIWorkflows
                await asyncio.wait_for(UIWorkflows(self.audit,{'ui_crud':[item]}).execute_one(item),timeout=min(150,remaining))
            else:
                from functional_actions import FunctionalActions
                await asyncio.wait_for(FunctionalActions(self.audit,{'functional':[item]}).execute(),timeout=min(remaining,180,max(60,30+10*len(item.get('steps',[])))))
            cases=self.run.discovery.get('executed_cases',[])[before:]
            from report_coverage import workflow_outcome
            status,reason=workflow_outcome(cases)
            row.update(status=status,reason=reason,case_ids=[c['id'] for c in cases])
        except Exception as exc:
            row.update(status='Blocked',reason='Case budget exceeded; no uncertain write is replayed.' if isinstance(exc,TimeoutError) else 'Execution interrupted: '+type(exc).__name__)
            # A cancelled case is never shown as a verified success or retried blindly.
            for c in self.run.discovery.get('executed_cases',[])[before:]:
                if c.get('status')=='Running':
                    from model import now
                    c.update(status='Blocked',finished=now());c.setdefault('verification_scope',[]).append(row['reason'])
            self.run.add('Functional / Document controls',row['page'],row['name']+' incomplete','Document case completes safely',row['reason'],'Blocked',execution_failure=True,execution_reason='Timing or transport')
        finally:
            atomic_json(self.run.path/'executed-cases.json',__import__('model').redact(self.run.discovery.get('executed_cases',[])))
            self.publish()
    async def on_page(self,page):
        route=route_key(page.url)
        # An explicitly declared collection may use the existing exact-slug convention.
        # Do not guess among several known pages or repeat an explicitly bound collection.
        if permits(self.run.active_policy,self.audit.root,'document-crud'):
            bound={i.get('collection') for k,i,r in self.entries.values() if k=='ui_crud'}
            known={route_key(t.url) for t in self.audit.crawler.tasks.values() if not t.actions}
            for collection in self.run.active_policy.get('crud_paths',[]):
                slug=collection.rstrip('/').rsplit('/',1)[-1]
                matches=[u for u in known if urllib.parse.urlsplit(u).path.rstrip('/').rsplit('/',1)[-1]==slug]
                if collection in bound or matches!=[route]:continue
                item={'name':slug+' automatic UI CRUD','collection':collection,'page':urllib.parse.urlsplit(page.url).path}
                key=case_key('ui_crud',item);row={'key':key,'id':'','name':item['name'],'kind':'ui_crud','page':safe_url(item['page']),'status':'Waiting','reason':''}
                if key not in self.entries:
                    self.entries[key]=('ui_crud',item,row);self.by_route.setdefault(route,[]).append(key)
        for key in self.by_route.get(route,[]):
            if self.run.cancel.is_set() or page.is_closed() or (hasattr(self.audit,"lost") and self.audit.lost(page)):break
            # Do not reopen a different route merely to run another case.
            if route_key(page.url)!=route:break
            await self.run_case(key)
    async def finish(self,allow_api=True):
        for key in self.api_cases:
            if not allow_api or self.run.cancel.is_set():break
            await self.run_case(key)
        for _,_,row in self.entries.values():
            if row['status'] in ('Waiting','Running'):row.update(status='Blocked',reason='Page not reached, execution interrupted or coverage budget reached. No test result inferred; uncertain writes are not replayed.')
        self.publish()
