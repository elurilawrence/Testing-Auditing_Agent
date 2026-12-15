import asyncio, os, queue
from test_core import local_data,browser_options
import pytest
from browser import BrowserAudit
from functional_reads import ReadChecks,numeric_order
from navigation import Explorer,Task
from model import Run
from defects import confirmed_issues

def test_numeric_oracle():
    assert numeric_order([['2'],['1']],0,'ascending') is False
    assert numeric_order([['2'],['1']],0,'descending') is True
    assert numeric_order([['2,000'],['10']],0,'ascending') is None
    assert numeric_order([['2'],['2']],0,'ascending') is None

HTML='''<main><h1>Records</h1><input aria-label="Search records" type="search"><select aria-label="Filter status"><option value="">All statuses</option><option>Active</option><option>Inactive</option></select><table><thead><tr><th aria-sort="none"><button type="button">ID</button></th><th>Status</th></tr></thead><tbody></tbody></table><button type="button" aria-label="Previous page">Previous</button><span aria-current="page">1</span><button type="button" aria-label="Next page">Next</button><input required type="email" name="contact"><input required type="checkbox" name="consent"><textarea required name="remarks"></textarea></main>
<script>
const data=[[3,'Active'],[1,'Inactive'],[2,'Active'],[4,'Inactive']];let page=1,dir='none';const input=document.querySelector('[type=search]'),filter=document.querySelector('select'),th=document.querySelector('th'),prev=document.querySelector('[aria-label="Previous page"]'),next=document.querySelector('[aria-label="Next page"]');
function draw(){let rows=data.filter(r=>r.join(' ').toLowerCase().includes(input.value.toLowerCase())&&(!filter.value||r[1]===filter.value));if(!BROKEN&&dir!=='none')rows.sort((a,b)=>dir==='ascending'?a[0]-b[0]:b[0]-a[0]);document.querySelector('tbody').innerHTML=rows.slice((page-1)*2,page*2).map(r=>'<tr><td>'+r[0]+'</td><td>'+r[1]+'</td></tr>').join('');prev.disabled=page===1;next.disabled=page*2>=rows.length;document.querySelector('[aria-current=page]').textContent=page;}
input.oninput=filter.onchange=()=>{page=1;draw()};next.onclick=()=>{page++;draw()};prev.onclick=()=>{page--;draw()};th.querySelector('button').onclick=()=>{dir=dir==='none'?'ascending':dir==='ascending'?'descending':'none';th.setAttribute('aria-sort',dir);draw()};draw();
</script>'''

@pytest.mark.integration
@pytest.mark.parametrize('broken',[False,True])
def test_read_controls_real_browser(local_data,browser_options,broken):
    async def run():
        from playwright.async_api import async_playwright
        r=Run({'url':'http://fixture.invalid/'});a=BrowserAudit(r,queue.Queue());e=Explorer(a)
        async with async_playwright() as pw:
            b=await pw.chromium.launch(executable_path=os.environ['AUDITPILOT_CHROMIUM'],headless=True,args=browser_options['extra_browser_args'])
            context=await b.new_context();page=await context.new_page()
            # In-memory fixture: no network or target-server access is needed.
            await page.set_content(HTML.replace('BROKEN',str(broken).lower()))
            probe=ReadChecks(e,page,Task('fixture',page.url,'Records'))
            # Only the fixture bypasses the HTTP-origin precondition; the production code is unchanged.
            probe.allowed=lambda: not r.cancel.is_set() and page.url=='about:blank'
            await probe.execute()
            await a.constraints(page)
            checks={c['title']:c['status'] for c in r.checks}
            assert checks['Search — no matching records']=='Passed'
            assert checks['Search — clear query']=='Passed'
            assert checks['Filter response']=='Passed'
            assert checks['Pagination — next page']=='Passed'
            assert checks['Pagination — previous page']=='Passed'
            assert checks['Sort order — ID']==('Failed' if broken else 'Passed')
            assert checks['Field required rule: consent']=='Passed'
            assert checks['Field required rule: remarks']=='Passed'
            assert await page.locator('input[type=search]').input_value()==''
            assert await page.locator('select').input_value()==''
            assert await page.locator('th[aria-sort]').get_attribute('aria-sort')=='none'
            assert await page.locator('[aria-current=page]').inner_text()=='1'
            assert len(confirmed_issues(r.checks))==int(broken)
            await b.close()
    asyncio.run(run())
