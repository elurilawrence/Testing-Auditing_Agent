"""Bounded read-only browser exercises. No arbitrary submit, CRUD, or business oracle.

Only unambiguous single-table or repeated card collections and clearly labeled controls are exercised.
Rows are used transiently, never serialized. Unchanged content alone is not a defect.
"""
from __future__ import annotations
import re, time, uuid
from decimal import Decimal
from model import safe_url
from policy import navigation_allowed
from single_pass import route_key

DISCOVER = r'''() => {
 const vis=e=>!!(e.getClientRects().length&&getComputedStyle(e).visibility!=='hidden');
 const scope=[...document.querySelectorAll('[role=tabpanel]')].find(vis)||document.querySelector('main,[role=main],.main-content,.page-content')||document.body;
 const tables=[...scope.querySelectorAll('table')].filter(vis);if(tables.length>1)return null;
 const table=tables[0]||null;
 const cardItem=e=>vis(e)&&!!e.querySelector('h2,h3,h4,[role=heading]')&&!!e.querySelector('a[href],button,[role=button]');
 const groups=table?[]:[...scope.querySelectorAll('[role=list],section,div,ul')].filter(e=>vis(e)&&[...e.children].filter(cardItem).length>=2&&[...e.children].filter(cardItem).length===[...e.children].filter(vis).length).slice(0,10);
 // Only a single recognizable repeated card collection; no guess among competing lists.
 if(!table&&groups.length!==1)return null;const collection=table||groups[0];
 const label=e=>(e.getAttribute('aria-label')||e.getAttribute('placeholder')||e.getAttribute('title')||e.labels?.[0]?.innerText||e.getAttribute('name')||e.parentElement?.querySelector('label')?.innerText||e.innerText||'').trim();
 const safe=e=>vis(e)&&!e.disabled&&e.getAttribute('aria-disabled')!=='true'&&!e.closest('form,[role=dialog],header,nav,[role=navigation]');
 const path=e=>{const p=[];for(let x=e;x&&x!==document.body;x=x.parentElement){const a=[...x.parentElement.children].filter(y=>y.tagName===x.tagName);p.unshift(x.tagName.toLowerCase()+':nth-of-type('+(a.indexOf(x)+1)+')')}return 'body > '+p.join(' > ')};
 const search=[...scope.querySelectorAll('input[type=search],input[type=text],input:not([type])')].filter(e=>safe(e)&&!e.readOnly&&(/\b(search|filter)\b/i.test(label(e))||e.type==='search')&&!e.value);
 const buttons=[...scope.querySelectorAll('button[type=button],button:not([type]),[role=button]:not(a)')].filter(e=>vis(e)&&!e.closest('form,[role=dialog],header,nav,[role=navigation]'));
 const matching=rx=>buttons.filter(e=>rx.test(label(e)));
 const one=a=>a.length===1?path(a[0]):null;
 const sort=table?[...table.querySelectorAll('thead th[aria-sort]')].filter(e=>vis(e)&&['ascending','descending','none'].includes(e.getAttribute('aria-sort'))).map(e=>{const b=[...e.querySelectorAll('button')].filter(safe);return b.length===1?{selector:path(e),button:path(b[0]),index:e.cellIndex,label:label(e).slice(0,80)}:null}).filter(Boolean):[];
 const filters=[...scope.querySelectorAll('select')].filter(e=>safe(e)&&!e.multiple&&/\b(filter|status|category|type|sector|range|district|mandal)\b/i.test(label(e)+' '+(e.options[e.selectedIndex]?.text||''))&&e.options.length>1&&/^(?:all(?:\s+.*)?|any|select.*|)$/i.test(e.options[e.selectedIndex]?.text.trim()||''));
 return {table:path(collection),cards:!table,search:one(search),searchButton:one(matching(/^search$/i).filter(safe)),next:one(matching(/^(?:next|next page|go to next page|go to the next page)$/i)),previous:one(matching(/^(?:previous|prev|previous page|go to previous page|go to the previous page)$/i)),first:one(matching(/^(?:first|first page|go to (?:the )?first page)$/i)),last:one(matching(/^(?:last|last page|go to (?:the )?last page)$/i)),size:one([...scope.querySelectorAll('select')].filter(e=>safe(e)&&/rows per page|page size|records per page|items per page/i.test(label(e))&&[...e.options].every(o=>/^\d+$/.test(o.value)))),sort:sort.slice(0,2),filter:one(filters),filters:filters.slice(0,4).map(path)};
}'''
SNAPSHOT = r'''arg => {const selector=typeof arg==='string'?arg:arg.selector;const t=document.querySelector(selector);if(!t)return null;
 const rows=arg.cards?[...t.children].filter(e=>e.getClientRects().length&&e.querySelector('h2,h3,h4,[role=heading]')&&e.querySelector('a[href],button,[role=button]')).map(e=>[e.innerText.trim()]):[...t.querySelectorAll('tbody tr')].filter(e=>e.getClientRects().length).map(r=>[...r.cells].map(c=>c.innerText.trim()));
 const scope=document.querySelector('main,[role=main],.main-content,.page-content')||document.body;
 const current=[...scope.querySelectorAll('[aria-current=page]')].filter(e=>e.getClientRects().length);
 if(arg.cards&&!rows.length&&!/\b(?:no (?:matching )?(?:projects|records|results|items|data)(?: found| available)?|nothing found|0 results)\b/i.test(scope.innerText||''))return null;
 return {rows:rows.slice(0,200),count:rows.length,empty:rows.length===0||(rows.length===1&&rows[0].length===1&&/^(?:no (?:matching )?(?:data|records|results|items)(?: found| available)?|nothing found|no entries|0 results)[.!]?$/i.test(rows[0][0])),page:current.length===1?(current[0].getAttribute('aria-label')||current[0].innerText).trim():''};}'''

def numeric_order(rows,index,direction):
    """Only strict numeric cells; never assume locale or mixed-string collation."""
    vals=[]
    for r in rows:
        if index>=len(r) or not re.fullmatch(r'[+-]?\d+(?:\.\d+)?',r[index]):return None
        vals.append(Decimal(r[index]))
    if len(set(vals))<2:return None
    return vals==sorted(vals,reverse=direction=='descending')

class ReadChecks:
    def __init__(self,explorer,page,task):
        self.explorer=explorer;self.audit=explorer.audit;self.run=explorer.run;self.page=page;self.task=task
        self.url=page.url;self.deadline=min(explorer.started+explorer.time_limit,time.monotonic()+55)
    def allowed(self):return not self.run.cancel.is_set() and time.monotonic()<self.deadline and route_key(self.page.url)==route_key(self.url) and navigation_allowed(self.url,self.audit.root)
    async def snap(self,d):
        if not self.allowed():raise ValueError('Page changed, scan cancelled or interaction budget reached.')
        return await self.page.evaluate(SNAPSHOT,{'selector':d['table'],'cards':d.get('cards',False)})
    async def settle(self,d=None,before=None):
        # Keep the debounce allowance for text input and confirmation probes.
        # A synchronous table update can start the stability check immediately.
        if d is None or not before or await self.snap(d)==before:
            await self.page.wait_for_timeout(500)
        await self.explorer.ready(self.page)
    def mark(self,title,expected,actual,status,steps='',evidence=None):
        self.run.add('Functional / Read controls',safe_url(self.url),title,expected,actual,status,severity='Medium' if status=='Failed' else 'Informational',confidence='Confirmed' if status in ('Failed','Passed') else 'Observation',page_url=safe_url(self.url),steps_to_reproduce=steps,evidence=evidence or [])
    def block_count(self):return self.audit.blocked_requests_count
    def blocked(self,n):return self.block_count()>n
    async def enabled(self,selector):
        if not selector:return False
        loc=self.page.locator(selector)
        return await loc.count()==1 and await loc.is_visible() and await loc.is_enabled() and await loc.get_attribute('aria-disabled')!='true'
    async def search(self,d):
        if not await self.enabled(d['search']):return
        before=await self.snap(d)
        if not before or before['empty']:return
        loc=self.page.locator(d['search']);token='AuditPilotNoMatch'+uuid.uuid4().hex[:12];n=self.block_count()
        after=None;restored=False
        try:
            await loc.fill(token,timeout=3000)
            if await self.enabled(d['searchButton']):await self.page.locator(d['searchButton']).click(timeout=3000)
            await self.settle();after=await self.snap(d)
            if self.blocked(n):status='Blocked';actual='A request was held back; search result cannot be verified.'
            elif after and after['empty']:status='Passed';actual='A unique no-match query displayed an empty result.'
            else:status='Needs Review';actual='The query did not produce a recognizable empty result. Search scope, debounce or matching rules need verification.'
            self.mark('Search — no matching records','A unique no-match query produces no matching rows',actual,status,'Enter '+token+' in Search; inspect the result list.')
        finally:
            if self.allowed() and await self.enabled(d['search']):
                await loc.fill('',timeout=3000)
                if await self.enabled(d['searchButton']):await self.page.locator(d['searchButton']).click(timeout=3000)
                await self.settle();restored=bool(await self.snap(d))
        if restored and not self.blocked(n):
            current=await self.snap(d)
            self.mark('Search — clear query','Clearing the search restores an unfiltered list','Visible row data returned to its original state.' if current==before else 'The search was cleared; original result data could not be matched.','Passed' if current==before else 'Needs Review')
    async def filter(self,d):
        if not await self.enabled(d['filter']):return
        loc=self.page.locator(d['filter']);before=await self.snap(d);n=self.block_count()
        initial=await loc.input_value();options=await loc.evaluate('e=>[...e.options].filter(o=>!o.disabled&&o.value&&o.value!==e.value).map(o=>o.value)')
        if not options or not before or before['empty']:return
        try:
            await loc.select_option(value=options[0],timeout=3000);await self.settle(d,before);after=await self.snap(d)
            if self.blocked(n):status='Blocked';actual='A request was held back during filtering.'
            elif after is not None and after!=before:status='Passed';actual='Choosing a filter changed the displayed table. Exact business filtering rules remain unverified.'
            else:status='Needs Review';actual='No table change was observed. All records may legitimately share this filter value.'
            self.mark('Filter response','Selecting an available filter updates the list when matching records differ',actual,status,'Select the available filter option and inspect the refreshed table.')
        finally:
            if self.allowed() and await self.enabled(d['filter']):await loc.select_option(value=initial,timeout=3000);await self.settle()
    async def sort(self,d,item):
        if not await self.enabled(item['button']):return
        th=self.page.locator(item['selector']);initial=await th.get_attribute('aria-sort');n=self.block_count()
        try:
            await self.page.locator(item['button']).click(timeout=3000);await self.settle();after=await self.snap(d);direction=await th.get_attribute('aria-sort')
            result=numeric_order(after['rows'],item['index'],direction) if after and direction in ('ascending','descending') and after['count']<=200 else None
            if self.blocked(n):status='Blocked';actual='A request was held back during sorting.'
            elif result is False and direction!=initial:
                # Confirm again after settling; no failure based on a transient state.
                await self.settle();second=await self.snap(d)
                confirmed=bool(second and second==after and await th.get_attribute('aria-sort')==direction and not self.blocked(n))
                status='Failed' if confirmed else 'Needs Review';actual='Numeric rows contradict the declared '+direction+' sort order.' if confirmed else 'Sorting was still changing; final order was not established.'
            elif result is True and direction!=initial:status='Passed';actual='Visible numeric values follow the declared '+direction+' order.'
            else:status='Needs Review';actual='A reliable numeric sort assertion could not be made for the visible values or declared sort direction.'
            evidence=[]
            if status=='Failed':
                shot=await self.audit.screenshot(self.page,'sort-'+self.task.key+'-'+str(item['index']));evidence=[shot] if shot else []
            self.mark('Sort order — '+item['label'],'Visible numeric rows follow the selected ascending or descending order',actual,status,'Open the module. Click the '+item['label']+' sort control. Compare the visible numeric values with the displayed sort direction.',evidence)
        finally:
            # Return to the original declared direction, within at most two additional clicks.
            for _ in range(2):
                if not self.allowed() or await th.get_attribute('aria-sort')==initial or not await self.enabled(item['button']):break
                await self.page.locator(item['button']).click(timeout=3000);await self.settle()
    async def pagination(self,d):
        from casebook import Case
        for name in ('next','previous','last','first'):
            if not self.allowed() or not await self.enabled(d.get(name)):continue
            before=await self.snap(d);n=self.block_count()
            if not before or before['empty']:continue
            case=Case(self.run,'Pagination — '+name+' page',self.url,template='pagination|'+name,inputs={'starting page':before['page'] or 'Unknown'})
            await self.page.locator(d[name]).click(timeout=3000);await self.settle(d,before);after=await self.snap(d)
            status='Needs Review';actual='Page movement could not be confirmed.'
            if self.blocked(n):status='Blocked';actual='A request was held back during pagination.'
            elif after and before['page'].isdigit() and after['page'].isdigit():
                old,new=int(before['page']),int(after['page'])
                expected={'next':old+1,'previous':old-1,'first':1}.get(name)
                if expected is not None and new!=expected:
                    await self.settle();confirmed=await self.snap(d)==after and not self.blocked(n)
                    status='Failed' if confirmed else 'Needs Review';actual=f'Clicked {name}; page indicator stayed at or moved to {new}, expected {expected}.'
                elif expected is not None and new==expected:
                    if before['rows']==after['rows'] and name in ('next','previous') and before['rows']:
                        status='Needs Review';actual='Page number changed but visible records are identical; record identity needs verification.'
                    else:status='Passed';actual=f'Page indicator changed to {new}.'
                elif name=='last' and new>old and not await self.enabled(d.get('next')):status='Passed';actual='Last page reached; Next is disabled.'
            elif after and after['rows']!=before['rows']:status='Passed';actual='Visible records changed.'
            expectation='The '+name+' page opens and displays the corresponding records.'
            case.step('Click '+name+' page',expected=expectation,actual=actual,status=status)
            case.check('Functional / Read controls','Pagination — '+name+' page',expectation,actual,status,layer='Frontend')
        if not self.allowed() or not await self.enabled(d.get('size')):return
        loc=self.page.locator(d['size']);initial=await loc.input_value();options=await loc.evaluate('e=>[...e.options].filter(o=>!o.disabled&&o.value!==e.value).map(o=>o.value)')
        if not options:return
        before=await self.snap(d);n=self.block_count();size=options[0]
        case=Case(self.run,'Pagination — page size',self.url,inputs={'page size':size})
        try:
            await loc.select_option(size,timeout=3000);await self.settle(d,before);after=await self.snap(d)
            expected='Visible row count does not exceed the selected page size.'
            status='Blocked' if self.blocked(n) else 'Needs Review' if not after else 'Failed' if after['count']>int(size) and not after['empty'] else 'Passed'
            actual='Request held back.' if status=='Blocked' else 'Table not available.' if not after else f'Selected {size} records per page; {after["count"]} visible rows.'
            case.step('Change records per page',value=size,expected=expected,actual=actual,status=status);case.check('Functional / Read controls','Pagination — page size',expected,actual,status,layer='Frontend')
        finally:
            if self.allowed() and await self.enabled(d.get('size')):await loc.select_option(initial,timeout=3000);await self.settle()
    async def execute(self):
        if not self.allowed():return
        d=await self.page.evaluate(DISCOVER)
        if not d:return
        attempted=set()
        for generation in range(2):
            # Only newly available controls on the same collection may run again.
            jobs=[]
            if d.get('search'):
                jobs.append(('Search',d['search'],lambda:self.search(d)))
            for selector in d.get('filters') or [d.get('filter')]:
                if selector and selector!=d.get('size'):
                    jobs.append(('Filter',selector,lambda s=selector:self.filter({**d,'filter':s})))
            keys=('next','previous','last','first','size')
            if any(d.get(k) for k in keys):
                jobs.append(('Pagination','pager',lambda:self.pagination(d)))
            for item in d.get('sort',[]):
                jobs.append(('Sort',item['button'],lambda i=item:self.sort(d,i)))
            for title,selector,fn in jobs:
                if not self.allowed():
                    self.task.reason='Read-control coverage budget reached or page state changed.'
                    return
                identity=(title,selector)
                if identity in attempted:continue
                attempted.add(identity)
                try:
                    await fn()
                except Exception as e:
                    self.task.reason=title+' exercise incomplete.'
                    self.mark(title+' exercise incomplete','Read control can be exercised safely','Interaction could not be completed ('+type(e).__name__+').','Blocked')
                    if not self.allowed():return
            if generation or not jobs or not self.allowed():return
            updated=await self.page.evaluate(DISCOVER)
            if not updated or updated==d or updated['table']!=d['table']:return
            d=updated
