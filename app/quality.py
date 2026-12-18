"""Current user workbook only. An observation never certifies the whole requirement."""
from __future__ import annotations
import hashlib,json,re,threading
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
TERMINAL={'Passed','Failed','Needs Review'}
SEVERITY={'Passed':0,'Needs Review':1,'Failed':2}

def catalog():
    d=json.loads((ROOT/'resources/quality-checks.json').read_text(encoding='utf-8'))
    if d['source_file']!='Quality Check Report.xlsx' or d['count']!=28 or len(d['items'])!=28 or {r['number'] for r in d['items']}!=set(range(1,29)):raise ValueError('The current 28-row quality catalog is inconsistent.')
    if hashlib.sha256((ROOT/'resources'/d['source_file']).read_bytes()).hexdigest()!=d['source_sha256']:raise ValueError('Quality workbook integrity check failed.')
    return d

def initial_rows():
    return [{**r,'execution':'Waiting','verdict':'Not assessed','scope':'Not started','reason':'Waiting for applicable execution evidence.','observations':0,'related_checks':[],'samples':[]} for r in catalog()['items']]

def summary(rows):
    return {'total':len(rows),'completed':sum(r['execution']=='Completed' for r in rows),**{k:sum(r['execution']=='Completed' and r['verdict']==v for r in rows) for k,v in [('passed','Passed'),('failed','Failed'),('review','Needs Review')]},'blocked':sum(r['execution']=='Blocked' for r in rows),'not_applicable':sum(r['execution']=='Not applicable' for r in rows),'waiting':sum(r['execution'] in ('Waiting','Running') for r in rows)}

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

def export_quality(run):
    import csv
    from model import atomic_json,redact
    rows=redact(run.quality_results);d=catalog()
    atomic_json(run.path/'quality-checks.json',{'source':d['source_file'],'source_sha256':d['source_sha256'],'summary':summary(rows),'checks':rows})
    fields=['id','number','title','source_sheet','source_cell','execution','verdict','scope','reason','observations','related_checks']
    with (run.path/'quality-checks.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader()
        for row in rows:
            values={k:'; '.join(row[k]) if isinstance(row[k],list) else row[k] for k in fields}
            writer.writerow({k:"'"+v if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@')) else v for k,v in values.items()})
    return [str(run.path/'quality-checks.json'),str(run.path/'quality-checks.csv')]
