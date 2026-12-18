import asyncio,os,threading
from types import SimpleNamespace
from pathlib import Path
import pytest
from test_core import local_data,browser_options
from model import Run
from webserver import Worker,Server
from reports import generate_reports,pdf,word
from defects import confirmed_issues


def test_every_report_entry_point_omits_success_review_and_solutions(local_data):
    from pypdf import PdfReader
    from docx import Document
    r=Run({'url':'http://fixture.invalid/'})
    for status in ('Passed','Needs Review','Skipped','Blocked'):
        r.add('API','/items','EXCLUDE-'+status,'Expected','Observed',status,severity='High')
    for name in ('Main menu','Records module'):
        r.add('API','http://fixture.invalid/api/items','Unable to load records','HTTP 200','HTTP 500','Failed',severity='Medium',module_name=name,
            page_url='http://fixture.invalid/api/items',evidence=['REQ-1'],remediation='EXCLUDE-SOLUTION')
    assert len(confirmed_issues(r.checks))==1
    generate_reports(r.result(),r.path)
    pdf(r.path/'legacy.pdf',r.result(),None);word(r.path/'legacy.docx',r.result(),None)
    from fallback_pdf import generate
    generate(r.result(),r.path)
    for file in r.path.glob('*.pdf'):
        text='\n'.join(p.extract_text() for p in PdfReader(file).pages)
        assert 'HTTP 500' in text and 'EXCLUDE-' not in text and 'Recommended' not in text
    for file in r.path.glob('*.docx'):
        doc=Document(file);text='\n'.join(p.text for p in doc.paragraphs)+'\n'+'\n'.join(c.text for t in doc.tables for row in t.rows for c in row.cells)
        assert 'HTTP 500' in text and 'EXCLUDE-' not in text


def test_visibility_uses_existing_window_and_does_not_relaunch():
    from browser_visibility import set_window,background
    calls=[]
    class Session:
        async def send(self,method,data=None):
            calls.append((method,data));return {'windowId':7} if method.endswith('getWindowForTarget') else {}
        async def detach(self):calls.append(('detach',None))
    class Context:
        async def new_cdp_session(self,page):return Session()
    page=SimpleNamespace(context=Context())
    audit=SimpleNamespace(run=SimpleNamespace(config={}))
    async def scenario():
        await background(audit,page)
        await set_window(page,'normal')
    asyncio.run(scenario())
    assert [data['bounds']['windowState'] for method,data in calls if method.endswith('setWindowBounds')]==['minimized','normal']


@pytest.mark.integration
def test_default_dashboard_shows_issues_and_browser_button_does_not_touch_login(local_data,browser_options):
    from playwright.sync_api import sync_playwright,expect
    class UIWorker(Worker):
        def __init__(self):
            super().__init__();self.commands=[]
            r=Run({'url':'http://fixture.invalid/'})
            r.add('API','/records','Success marker','HTTP 200','HTTP 200','Passed')
            r.add('API','/records','Records API failed','HTTP 200','HTTP 500','Failed',severity='Medium',evidence=['REQ-1'],remediation='SOLUTION MUST NOT APPEAR')
            self.state.update(running=True,run_id='fixture',checks=r.checks,browser_status={'status':'Open'},auth=True,
                auth_details={'mode':'phone_otp','stage':'identity','allow_identity':True,'allow_code':False})
        def command(self,action,value='',identity=''):self.commands.append((action,value,identity))
    worker=UIWorker();server=Server(0,worker);threading.Thread(target=server.serve_forever,daemon=True).start()
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(headless=True,executable_path=os.environ['AUDITPILOT_CHROMIUM'],args=browser_options['extra_browser_args'])
            page=browser.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.goto(f'http://127.0.0.1:{server.server_port}/')
            expect(page.locator('#tab-issues')).to_be_visible();expect(page.locator('#issues')).to_contain_text('Records API failed')
            assert 'Success marker' not in page.locator('#issues').inner_text()
            page.locator('#identity').fill('9876543210');page.locator('#show-browser-current').click()
            assert worker.commands==[('show_browser','','')]
            assert page.locator('#identity').input_value()=='9876543210'
            page.locator('#issues tr').click();expect(page.locator('#detail')).to_contain_text('HTTP 500')
            assert 'SOLUTION' not in page.locator('#detail').inner_text() and page.locator('#filter').input_value()=='Application bug'
            assert not errors;browser.close()
    finally:server.shutdown();server.server_close()
