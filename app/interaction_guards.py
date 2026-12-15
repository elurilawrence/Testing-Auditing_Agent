"""Browser print suppression and bounded, evidence-based dialog recovery."""
import re
from casebook import Case
from model import safe_url
PRINT_GUARD=r'''(() => { const original=window.print; Object.defineProperty(window,'print',{configurable:false,writable:false,value:()=>{window.__auditpilotPrintRequests=(window.__auditpilotPrintRequests||0)+1;window.dispatchEvent(new Event('auditpilot-print-request'));}}); })();'''
DIALOGS='[role="dialog"]:visible,dialog[open]:visible,.modal.show:visible,mat-dialog-container:visible'
class InteractionGuards:
    def __init__(self,audit):self.audit=audit;self.seen=set();self.prints={}
    async def install(self):await self.audit.context.add_init_script(PRINT_GUARD)
    async def native_dialog(self,dialog):
        gate=getattr(self.audit,'write_gate',None)
        if dialog.type=='confirm' and gate and gate.phase=='DELETE' and gate.armed:await dialog.accept()
        else:await dialog.dismiss()
    async def recover(self,page):
        count=await page.evaluate('() => window.__auditpilotPrintRequests||0')
        if count>self.prints.get(page,0):
            self.prints[page]=count
            self.audit.run.add('Functional / Print',safe_url(page.url),'Print request captured','Print action can be inspected without sending a physical print job',f'{count} print request(s) captured; browser print preview suppressed. Paper formatting and native print controls were not tested.','Needs Review')
        dialogs=page.locator(DIALOGS)
        if not await dialogs.count():return
        dialog=dialogs.last
        title=(await dialog.inner_text())[:100].split('\n')[0]
        key=(safe_url(page.url),title)
        case=Case(self.audit.run,'Close dialog: '+title,page.url,template='modal-close|'+title)
        # Icon buttons need not have an English accessible name. Resolve within the active dialog only.
        selectors=['button[aria-label*="close" i]','button[title*="close" i]','button:has-text("×")','button:has-text("✕")','button:has-text("✖")','button:text-is("x")','button:text-is("X")','[data-bs-dismiss="modal"]','[mat-dialog-close]','button:text-is("Close")','button:text-is("Cancel")']
        attempted=False
        for selector in selectors:
            controls=dialog.locator(selector)
            for i in range(min(await controls.count(),3)):
                control=controls.nth(i)
                if not await control.is_visible():continue
                attempted=True
                try:
                    await control.click(timeout=1800)
                    try:await dialog.wait_for(state='hidden',timeout=1500);closed=True
                    except Exception:closed=False
                    case.step('Click dialog close control',selector,expected='Dialog disappears',actual='Dialog closed' if closed else 'Click completed, dialog stayed visible',status='Passed' if closed else 'Failed')
                    if not closed and key not in self.seen:
                        self.seen.add(key)
                        shot=await self.audit.screenshot(page,case.data['id']+'-modal-failure')
                        if shot:case.step('Capture failed dialog',actual='Masked screenshot saved',evidence=[shot])
                        case.check('Functional / Modal','Dialog close control did not close the dialog','Clicking this close control closes its dialog','The click completed; the same dialog remained visible.','Failed',layer='Frontend')
                    if closed:
                        if case.data['status']=='Running':case.check('Functional / Modal','Dialog closed','Close control dismisses the dialog','Dialog disappeared.','Passed',layer='Frontend')
                        return
                except Exception:
                    case.step('Try dialog close control',selector,expected='Control is actionable',actual='Could not click within action timeout',status='Blocked')
        try:
            await page.keyboard.press('Escape');await dialog.wait_for(state='hidden',timeout=1200)
            case.step('Recover with Escape',expected='Dialog disappears',actual='Dialog closed',status='Passed')
        except Exception:
            if case.data['status']=='Running':case.check('Functional / Modal','Dialog recovery blocked','A supported close control or Escape dismisses the dialog','No tested close action dismissed this dialog; remaining modules continue from their own route.','Blocked',layer='Frontend')
            raise ValueError('Dialog could not be dismissed; continue from the next module route.')
        if case.data['status']=='Running':case.check('Functional / Modal','Dialog recovery','Dialog can be dismissed','Escape dismissed dialog; icon click coverage remains incomplete.' if attempted else 'No supported close control identified; Escape dismissed dialog.','Needs Review',layer='Frontend')
