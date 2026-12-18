"""Developer-facing projection of verified functional failures only. Raw evidence remains internal."""
import re, html
from urllib.parse import urlsplit
from model import redact

HEADERS=('Sl. No.','Error','Route / Page','Executed Test Case')
EXCLUDED=re.compile(r'colour contrast|color contrast|contrast ratio|aria-|accessible name|font size|font family|padding|spacing|layout overflow|keyboard access|missing label|overlap|broken rendered image',re.I)

def plain(value):
    if not isinstance(value,(str,int,float,bool)):return ''
    s=html.unescape(str(redact(str(value))))
    s=re.sub(r'<[^>]*>',' ',s)
    s=re.sub(r'```[\s\S]*?```',' ',s)
    s=re.sub(r'\b(?:Traceback|Stack trace|Response body|Raw response)\b[\s\S]*','',s,flags=re.I)
    s=re.sub(r'\{[^{}]*\}|\[["\'][^\]]*\]','[details omitted]',s)
    s=re.sub(r'(?i)\b(?:password|otp|token|secret|authorization|cookie|api[_ -]?key)\s*[:=]\s*\S+','[sensitive value omitted]',s)
    s=re.sub(r'\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b',lambda m:m.group() if m.group().endswith('@example.invalid') else '[email masked]',s)
    s=re.sub(r'(?<!\w)\d{10,}(?!\w)',lambda m:'*'*(len(m.group())-4)+m.group()[-4:],s)
    return re.sub(r'[\s\x00-\x1f]+',' ',s).strip()[:1800]

def route(value):
    try:
        p=urlsplit(str(value));path=p.path or '/'
        if p.scheme in ('http','https') or str(value).startswith('/'):
            return plain(path+('#'+p.fragment.split('?')[0] if p.fragment.startswith(('/','!/')) else ''))
    except ValueError:pass
    return plain(value)

def input_text(value):
    if isinstance(value,dict):
        return '; '.join(plain(k)+': '+input_text(v) for k,v in value.items() if not re.search(r'password|otp|secret|token|cookie|credential|authorization|api.?key',str(k),re.I))
    if isinstance(value,list):return ', '.join(input_text(v) for v in value)
    return '(empty)' if value=='' else plain(value)

def case_text(c):
    case=c.get('test_case') or {}; parts=[]
    ident=plain(case.get('id') or c.get('id'));scenario=plain(case.get('scenario') or c.get('title'))
    reference=plain(case.get('template',''))
    if re.fullmatch(r'(?:TC|TEST|QA)[-_][A-Za-z0-9_-]+',reference,re.I) and reference!=ident:ident+=' ('+reference+')'
    parts.append(ident+': '+scenario)
    inputs=input_text(case.get('inputs',{}))
    if inputs:parts.append('Inputs: '+inputs)
    # Only recorded executed steps; never use unexecuted document prose as evidence.
    for step in case.get('steps',[]):
        if not isinstance(step,dict) or step.get('status') not in ('Passed','Failed','Needs Review'):continue
        action=plain(step.get('action',''))
        if action.startswith(('Capture failed state','Observe ')):continue
        target=plain(step.get('target',''));api=step.get('api') or {}
        if api and api.get('path'):target=plain(api.get('method',''))+' '+route(api['path'])
        elif target.startswith(('http://','https://')):target=route(target)
        line=action+(' - '+target if target else '')
        if 'input' in step:line+='; input: '+input_text(step['input'])
        if action.startswith('assert ') and step.get('expected'):line+='; expected: '+plain(step['expected'])
        if action:parts.append(line)
    if len(parts)==1 or (len(parts)==2 and inputs):
        if c.get('steps_to_reproduce'):parts.append('Recorded action: '+plain(c['steps_to_reproduce']))
        else:parts.append('Observed '+scenario+' during the recorded check; detailed actions were not captured.')
    parts.append('Expected: '+plain(c.get('expected','')))
    return '\n'.join(parts)

def functional_rows(checks):
    groups={}
    for c in checks:
        if c.get('status')!='Failed' or c.get('execution_failure') or not str(c.get('confidence','')).startswith('Confirmed'):continue
        # Older releases treated an unobserved download as a confirmed bug.
        # Without a verified endpoint response or file, the cause is inconclusive.
        if c.get('category')=='Functional / Download' and c.get('actual')=='File did not download.':continue
        cat=str(c.get('category','')); title=plain(c.get('title',''));actual=plain(c.get('actual',''));expected=plain(c.get('expected',''))
        if not title or not actual or not expected or actual==expected or EXCLUDED.search(title):continue
        if not (cat.startswith(('Functional','Validation','API','Navigation','Authentication')) or (cat=='Runtime' and title=='Server error response' and c.get('page_url')==c.get('module'))):continue
        if cat.startswith(('API / Coverage','Validation')) and not cat.startswith('Validation / UI'):continue
        if cat.startswith('Validation / UI') and not (c.get('test_case') or {}).get('steps'):continue
        if not c.get('evidence') and not (c.get('test_case') or {}).get('steps') and not c.get('steps_to_reproduce'):continue
        if 'HTTP 404' in actual and cat.startswith('API') and 'document' not in cat.lower() and 'workflow' not in title.lower():continue
        # Only observed requests or explicitly executed functional assertions; no generated security/fuzz findings.
        if cat.startswith(('API / Generated','API / Fuzz','API / Schema')):continue
        page=route(c.get('page_url') or (c.get('test_case') or {}).get('page_url') or c.get('module',''))
        endpoint=route(c.get('module',''))
        if cat.startswith('API') and endpoint.startswith('/') and endpoint!=page:page+='\nAPI: '+endpoint
        apis=[route(s.get('api',{}).get('path','')) for s in (c.get('test_case') or {}).get('steps',[]) if s.get('status')=='Failed' and s.get('api',{}).get('path')]
        if apis and apis[-1]!=page and apis[-1] not in page.split('\n'):page+='\nAPI: '+apis[-1]
        error=title if actual.casefold() in title.casefold() else title+'. '+actual
        key=(c.get('issue_key') or (title.casefold(),actual.casefold()),page)
        text=case_text(c)
        if key in groups:
            if text not in groups[key]['cases']:groups[key]['cases'].append(text)
        else:groups[key]={'error':error,'route':page or 'Not recorded','cases':[text]}
    return [[str(i),r['error'],r['route'],'\n\n'.join(r['cases'])] for i,r in enumerate(groups.values(),1)]
