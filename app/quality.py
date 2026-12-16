<<<<<<< HEAD
"""Current user workbook only. An observation never certifies the whole requirement."""
from __future__ import annotations
import hashlib,json,re,threading
=======
"""Permanent user-workbook checklist. Evidence is explicitly scoped, never inferred from prose matches."""
from __future__ import annotations
import hashlib,json,re,threading,urllib.parse
>>>>>>> origin/main
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
TERMINAL={'Passed','Failed','Needs Review'}
SEVERITY={'Passed':0,'Needs Review':1,'Failed':2}

<<<<<<< HEAD
def catalog():
    d=json.loads((ROOT/'resources/quality-checks.json').read_text(encoding='utf-8'))
    if d['source_file']!='Quality Check Report.xlsx' or d['count']!=28 or len(d['items'])!=28 or {r['number'] for r in d['items']}!=set(range(1,29)):raise ValueError('The current 28-row quality catalog is inconsistent.')
    if hashlib.sha256((ROOT/'resources'/d['source_file']).read_bytes()).hexdigest()!=d['source_sha256']:raise ValueError('Quality workbook integrity check failed.')
    return d

def initial_rows():
    return [{**r,'execution':'Waiting','verdict':'Not assessed','scope':'Not started','reason':'Waiting for applicable execution evidence.','observations':0,'related_checks':[],'samples':[]} for r in catalog()['items']]

def summary(rows):
    return {'total':len(rows),'completed':sum(r['execution']=='Completed' for r in rows),**{k:sum(r['execution']=='Completed' and r['verdict']==v for r in rows) for k,v in [('passed','Passed'),('failed','Failed'),('review','Needs Review')]},'blocked':sum(r['execution']=='Blocked' for r in rows),'not_applicable':sum(r['execution']=='Not applicable' for r in rows),'waiting':sum(r['execution'] in ('Waiting','Running') for r in rows)}
=======

def catalog():
    data=json.loads((ROOT/'resources/quality-checks.json').read_text(encoding='utf-8'))
    if hashlib.sha256((ROOT/'resources/Quality_Checks.xlsx').read_bytes()).hexdigest()!=data['source_sha256']:raise ValueError('Fixed quality workbook integrity check failed.')
    if len(data['items'])!=data['count'] or len({r['id'] for r in data['items']})!=data['count']:raise ValueError('Fixed quality catalog is inconsistent.')
    return data


def initial_rows():
    return [{**item,'execution':'Waiting','verdict':'Not assessed','scope':'Not started','reason':'Included in every assessment; waiting for applicable evidence.','observations':0,'related_checks':[],'samples':[]} for item in catalog()['items']]


def summary(rows):
    return {'total':len(rows),'completed':sum(r['execution']=='Completed' for r in rows),'passed':sum(r['execution']=='Completed' and r['verdict']=='Passed' for r in rows),'failed':sum(r['execution']=='Completed' and r['verdict']=='Failed' for r in rows),'review':sum(r['execution']=='Completed' and r['verdict']=='Needs Review' for r in rows),'blocked':sum(r['execution']=='Blocked' for r in rows),'not_applicable':sum(r['execution']=='Not applicable' for r in rows),'waiting':sum(r['execution'] in ('Waiting','Running') for r in rows)}

>>>>>>> origin/main

class QualitySuite:
    def __init__(self,run):
        self.run=run;self.rows=initial_rows();self.index={r['number']:r for r in self.rows};self.lock=threading.RLock();self.seen=set();self.page_count=0;self.raw_count=0;self.console_counts={};self.resource_sizes={};self.detected=set();self.finished=False
        run.quality=self;run.quality_results=self.rows
        from model import atomic_json
        atomic_json(run.path/'quality-initial.json',self.rows)
        run.event('quality_baseline',checks=self.rows,summary=summary(self.rows),source=catalog()['source_file'])
    def publish(self,row):
        from model import redact
        with (self.run.path/'quality-journal.jsonl').open('a',encoding='utf-8') as f:f.write(json.dumps(redact(row),ensure_ascii=False)+'\n')
        self.run.event('quality_update',check=row,summary=summary(self.rows))
<<<<<<< HEAD
    def link(self,numbers,check,reason,scope='Executed observation only; complete business requirement remains unverified',verdict='Needs Review'):
        with self.lock:
            for n in numbers:
                row=self.index.get(n)
                if not row or check['id'] in row['related_checks']:continue
                row['observations']+=1
                if len(row['related_checks'])<100:row['related_checks'].append(check['id'])
                if len(row['samples'])<20:row['samples'].append({'module':check['module'],'result':verdict,'reason':reason,'check':check['id']})
                if row['execution']!='Completed' or SEVERITY[verdict]>=SEVERITY.get(row['verdict'],-1):row.update(verdict=verdict,reason=reason,scope=scope)
                row['execution']='Completed';self.publish(row)
    def record(self,numbers,module,title,verdict,reason,scope='Observed page sample',evidence=None,severity='Informational',coverage='Bounded observation'):
        key=(tuple(numbers),str(module),title,verdict)
        if key in self.seen or self.raw_count>=600:return
        self.seen.add(key);self.raw_count+=1
        c=self.run.add('Quality / Current workbook',module,title,'Apply current workbook requirement within the stated scope',reason,verdict,severity=severity,confidence=coverage,evidence=evidence or [],quality_ids=[self.index[n]['id'] for n in numbers],expectation_source='Quality Check Report.xlsx; original 28 requirements')
        self.link(numbers,c,reason,scope,verdict)
    def observe_check(self,c):
        if c.get('quality_ids') or (c['status'] not in TERMINAL and not (c['category']=='Authentication' and c['title']=='Sign-in attempt rejected')):return
        cat=c['category'];ids=[]
        if cat=='API' or cat.startswith('API /') or cat in ('Runtime','Network'):ids += [1,11,12,25]
        if cat.startswith('Responsive'):ids += [16]
        if cat.startswith('Performance'):ids += [15]
        if cat.startswith('Validation') or cat.startswith('Functional / Document'):ids += [3,15,28]
        mapping={'Security / Dependencies':[21],'Security / Retire.js':[21],'Security / Secrets':[11,20],'Security / Gitleaks':[11,20],'Security / Transport':[5,17],'Security / Headers':[23,27],'Security / CORS':[18],'Security / Session':[4,22]}
        ids += mapping.get(cat,[])
        if re.search(r'\b(?:CWE-)?89\b',str(c.get('classification',''))):ids += [17]
        if cat=='Authentication' and c['title']=='Sign-in attempt rejected':ids += [14,25]+([7,19] if re.search('otp|code',c['actual'],re.I) else [])
        if ids:self.link(sorted(set(ids)),c,c['actual'],verdict='Failed' if c['status']=='Failed' and str(c.get('confidence','')).startswith('Confirmed') else 'Needs Review')
    def console(self,url,kind,sensitive=False):
        if sensitive:self.record([11,20],url,'Potential sensitive console output','Needs Review','Credential/code-related console text observed. Values withheld; actual secret exposure is not established.',severity='High')
    def response(self,url,status,headers,is_api=False,data=None,is_image=False,is_document=False):
        headers={str(k).lower():str(v) for k,v in headers.items()}
        if is_image:
            try:self.resource_sizes[str(url)]=max(0,int(headers.get('content-length','0')))
            except (TypeError,ValueError):pass
        if is_api:
            self.record([1,11,12],url,'API response observed','Needs Review' if status>=400 else 'Passed',f'HTTP {status} observed. Expected error handling requires the operation contract.','Observed API transport')
            if headers.get('access-control-allow-origin'):self.record([18],url,'CORS response observed','Needs Review','CORS headers observed; approved origin policy and cross-origin fixtures are required.')
        if is_document:self.record([23,27],url,'Frame protection declaration','Needs Review','Frame protection declaration present; policy semantics need verification.' if headers.get('x-frame-options') or 'frame-ancestors' in headers.get('content-security-policy','') else 'No frame protection declaration observed. Exploitability is not established.')
        if isinstance(data,(dict,list)) and not (isinstance(data,dict) and ('openapi' in data or 'swagger' in data)):
            def otp(v,depth=0):
                if depth>8:return False
                if isinstance(v,dict):return any((re.fullmatch(r'(?i)otp|one_?time_?(?:code|password)',str(k)) and isinstance(x,(str,int)) and re.fullmatch(r'\d{4,8}',str(x))) or otp(x,depth+1) for k,x in list(v.items())[:100])
                if isinstance(v,list):return any(otp(x,depth+1) for x in v[:100])
                return False
            if otp(data):self.record([11,20],url,'One-time-code field in response','Needs Review','OTP-like value appeared in an API field. Value withheld; validity and intended audience unverified.',severity='High')
    def source(self,rel,text):
        for n,pattern in [(10,r'(?i)razorpay'),(19,r'(?i)otp.{0,20}(?:limit|reuse|expire)'),(22,r'(?i)captcha|jwt'),(8,r'(?i)multer|file.?upload')]:
            if self.index[n]['observations']<3:
                m=re.search(pattern,text)
                if m:self.record([n],rel,'Related source declaration','Needs Review',f'Related declaration at line {text.count(chr(10),0,m.start())+1}; presence alone does not validate the requirement.')
    def page(self,module,data,evidence=None):
        self.page_count+=1
        def record(ids,title,reason):self.record(ids,module,title,'Needs Review',reason,evidence=evidence or [])
        record([2],'Directory listing observation','Index/listing-like page observed.' if data.get('directory_index') else 'No listing-like page observed in this sample. Workbook wording needs an intended policy; no listing was enabled.')
        if data.get('unmasked_ids'):record([6,20],'Possible unmasked Aadhaar','Aadhaar-labeled 12-digit candidates observed. Values withheld; identity and exposure are not confirmed.')
        if data.get('fields'):self.detected.add('forms');record([3,15,28],'Form constraints observed','Form metadata inspected. Server enforcement requires documented requests with known expected results.')
        if data.get('file_fields'):self.detected.add('uploads');record([8,23],'Upload control observed','Upload field present. Server and file-content validation need isolated fixtures.')
        if data.get('image_count'):self.detected.add('images');record([13],'Image dimensions observed',f"{data['image_count']} images; {data.get('image_without_dimensions',0)} without explicit dimensions. No arbitrary size or 5 KB limit imposed.")
        if data.get('alerts'):record([14],'Alert regions observed','Alert regions found; action-specific message correctness requires an expected result.')
        if data.get('auth_fields'):self.detected.add('auth');record([22],'Authentication controls observed','CAPTCHA indicator: '+str(data.get('captcha',False))+'. JWT lifecycle and CAPTCHA enforcement cannot be inferred from UI presence.')
        if data.get('external_resources'):record([26],'Subresource integrity declarations',f"{data['external_resources']} cross-origin resources; {data.get('external_without_integrity',0)} without SRI metadata. Applicability and byte integrity remain unverified.")
    def finalize(self):
        if self.finished:return
        self.finished=True
        for row in self.rows:
            if row['execution']=='Completed':continue
            gate={8:'uploads',13:'images'}.get(row['number'])
            if self.page_count and gate and gate not in self.detected:row.update(execution='Not applicable',verdict='Not assessed',scope='Accessible samples only',reason='Matching feature not observed; hidden or inaccessible features remain unknown.')
            else:row.update(execution='Blocked',verdict='Not assessed',scope='Evidence unavailable',reason=row['prerequisite'])
            self.publish(row)
        self.run.discovery['fixed_quality']={'source':catalog()['source_file'],'count':28,'page_samples':self.page_count,'raw_evidence_records':self.raw_count}
        self.run.event('quality_finished',summary=summary(self.rows))

def ensure_quality(run):return run.quality if getattr(run,'quality',None) else QualitySuite(run)
=======
    def record(self,numbers,module,title,verdict,reason,scope='Observed pages only',evidence=None,severity='Informational',coverage='Bounded observation'):
        if verdict not in TERMINAL:raise ValueError('Quality observations require an actual result.')
        numbers=[n for n in numbers if n in self.index]
        if not numbers:return
        from model import safe_url
        if str(module).startswith(('http://','https://')):module=safe_url(module)
        key=(tuple(numbers),str(module),title,verdict)
        with self.lock:
            if key in self.seen:return
            self.seen.add(key);check=None
            if self.raw_count<600:
                self.raw_count+=1
                security_ids={5,8,9,10,11,23,71,72,73,74,75,76,77,78,79,80,81,82,83,84,85,86,88,89,90,91,92,93,94,95,96,97,98,99,101,102,103,104,105}
                area='Security / Fixed checks' if security_ids.intersection(numbers) else 'Quality / Fixed checks'
                check=self.run.add(area,module,title,'Apply the linked fixed workbook requirement within the stated scope',reason,verdict,severity=severity,confidence=coverage,evidence=evidence or [],quality_ids=[self.index[n]['id'] for n in numbers],expectation_source='User Quality_Checks.xlsx; original numbered requirements; scope/remaining gaps are explicit')
            for n in numbers:
                row=self.index[n];row['observations']+=1
                if check and len(row['related_checks'])<60:row['related_checks'].append(check['id'])
                if len(row['samples'])<20:row['samples'].append({'module':str(module),'result':verdict,'reason':reason,'scope':scope,'check':check['id'] if check else 'Evidence journal cap reached'})
                if row['execution']!='Completed' or SEVERITY[verdict]>=SEVERITY.get(row['verdict'],-1):row.update(verdict=verdict,reason=reason,scope=scope)
                row['execution']='Completed'
                self.publish(row)
    def link(self,numbers,check,reason,scope='Related actual evidence; full requirement remains unverified',verdict='Needs Review'):
        with self.lock:
            for n in numbers:
                row=self.index[n]
                if check['id'] in row['related_checks']:continue
                row['observations']+=1
                if len(row['related_checks'])<60:row['related_checks'].append(check['id'])
                if row['execution']!='Completed' or SEVERITY[verdict]>=SEVERITY.get(row['verdict'],-1):row.update(verdict=verdict,reason=reason,scope=scope)
                row['execution']='Completed';self.publish(row)
    def observe_check(self,c):
        if c.get('quality_ids'):return
        if c['status'] not in TERMINAL and not (c['category']=='Authentication' and c['title']=='Sign-in attempt rejected'):return
        if c['title']=='Read-only project inventory':self.link([21,26],c,'Source structure/code inventory ran within its limits. Cross-file business correctness still needs review.')
        if c['category'] in ('Security / Dependencies','Security / Retire.js') or c['title']=='Advisory lookup coverage':self.link([82],c,'Dependency/library evidence was inspected. Advisory matching does not prove exploitability or complete inventory coverage.')
        if c['category'].startswith('Responsive'):self.link([46,70],c,'Responsive checks ran on accessible browser pages. Real Ionic/native devices and undiscovered modules remain unverified.')
        if c['category'].startswith('Performance'):self.link([24],c,'Measured performance observations are available. No agreed SLA, full capacity or native-app guarantee is implied.')
        if c['category']=='Functional / Navigation' or c['title']=='Page loaded':self.link([25,30],c,'Discovered navigation/page behavior was checked; hidden roles, routes and full workflows remain unverified.')
        if c['category']=='Functional / Read controls':
            numbers=[28,35] if c['title'].startswith('Sort order') else [35]
            self.link(numbers,c,'Live read-only interaction was exercised; full business behavior and unvisited controls remain unverified.',verdict='Failed' if c['status']=='Failed' else 'Needs Review')
        if c['category'].startswith('Validation'):self.link([45,47],c,'Declared browser validation was checked on cloned controls only. Spelling, unrestricted special characters and server-side enforcement are not established.')
        if c['category']=='API' or c['category'].startswith('API /'):
            self.link([31,96,108],c,'Actual API/HTTP/contract evidence was recorded. Error semantics and whether to redirect to an error screen require the application contract.')
        if c['title']=='Loading indicator still visible':self.link([32],c,'A loading indicator remained after settling; inspect the page/API state.',verdict='Needs Review')
        classification=str(c.get('classification',''))
        if re.search(r'\b(?:CWE-)?89\b',classification):self.link([71],c,'A SQL-related source/scanner finding needs data-flow review; no injection exploitation was performed.')
        if c['category'] in ('Security / Secrets','Security / Gitleaks'):self.link([80],c,'Secret exposure evidence was inspected; values withheld and validity not tested.')
        if c['category']=='Security / Transport':self.link([7,44,73,74,99],c,'Transport evidence was measured for the entry host; redirects, alternate ports and sensitive field encryption still require contract/fixtures.')
        if c['category']=='Security / Headers':self.link([91,98],c,'Main-document security-header presence was inspected; each policy and protected workflow still requires context.')
        if c['category']=='Security / CORS':self.link([76],c,'Observed CORS settings need an approved origin/credential policy and cross-origin fixtures.')
        if c['category']=='Security / Session':self.link([88],c,'Session-like cookie attributes were observed; token lifecycle and revocation need fixtures.')
        if c['category']=='Authentication' and c['title']=='Sign-in attempt rejected':
            self.link([36],c,'A real sign-in rejection message was captured with user-entered values masked. Messages for other business conditions remain unverified.')
            if re.search(r'otp|code',c['actual'],re.I):self.link([9,38,79,81],c,'A user-supplied sign-in code was rejected. This observation does not prove absence of all bypasses or duplicate-send paths.')
            if re.search(r'expir',c['actual'],re.I):self.link([95],c,'An expiry rejection was observed; the complete expiry/reuse lifecycle was not exercised.')
    def console(self,url,kind,sensitive=False):
        key=str(url);counts=self.console_counts.setdefault(key,{'debug':0,'sensitive':0})
        if kind in ('log','debug','info'):counts['debug']+=1
        if sensitive:
            counts['sensitive']+=1
            self.record([23,80],url,'Sensitive console output observed','Needs Review','Potential sensitive/code values were emitted to the browser console. Values were withheld.','Observed console messages',severity='High')
        if kind in ('log','debug','info'):self.record([1],url,'Browser debug console output','Needs Review','Debug/info/log console output was observed. Remove unnecessary debug output while retaining appropriate secure error/audit logging.','Observed console messages',severity='Low')
    def response(self,url,status,headers,is_api=False,data=None,is_image=False,is_document=False):
        headers={str(k).lower():str(v) for k,v in headers.items()}
        if is_image:
            try:
                size=int(headers.get('content-length','0'))
                if size>0:self.resource_sizes[str(url)]=size
            except (ValueError,TypeError):pass
        if is_api:
            self.record([31,96],url,'Observed API HTTP status','Needs Review' if status>=400 else 'Passed',f'Observed HTTP {status}; business error behavior requires an API contract.','Observed API transport',severity='Medium' if status>=500 else 'Informational')
            allow=headers.get('access-control-allow-origin','');creds=headers.get('access-control-allow-credentials','').lower()
            self.record([76],url,'Observed CORS configuration','Needs Review',('CORS headers were present' if allow else 'No CORS allow-origin header was observed on this response')+('; wildcard with credentials was observed' if allow=='*' and creds=='true' else '')+'. Origin reflection and authorization require dedicated fixtures.','Observed API response headers',severity='Medium' if allow=='*' and creds=='true' else 'Informational')
        if isinstance(data,(dict,list)) and not (isinstance(data,dict) and ('openapi' in data or 'swagger' in data)):
            def exposed(value,depth=0):
                if depth>8:return False
                if isinstance(value,dict):
                    for key,item in list(value.items())[:100]:
                        if re.fullmatch(r'(?i)otp|one_?time_?(?:code|password)',str(key)) and isinstance(item,(str,int)) and not isinstance(item,bool) and re.fullmatch(r'\d{4,8}',str(item)):return True
                        if isinstance(item,(dict,list)) and exposed(item,depth+1):return True
                elif isinstance(value,list):return any(exposed(v,depth+1) for v in value[:100])
                return False
            if exposed(data):self.record([23,80,81],url,'Code value returned to the browser','Needs Review','An explicit one-time-code field contained a code-like value in a normal API response. Value withheld; confirm whether this exposes a live code.','Observed JSON structure',severity='High')
        if is_document:
            headers={str(k).lower():v for k,v in headers.items()}
            frame=headers.get('x-frame-options','').upper();policy=headers.get('content-security-policy','')
            protected=frame in ('DENY','SAMEORIGIN') or bool(re.search(r"frame-ancestors\s+(?:'none'|'self')(?:\s*;|\s*$)",policy,re.I))
            self.record([91,98,102],url,'Frame protection headers','Passed' if protected else 'Needs Review','Restrictive frame protection was observed.' if protected else 'Restrictive frame protection was not established from the observed response headers.','Observed main-document headers',severity='Informational' if protected else 'Medium')
    def source(self,rel,text):
        patterns={1:r'\bconsole\.(?:log|debug|info)\s*\(',13:r'(?i)\b(?:cron|schedule|scheduler|23:00|Asia/Kolkata)\b',14:r'Asia/(?:Kolkata|Calcutta)|\bIST\b',15:r'(?i)razorpay|razor.pay',16:r'(?i)(?:CREATE\s+TABLE|collection|model).*?\bcarts?\b',20:r'(?i)remember.?me',22:r'\b(?:TODO|FIXME|unreachable)\b',39:r'(?i)designed.*developed.*amaravathi',41:r'(?i)cache-control|no-store|clearcache',43:r'(?i)(?:confirm|dialog).*logout|logout.*(?:confirm|dialog)',55:r'(?i)force.?update|min.?version',59:r'(?i)(?:confirm|dialog).*delet|delet.*(?:confirm|dialog)',60:r'(?i)super.?admin',62:r'(?i)whatsapp|sendmail|nodemailer',64:r'(?i)statusbar|status-bar|battery',67:r'(?i)max.?length|description.?length',78:r'(?i)rate.?limit|throttle',83:r'(?i)rate.?limit|attempt.?limit',84:r'(?i)used.?otp|otp.?used|invalidate.?otp',85:r'(?i)resend.?limit|resend.?cooldown',86:r'(?i)captcha',92:r'(?i)idempotenc|duplicate.?request',95:r'(?i)otp.?expir|expir.*otp',100:r'(?i)last.?login',106:r'\b(?:TODO|FIXME)\b'}
        for number,pattern in patterns.items():
            if self.index[number]['observations']>=3:continue
            match=re.search(pattern,text)
            if match:
                line=text.count('\n',0,match.start())+1
                self.record([number],rel,'Source indicator for '+self.index[number]['id'],'Needs Review',f'Related source construct at line {line}; matched text/values withheld. Presence alone does not prove the entire requirement.','Read-only source pattern',evidence=[f'{rel}:{line}'],severity='Low' if number==1 else 'Informational')
    def page(self,module,data,evidence=None):
        self.page_count+=1;evidence=evidence or []
        if data.get('scope_limited'):self.run.discovery['fixed_page_probe_limit_reached']=True
        def add(ids,title,verdict,reason,severity='Informational'):self.record(ids,module,title,verdict,reason,'Accessible page sample',evidence,severity)
        if not self.console_counts.get(str(module),{}).get('debug'):add([1],'Debug console observation','Passed','No debug/info/log output was observed during this page sample; this does not prove all code is console-free.')
        add([3],'Directory-listing policy observation','Needs Review','An index/listing-like screen was observed.' if data['directory_index'] else 'No index/listing-like screen was observed. Original wording asks for display; confirm the intended policy. Directory listing is not enabled by this auditor.')
        add([4],'Browser inspection/right-click policy','Needs Review','Inline context-menu blocking: '+str(data['context_block'])+'. Blocking inspect/right-click is not a security boundary; browser developer tools remain usable.')
        add([8],'Visible Aadhaar masking','Failed' if data['unmasked_ids'] else 'Passed',f"{data['unmasked_ids']} unmasked 12-digit Aadhaar-labeled text candidates observed. Values withheld; screenshots mask candidate elements." if data['unmasked_ids'] else 'No unmasked 12-digit values were found near Aadhaar labels in sampled visible text. Hidden/API data is not certified.', 'High' if data['unmasked_ids'] else 'Informational')
        add([14],'Displayed timezone policy','Needs Review','Browser-reported zone: '+data['zone']+'. Server storage, mail scheduling and business timestamps require independent IST verification.')
        add([32],'Settled loading indicators','Needs Review' if data['busy'] else 'Passed',f"{data['busy']} visible busy/loading regions remained in the settled page sample.",'Low' if data['busy'] else 'Informational')
        add([39],'Company attribution observation','Passed' if data['attribution'] else 'Needs Review','Amaravathi design/development attribution was observed.' if data['attribution'] else 'Attribution was not observed; confirm this company-specific requirement applies to this target.')
        add([68],'Website favicon declaration','Passed' if data['favicon'] else 'Failed','A favicon link is declared; byte loading is a separate asset check.' if data['favicon'] else 'No favicon link declaration was found on this page.','Low' if not data['favicon'] else 'Informational')
        if data.get('menu_items'):add([61],'Module menu icon metadata','Needs Review',f"{data['menu_items']} menu/navigation links; {data['menu_without_icon']} without a detected child SVG/image/icon element. CSS/background/font/pseudo-element icons and intended module coverage require review.")
        if data.get('alerts'):add([36],'Visible alert semantics','Needs Review',f"{data['alerts']} alert/assertive regions observed. Trigger-specific message correctness requires expected scenarios; content values withheld.")
        if data['grid_controls']:
            self.detected.add('grid');add([28,35],'Grid/search/sort controls','Needs Review',f"{data['grid_controls']} search/sort/pagination-like controls observed. Correct ordering/filtering/page data needs deterministic fixtures.")
        if data['fields']:
            self.detected.add('forms');add([45,47,104,105],'Form validation/accessibility metadata','Needs Review',f"{data['fields']} fields, {data['required']} required, {data['dropdowns']} dropdowns, {data['readonly']} readonly controls observed. Server validation, special-character policy and immutability remain unverified.")
            if data['descriptions']:add([67],'Description length guidance','Needs Review' if data['description_without_limit'] else 'Passed',f"{data['descriptions']} description fields; {data['description_without_limit']} lack detected length constraints/guidance. Source/business word-vs-character policy needs review.")
            add([87],'Autocomplete metadata','Needs Review',f"{data['autocomplete_missing']} eligible fields lack explicit autocomplete metadata. Appropriate tokens depend on field purpose; blanket disabling is not assumed.")
        if data['file_fields']:
            self.detected.add('uploads');add([10,89,90,93],'Upload control declaration','Needs Review',f"{data['file_fields']} upload controls; {data['file_without_accept']} without an accept hint. File contents, extension tricks and server access controls were not attack-tested.")
        if data['downloads']:
            self.detected.add('exports');add([2,34,42,77],'Export/download declarations','Needs Review',f"{data['downloads']} export/download candidates; {data['explicit_download_names']} explicit filenames. Files were not downloaded or generated: workbook display, serial numbers, print naming and formula-injection resistance need approved fixtures.")
        if data['cart']:self.detected.add('cart');add([12,16,17,18],'Cart UI observed','Needs Review','A cart-related control/label was observed. Database separation, counts, persistence and calculations were not mutated or independently verified.')
        if data['image_count']:
            self.detected.add('images');known=[i['bytes'] for i in data['images'] if i['bytes']>0];large=sum(i>5000 for i in known)
            add([33,56,57],'Image byte-size and dimension policy','Failed' if large else 'Needs Review' if len(known)<data['image_count'] or data['image_without_dimensions'] else 'Passed',f"{data['image_count']} sampled images; {len(known)} known transfer/file-size observations; {large} exceed the workbook 5 KB policy (5000 bytes); {data['image_without_dimensions']} lack explicit dimension/aspect-ratio declarations. Visual quality and unknown/cached/CDN sizes remain unverified.", 'Low' if large else 'Informational')
            add([58],'Image preview availability','Needs Review','Images were observed. Every-image preview behavior requires safe preview controls/test fixtures; no arbitrary image/button clicks were triggered.')
        if data['text_cells']:add([48],'Text alignment observation','Needs Review' if data['text_not_left'] else 'Passed',f"{data['text_cells']} sampled label/text cells; {data['text_not_left']} are not computed left/start aligned. Confirm intentional layout exceptions.")
        if data['number_cells']:add([49],'Numeric alignment observation','Needs Review' if data['number_not_center'] else 'Passed',f"{data['number_cells']} sampled numeric cells; {data['number_not_center']} are not centered. Icon placement and approved layout exceptions need review.")
        if data['external_resources']:add([97],'Subresource integrity declarations','Needs Review' if data['external_without_integrity'] else 'Passed',f"{data['external_resources']} cross-origin script/stylesheet references; {data['external_without_integrity']} lack detected SRI attributes. Declaration is not an independent byte-hash verification.",'Low' if data['external_without_integrity'] else 'Informational')
        if data['email_candidates']:add([101],'Visible email exposure review','Needs Review',f"{data['email_candidates']} email-like visible text candidates observed. Values withheld/masked; public contact information may be intentional.",'Low')
        if data['auth_fields']:
            self.detected.add('auth');add([86],'Anti-automation UI indicator','Needs Review','CAPTCHA indicator present: '+str(data['captcha'])+'. No challenge bypass, guessing, flooding or rate-limit attack was attempted.')
            add([23,88],'Browser storage key observation','Needs Review',f"{data['sensitive_storage_keys']} credential/code-like storage key names observed. Names/values withheld; key presence alone does not establish a leak, expiration or secure storage.")
        add([7,73,74,99],'Observed transport and port scope','Needs Review','Entry scheme: '+urllib.parse.urlsplit(str(module)).scheme+'. No alternate-port scan or sensitive payload was transmitted. HTTPS/redirect coverage and application-level protection require the related transport evidence.')
    def finalize(self):
        if self.finished:return
        self.finished=True
        gates={28:'grid',35:'grid',10:'uploads',89:'uploads',90:'uploads',93:'uploads',2:'exports',34:'exports',42:'exports',77:'exports',12:'cart',16:'cart',17:'cart',18:'cart',58:'images',33:'images',56:'images',57:'images',67:'forms',87:'forms',104:'forms',105:'forms',86:'auth'}
        for row in self.rows:
            if row['execution']=='Completed':continue
            n=row['number'];gate=gates.get(n)
            if row['category']=='native':row.update(execution='Not applicable',verdict='Not assessed',scope='Current web/source assessment input',reason='This row is retained, but no native app/device/release artifact was supplied or executed. It is not a native-app pass.')
            elif self.page_count and gate and gate not in self.detected:row.update(execution='Not applicable',verdict='Not assessed',scope=f'{self.page_count} observed page samples only',reason='No matching '+gate+' feature was observed in accessible samples; hidden/unvisited features are not ruled out.')
            else:row.update(execution='Blocked',verdict='Not assessed',scope='Required evidence unavailable',reason=row['prerequisite']+(' No accessible runtime page was inspected.' if row['category']=='browser' and not self.page_count else ''))
            self.publish(row)
        self.run.discovery['fixed_quality']={'source':'Quality_Checks.xlsx','count':len(self.rows),'page_samples':self.page_count,'raw_evidence_limit':600,'raw_evidence_records':self.raw_count,'evidence_limit_reached':self.raw_count>=600,'scope':'Only accessible pages/readable source/observed traffic; sample and evidence limits apply'}
        self.run.event('quality_finished',summary=summary(self.rows))


def ensure_quality(run):
    return run.quality if getattr(run,'quality',None) else QualitySuite(run)

>>>>>>> origin/main

def export_quality(run):
    import csv
    from model import atomic_json,redact
<<<<<<< HEAD
    rows=redact(run.quality_results);d=catalog()
    atomic_json(run.path/'quality-checks.json',{'source':d['source_file'],'source_sha256':d['source_sha256'],'summary':summary(rows),'checks':rows})
=======
    rows=redact(run.quality_results)
    data={'source':catalog()['source_file'],'source_sha256':catalog()['source_sha256'],'numbering_note':catalog()['numbering_note'],'summary':summary(rows),'coverage':run.discovery.get('fixed_quality',{}),'checks':rows}
    atomic_json(run.path/'quality-checks.json',data)
>>>>>>> origin/main
    fields=['id','number','title','source_sheet','source_cell','execution','verdict','scope','reason','observations','related_checks']
    with (run.path/'quality-checks.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader()
        for row in rows:
<<<<<<< HEAD
            values={k:'; '.join(row[k]) if isinstance(row[k],list) else row[k] for k in fields}
            writer.writerow({k:"'"+v if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@')) else v for k,v in values.items()})
=======
            values={k:('; '.join(row[k]) if isinstance(row[k],list) else row[k]) for k in fields}
            # Spreadsheet exports never execute formulas from project-controlled strings.
            values={k:("'"+v if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@')) else v) for k,v in values.items()}
            writer.writerow(values)
>>>>>>> origin/main
    return [str(run.path/'quality-checks.json'),str(run.path/'quality-checks.csv')]
