"""Ground documents in runtime evidence. Never execute code or infer successful CRUD from prose.
Exact REST fixtures can be embedded as JSON in any text-decodable document.
"""
from __future__ import annotations
import json,re,urllib.parse
from model import atomic_json,safe_url,redact
from policy import origin,navigation_allowed
from audit_scope import permits,allowed_read

METHODS='GET|HEAD|POST|PUT|PATCH|DELETE'

def analyze_document(path,text,cases):
    endpoints={};pages=set();crud=[];ui_crud=[];functional=[]
    api_origin=''
    match=re.search(r'(?im)^\s*[-* ]*\*{0,2}API origin:\*{0,2}\s*`?(https?://[^\s`<>]+)',text)
    if match:api_origin=match.group(1).rstrip('.,;')
    def endpoint(method,path,reference):
        method=str(method).upper();path=str(path).strip().strip('`.,;')
        if method not in METHODS.split('|') or not path.startswith('/') or path.startswith('//') or len(path)>1000:return
        key=(method,path)
        endpoints.setdefault(key,{'method':method,'path':path,'references':[]})['references'].append(reference)
    for c in cases:
        endpoint(c.get('method',''),c.get('endpoint',''),c['id'])
        for p in re.findall(r'(?<!\w)(/(?:user|admin|dashboard|login|pages|modules)[/\w{}:.?=&%#-]*)',c.get('steps','')):
            if '{' not in p:pages.add(p.rstrip('.,;'))
    for method,p in re.findall(r'\b('+METHODS+r')\s+[`\"\']?(/[^\s`\"\'<>|]+)',text,re.I):endpoint(method,p,'Document text')
    # JSON is data, never Python/JS, executable selectors, or shell commands.
    candidates=[]
    try:candidates.append(json.loads(text))
    except (ValueError,TypeError):pass
    for block in re.findall(r'```(?:json)?\s*\n(.*?)```',text,re.S|re.I):
        try:candidates.append(json.loads(block))
        except ValueError:continue
    for d in candidates:
        if not isinstance(d,dict) or d.get('auditpilot_document')!=1:continue
        for row in d.get('functional',[])[:100]:
            if isinstance(row,dict):functional.append(row)
        for row in d.get('ui_crud',[])[:20]:
            if isinstance(row,dict):ui_crud.append(row)
        for row in d.get('crud',[])[:20]:
            if isinstance(row,dict):crud.append(row)
        for row in d.get('endpoints',[])[:500]:
            if isinstance(row,dict):endpoint(row.get('method','GET'),row.get('path',''),'Document endpoint fixture')
        for p in d.get('pages',[])[:250]:
            if isinstance(p,str) and p.startswith('/') and not p.startswith('//'):pages.add(p)
    return {'source':str(path.name),'modules':sorted({c['module'] for c in cases if c.get('module')}),
        'pages':sorted(pages)[:250],'endpoints':list(endpoints.values())[:1000],'api_origin':api_origin,
        'crud':crud,'ui_crud':ui_crud,'functional':functional,'reference_cases':cases,'limits':{'endpoints':1000,'pages':250,'crud_flows':20}}

def public_plan(plan):
    """No request values (possibly credentials) are written to disk or sent to the UI."""
    from single_pass import case_key
    return redact({**plan,'functional':[{'id':r.get('id',''),'key':case_key('functional',r),'name':r.get('name','Functional workflow'),'page':r.get('page',''),'kind':r.get('kind',''),'status':'Waiting'} for r in plan.get('functional',[])],'ui_crud':[{'id':r.get('id',''),'key':case_key('ui_crud',r),'name':r.get('name','UI CRUD'),'page':r.get('page',''),'collection':r.get('collection',''),'status':'Waiting'} for r in plan.get('ui_crud',[])],'crud':[{'id':r.get('id',''),'key':case_key('crud',r),'name':str(r.get('name','CRUD workflow')),'collection':str(r.get('collection','')),
        'status':'Waiting','reason':'Requires declared disposable collection and explicit request fixtures.'} for r in plan['crud']]})

class DocumentFlow:
    def __init__(self,audit,plan):
        self.audit=audit;self.run=audit.run;self.plan=plan;self.inventory=[];self.sent=0
        self.case=None;self.marker='auditpilot-'+self.run.id;self.owned=set();self.candidates=set()
    def publish(self):
        atomic_json(self.run.path/'document-execution.json',self.inventory)
        self.run.discovery['document_execution']=self.inventory
        self.run.event('document_execution',cases=self.inventory)
    def outcome(self,row,status,reason,check=None):
        row.update(status=status,reason=reason)
        if check:row['related_checks']=[check['id']]
        self.publish()
    def url(self,path):
        if not isinstance(path,str) or not path.startswith('/') or path.startswith('//') or '\\' in path:raise ValueError('An exact same-origin path is required.')
        u=urllib.parse.urljoin(self.audit.root,path)
        if origin(u)!=origin(self.audit.root):raise ValueError('Document URL escaped target origin.')
        return u
    async def request(self,method,path,payload=None,crud=False):
        if self.run.cancel.is_set():raise ValueError('Testing stopped.')
        if self.sent>=100:raise ValueError('Document request budget reached (100).')
        u=self.url(path)
        if crud:
            if not permits(self.run.active_policy,self.audit.root,'document-crud'):raise ValueError('Disposable CRUD permission missing or expired.')
            if method=='POST':
                if path not in self.run.active_policy.get('crud_paths',[]):raise ValueError('Create escaped declared collection.')
            elif method=='GET':
                if path not in self.candidates and path not in self.owned:raise ValueError('Read identifier was not returned by this run create request.')
            elif method in ('PUT','PATCH','DELETE'):
                if path not in self.owned:raise ValueError('Mutation denied: record ownership is not verified.')
            else:raise ValueError('Unsupported CRUD operation.')
        elif not permits(self.run.active_policy,self.audit.root,'generated-read-api') or not allowed_read(method,u,self.audit.root):
            raise ValueError('Generated read permission missing or request is not a safe read.')
        self.sent+=1
        headers={}
        if self.audit.addons.authorization:headers['Authorization']=self.audit.addons.authorization
        kwargs={'headers':headers,'timeout':7000,'max_redirects':0}
        if payload is not None:kwargs['data']=payload
        res=await self.audit.context.request.fetch(u,method=method,**kwargs)
        try:
            if int(res.headers.get('content-length','0'))>2*1024*1024:raise ValueError('Response exceeds document read budget.')
            body=await res.body()
            if len(body)>2*1024*1024:raise ValueError('Response exceeds document read budget.')
            try:value=json.loads(body)
            except (ValueError,UnicodeError):value=None
            if self.case:
                self.case.step('Request '+method,safe_url(u),value=payload,expected='Documented operation returns its expected result',actual='HTTP '+str(res.status),status='Passed' if res.status<400 else 'Needs Review',api={'method':method,'path':path,'status':res.status})
            return res.status,value
        finally:await res.dispose()
    async def reads(self):
        observed={}
        for r in self.run.api_results:
            observed.setdefault((r['method'],urllib.parse.urlsplit(r['url']).path),[]).append(r)
        observed_origins={origin(r['url']) for r in self.run.api_results if r.get('url','').startswith(('http://','https://'))}
        for item in self.plan['endpoints']:
            row={**item,'id':'DOC-API-'+str(len(self.inventory)+1),'kind':'endpoint','status':'Waiting'};self.inventory.append(row)
            matches=observed.get((item['method'],urllib.parse.urlsplit(item['path']).path),[])
            if len({origin(r['url']) for r in matches})>1:
                self.outcome(row,'Blocked','Endpoint observed on multiple origins; explicit binding required.');continue
            previous=next((r for r in matches if int(r.get('status') or 0)>=500),matches[-1] if matches else None)
            if previous:
                # Match transport evidence only; never claim the document business assertion passed.
                code=int(previous.get('status') or 0)
                if code>=500:
                    # The browser has already recorded the actual response; link it instead of making a duplicate failed check.
                    linked=next((c for c in self.run.checks if previous['id'] in c.get('evidence',[]) and c.get('status')=='Failed'),None)
                    if linked:self.outcome(row,'Failed',linked['actual'],linked);continue
                if code in (404,410) and not any(c.get('status')=='Failed' and previous['id'] in c.get('evidence',[]) for c in self.run.checks):
                    self.outcome(row,'Observed',f'HTTP {code} recorded; expected record/validation outcome is not established.');continue
                if code>=500 or code in (404,410):
                    c=self.run.add('API / Document',previous['url'],'Documented endpoint unavailable',
                        'The documented endpoint exists and responds without a server error',f"{item['method']} returned HTTP {code}.",
                        'Failed',severity='Medium',confidence='Confirmed observed response',evidence=[previous['id']],
                        expectation_source='Explicit endpoint in uploaded document')
                    self.outcome(row,'Failed',c['actual'],c)
                else:self.outcome(row,'Observed',f"Actual HTTP {code} recorded; document business assertion remains unverified.")
                continue
            from single_pass import concrete
            if item['method'] not in ('GET','HEAD') or not concrete(item['path']):
                self.outcome(row,'Blocked','Request body/path fixture unavailable. No guessed writes or record IDs were sent.');continue
            declared=self.plan.get('api_origin','')
            if any(o!=origin(self.audit.root) for o in observed_origins) or (declared and origin(declared)!=origin(self.audit.root)):
                self.outcome(row,'Blocked','Unobserved endpoint in split-origin deployment; no request is guessed on the frontend origin. Separate API target authorization and binding required.');continue
            try:
                status,_=await self.request(item['method'],item['path'])
                failed=status>=500 or status in (404,410)
                c=self.run.add('API / Document',safe_url(self.url(item['path'])),'Documented endpoint unavailable' if failed else 'Document endpoint response',
                    'The documented endpoint exists and responds without a server error',f"{item['method']} returned HTTP {status}.",
                    'Failed' if failed else 'Needs Review' if status>=300 else 'Passed',severity='Medium' if failed else 'Informational',
                    confidence='Confirmed transport result',evidence=['document-execution.json'],expectation_source='Explicit endpoint in uploaded document',
                    steps_to_reproduce=f"Request {item['method']} {safe_url(self.url(item['path']))} with the test session.")
                self.outcome(row,c['status'],c['actual'],c)
            except Exception as e:self.outcome(row,'Blocked',str(e) if isinstance(e,ValueError) else type(e).__name__+': request could not complete')
            if self.run.cancel.is_set():break
    @staticmethod
    def at(value,path):
        for key in path.split('.'):
            if not isinstance(value,dict) or key not in value:raise ValueError('Documented response field is absent.')
            value=value[key]
        return value
    def fixture(self,value):
        if not isinstance(value,dict) or not value or len(value)>50:raise ValueError('An explicit JSON object fixture with at most 50 fields is required.')
        raw=json.dumps(value)
        if len(raw)>16000 or '{{run_token}}' not in raw:raise ValueError('Each write fixture must contain {{run_token}} to identify disposable test data.')
        if any(re.search(r'password|otp|token|authorization|cookie|secret',str(key),re.I) for key in value):raise ValueError('Credentials and authentication requests are excluded from CRUD fixtures.')
        return json.loads(raw.replace('{{run_token}}',self.marker))
    def collection(self,item):
        path=item.get('collection','');self.url(path)
        if urllib.parse.urlsplit(path).query or urllib.parse.urlsplit(path).fragment or not re.fullmatch(r'/[A-Za-z0-9_/-]+',path):raise ValueError('CRUD collection must be an exact resource path.')
        path=path.rstrip('/')
        allowed=self.run.active_policy.get('crud_paths',[])
        if path not in allowed:raise ValueError('Collection is not explicitly declared disposable by the target.')
        if re.search(r'(?i)auth|login|otp|payment|razorpay|transfer|user|account|role|permission',path):raise ValueError('Identity, payment and permission collections cannot be mutated by document CRUD.')
        return path
    async def crud(self,item):
        from single_pass import case_key
        row={'id':'DOC-CRUD-'+str(len(self.inventory)+1),'kind':'crud','plan_key':case_key('crud',item),'collection':str(item.get('collection','')),'name':str(item.get('name','CRUD workflow'))[:120],'status':'Waiting','operations':[]};self.inventory.append(row)
        from casebook import Case
        self.case=Case(self.run,row['name'],self.audit.root,module=row['name'],inputs={},template='rest-crud|'+str(item.get('collection','')),preconditions=['Owner-declared disposable resource and explicit fixture'])
        owned=None;collection=None;cleaned=False;delete_attempted=False;hard=item.get('delete_mode','soft')=='hard'
        try:
            if not permits(self.run.active_policy,self.audit.root,'document-crud'):raise ValueError('Document CRUD needs isolated-environment permission; normal browsing continues.')
            if self.sent>92:raise ValueError('Insufficient remaining request budget for CRUD verification and cleanup; no create request sent.')
            collection=self.collection(item);create=self.fixture(item.get('create'));update=self.fixture(item.get('update'))
            self.case.data['inputs']={'create':create,'update':update};self.case.publish()
            id_field=item.get('id_field','id');record_field=item.get('record_field','');update_method=item.get('update_method','PATCH')
            if update_method not in ('PATCH','PUT'):raise ValueError('Document update_method must be PATCH or PUT.')
            if not isinstance(id_field,str) or not re.fullmatch(r'[\w.]{1,100}',id_field):raise ValueError('Invalid response identifier field.')
            if not isinstance(record_field,str) or record_field and not re.fullmatch(r'[\w.]{1,100}',record_field):raise ValueError('Invalid record response field.')
            for payload in (create,update):
                if any(isinstance(v,(dict,list)) for v in payload.values()):raise ValueError('Nested business payloads require a dedicated adapter; no guessed assertions.')
            self.run.progress('Document workflows','Testing '+row['name']+' using disposable records',None)
            code,value=await self.request('POST',collection,create,True)
            if code>=500 or code==404:
                self.mismatch(row,'Create operation failed','Declared disposable create operation succeeds',f'POST {collection} returned HTTP {code}.');return
            if code not in (200,201):
                # A rejected candidate fixture is not sufficient to prove a product defect.
                raise ValueError(f'Create returned HTTP {code}. No owned record established; business fixture acceptance needs verification.')
            ident=self.at(value,id_field)
            if isinstance(ident,bool) or not isinstance(ident,(str,int)) or not re.fullmatch(r'[A-Za-z0-9_-]{1,100}',str(ident)):
                raise ValueError('Create response did not provide a safe scalar record identifier; no update/delete attempted.')
            candidate=collection+'/'+str(ident);self.candidates.add(candidate);self.case.record(id=ident,path=candidate)
            row['created_record_path']=safe_url(self.url(candidate));row['cleanup']='Ownership not yet verified: no automatic delete';row['operations'].append('Create response accepted; identifier captured')
            # Read-back verifies server persistence rather than treating HTTP 201 as a CRUD pass.
            code,value=await self.request('GET',candidate,crud=True)
            record=self.at(value,record_field) if record_field else value
            if code!=200 or not isinstance(record,dict) or any(record.get(k)!=v for k,v in create.items()):
                self.mismatch(row,'Read after create','The created record returns the submitted fields',f'HTTP {code}; submitted fixture did not match the read-back record.');return
            owned=candidate;self.owned.add(owned);row['cleanup']='Owned test record: cleanup pending'
            row['operations'].append('Read verified')
            if not hard and not await self.verify_flag(item,ident,record,0,row):return
            code,_=await self.request(update_method,owned,update,True)
            if code not in (200,204):
                self.mismatch(row,'Update rejected','The documented update operation accepts the owned test record',f'{update_method} returned HTTP {code}.');return
            code,value=await self.request('GET',owned,crud=True);record=self.at(value,record_field) if record_field else value
            if code!=200 or not isinstance(record,dict) or any(record.get(k)!=v for k,v in update.items()):
                self.mismatch(row,'Update did not persist','Updated fixture fields persist on read-back',f'HTTP {code}; updated fixture fields did not match the read-back record.');return
            row['operations'].append('Update verified')
            if not hard and not await self.verify_flag(item,ident,record,0,row):return
            delete_attempted=True;code,_=await self.request('DELETE',owned,crud=True)
            if code not in (200,204):
                self.mismatch(row,'Delete rejected','The documented DELETE operation removes the owned test record',f'DELETE returned HTTP {code}.');return
            code,deleted=await self.request('GET',owned,crud=True)
            if hard:
                if code not in (404,410):
                    self.mismatch(row,'Deleted record still available','The deleted record returns HTTP 404 or 410',f'Read after DELETE returned HTTP {code}.');return
                row['cleanup']='Verified removed'
            else:
                record=self.at(deleted,record_field) if record_field and code==200 else deleted
                if not await self.verify_flag(item,ident,record if code==200 else None,1,row):return
                row['cleanup']='Verified retained with d_in=1'
            cleaned=True;self.owned.discard(owned);row['operations'].append('Delete verified')
            self.case.finish('Passed')
            c=self.run.add('Functional / Document CRUD',safe_url(self.url(collection)),row['name'],'Create, read, update and delete match explicit document fixtures','All four operations verified on one newly created disposable record.','Passed',evidence=['document-execution.json'],expectation_source='Uploaded document REST fixture',test_case=self.case.data,layer='API / Integration')
            self.outcome(row,'Passed','CRUD verified on this fixture only.',c)
        except Exception as e:
            self.case.step('Workflow blocked',expected='Workflow has executable fixtures and verification',actual=str(e) if isinstance(e,ValueError) else type(e).__name__+': workflow interrupted',status='Blocked');self.case.finish('Blocked')
            self.outcome(row,'Blocked',self.case.data['steps'][-1]['actual'])
        finally:
            if owned and not cleaned:
                if hard and not delete_attempted and not self.run.cancel.is_set():
                    try:
                        code,_=await self.request('DELETE',owned,crud=True)
                        after,_=await self.request('GET',owned,crud=True)
                        cleaned=code in (200,204) and after in (404,410)
                    except Exception:pass
                row['cleanup']=('Verified removed' if hard else 'Verified retained with d_in=1') if cleaned else 'Unverified: inspect this owned test record; no blind write retry'
                self.case.record(retention=row['cleanup'])
                if cleaned:self.owned.discard(owned)
                self.publish()
    async def verify_flag(self,item,ident,record,expected,row):
        flag=record.get('d_in') if isinstance(record,dict) else None;source='API'
        if item.get('db_table'):
            import asyncio
            from db_verifier import DatabaseVerifier
            found=await asyncio.to_thread(DatabaseVerifier().read,item['db_table'],ident,item.get('db_id_column','id'))
            if found is None and expected==1:
                self.mismatch(row,'Soft delete removed the database row','Record remains with d_in=1','SELECT-only lookup found the owned record absent.');return False
            flag=found.get('d_in') if found else None;source='SELECT-only database'
        if flag is None:raise ValueError('d_in verification unavailable. HTTP 404 alone does not prove a retained soft-deleted row; configure read-only DB verification or expose the flag in the test API.')
        self.case.record(**({'d_in_after':flag} if expected==1 else {'d_in_before':flag}),verification_source=source)
        self.case.step('Verify soft-delete flag',str(ident),expected='d_in='+str(expected),actual='d_in='+str(flag),status='Passed' if str(flag)==str(expected) else 'Failed')
        if str(flag)!=str(expected):
            self.mismatch(row,'Incorrect soft-delete flag','d_in='+str(expected),'d_in='+str(flag)+' observed.');return False
        return True
    def mismatch(self,row,title,expected,actual):
        self.case.step(title,expected=expected,actual=actual,status='Failed');self.case.finish('Failed')
        c=self.run.add('Functional / Document CRUD',row['name'],title,expected,actual,'Failed',severity='Medium',confidence='Confirmed fixture assertion',
            evidence=['document-execution.json'],expectation_source='Explicit uploaded document fixture',
            test_case=self.case.data,layer='API / Integration',page_url=safe_url(self.audit.root),
            steps_to_reproduce='Run the documented CRUD fixture against its declared disposable collection; repeat the recorded operations with a new unique test marker.')
        self.outcome(row,'Failed',actual,c)
    async def execute(self):
        self.run.current_module='';self.run.current_page_id=''
        for item in self.plan['crud']:
            if self.run.cancel.is_set():break
            await self.crud(item)
        await self.reads()
        for c in self.plan['reference_cases']:
            self.inventory.append({'id':c['id'],'kind':'reference','name':c['scenario'],'status':'Blocked',
                'reason':'Document business expectation has no exact executable binding; related page/API observations do not prove it.'})
        self.publish()
