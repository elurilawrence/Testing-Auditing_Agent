"""Single, conservative developer issue projection. Raw execution is never altered."""
import re
from model import redact
RANK={'Critical':0,'High':1,'Medium':2,'Low':3,'Informational':4}
COLUMNS=['sno','module','title','steps_to_reproduce','actual','expected','severity','evidence']
HEADERS=['S.No.','Module / Page','Issue','Steps to Reproduce','Actual Result','Expected Result','Severity','Evidence']
TITLES={'Unhandled JavaScript exception':'JavaScript error in the page','Server error response':'Server returned an error','Broken rendered image':'Image did not load','Buttons must have discernible text':'Buttons have no accessible name','Elements must meet minimum color contrast ratio thresholds':'Text contrast is too low','Scrollable region must have keyboard access':'Scrollable area cannot be reached by keyboard','Select element must have an accessible name':'Dropdown has no accessible name'}

def confirmed_issues(checks):
    groups={}
    for c in checks:
        if c.get('status')!='Failed' or not str(c.get('confidence','')).startswith('Confirmed'):continue
        if c.get('category','').split(' / ')[0] in {'AI','Browser','Execution','Reporting','Discovery','Document analysis','Coverage'}:continue
        actual=str(c.get('actual','')).strip(); expected=str(c.get('expected','')).strip();title=str(c.get('title','')).strip()
        if not actual or not expected or not title or actual==expected:continue
        if 'candidates observed' in actual and 'Aadhaar' in actual:continue
        if actual.startswith(('Browser console error observed','Console error: ERROR HttpErrorResponse','Console error: ERROR ChunkLoadError')):continue
        severity=c.get('severity','Low')
        if severity not in RANK or severity=='Informational':continue
        module=c.get('module',''); name=c.get('module_name','');page=c.get('page_url','')
        location=' · '.join(dict.fromkeys(x for x in (name,page,module) if x and x!='Browser')) or module
        # Keep distinct affected controls/actual messages; ignore exact duplicate observations only.
        key=(location,title,re.sub(r'\s+',' ',actual))
        if key in groups:
            item=groups[key];item['evidence']=list(dict.fromkeys(item['evidence']+list(c.get('evidence',[]))+[c['id']]))
            if RANK[severity]<RANK[item['severity']]:item['severity']=severity
            continue
        steps=c.get('steps_to_reproduce') or ('Open '+(page or module)+'. Repeat the recorded check: '+title+'.')
        if name and not c.get('steps_to_reproduce'):steps='Open '+(page or module)+'. Navigate to '+name+'. Repeat the recorded check: '+title+'.'
        groups[key]={'id':c['id'],'module':location,'title':TITLES.get(title,title),'steps_to_reproduce':steps,'actual':actual,'expected':expected,'severity':severity,'evidence':list(dict.fromkeys(list(c.get('evidence',[]))+['Recorded check '+c['id']])),'category':c.get('category',''),'status':'Failed'}
    rows=sorted(groups.values(),key=lambda c:(RANK[c['severity']],c['module'].casefold(),c['title']))
    for i,c in enumerate(rows,1):c['sno']=i
    return redact(rows)

def values(row):return [str(row[k]) if k!='evidence' else '\n'.join(row[k]) for k in COLUMNS]
