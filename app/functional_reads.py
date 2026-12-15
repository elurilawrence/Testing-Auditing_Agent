"""Bounded read-only browser exercises. No arbitrary submit, CRUD, or business oracle.

Only unambiguous single-table screens and clearly labeled controls are exercised.
Rows are used transiently, never serialized. Unchanged content alone is not a defect.
"""
from __future__ import annotations
import re, time, uuid
from decimal import Decimal
from model import safe_url
from policy import navigation_allowed

DISCOVER = r'''() => {
 const vis=e=>!!(e.getClientRects().length&&getComputedStyle(e).visibility!=='hidden');
 const scope=document.querySelector('main,[role=main],.main-content,.page-content')||document.body;
 const tables=[...scope.querySelectorAll('table')].filter(vis);if(tables.length!==1)return null;
 const table=tables[0];
 const label=e=>(e.getAttribute('aria-label')||e.getAttribute('placeholder')||e.getAttribute('title')||e.labels?.[0]?.innerText||e.innerText||'').trim();
 const safe=e=>vis(e)&&!e.disabled&&e.getAttribute('aria-disabled')!=='true'&&!e.closest('form,[role=dialog],header,nav,aside');
 const path=e=>{const p=[];for(let x=e;x&&x!==document.body;x=x.parentElement){const a=[...x.parentElement.children].filter(y=>y.tagName===x.tagName);p.unshift(x.tagName.toLowerCase()+':nth-of-type('+(a.indexOf(x)+1)+')')}return 'body > '+p.join(' > ')};
 const search=[...scope.querySelectorAll('input[type=search],input[type=text],input:not([type])')].filter(e=>safe(e)&&!e.readOnly&&(/\b(search|filter)\b/i.test(label(e))||e.type==='search')&&!e.value);
 const buttons=[...scope.querySelectorAll('button[type=button],button:not([type]),[role=button]:not(a)')].filter(e=>vis(e)&&!e.closest('form,[role=dialog],header,nav,aside'));
 const matching=rx=>buttons.filter(e=>rx.test(label(e)));
 const one=a=>a.length===1?path(a[0]):null;
 const sort=[...table.querySelectorAll('thead th[aria-sort]')].filter(e=>vis(e)&&['ascending','descending','none'].includes(e.getAttribute('aria-sort'))).map(e=>{const b=[...e.querySelectorAll('button')].filter(safe);return b.length===1?{selector:path(e),button:path(b[0]),index:e.cellIndex,label:label(e).slice(0,80)}:null}).filter(Boolean);
 const filters=[...scope.querySelectorAll('select')].filter(e=>safe(e)&&!e.multiple&&/\b(filter|status|category|type)\b/i.test(label(e))&&e.options.length>1&&/^(?:all(?:\s+.*)?|any|select.*|)$/i.test(e.options[e.selectedIndex]?.text.trim()||''));
 return {table:path(table),search:one(search),searchButton:one(matching(/^search$/i).filter(safe)),next:one(matching(/^(?:next|next page|go to next page|go to the next page)$/i)),previous:one(matching(/^(?:previous|prev|previous page|go to previous page|go to the previous page)$/i)),sort:sort.slice(0,2),filter:one(filters)};
}'''
SNAPSHOT = r'''selector => {const t=document.querySelector(selector);if(!t)return null;
 const rows=[...t.querySelectorAll('tbody tr')].filter(e=>e.getClientRects().length).map(r=>[...r.cells].map(c=>c.innerText.trim()));
 const scope=document.querySelector('main,[role=main],.main-content,.page-content')||document.body;
 const current=[...scope.querySelectorAll('[aria-current=page]')].filter(e=>e.getClientRects().length);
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
        self.url=page.url;self.deadline=min(explorer.started+explorer.time_limit,time.monotonic()+30)
    def allowed(self):return not self.run.cancel.is_set() and time.monotonic()<self.deadline and self.page.url==self.url and navigation_allowed(self.url,self.audit.root)
    async def snap(self,d):
        if not self.allowed():raise ValueError('Page changed, scan cancelled or interaction budget reached.')
        return await self.page.evaluate(SNAPSHOT,d['table'])
    async def settle(self):
        # Wait for typical debounce plus actual in-flight requests. No fixed result is assumed.
        await self.page.wait_for_timeout(500);await self.explorer.ready(self.page)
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
            await loc.fill(token,timeout=1500)
            if await self.enabled(d['searchButton']):await self.page.locator(d['searchButton']).click(timeout=1500)
            await self.settle();after=await self.snap(d)
            if self.blocked(n):status='Blocked';actual='A request was held back; search result cannot be verified.'
            elif after and after['empty']:status='Passed';actual='A unique no-match query displayed an empty result.'
            else:status='Needs Review';actual='The query did not produce a recognizable empty result. Search scope, debounce or matching rules need verification.'
            self.mark('Search — no matching records','A unique no-match query produces no matching rows',actual,status,'Open the module. Enter a unique nonmatching string in Search. Inspect the result list.')
        finally:
            if self.allowed() and await self.enabled(d['search']):
                await loc.fill('',timeout=1500)
                if await self.enabled(d['searchButton']):await self.page.locator(d['searchButton']).click(timeout=1500)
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
            await loc.select_option(value=options[0],timeout=1500);await self.settle();after=await self.snap(d)
            if self.blocked(n):status='Blocked';actual='A request was held back during filtering.'
            elif after is not None and after!=before:status='Passed';actual='Choosing a filter changed the displayed table. Exact business filtering rules remain unverified.'
            else:status='Needs Review';actual='No table change was observed. All records may legitimately share this filter value.'
            self.mark('Filter response','Selecting an available filter updates the list when matching records differ',actual,status)
        finally:
            if self.allowed() and await self.enabled(d['filter']):await loc.select_option(value=initial,timeout=1500);await self.settle()
    async def sort(self,d,item):
        if not await self.enabled(item['button']):return
        th=self.page.locator(item['selector']);initial=await th.get_attribute('aria-sort');n=self.block_count()
        try:
            await self.page.locator(item['button']).click(timeout=1500);await self.settle();after=await self.snap(d);direction=await th.get_attribute('aria-sort')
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
                await self.page.locator(item['button']).click(timeout=1500);await self.settle()
    async def pagination(self,d):
        if not await self.enabled(d['next']) or not d['previous']:return
        before=await self.snap(d);n=self.block_count()
        if not before or before['empty']:return
        await self.page.locator(d['next']).click(timeout=1500);await self.settle();after=await self.snap(d)
        if self.blocked(n):status='Blocked';actual='A request was held back during page navigation.'
        elif after and after['page'] and before['page'] and after['page']!=before['page']:status='Passed';actual='The active page indicator changed after Next; server data correctness is not established.'
        elif after and after['rows']!=before['rows']:status='Passed';actual='Next changed the visible records; full pagination boundaries remain unverified.'
        else:status='Needs Review';actual='Next did not produce an observable page or row change.'
        self.mark('Pagination — next page','Next advances the list to another page',actual,status)
        if after and after!=before and self.allowed() and await self.enabled(d['previous']):
            await self.page.locator(d['previous']).click(timeout=1500);await self.settle();restored=await self.snap(d)
            self.mark('Pagination — previous page','Previous returns to the initial page','Initial page and rows restored.' if restored==before else 'Initial page and rows could not be matched.','Passed' if restored==before and not self.blocked(n) else 'Blocked' if self.blocked(n) else 'Needs Review')
    async def execute(self):
        if not self.allowed():return
        d=await self.page.evaluate(DISCOVER)
        if not d:return
        for title,fn in [('Search',lambda:self.search(d)),('Filter',lambda:self.filter(d)),('Pagination',lambda:self.pagination(d))]+[('Sort',lambda item=item:self.sort(d,item)) for item in d['sort']]:
            if not self.allowed():break
            try:await fn()
            except Exception as e:
                self.mark(title+' exercise incomplete','Read control can be exercised safely','Interaction could not be completed ('+type(e).__name__+').','Blocked');break
