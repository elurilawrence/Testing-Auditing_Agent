"""A separate progress tab: no widgets are injected into audited application pages."""
from __future__ import annotations
import asyncio,base64
from pathlib import Path
from model import safe_url
ROOT=Path(__file__).resolve().parent.parent

class LiveView:
    def __init__(self,audit):self.audit=audit;self.run=audit.run;self.context=None;self.page=None;self.task=None
    async def open(self):
        self.task=asyncio.create_task(self.pump())
        enabled=self.run.config.get('live_browser',not self.run.config.get('headless',False))
        if not enabled:return
        try:
            self.context=self.audit.context;self.page=await self.context.new_page()
            html=(ROOT/'web/live.html').read_text(encoding='utf-8');css=base64.b64encode((ROOT/'web/live.css').read_bytes()).decode('ascii')
            await self.page.set_content(html.replace('href="live.css"','href="data:text/css;base64,'+css+'"'))
        except Exception:
            self.run.event('browser_status',status='Open',message='The testing application tab is open. The additional progress tab could not be created.')
    async def update(self):
        if not self.page or self.page.is_closed():return
        checks=list(self.run.checks);summary=self.run.summary();entry=self.run.log[-1] if self.run.log else {}
        try:url=safe_url(self.audit.page.url) if self.audit.page else safe_url(self.audit.root)
        except Exception:url=safe_url(self.audit.root)
        data={'phase':entry.get('phase','Testing'),'activity':entry.get('message','Checking the current page'),'module':self.run.current_module or ('Sign-in needed' if self.audit.auth else 'Application checks'),'url':url,'completed':sum(c['status'] in ('Passed','Failed','Needs Review') for c in checks),'passed':summary['Passed'],'failed':summary['Failed'],'review':summary['Needs Review'],'unrun':summary['Blocked']+summary['Skipped'],'checks':[{'execution':'Completed' if c['status'] in ('Passed','Failed','Needs Review') else c['status'],'result':c['status'],'module':c.get('module_name') or c['module'],'title':c['title']} for c in checks[-80:]][::-1]}
        from quality import summary as quality_summary
        fixed=getattr(self.run,'quality_results',[]);q=quality_summary(fixed)
        data['quality']=f"Fixed Excel checklist: {q['total']} · {q['completed']} completed observations · {q['blocked']} blocked · {q['not_applicable']} not applicable · {q['waiting']} waiting"
        data['fixed']=[{'id':r['id'],'title':r['title'],'execution':r['execution'],'verdict':r['verdict'],'reason':r['reason']} for r in fixed]
        await self.page.evaluate('''data => {for(const id of ['phase','activity','module','url','completed','passed','failed','review','unrun','quality'])document.getElementById(id).textContent=data[id];const body=document.getElementById('checks');body.replaceChildren();for(const item of data.checks){const row=document.createElement('tr');for(const key of ['execution','result','module','title']){const td=document.createElement('td');td.textContent=item[key];row.append(td)}body.append(row)}const fixed=document.getElementById('fixed');fixed.replaceChildren();for(const item of data.fixed){const row=document.createElement('tr');for(const key of ['id','title','execution','verdict','reason']){const td=document.createElement('td');td.textContent=item[key];row.append(td)}fixed.append(row)}}''',data)
    async def pump(self):
        while True:
            try:
                if getattr(self.run,'browser_focus',None) and self.run.browser_focus.is_set():
                    self.run.browser_focus.clear()
                    if self.audit.page and not self.audit.page.is_closed():
                        from authentication import AuthController
                        await asyncio.wait_for(AuthController(self.audit,self.audit.page).show_browser(),timeout=8)
                await asyncio.wait_for(self.update(),timeout=5)
            except Exception:pass
            await asyncio.sleep(.3)
    async def close(self):
        if self.task:
            self.task.cancel()
            try:await self.task
            except asyncio.CancelledError:pass
        if self.page:
            try:await self.page.close()
            except Exception:pass
