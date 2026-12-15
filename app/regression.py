"""Compare executed checks only against the latest comparable saved assessment."""
import hashlib,json,urllib.parse
from model import atomic_json

def context_key(run):
    p=urllib.parse.urlsplit(run.config.get('url',''));role=run.config.get('test_role')
    if not role:return None
    return hashlib.sha256(json.dumps({'origin':(p.scheme,p.netloc),'role':role,'plan':getattr(run,'document_plan',{}),'viewports':getattr(run,'viewport_profile',[]),'engine_schema':2},sort_keys=True,default=str).encode()).hexdigest()
def check_key(c):
    case=c.get('test_case',{});p=urllib.parse.urlsplit(case.get('page_url') or c.get('page_url') or '')
    return json.dumps([c['category'],c['title'],c['expected'],p.path,c.get('module_name'),case.get('template'),case.get('viewport')],sort_keys=True)
def compare(run):
    key=context_key(run);baseline=None
    if key:
        for path in sorted(run.path.parent.glob('*/regression.json'),key=lambda p:p.stat().st_mtime_ns,reverse=True):
            if path.parent==run.path:continue
            try:d=json.loads(path.read_text(encoding='utf-8'))
            except (OSError,ValueError):continue
            if d.get('context')==key:baseline=d;break
    prior=baseline.get('checks',{}) if baseline else {};current={};counts={}
    for c in list(run.checks):
        if not str(c.get('confidence','')).startswith('Confirmed') or c['status'] not in ('Passed','Failed'):continue
        ck=check_key(c);old=prior.get(ck)
        label=('Regressed' if old=='Passed' else 'Existing issue' if old=='Failed' else 'New issue') if c['status']=='Failed' else ('Fixed in this check' if old=='Failed' else 'Passed')
        if not baseline:label='No comparable baseline'
        run.update_check(c['id'],regression_status=label)
        # Multiple samples with a failure cannot become a passed baseline.
        current[ck]='Failed' if c['status']=='Failed' or current.get(ck)=='Failed' else 'Passed'
        counts[label]=counts.get(label,0)+1
    result={'context':key,'baseline_run':baseline.get('run_id') if baseline else None,'run_id':run.id,'status':'Compared' if baseline else 'No comparable baseline; authenticated role must be established for comparison','counts':counts,'checks':current}
    atomic_json(run.path/'regression.json',result);run.discovery['regression']={k:v for k,v in result.items() if k not in ('context','checks')};run.event('regression',result=run.discovery['regression'])
