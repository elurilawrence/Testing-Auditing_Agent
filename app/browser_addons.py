"""Browser-session-aware adapters; credentials stay in memory and worker stdin only."""
from __future__ import annotations
import asyncio,hashlib,json,socket,tempfile,urllib.parse
from pathlib import Path
from model import safe_url,atomic_json
from audit_scope import origin,validate_attestation,permits
from advanced import state,blocked,network_scanners,retire
from scanner_runtime import ROOT,node,invoke,worker

class BrowserTools:
    def __init__(self,audit):
        self.audit=audit;self.run=audit.run;self.temporary=None;self.scripts=0;self.script_bytes=0;self.authorization='';self.port=None;self.script_urls={}
    def chrome_args(self):
        if self.run.config.get('skip_external_workers') or not node():return []
        with socket.socket() as sock:sock.bind(('127.0.0.1',0));self.port=sock.getsockname()[1]
        return [f'--remote-debugging-port={self.port}','--remote-debugging-address=127.0.0.1']
    def observe_headers(self,request,headers):
        try:
            if origin(request.url)==origin(self.audit.root) and headers.get('authorization'):self.authorization=headers['authorization']
        except Exception:pass
    async def script(self,response,content_type):
        if self.run.config.get('skip_external_workers') or self.scripts>=10 or self.script_bytes>=4*1024*1024:return
        try:
            q=response.request
            if q.resource_type!='script' or origin(q.url)!=origin(self.audit.root) or response.status!=200:return
            length=response.headers.get('content-length','0')
            if int(length)>512*1024:return
            body=await response.body()
            if not body or len(body)>512*1024 or self.script_bytes+len(body)>4*1024*1024:return
            if self.temporary is None:self.temporary=tempfile.TemporaryDirectory(prefix='auditpilot_browser_js_')
            name=hashlib.sha256(q.url.encode()).hexdigest()[:20]+'.js';path=Path(self.temporary.name)/name
            if not path.exists():
                path.write_bytes(body);self.scripts+=1;self.script_bytes+=len(body);self.script_urls[name]=safe_url(q.url)
                self.run.discovery['captured_javascript']=[{'file':key,'url':value} for key,value in self.script_urls.items()]
        except Exception:pass
    async def auth(self):
        return {'authorization':self.authorization,'cookies':await self.audit.context.cookies(self.audit.root)}
    async def eligibility(self):
        if not self.run.config.get('allow_active'):state(self.run,'Active environment','Blocked','Observation mode: user authorization for isolated active tests was not supplied.');return
        try:
            parts=urllib.parse.urlsplit(self.audit.root);url=urllib.parse.urlunsplit((parts.scheme,parts.netloc,'/.well-known/auditpilot.json','',''))
            headers={'Authorization':self.authorization} if self.authorization else {}
            response=await self.audit.context.request.get(url,headers=headers,max_redirects=0,timeout=5000)
            if response.status!=200:raise ValueError('Target declaration is unavailable.')
            data=await response.body()
            if len(data)>16384:raise ValueError('Target declaration exceeds 16 KB.')
            self.run.active_policy=validate_attestation(json.loads(data),self.audit.root,True)
            state(self.run,'Active environment','Completed',self.run.active_policy['evidence'])
            self.run.add('Safety / Environment',safe_url(url),'Active-test environment declaration','Target declares isolated testing and current allowed capabilities',self.run.active_policy['evidence'],'Passed',confidence='Owner declaration, not independent infrastructure verification')
        except Exception:blocked(self.run,'Active environment','Target declaration missing, invalid, expired, redirected or from the wrong origin. Active tests remain disabled.')
    async def discovery(self):
        await self.eligibility()
        if self.run.config.get('skip_external_workers'):return []
        return await asyncio.to_thread(network_scanners,self.run)
    async def after(self,page):
        if self.run.config.get('skip_external_workers'):return
        run=self.run;run.current_module='';run.current_page_id='';auth=await self.auth();target=self.audit.root
        if permits(run.active_policy,target,'generated-read-api'):
            if not self.audit.schemas:blocked(run,'Schemathesis','No OpenAPI/Swagger schema was discovered in source or runtime traffic.')
            else:
                state(run,'Schemathesis','Running','Generating positive/negative same-origin read API cases, at most 24 requests.')
                try:
                    result=await asyncio.to_thread(worker,'api_worker.py',{'target':target,'permission':run.active_policy,'auth':auth,'schemas':[s for _,s in self.audit.schemas[:3]]},run,50)
                    if result.get('blocked'):raise ValueError(result['blocked'])
                    for row in result.get('tests',[]):
                        run.add('API / Generated',safe_url(target)+str(row['path']),'Schemathesis '+row['method']+' '+row.get('mode','coverage'),'Generated case satisfies declared response and server-error checks',row['message']+(' HTTP '+str(row['http_status']) if 'http_status' in row else ''),row['status'],severity='Medium' if row['status']=='Failed' else 'Informational',confidence='Contract-generated request',expectation_source='OpenAPI/Swagger contract; pinned Schemathesis and Hypothesis',remediation='Reproduce in an isolated fixture with the pinned generator, operation and generation mode; review contract versus implementation.')
                    run.generated_api=result;state(run,'Schemathesis','Partial' if result.get('limited') or any(t['status']=='Blocked' for t in result['tests']) else 'Completed',f"{result['operations']} operation candidates; {result['requests']} actual generated read requests. Remaining operations/writes are not covered.")
                except Exception as e:blocked(run,'Schemathesis',type(e).__name__+': generated API worker did not complete.')
        else:blocked(run,'Schemathesis','Generated API requests require current generated-read-api staging permission. Observed API checks still ran.')
        if self.temporary and self.scripts:
            await asyncio.to_thread(retire,run,self.temporary.name,self.script_urls)
            from security import gitleaks_scan
            await asyncio.to_thread(gitleaks_scan,run,self.temporary.name,'Downloaded JavaScript',self.script_urls)
        else:blocked(run,'Retire.js','No same-origin JavaScript was captured within the 10-file / 512 KB-per-file / 4 MB total budget.')
        if self.port and node():
            state(run,'Lighthouse','Running','Snapshot of the current authenticated page; no navigation/refresh.')
            try:
                result=json.loads(await asyncio.to_thread(invoke,[node(),ROOT/'runtime/node_worker.mjs'],run,{'action':'lighthouse','browser_url':f'http://127.0.0.1:{self.port}','page_url':page.url},40))
                if result.get('blocked'):raise ValueError(result['blocked'])
                for row in result.get('audits',[]):
                    if row['score']<1:run.add('UI / Lighthouse',safe_url(page.url),row['title'],'Applicable snapshot audit passes','Lighthouse snapshot rule '+row['id']+f" scored {row['score']}. Verify context; no business correctness or navigation performance score is implied.",'Needs Review',severity='Low',confidence='Lighthouse snapshot audit')
                run.lighthouse=result;state(run,'Lighthouse','Completed',result['limitation'],audits=len(result.get('audits',[])))
                run.add('UI / Lighthouse',safe_url(page.url),'Lighthouse snapshot executed','Current-page snapshot audits complete',f"{len(result.get('audits',[]))} applicable audit scores recorded. "+result['limitation'],'Passed',confidence='Tool execution only')
            except Exception as e:blocked(run,'Lighthouse',type(e).__name__+': managed browser snapshot could not complete.')
        else:blocked(run,'Lighthouse','Managed Node/QA packages are unavailable. Run setup_advanced.py.')
        if permits(run.active_policy,target,'bounded-load'):
            try:
                state(run,'Locust','Running','Two virtual readers, at most 12 GET requests, 10 seconds; no stress test.')
                result=await asyncio.to_thread(worker,'load_worker.py',{'target':target,'endpoint':target,'permission':run.active_policy,'auth':auth},run,20)
                if result.get('blocked'):raise ValueError(result['blocked'])
                run.load_probe=result;state(run,'Locust','Completed',result['limitation'],requests=result['requests'])
                run.add('Performance / Locust',safe_url(target),'Bounded read-load probe','Measured read latency/error observations are recorded',json.dumps(result),'Needs Review' if result['failures'] else 'Passed',severity='Low' if result['failures'] else 'Informational',confidence='Measured bounded probe',expectation_source='Owner-authorized isolated environment; no agreed SLA/capacity oracle')
            except Exception as e:blocked(run,'Locust',type(e).__name__+': bounded read-load probe did not complete.')
        else:blocked(run,'Locust','Requires current bounded-load staging permission. Normal page/API timing remains available.')
    def close(self):
        self.authorization=''
        if self.temporary:self.temporary.cleanup();self.temporary=None
