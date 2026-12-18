"""Inventory real visible controls; exercise bounded native validation in isolated sessions only."""
import re,time
from audit_scope import permits
from casebook import Case
from policy import navigation_allowed
from model import safe_url,atomic_json
from single_pass import route_key

DISCOVER=r'''() => {
 const visible=e=>!!e.getClientRects().length&&getComputedStyle(e).visibility!=='hidden';
 const label=e=>(e.labels?.[0]?.innerText||e.getAttribute('aria-label')||e.getAttribute('placeholder')||e.innerText||e.getAttribute('title')||e.name||e.id||'').trim().slice(0,120);
 const path=e=>{const p=[];for(let x=e;x&&x!==document.body;x=x.parentElement){const a=[...x.parentElement.children].filter(y=>y.tagName===x.tagName);p.unshift(x.tagName.toLowerCase()+':nth-of-type('+(a.indexOf(x)+1)+')')}return 'body > '+p.join(' > ')};
 const scope=[...document.querySelectorAll('[role=tabpanel]')].find(visible)||document.querySelector('main,[role=main],.main-content,.page-content')||document.body;
 return [...scope.querySelectorAll('input:not([type=hidden]),select,textarea,button,a[href],[role=combobox],[role=button],[role=checkbox],[role=radio]')].filter(visible).slice(0,250).map(e=>({label:label(e),selector:path(e),kind:e.tagName==='A'?'link':(e.type||e.getAttribute('role')||e.tagName).toLowerCase(),tag:e.tagName,disabled:!!e.disabled||e.getAttribute('aria-disabled')==='true',readonly:!!e.readOnly,empty:!e.value,required:!!e.required,pattern:!!e.pattern,min:e.getAttribute('min'),max:e.getAttribute('max'),inForm:!!e.closest('form,[role=dialog]'),href:e.tagName==='A'?e.href:''}));
}'''
SENSITIVE=re.compile(r'password|otp|token|secret|captcha|aadhar|aadhaar|pin|login|sign.?in|payment|card|account|credential',re.I)

async def discover(explorer,page,task):
    run=explorer.run;audit=explorer.audit;url=page.url
    if not navigation_allowed(url,audit.root):return
    items=await page.evaluate(DISCOVER);inventory=run.discovery.setdefault('functional_inventory',[])
    for i in items:
        # Do not store selectors, values, or raw link destinations; this is a coverage inventory, not an execution result.
        inventory.append({'page':safe_url(url),'control':i['label'] or 'Unlabelled control','type':i['kind'],'status':'Discovered','reason':'See executed checks for verified actions; inventory does not assert coverage.'})
    atomic_json(run.path/'functional-inventory.json',inventory)
    if not permits(run.active_policy,audit.root,'functional-controls'):return
    deadline=time.monotonic()+20
    for field in items:
        if run.cancel.is_set() or time.monotonic()>deadline or route_key(page.url)!=route_key(url):
            task.reason='Field validation coverage budget reached or page state changed.';break
        if field['disabled'] or field['readonly'] or not field['empty'] or SENSITIVE.search(field['label']) or not field['inForm']:continue
        kind=field['kind'];label=field['label']
        if not label or kind not in ('email','tel','text','number','url','textarea'):continue
        candidates=[]
        if field['required']:candidates.append(('', 'valueMissing','Required field must reject an empty value.'))
        if kind=='email':candidates.append(('invalid-email','typeMismatch','Invalid email format is rejected.'))
        if kind=='url':candidates.append(('not-a-url','typeMismatch','Invalid URL format is rejected.'))
        if kind=='number':
            for bound,prop,offset in [('min','rangeUnderflow',-1),('max','rangeOverflow',1)]:
                try:
                    if field[bound] is not None:candidates.append((str(float(field[bound])+offset),prop,'Declared numeric '+bound+' constraint rejects an out-of-range value.'))
                except (TypeError,ValueError):pass
        # A telephone type alone does not declare country/length/format. Probe only an actual pattern.
        if field['pattern']:candidates.append(('!','patternMismatch','The declared input pattern rejects an invalid value.'))
        if not candidates:continue
        loc=page.locator(field['selector']);n=audit.blocked_requests_count
        try:
            if await loc.count()!=1 or await loc.input_value()!='':continue
            for value,prop,expected in candidates:
                if run.cancel.is_set() or time.monotonic()>deadline or route_key(page.url)!=route_key(url):break
                case=Case(run,label+' - '+expected,url,inputs={label:value},template='native live validation')
                try:
                    # Pattern probe must first be proved invalid by the declared pattern on a detached clone.
                    if prop=='patternMismatch' and not await loc.evaluate('(e,v)=>{const f=e.cloneNode(true);f.value=v;return f.validity.patternMismatch}',value):
                        case.check('Validation / UI',case.data['scenario'],expected,'Probe is not outside this field pattern.','Needs Review');continue
                    await loc.fill(value,timeout=3000);await loc.press('Tab',timeout=3000)
                    await explorer.ready(page)
                    state=await loc.evaluate('(e,p)=>({invalid:e.validity?.[p]===true,accepted:e.value,valid:e.validity?.valid})',prop)
                    status='Blocked' if audit.blocked_requests_count>n else 'Passed' if state['invalid'] or (value and state['accepted']!=value and kind!='number') else 'Needs Review'
                    actual='Native validation rejected the synthetic input.' if status=='Passed' else 'A dependent request was held back.' if status=='Blocked' else 'Live field did not establish the declared rejection; explicit submission test required.'
                    case.step('Enter synthetic value and leave field',label,value,expected,actual,status)
                    case.check('Validation / UI',case.data['scenario'],expected,actual,status,layer='Frontend')
                except Exception:case.check('Validation / UI',case.data['scenario'],expected,'Live field probe could not finish.','Blocked')
                finally:
                    if route_key(page.url)==route_key(url) and await loc.count()==1 and await loc.is_visible() and await loc.is_enabled():await loc.fill('',timeout=3000)
        except Exception:continue
