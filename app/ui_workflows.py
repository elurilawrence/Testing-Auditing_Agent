"""Real browser CRUD for standard resource forms. Unsupported widgets are coverage gaps.
Writes are one-shot, exact-resource, payload-bound and restricted to run-owned records.
"""
import asyncio,json,re,time,urllib.parse
from casebook import Case
from document_flow import DocumentFlow
from audit_scope import permits
from policy import origin,navigation_allowed
from model import safe_url

class WriteGate:
    def __init__(self,audit):self.audit=audit;self.armed=False;self.phase='';self.used=False
    def arm(self,method,path,payload=None):
        self.phase=method;self.path=path;self.payload=payload;self.deadline=time.monotonic()+10;self.armed=True;self.used=False
    def disarm(self):self.armed=False
    def allows(self,request):
        if not self.armed or self.used or time.monotonic()>self.deadline:return False
        if not permits(self.audit.run.active_policy,self.audit.root,'document-crud'):return False
        try:
            if request.frame.page!=self.audit.page or request.frame!=self.audit.page.main_frame:return False
            parsed=urllib.parse.urlsplit(request.url)
            if origin(request.url)!=origin(self.audit.root) or parsed.path!=self.path or parsed.query or request.method!=self.phase:return False
            if self.payload is not None:
                raw=request.post_data or ''
                try:body=json.loads(raw)
                except ValueError:body={k:v[-1] for k,v in urllib.parse.parse_qs(raw).items()}
                if not isinstance(body,dict) or any(str(body.get(k))!=str(v) for k,v in self.payload.items()):return False
            self.used=True;return True
        except Exception:return False

FORM_FIELDS=r'''() => {const vis=e=>{const r=e.getBoundingClientRect();return r.width&&r.height&&getComputedStyle(e).visibility!=='hidden'};const dialogs=[...document.querySelectorAll('[role=dialog],dialog[open],.modal.show,mat-dialog-container')].filter(vis);const forms=[...document.querySelectorAll('form')].filter(vis);const scope=dialogs.at(-1)||(forms.length===1?forms[0]:document);return [...scope.querySelectorAll('input:not([type=hidden]),textarea,select,mat-select,[role=combobox]:not(input)')].filter(e=>{const r=e.getBoundingClientRect();return r.width&&r.height&&!e.disabled&&!e.readOnly&&!['submit','button','reset','file','password'].includes(e.type)}).map(e=>({key:e.name||e.getAttribute('formcontrolname')||e.id,label:e.labels?.[0]?.innerText?.trim()||e.getAttribute('aria-label')||e.name||e.id,type:e.type,tag:e.tagName,required:e.required,min:e.min,max:e.max,minLength:e.minLength,maxLength:e.maxLength,pattern:e.pattern,options:e.options?[...e.options].filter(x=>!x.disabled&&x.value).map(x=>x.value):[]}))}'''

def generated_values(fields,marker):
    if len(fields)>50:raise ValueError('Form exceeds automatic 50-field fixture budget; needs a dedicated workflow adapter.')
    result={};marked=False
    for f in fields:
        key=f['key'];kind=f.get('type','text')
        if not key:raise ValueError('A visible form field has no stable name or ID.')
        if re.search(r'password|otp|token|secret|aadhar|aadhaar|phone|mobile|account|amount|payment',key,re.I):raise ValueError('Sensitive/business-specific field needs an explicit disposable fixture: '+key)
        if f.get('pattern'):raise ValueError('Pattern-constrained field needs a documented valid fixture: '+key)
        if f.get('options'):value=f['options'][0]
        elif kind in ('checkbox','radio'):value=True
        elif kind in ('number','range'):
            lo=float(f.get('min') or 1);hi=float(f.get('max') or max(lo,100));value=float(max(lo,min(hi,5)));value=int(value) if value.is_integer() else value
        elif kind in ('date','datetime-local','month','time','week'):value={'date':'2026-01-15','datetime-local':'2026-01-15T10:00','month':'2026-01','time':'10:00','week':'2026-W03'}[kind]
        elif kind=='email':value=marker+'@example.invalid';marked=True
        elif kind=='url':value='https://example.invalid/'+marker;marked=True
        else:
            limit=f.get('maxLength',-1)
            if limit>=0 and limit<len(marker):raise ValueError('Field is too short for a unique run marker: '+key)
            if f.get('minLength',0)>512:raise ValueError('Required text length exceeds bounded automatic fixture size: '+key)
            value=marker+' test';value=value if limit<0 else value[:limit];value=value.ljust(max(0,f.get('minLength',0)),'x');marked=True
        result[key]=value
    if not result or not marked:raise ValueError('Form has no suitable uniquely identifiable disposable text field.')
    return result

class UIWorkflows:
    def __init__(self,audit,plan):
        self.audit=audit;self.run=audit.run;self.page=audit.page;self.plan=plan;self.api=DocumentFlow(audit,{'crud':[],'endpoints':[],'reference_cases':[]})
        self.gate=WriteGate(audit);audit.write_gate=self.gate
        self.marker='AP'+self.run.id[-6:]+str(int(time.time())%100000)
    async def button(self,scope,name,default):
        locator=scope.get_by_role('button',name=name,exact=True) if name else scope.get_by_role('button',name=re.compile(default,re.I))
        from control_recovery import unique_visible,exact_pattern
        candidates=[('Exact button',locator)]
        if name:candidates.append(('Normalized button',scope.get_by_role('button',name=exact_pattern(name))))
        return await unique_visible(candidates,name or default,cancel=self.run.cancel)
    async def open_form(self,item):
        button=await self.button(self.page,item.get('open_button'),r'^(add|new|create)(\s+.+)?$');await button.click(timeout=2500)
        await self.audit.crawler.ready(self.page)
    async def fill(self,values,item,case):
        fields=await self.page.evaluate(FORM_FIELDS)
        for key,value in values.items():
            mapped=item.get('fields',{}).get(key,key)
            matches=[f for f in fields if mapped in (f['key'],f['label'])]
            if len(matches)!=1:raise ValueError('Field binding is absent or ambiguous: '+key)
            f=matches[0];loc=self.page.locator('[name='+json.dumps(f['key'])+']')
            if await loc.count()!=1:loc=self.page.locator('[id='+json.dumps(f['key'])+']')
            if await loc.count()!=1:loc=self.page.locator('[formcontrolname='+json.dumps(f['key'])+']')
            if await loc.count()!=1:raise ValueError('Field is not unique: '+key)
            if f['tag']=='MAT-SELECT' or await loc.get_attribute('role')=='combobox':
                await loc.click(timeout=2000)
                label=item.get('option_labels',{}).get(key,{}).get(str(value),str(value))
                option=self.page.get_by_role('option',name=label,exact=True)
                from control_recovery import unique_visible,exact_pattern
                option=await unique_visible([('Exact option',option),('Normalized option',self.page.get_by_role('option',name=exact_pattern(label)))],label,cancel=self.run.cancel)
                await option.click(timeout=4000)
            elif f['tag']=='SELECT':await loc.select_option(str(value),timeout=2000)
            elif f['type'] in ('checkbox','radio'):await loc.set_checked(bool(value),timeout=2000)
            else:await loc.fill(str(value),timeout=2000);await loc.press('Tab',timeout=1500)
            if f['tag'] in ('INPUT','TEXTAREA','SELECT'):
                observed=await loc.is_checked() if f['type'] in ('checkbox','radio') else await loc.input_value()
                matches=str(observed)==str(value)
                if f['type']=='number':
                    try:matches=float(observed)==float(value)
                    except (TypeError,ValueError):pass
                if not matches:
                    case.step('Enter field',key,value,expected='Input reflects supplied value',actual='Control reflected '+str(observed),status='Failed')
                    case.check('Functional / UI CRUD','Entered value was not reflected','Control reflects supplied synthetic input','Field '+key+' displayed a different value.','Failed',layer='Frontend')
                    raise ValueError('Control did not reflect the fixture input: '+key)
            case.step('Enter field',key,value,expected='Input reflects the supplied value',actual='Value entered and change/blur triggered')
    async def validation(self,item,values,workflow):
        fields=await self.page.evaluate(FORM_FIELDS)
        for field in [f for f in fields if f.get('required') and f.get('type') in ('text','email','url')][:3]:
            key=field['key'];payload_key=next((k for k in values if item.get('fields',{}).get(k,k) in (key,field['label'])),None)
            if payload_key is None:continue
            loc=self.page.locator('[name='+json.dumps(key)+']')
            if await loc.count()!=1:loc=self.page.locator('[id='+json.dumps(key)+']')
            if await loc.count()!=1:continue
            validation=Case(self.run,'Required field: '+field['label'],self.page.url,module=workflow.data['module'],template='required|'+self.page.url+'|'+key,inputs={key:''})
            try:
                await loc.fill('',timeout=1500)
                button=await self.button(self.page,item.get('save_button'),r'^(save|submit|create|update)(\s+.+)?$')
                before=self.audit.blocked_requests_count
                if await button.is_enabled():await button.click(timeout=1500)
                missing=await loc.evaluate('e=>e.validity?.valueMissing===true')
                blocked=self.audit.blocked_requests_count>before
                validation.step('Submit with required field empty',key,'',expected='Browser required constraint rejects the empty field',actual='Native required validation rejected empty input' if missing and not blocked else 'Custom submission or navigation needs a dedicated validation contract',status='Passed' if missing and not blocked else 'Needs Review')
                validation.check('Validation / UI','Required field native validation','Empty required field is rejected by native validation',validation.data['steps'][-1]['actual'],'Passed' if missing and not blocked else 'Needs Review',layer='Frontend')
            finally:
                await self.fill({payload_key:values[payload_key]},item,workflow)
    async def submit(self,method,path,values,item,case,delete=False):
        button=await self.button(self.page,item.get('delete_button') if delete else item.get('save_button'),r'^(delete|remove)$' if delete else r'^(save|submit|create|update)(\s+.+)?$')
        self.gate.arm(method,path,values)
        try:
            async with self.page.expect_response(lambda r:origin(r.url)==origin(self.audit.root) and urllib.parse.urlsplit(r.url).path==path and r.request.method==method,timeout=8000) as pending:
                await button.click(timeout=2500)
            response=await pending.value
            try:body=await response.json()
            except Exception:body=None
            info={'method':method,'path':path,'status':response.status}
            case.step('Submit '+method,path,expected='Application accepts the documented operation',actual='HTTP '+str(response.status),status='Passed' if response.ok else 'Failed' if response.status>=500 else 'Blocked',api=info)
            if response.status>=500 or response.status==404:case.check('Functional / UI CRUD','Workflow request failed','Documented operation completes without a server error','HTTP '+str(response.status)+' from '+method+' '+path,'Failed',layer='API / Integration',issue_key='http|'+method+'|'+safe_url(self.api.url(path))+'|'+str(response.status),request_id=self.audit.records.get(response.request,{}).get('id',''))
            if not response.ok:raise ValueError('UI request returned HTTP '+str(response.status)+'; fixture acceptance needs verification.')
            await self.page.wait_for_timeout(180)
            return body
        finally:self.gate.disarm()
    async def proof(self,item,path,ident,values,expected_flag,case):
        code,value=await self.api.request('GET',path,crud=True)
        if code>=500 or code==404:
            case.step('Read back persisted record',path,expected='Owned record can be read',actual='HTTP '+str(code),status='Failed',api={'method':'GET','path':path,'status':code})
            case.check('Functional / UI CRUD','Record read returned a server error','Read completes without a server error','GET '+path+' returned HTTP '+str(code),'Failed',layer='API / Integration');return False
        record=DocumentFlow.at(value,item['record_field']) if item.get('record_field') and code==200 else value
        if code==200 and isinstance(record,dict):
            if any(record.get(k)!=v for k,v in values.items()):
                case.step('Read back persisted fields',path,expected='Submitted values persist',actual='HTTP 200; persisted fields differ',status='Failed',api={'method':'GET','path':path,'status':code})
                case.check('Functional / UI CRUD','Saved form values did not persist','Submitted fixture fields persist','Read-back values differ from the submitted fixture.','Failed',layer='API / Integration');return False
            flag=record.get('d_in');source='API read-back'
        else:flag=None;source='Unavailable'
        if item.get('db_table'):
            from db_verifier import DatabaseVerifier
            db_record=await asyncio.to_thread(DatabaseVerifier().read,item['db_table'],ident,item.get('db_id_column','id'),tuple(dict.fromkeys(['d_in',*values])))
            if db_record is None:
                if expected_flag==1:
                    case.step('Verify retained soft-deleted row',item['db_table'],expected='Row retained with d_in=1',actual='Owned row is absent',status='Failed')
                    case.check('Functional / UI CRUD','Soft delete removed the database row','Deleted record remains with d_in=1','Read-only database lookup found no owned record.','Failed',layer='API / Integration');return False
                raise ValueError('Owned record was not found by read-only DB verification.')
            if any(db_record.get(k)!=v for k,v in values.items()):raise ValueError('Database fields did not match the owned fixture.')
            flag=db_record.get('d_in');source='SELECT-only database verification'
        if flag is None:raise ValueError('Persistence/soft-delete flag could not be verified: need API d_in evidence or a configured read-only DB. HTTP 404 alone does not prove soft deletion.')
        case.record(id=ident,path=path,**({'d_in_after':flag} if expected_flag==1 else {'d_in_before':flag}),verification_source=source)
        ok=str(flag)==str(expected_flag)
        case.step('Verify d_in='+str(expected_flag),path,expected='d_in='+str(expected_flag),actual='d_in='+str(flag)+' via '+source,status='Passed' if ok else 'Failed',api={'method':'GET','path':path,'status':code})
        if not ok:case.check('Functional / UI CRUD','Record soft-delete flag is incorrect','d_in='+str(expected_flag),'d_in='+str(flag)+' observed after operation.','Failed',layer='API / Integration')
        return ok
    async def reload_list(self,url,collection,case):
        # Wait for this module's actual read response, not merely DOMContentLoaded.
        previous_requests=set(self.audit.inflight)|set(self.audit.records)
        async with self.page.expect_response(lambda r:r.request not in previous_requests and r.request.method=='GET' and origin(r.url)==origin(self.audit.root) and urllib.parse.urlsplit(r.url).path==collection,timeout=7000) as pending:
            await self.page.goto(url,wait_until='domcontentloaded',timeout=15000)
        response=await pending.value
        await response.finished()
        if not response.ok:raise ValueError('Active-list request did not succeed: HTTP '+str(response.status))
        # Let the app process the completed read and finish its rendering cycle.
        await self.page.evaluate("""() => new Promise(resolve=>{let quiet;const done=()=>{clearTimeout(quiet);observer.disconnect();resolve()};const observer=new MutationObserver(()=>{clearTimeout(quiet);quiet=setTimeout(done,200)});observer.observe(document.body,{subtree:true,childList:true,attributes:true,characterData:true});quiet=setTimeout(done,200);setTimeout(done,2000)})""")
        tables=self.page.locator('table:visible,[role="table"]:visible,mat-table:visible')
        try:await tables.first.wait_for(state='visible',timeout=4000)
        except Exception:raise ValueError('Active table was not visible after the new list response; no list assertion made.')
        case.step('Load active record list',safe_url(url),expected='Module list read finishes before row checks',actual='List response completed and visible table settled',api={'method':'GET','path':collection,'status':response.status})
    async def row(self,marker):
        rows=self.page.locator('tr,[role="row"],mat-row').filter(has_text=marker)
        try:await rows.first.wait_for(state='visible',timeout=5000)
        except Exception:raise ValueError('Owned record did not become visible within the bounded list-loading wait.')
        if await rows.count()!=1:raise ValueError('Owned record is not uniquely visible in a supported table row; search/pagination needs a module adapter.')
        return rows.first
    async def execute_one(self,item):
        page_path=item.get('page','');case=Case(self.run,item.get('name','Browser data entry and soft-delete CRUD'),urllib.parse.urljoin(self.audit.root,page_path),module=item.get('name','UI CRUD'),template='ui-crud|'+page_path,preconditions=['Existing authenticated testing session','Owner-declared isolated disposable collection'])
        ident=None
        self.run.current_viewport=dict(self.page.viewport_size or {})
        case.data['viewport']=dict(self.run.current_viewport)
        try:
            self.run.progress('Workflow testing','Testing '+case.data['scenario']+' in '+page_path,None)
            collection=self.api.collection(item)
            if not permits(self.run.active_policy,self.audit.root,'document-crud'):raise ValueError('Isolated document-crud permission missing or expired.')
            url=self.api.url(page_path)
            if not navigation_allowed(url,self.audit.root):raise ValueError('UI page is outside safe navigation scope.')
            self.run.current_module=item.get('name','UI CRUD');self.run.current_steps=[]
            from single_pass import route_key
            if route_key(self.page.url)!=route_key(url):
                if getattr(self.audit,'single_pass',None):raise ValueError('Scheduled page changed; no second full browser pass is performed.')
                await self.page.goto(url,wait_until='domcontentloaded',timeout=15000)
            case.step('Open module',safe_url(url),expected='Module opens',actual='Module opened')
            await self.open_form(item)
            create=item.get('create')
            if create is not None:create=self.api.fixture(create)
            else:create=generated_values(await self.page.evaluate(FORM_FIELDS),self.marker)
            if not any(self.marker in str(x) or self.api.marker in str(x) for x in create.values()):raise ValueError('Create fixture requires a unique run marker.')
            case.data['inputs']={'create':create};case.publish()
            await self.fill(create,item,case)
            # Exercise real native required validation before sending the valid form.
            case.data['verification_scope'].append('Required/custom validation is asserted only when an explicit form or document expectation is available; native detached probes do not prove backend validation.')
            await self.validation(item,create,case)
            response=await self.submit('POST',collection,create,item,case)
            ident=DocumentFlow.at(response,item.get('id_field','id'))
            if isinstance(ident,bool) or not re.fullmatch(r'[A-Za-z0-9_-]{1,100}',str(ident)):raise ValueError('Create response lacks a safe scalar record ID.')
            path=collection+'/'+str(ident);self.api.candidates.add(path)
            # Before granting write ownership, verify ALL create fields through a GET.
            code,value=await self.api.request('GET',path,crud=True)
            record=DocumentFlow.at(value,item['record_field']) if item.get('record_field') else value
            if code!=200 or not isinstance(record,dict) or any(record.get(k)!=v for k,v in create.items()):raise ValueError('Create identifier ownership could not be established; no update or delete sent.')
            self.api.owned.add(path);case.record(id=ident,path=path,ownership='Read-back matches unique create fixture')
            if not await self.proof(item,path,ident,create,0,case):return
            await self.reload_list(url,collection,case)
            marker=next(str(v) for v in create.values() if self.marker in str(v) or self.api.marker in str(v))
            row=await self.row(marker);edit=await self.button(row,item.get('edit_button'),r'^(edit|update)$');await edit.click(timeout=2500)
            case.step('Open owned record edit form',str(ident),expected='Owned record form opens',actual='Edit form opened')
            update=self.api.fixture(item['update']) if item.get('update') else {k:v+' updated' for k,v in create.items() if isinstance(v,str) and (self.marker in v or self.api.marker in v) and '@' not in v and not v.startswith('http')}
            if not update:raise ValueError('No suitable documented update fixture or editable marker field.')
            case.data['inputs']['update']=update;case.publish();await self.fill(update,item,case)
            method=item.get('update_method','PATCH')
            if method not in ('PATCH','PUT'):raise ValueError('Unsupported update method.')
            await self.submit(method,path,update,item,case)
            if not await self.proof(item,path,ident,update,0,case):return
            await self.reload_list(url,collection,case)
            updated_marker=next(str(v) for v in update.values() if self.marker in str(v) or self.api.marker in str(v))
            row=await self.row(updated_marker)
            # Restrict button lookup to the owned row. Native confirm is accepted only while gate is armed.
            delete=await self.button(row,item.get('delete_button'),r'^(delete|remove)$')
            self.gate.arm('DELETE',path)
            try:
                async with self.page.expect_response(lambda r:r.request.method=='DELETE' and r.url==self.api.url(path),timeout=8000) as pending:
                    await delete.click(timeout=2500)
                    confirmations=self.page.get_by_role('dialog').get_by_role('button',name=re.compile(r'^(delete|confirm|yes)$',re.I))
                    if await confirmations.count()==1 and await confirmations.is_visible():await confirmations.click(timeout=1500)
                response=await pending.value
                case.step('Soft-delete owned record',str(ident),expected='DELETE accepted',actual='HTTP '+str(response.status),status='Passed' if response.ok else 'Failed',api={'method':'DELETE','path':path,'status':response.status})
                if not response.ok:
                    case.check('Functional / UI CRUD','Delete was rejected','Owned record can be soft-deleted','HTTP '+str(response.status),'Failed',layer='API / Integration');return
            finally:self.gate.disarm()
            if not await self.proof(item,path,ident,{},1,case):return
            await self.reload_list(url,collection,case)
            if await self.page.locator('tr,[role="row"],mat-row').filter(has_text=updated_marker).count():
                case.step('Verify active list hides deleted record',expected='Owned deleted row is absent',actual='Owned row remains visible',status='Failed')
                case.check('Functional / UI CRUD','Soft-deleted record remains in the active list','Active list excludes d_in=1 records','Owned soft-deleted row is still visible.','Failed',layer='API / Integration');return
            case.step('Verify active list',expected='Deleted record absent',actual='Owned row absent from active list')
            case.check('Functional / UI CRUD',item.get('name','UI CRUD'),'Actual browser create, read, update and soft delete complete','UI input, persistence and d_in 0 to 1 verified for this fixture.','Passed',layer='API / Integration')
        except Exception as exc:
            if case.data['status']=='Running':
                case.step('Workflow coverage limit',expected='Executable workflow binding and verification available',actual=str(exc) if isinstance(exc,ValueError) else type(exc).__name__+': action did not complete',status='Blocked')
                case.check('Functional / UI CRUD','UI workflow incomplete','Workflow operations have verified evidence',case.data['steps'][-1]['actual'],'Blocked',layer='API / Integration')
        finally:
            self.gate.disarm()
            if case.data['status']=='Failed':
                shot=await self.audit.screenshot(self.page,case.data['id']+'-failure')
                if shot:case.step('Capture failed state',actual='Masked screenshot saved',evidence=[shot])
            if ident:case.record(retention='Run-created record retained; delete only occurs in the explicitly tested soft-delete step. No cleanup write retries.')
            self.run.discovery['data_activity']=[c for c in self.run.discovery.get('executed_cases',[]) if c.get('record')];self.run.event('data_activity',records=self.run.discovery['data_activity'])
    async def execute(self):
        items=list(self.plan.get('ui_crud',[]))
        # Automatic standard binding where a declared disposable REST collection and discovered page match exactly.
        bound={i.get('collection') for i in items}
        for collection in self.run.active_policy.get('crud_paths',[]):
            slug=collection.rstrip('/').rsplit('/',1)[-1]
            candidates=[p for p in self.run.pages if urllib.parse.urlsplit(p.get('url','')).path.rstrip('/').rsplit('/',1)[-1]==slug]
            if collection not in bound and len(candidates)==1:
                items.append({'name':slug+' automatic UI CRUD','collection':collection,'page':urllib.parse.urlsplit(candidates[0]['url']).path})
        for item in items[:20]:
            if self.run.cancel.is_set():break
            await self.execute_one(item)
