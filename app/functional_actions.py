"""Bounded owner-authorized, document-bound functional browser tests.
No arbitrary JavaScript, selectors, generated writes or production import. All assertions use observed evidence.
"""
import asyncio, csv, io, re, tempfile, time, urllib.parse, zipfile
from pathlib import Path
from audit_scope import permits
from casebook import Case
from model import safe_url
from policy import origin,navigation_allowed

FILE_LIMIT=8*1024*1024
FORBIDDEN=re.compile(r'auth|login|otp|payment|transfer|checkout|delete|remove|destroy|permission|role|password|secret|token|logout|user|account',re.I)

def excel_content(path):
    """Read bounded XLSX/CSV only; never evaluate formulas, macros or external links."""
    path=Path(path)
    if path.stat().st_size>FILE_LIMIT:raise ValueError('Downloaded file exceeds inspection limit.')
    if path.suffix.lower()=='.csv':
        with path.open(encoding='utf-8-sig',newline='') as f:
            rows=list(csv.reader(f))
        if len(rows)>10001:raise ValueError('Too many exported rows for bounded verification.')
    elif path.suffix.lower()=='.xlsx':
        with zipfile.ZipFile(path) as z:
            if len(z.infolist())>2000 or sum(i.file_size for i in z.infolist())>32*1024*1024:raise ValueError('Workbook exceeds expanded size limit.')
        from openpyxl import load_workbook
        w=load_workbook(path,read_only=True,data_only=True,keep_links=False)
        try:
            rows=[]
            for i,row in enumerate(w.active.iter_rows(values_only=True)):
                if i>=10001 or len(row)>200:raise ValueError('Workbook exceeds row/column limit.')
                rows.append(['' if v is None else str(v) for v in row])
        finally:w.close()
    else:raise ValueError('Unsupported spreadsheet format; XLSX or CSV expected.')
    if not rows or not any(str(v).strip() for v in rows[0]):raise ValueError('Spreadsheet has no readable column headings.')
    return rows

class TransferGate:
    """One same-origin exact GET export or POST fixture upload from the testing page."""
    def __init__(self,audit,method,path,data=None):
        self.audit=audit;self.method=method;self.path=path;self.data=data;self.used=False;self.end=time.monotonic()+12
    def allows(self,q):
        cap='functional-upload' if self.method=='POST' else 'functional-download'
        try:
            if self.used or time.monotonic()>self.end or not permits(self.audit.run.active_policy,self.audit.root,cap):return False
            p=urllib.parse.urlsplit(q.url)
            if q.method!=self.method or p.path!=self.path or p.query or origin(q.url)!=origin(self.audit.root) or q.frame!=self.audit.page.main_frame:return False
            if self.method=='POST':
                raw=q.post_data_buffer or b''
                if not self.data or len(raw)>FILE_LIMIT+65536 or self.data not in raw or 'multipart/form-data' not in q.headers.get('content-type',''):return False
                # Parse multipart, accept only the exact generated file, no additional fields or files.
                from email.parser import BytesParser
                from email.policy import default
                msg=BytesParser(policy=default).parsebytes(b'Content-Type: '+q.headers['content-type'].encode()+b'\r\nMIME-Version: 1.0\r\n\r\n'+raw)
                parts=list(msg.iter_parts())
                if len(parts)!=1 or parts[0].get_payload(decode=True)!=self.data or parts[0].get_filename() not in ('auditpilot-fixture.xlsx','auditpilot-fixture.txt'):return False
            self.used=True;return True
        except Exception:return False

class FunctionalActions:
    def __init__(self,audit,plan):self.audit=audit;self.run=audit.run;self.page=audit.page;self.plan=plan;self.recovery_attempts=[]
    def url(self,path):
        if not isinstance(path,str) or not path.startswith('/') or path.startswith('//') or '\\' in path:raise ValueError('Exact same-origin path required.')
        u=urllib.parse.urljoin(self.audit.root,path)
        if origin(u)!=origin(self.audit.root):raise ValueError('Path outside target.')
        return u
    async def control(self,label,role=None):
        if not isinstance(label,str) or not label.strip() or len(label)>160:raise ValueError('Exact control label required.')
        from control_recovery import unique_visible,exact_pattern
        get=(lambda name:self.page.get_by_role(role,name=name,exact=True)) if role else (lambda name:self.page.get_by_label(name,exact=True))
        return await unique_visible([('Exact label',get(label)),('Normalized label',get(exact_pattern(label)))],label,cancel=self.run.cancel,record=self.record_recovery)
    def record_recovery(self,attempt):
        self.recovery_attempts.append(attempt)
    async def button(self,label):
        from control_recovery import unique_visible,exact_pattern
        candidates=[('Exact '+role,self.page.get_by_role(role,name=label,exact=True)) for role in ('button','link')]
        candidates += [('Normalized '+role,self.page.get_by_role(role,name=exact_pattern(label))) for role in ('button','link')]
        return await unique_visible(candidates,label,cancel=self.run.cancel,record=self.record_recovery)
    async def open(self,item,case):
        u=self.url(item['page'])
        if not navigation_allowed(u,self.audit.root):raise ValueError('Unsafe page navigation.')
        from single_pass import route_key
        response=None
        if route_key(self.page.url)!=route_key(u):
            if getattr(self.audit,'single_pass',None):raise ValueError('Scheduled page changed; no second full browser pass is performed.')
            response=await self.page.goto(u,wait_until='domcontentloaded',timeout=15000)
        await self.audit.crawler.ready(self.page)
        if origin(self.page.url)!=origin(self.audit.root) or route_key(self.page.url)!=route_key(u):raise ValueError('Login or target scope not established.')
        # Explicit negative login cases may run on the requested login page; mutation gates remain in force.
        if await self.audit.is_login(self.page) and not re.search(r'/(?:login|signin|sign-in)(?:/|$)',urllib.parse.urlsplit(u).path,re.I):raise ValueError('Login or target scope not established.')
        if response and response.status>=400:raise ValueError('Page failed to open; normal navigation evidence retained.')
        case.step('Open module',safe_url(self.page.url),expected='Module opens',actual='Module opened')
    def endpoint(self,item,cap):
        path=item.get('endpoint','');u=self.url(path);p=urllib.parse.urlsplit(u)
        if p.query or p.fragment or FORBIDDEN.search(p.path):raise ValueError('Unsafe or non-exact transfer endpoint.')
        if not permits(self.run.active_policy,self.audit.root,cap) or path not in self.run.active_policy.get('functional_paths',[]):raise ValueError('Exact transfer endpoint must be declared by an authorized isolated test environment.')
        return path
    async def steps(self,item,case):
        """Document-defined visible controls: no writes allowed by the normal browser policy."""
        for step in item.get('steps',[])[:25]:
            if self.run.cancel.is_set():raise ValueError('Run cancelled.')
            action=step.get('action');label=step.get('label','');value=step.get('value');n=self.audit.blocked_requests_count
            if FORBIDDEN.search(label) or action not in ('fill','select','check','click','assert_text','assert_value','assert_invalid','assert_count','assert_enabled'):raise ValueError('Unsupported or sensitive action.')
            if action=='fill':
                loc=await self.control(label);await loc.fill(str(value),timeout=2500);await loc.press('Tab',timeout=1500)
            elif action=='select':
                from control_recovery import unique_visible,exact_pattern
                loc=await self.control(label,step.get('role'))
                if await loc.evaluate('e=>e.tagName')=='SELECT':await loc.select_option(label=str(value),timeout=4500)
                elif await loc.get_attribute('role')=='combobox' or await loc.evaluate('e=>e.tagName')=='MAT-SELECT':
                    await loc.click(timeout=4500)
                    opt=await unique_visible([('Exact option',self.page.get_by_role('option',name=str(value),exact=True)),('Normalized option',self.page.get_by_role('option',name=exact_pattern(str(value))))],str(value),cancel=self.run.cancel,record=self.record_recovery)
                    await opt.click(timeout=4500)
                else:raise ValueError('Unsupported dropdown binding; use an exact combobox role or native select.')
            elif action=='check':
                loc=await self.control(label);await loc.set_checked(bool(value),timeout=2500)
            elif action=='click':
                # Validation submit may be attempted, but any unknown write is blocked. Never call it a product failure for that reason.
                loc=await self.button(label);await loc.click(timeout=2500)
            else:
                for observation in range(3):
                    if action=='assert_text':
                        loc=self.page.get_by_text(str(value),exact=True);ok=await loc.first.is_visible() if await loc.count() else False
                    elif action=='assert_count':
                        role=step.get('role','row')
                        if role not in ('row','option','listitem','button'):raise ValueError('Unsupported count target.')
                        loc=self.page.get_by_role(role);ok=await loc.count()==int(value)
                    else:
                        loc=await self.control(label,step.get('role'))
                        if action=='assert_invalid':ok=await loc.evaluate('e=>e.validity ? !e.validity.valid : e.getAttribute("aria-invalid")==="true"')
                        elif action=='assert_enabled':ok=(await loc.is_enabled())==bool(value)
                        else:ok=await loc.input_value()==str(value)
                    if ok or self.run.cancel.is_set():break
                    await self.page.wait_for_timeout(500);await self.audit.crawler.ready(self.page)
                expected=step.get('expected') or {'assert_text':'Expected message is visible: '+str(value),'assert_value':'Control displays the specified value','assert_invalid':'Invalid input is rejected by the control','assert_count':'Expected number of items is displayed','assert_enabled':'Control has the expected enabled state'}[action]
                actual='Expected behaviour observed.' if ok else 'Expected behaviour was not observed.'
                # If any earlier request was blocked, business assertion is not conclusive.
                status='Blocked' if self.run.cancel.is_set() or self.audit.blocked_requests_count>self.initial_blocks else 'Passed' if ok else 'Failed'
                case.step(action.replace('_',' '),label,value,expected,actual,status)
                if status!='Passed':case.check('Functional / Document controls',item['name'],expected,actual,status,layer='Frontend');return
                continue
            await self.audit.crawler.ready(self.page)
            case.step(action.capitalize(),label,value,expected='Control action completes',actual='Action performed',status='Passed')
            if self.audit.blocked_requests_count>n:raise ValueError('A dependent request was blocked by safety policy; result cannot be verified.')
        if not any(s['action'].startswith('assert ') for s in case.data['steps']):raise ValueError('No explicit functional assertion provided.')
        case.check('Functional / Document controls',item['name'],'Documented assertions succeed','Recorded assertions passed.','Passed')
    async def download(self,item,case):
        if item.get('format','xlsx').lower() not in ('xlsx','csv','pdf'):raise ValueError('Supported download formats: XLSX, CSV, PDF.')
        path=self.endpoint(item,'functional-download');label=item['button'];button=await self.button(label)
        gate=TransferGate(self.audit,'GET',path);self.audit.transfer_gate=gate;n=self.audit.blocked_requests_count
        expected='Download a readable '+item.get('format','xlsx').upper()+' file with the documented contents.'
        responses=[]
        def observed(response):
            if response.url==self.url(path) and response.request.method=='GET':responses.append(response.status)
        self.page.on('response',observed)
        try:
            clicked=False
            try:
                async with self.page.expect_download(timeout=15000) as pending:
                    await button.click(timeout=4500);clicked=True
                    case.step('Click download',label,expected=expected,actual='Button clicked')
                download=await pending.value
            except Exception:
                code=responses[-1] if responses else None
                status='Blocked' if self.audit.blocked_requests_count>n else 'Failed' if clicked and code is not None and (code==404 or code>=500) else 'Needs Review'
                actual='Download endpoint returned HTTP '+str(code)+'.' if status=='Failed' else 'No file download was received within the bounded wait; action or transport could not be verified.'
                case.step('Wait for file',label,expected=expected,actual=actual,status=status,api={'method':'GET','path':path,'status':code} if code else None)
                case.check('Functional / Download',item['name'],expected,actual,status);return
            with tempfile.TemporaryDirectory() as td:
                ext=Path(download.suggested_filename).suffix.lower();wanted='.'+item.get('format','xlsx').lower();p=Path(td)/('download'+ext)
                try:
                    if ext!=wanted:raise ValueError('Downloaded file extension differs from the expected '+wanted+' format.')
                    await download.save_as(p)
                    if p.stat().st_size>FILE_LIMIT:raise ValueError('Download exceeds inspection limit.')
                    if ext=='.pdf':
                        from pypdf import PdfReader
                        if not len(PdfReader(p).pages):raise ValueError('PDF has no pages.')
                    else:
                        rows=excel_content(p);headers=item.get('headers')
                        if headers is not None and rows[0]!=[str(v) for v in headers]:raise ValueError('Spreadsheet column headings do not match the documented template.')
                        if 'row_count' in item and len(rows)-1!=int(item['row_count']):raise ValueError('Exported record count differs from the documented count.')
                        if 'expected_rows' in item and rows[1:]!=[[str(v) for v in r] for r in item['expected_rows']]:raise ValueError('Exported records differ from the documented expected records.')
                    actual='File downloaded and format/content assertions passed.';status='Passed'
                except (ImportError,ModuleNotFoundError):actual='Required file reader not installed.';status='Blocked'
                except Exception as e:actual=str(e) if isinstance(e,ValueError) else 'Downloaded file could not be read.';status='Blocked' if 'limit' in actual else 'Failed'
                case.step('Inspect downloaded file',label,expected=expected,actual=actual,status=status);case.check('Functional / Download',item['name'],expected,actual,status)
        finally:
            self.page.remove_listener('response',observed);self.audit.transfer_gate=None
    async def upload(self,item,case):
        path=self.endpoint(item,'functional-upload');label=item['file_label'];button=None if item.get('auto_upload',False) else await self.button(item['button']);loc=self.page.get_by_label(label,exact=True)
        if await loc.count()!=1 or await loc.get_attribute('type')!='file':raise ValueError('Exact file input not found.')
        headers=item.get('headers',[]);rows=item.get('rows',[])
        if not isinstance(headers,list) or not headers or len(headers)>50 or not isinstance(rows,list) or len(rows)>20:raise ValueError('Bounded explicit Excel fixture required.')
        if any(FORBIDDEN.search(str(h)) for h in headers):raise ValueError('Sensitive fields are not permitted in imports.')
        if rows and '{{run_token}}' not in str(rows):raise ValueError('Each nonempty import fixture must include a unique run marker.')
        marker='auditpilot-'+self.run.id
        from openpyxl import Workbook
        w=Workbook();ws=w.active;ws.append([str(h) for h in headers])
        for r in rows:
            if not isinstance(r,list) or len(r)!=len(headers):raise ValueError('Fixture row shape does not match headers.')
            values=[str(v).replace('{{run_token}}',marker) for v in r]
            if not any(marker in v for v in values) or any(v.startswith(('=','+','-','@')) for v in values):raise ValueError('Each row needs a unique test marker and safe literal values.')
            ws.append(values)
        buf=io.BytesIO();w.save(buf);data=buf.getvalue();filename='auditpilot-fixture.xlsx';mime='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        if item.get('invalid_format') is True:
            data=('AuditPilot invalid spreadsheet '+marker).encode();filename='auditpilot-fixture.txt';mime='text/plain'
        gate=TransferGate(self.audit,'POST',path,data);self.audit.transfer_gate=gate
        expected_status=int(item['expected_status']);expected='Upload returns HTTP '+str(expected_status)+' and displays the documented result.'
        case.data['inputs']={'fixture headers':headers,'fixture rows':[[str(v).replace('{{run_token}}',marker) for v in r] for r in rows],'file format':filename.rsplit('.',1)[-1],'expected HTTP status':expected_status};case.publish()
        try:
            async with self.page.expect_response(lambda r:r.request.method=='POST' and r.url==self.url(path),timeout=10000) as pending:
                await loc.set_input_files({'name':filename,'mimeType':mime,'buffer':data})
                if not item.get('auto_upload',False):await button.click(timeout=2500)
            res=await pending.value
            status='Failed' if res.status!=expected_status else 'Passed';actual='Upload returned HTTP '+str(res.status)+'.'
            case.step('Upload generated Excel fixture',label,expected=expected,actual=actual,status=status,api={'method':'POST','path':path,'status':res.status})
            if status=='Passed' and item.get('expected_text'):
                await self.audit.crawler.ready(self.page);visible=await self.page.get_by_text(item['expected_text'],exact=True).first.is_visible()
                status='Passed' if visible else 'Failed';actual+=' Expected confirmation '+('displayed.' if visible else 'not displayed.')
                case.step('Verify import result',expected=expected,actual=actual,status=status)
            if status=='Passed' and expected_status<400 and rows:
                if item.get('verify_page'):
                    verify=self.url(item['verify_page'])
                    if not navigation_allowed(verify,self.audit.root):raise ValueError('Unsafe read-back page.')
                    await self.page.goto(verify,wait_until='domcontentloaded');await self.audit.crawler.ready(self.page)
                    # The fixture marker must be visibly present, not inferred from status alone.
                    visible=await self.page.get_by_text(marker,exact=False).first.is_visible()
                    status='Passed' if visible else 'Needs Review';actual+=' Imported marker '+('visible on read-back page.' if visible else 'not verified on read-back page.')
                    case.step('Read back imported fixture',item['verify_page'],expected='Imported test record appears',actual=actual,status=status)
                else:status='Needs Review';actual+=' Persistence was not verified; provide a read-back page.'
            case.check('Functional / Excel upload',item['name'],expected,actual,status,layer='API / Integration')
        finally:self.audit.transfer_gate=None
    async def api_validation(self,item,case):
        from document_flow import DocumentFlow
        flow=DocumentFlow(self.audit,{});flow.case=case;collection=flow.collection(item)
        payload=flow.fixture(item['payload']);expected_code=int(item['expected_status'])
        if expected_code not in (400,409,413,415,422):raise ValueError('Explicit negative validation requires an expected rejection status.')
        case.data['inputs']=payload;case.publish()
        code,_=await flow.request('POST',collection,payload,crud=True)
        expected='Invalid synthetic fixture is rejected with HTTP '+str(expected_code)+'.'
        status='Passed' if code==expected_code else 'Failed';actual='POST '+collection+' returned HTTP '+str(code)+'.'
        case.step('Verify validation response',collection,expected=expected,actual=actual,status=status,api={'method':'POST','path':collection,'status':code})
        if code<300:case.record(retention='Invalid fixture accepted; inspect disposable environment for a retained test record. No blind cleanup.')
        case.check('Validation / UI API',item['name'],expected,actual,status,layer='API / Integration')
    async def form_validation(self,item,case):
        from ui_workflows import UIWorkflows
        ui=UIWorkflows(self.audit,{});collection=ui.api.collection(item)
        if not permits(self.run.active_policy,self.audit.root,'document-crud'):raise ValueError('Form submission requires disposable CRUD permission.')
        values=ui.api.fixture(item['payload']);case.data['inputs']=values;case.publish()
        expected_code=int(item.get('expected_status',400));message=item.get('expected_text')
        if expected_code not in (400,409,413,415,422):raise ValueError('Expected validation response must be an explicit client rejection status.')
        if item.get('open_button'):await ui.open_form(item)
        for key,value in values.items():
            label=item.get('fields',{}).get(key,key);loc=await self.control(label)
            await loc.fill(str(value),timeout=2500);await loc.press('Tab',timeout=1500)
            case.step('Enter field',label,value,expected='Enter the synthetic test value',actual='Input attempted')
        button=await ui.button(self.page,item.get('save_button'),r'^(save|submit|create)(\s+.+)?$')
        before=self.audit.blocked_requests_count;ui.gate.arm('POST',collection,values)
        try:
            response=None
            if await button.is_enabled():
                try:
                    async with self.page.expect_response(lambda r:r.request.method=='POST' and r.url==self.url(collection),timeout=6000) as pending:await button.click(timeout=2500)
                    response=await pending.value
                except Exception:pass
            await self.audit.crawler.ready(self.page)
            visible=bool(message and await self.page.get_by_text(message,exact=True).first.is_visible())
            expected='Invalid fixture is rejected'+(' and the expected validation message is shown' if message else '')+'.'
            if self.audit.blocked_requests_count>before:status='Blocked';actual='A dependent request was held back.'
            elif response:
                status='Passed' if response.status==expected_code and (not message or visible) else 'Failed';actual='Submit returned HTTP '+str(response.status)+('. Expected validation message '+('displayed.' if visible else 'not displayed.') if message else '.')
                if response.status<300:case.record(retention='Invalid fixture may have been stored. Inspect the isolated collection; no blind cleanup.')
            elif visible:status='Passed';actual='Expected validation message displayed without sending the write.'
            else:status='Needs Review';actual='No matching response or expected validation message was verified.'
            case.step('Submit invalid form',item.get('save_button','Save'),expected=expected,actual=actual,status=status,api={'method':'POST','path':collection,'status':response.status} if response else None)
            case.check('Validation / UI',item['name'],expected,actual,status,layer='Frontend')
        finally:ui.gate.disarm()
    async def execute(self):
        for item in self.plan.get('functional',[])[:100]:
            if self.run.cancel.is_set():break
            self.recovery_attempts=[]
            case=Case(self.run,str(item.get('name','Functional workflow')),self.audit.root,template=str(item.get('id','document functional')))
            try:
                case.data['page_url']=safe_url(self.url(item['page']));case.publish()
                if not permits(self.run.active_policy,self.audit.root,'functional-controls'):raise ValueError('Document functional tests require isolated-environment authorization.')
                if item.get('kind')!='api_validation':await self.open(item,case)
                self.initial_blocks=self.audit.blocked_requests_count
                kind=item.get('kind','controls')
                if kind=='download':await self.download(item,case)
                elif kind=='upload':await self.upload(item,case)
                elif kind=='controls':await self.steps(item,case)
                elif kind=='form_validation':await self.form_validation(item,case)
                elif kind=='api_validation':await self.api_validation(item,case)
                else:raise ValueError('Unsupported functional test type.')
            except Exception as e:
                if case.data['status']=='Running':
                    check=case.check('Functional / Document controls',case.data['scenario'],'Documented functional operation executes',str(e) if isinstance(e,ValueError) else 'Operation could not be completed safely ('+type(e).__name__+').','Blocked')
                    from control_recovery import ControlUnavailable
                    if isinstance(e,ControlUnavailable):self.run.update_check(check['id'],execution_failure=True,execution_reason='Control discovery')
            finally:
                if self.recovery_attempts:
                    for check in self.run.checks:
                        if check.get('test_case',{}).get('id')==case.data['id']:
                            self.run.update_check(check['id'],recovery_attempts=self.recovery_attempts)
