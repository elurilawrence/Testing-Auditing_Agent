import io,json,threading
from pathlib import Path
import pytest
from test_core import local_data,browser_options
from model import Run
from webserver import Server,Worker
from reports import generate_reports

@pytest.mark.integration
def test_dashboard_live_cards_filters_coverage_and_download(local_data,browser_options):
    from playwright.sync_api import sync_playwright,expect
    r=Run({'url':'https://fixture.invalid/'})
    for status in ('Passed','Failed','Needs Review','Blocked','Skipped'):
        r.add('API' if status=='Failed' else 'Functional / Navigation','Fixture / Users',status+' fixture','Expected behavior','Observed fixture behavior',status)
    r.coverage={'pages_found':3,'pages_checked':2,'pages_pending':1,'api_endpoints':1,'api_errors':1,'requests_blocked':1,'pages':[{'name':'Users module','kind':'Menu','url':'https://fixture.invalid/users','status':'Checked','reason':''},{'name':'Protected reports','kind':'Link','url':'https://fixture.invalid/reports','status':'Queued','reason':'Page limit reached.'}]}
    r.api_results=[{'id':'REQ-1','method':'GET','url':'https://fixture.invalid/api/users','status':500,'duration_ms':24,'page':'https://fixture.invalid/users'}]
    r.finished=r.started;r.state='Completed controlled UI fixture';r.save();generate_reports(r.result(),r.path)
    worker=Worker();worker.folder=r.path;worker.state.update(running=True,checks=r.checks,coverage=r.coverage,api_results=r.api_results,network_blocks=[{'method':'POST','url':'https://fixture.invalid/api/write','type':'fetch','page':'https://fixture.invalid/users','reason':'Unknown write was held back'}],summary=r.summary(),run_id=r.id,files=['AuditPilot_Report.pdf','AuditPilot_Report.docx'])
    server=Server(0,worker);threading.Thread(target=server.serve_forever,daemon=True).start()
    try:
        with sync_playwright() as pw:
            import os
            browser=pw.chromium.launch(headless=True,executable_path=os.environ['AUDITPILOT_CHROMIUM'],args=browser_options['extra_browser_args'])
            page=browser.new_page(viewport={'width':1600,'height':1000});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
            page.goto(f'http://127.0.0.1:{server.server_port}/');expect(page.locator('#total')).to_have_text('5')
            page.locator('#raw-failures').click()
            assert page.locator('#checks tr').count()==1
            assert 'Failed fixture' in page.locator('#checks').inner_text()
            page.locator('#checks tr').click();assert 'What should happen' in page.locator('#detail').inner_text()
            with worker.lock:
                r.add('API','Fixture / Reports','Second API failure','HTTP success','HTTP 500','Failed')
                worker.state['summary']=r.summary()
            expect(page.locator('#raw-failures')).to_contain_text('checks: 2')
            assert page.locator('#checks tr').count()==2
            page.locator('[data-status="All outcomes"]').click();assert page.locator('#checks tr').count()==6
            page.locator('#show-pages').click();assert page.locator('#pages tr').count()==2
            expect(page.locator('#pages')).to_contain_text('Waiting')
            expect(page.locator('#pages')).to_contain_text('Page limit reached.')
            page.locator('.tabs [data-tab="api"]').click();assert '/api/users' in page.locator('#api-calls').inner_text()
            assert 'Not sent' in page.locator('#api-calls').inner_text() and 'Unknown write was held back' in page.locator('#api-calls').inner_text()
            assert page.locator('#reports a').count()==1
            assert page.locator('#tab-issues a.button').count()==0
            with page.expect_download() as download:page.get_by_role('link',name='Download report.pdf',exact=True).click()
            assert download.value.suggested_filename=='AuditPilot_Report.pdf'
            page.set_viewport_size({'width':390,'height':844})
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            assert not errors
            browser.close()
    finally:server.shutdown();server.server_close()

def test_api_updates_do_not_double_count():
    worker=Worker()
    class Proc:
        stdin=io.StringIO()
        stdout=io.StringIO('\n'.join(json.dumps(e) for e in [
            {'type':'api','request':{'id':'REQ-1','duration_ms':0}},
            {'type':'api','request':{'id':'REQ-1','duration_ms':89}},
            {'type':'api','request':{'id':'REQ-2','duration_ms':21}}]))
        def wait(self):return 0
    worker.read(Proc())
    assert len(worker.state['api_results'])==2
    assert worker.state['api_results'][0]['duration_ms']==89
