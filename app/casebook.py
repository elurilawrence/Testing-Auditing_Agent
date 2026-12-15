"""Recorded execution, never inferred completion. Secrets and real response bodies stay out."""
from __future__ import annotations
import copy,json,time,hashlib,re
from model import atomic_json,redact,safe_url,now


def layer_for(check):
    if check.get('layer') in ('Frontend','Backend','API / Integration','Unclassified'):return check['layer']
    category=check.get('category','')
    if category.startswith(('Responsive','Accessibility','UI','Assets','Validation','Functional / Modal')) or check.get('title')=='Unhandled JavaScript exception':return 'Frontend'
    if category.startswith(('API','Network')):return 'API / Integration'
    return 'Unclassified'


def protect_input(values):
    values=redact(values)
    if isinstance(values,dict):
        for key,value in values.items():
            if re.search(r'aadhaa?r|mobile|phone',key,re.I) and isinstance(value,(str,int)):
                text=str(value);values[key]='*'*max(0,len(text)-4)+text[-4:]
    return values

class Case:
    def __init__(self,run,scenario,page='',module='',inputs=None,preconditions=None,template=''):
        self.run=run
        book=run.discovery.setdefault('executed_cases',[])
        self.data={'id':f'CASE-{len(book)+1:05d}','template':template or scenario,'scenario':scenario,
            'module':module or run.current_module,'page_url':safe_url(page) if page.startswith(('http://','https://')) else page,
            'preconditions':preconditions or [],'inputs':protect_input(inputs or {}),'steps':[],
            'started':now(),'finished':None,'status':'Running','role':run.config.get('test_role','Not established'),
            'viewport':copy.deepcopy(getattr(run,'current_viewport',{})),'record':{},'verification_scope':[]}
        book.append(self.data);self.publish()
    def step(self,action,target='',value=None,expected='',actual='',status='Passed',api=None,evidence=None):
        step={'number':len(self.data['steps'])+1,'action':action,'target':target,'expected':expected,'actual':actual,'status':status}
        if value is not None:step['input']=protect_input({target:value}).get(target)
        if api:step['api']=redact(api)
        if evidence:step['evidence']=evidence
        self.data['steps'].append(step);self.publish()
        self.run.event('workflow_progress',scenario=self.data['scenario'],action=action,status=status)
        return step
    def record(self,**values):self.data['record'].update(redact(values));self.publish()
    def publish(self):
        atomic_json(self.run.path/'executed-cases.json',redact(self.run.discovery['executed_cases']))
        # Update linked checks too, including late cleanup/retention evidence.
        for check in list(self.run.checks):
            if check.get('test_case',{}).get('id')==self.data['id']:
                self.run.update_check(check['id'],test_case=copy.deepcopy(self.data))
        self.run.event('case_updated',case=self.data)
    def finish(self,status):self.data.update(status=status,finished=now());self.publish()
    def check(self,category,title,expected,actual,status,layer='Unclassified',evidence=None,issue_key='',request_id=''):
        self.finish(status)
        return self.run.add(category,self.data['module'] or self.data['page_url'],title,expected,actual,status,
            layer=layer,issue_key=issue_key,request_id=request_id,severity='Medium' if status=='Failed' else 'Informational',
            page_url=self.data['page_url'],test_case=copy.deepcopy(self.data),
            evidence=evidence or ['executed-cases.json'],expectation_source='Recorded workflow actions and documented contract')


def observation_case(check,run):
    """Legacy/built-in checks describe only observed actions; no fabricated form inputs."""
    return {'id':check['id'],'template':check['category']+'|'+check['title'],'scenario':check['title'],
        'module':check.get('module_name') or check['module'],'page_url':check.get('page_url') or (check['module'] if check['module'].startswith(('http://','https://')) else ''),
        'preconditions':['Accessible input/session; see recorded coverage'],'inputs':{},
        'steps':copy.deepcopy(getattr(run,'current_steps',[]))+[{'number':len(getattr(run,'current_steps',[]))+1,'action':'Observe '+check['title'],
        'target':check['module'],'expected':check['expected'],'actual':check['actual'],'status':check['status']}],
        'record':{},'role':run.config.get('test_role','Not established'),'viewport':copy.deepcopy(getattr(run,'current_viewport',{})),
        'started':check['timestamp'],'finished':check['timestamp'],'status':check['status'],
        'verification_scope':['Only recorded actions are represented; unavailable inputs/business steps are not inferred.']}


def case_lines(case):
    yield 'Scenario: '+case.get('scenario','')
    yield 'Page URL: '+case.get('page_url','Not recorded')
    yield 'Module: '+case.get('module','')
    yield 'Preconditions: '+json.dumps(case.get('preconditions',[]),ensure_ascii=False)
    yield 'Test inputs: '+json.dumps(case.get('inputs',{}),ensure_ascii=False)
    yield 'Role: '+str(case.get('role','Not established'))+'; viewport: '+json.dumps(case.get('viewport',{}))
    yield 'Execution: '+str(case.get('started',''))+' to '+str(case.get('finished',''))
    for step in case.get('steps',[]):
        yield f"Step {step.get('number','')}: {step.get('action','')} | Target: {step.get('target','')} | Result: {step.get('status','')}"
        for label,key in [('Input','input'),('Expected','expected'),('Actual','actual'),('API','api'),('Evidence','evidence')]:
            if key in step:yield '  '+label+': '+(json.dumps(step[key],ensure_ascii=False) if isinstance(step[key],(dict,list)) else str(step[key]))
    if case.get('record'):yield 'Record / d_in evidence: '+json.dumps(case['record'],ensure_ascii=False)
    for note in case.get('verification_scope',[]):yield 'Verification scope: '+str(note)
