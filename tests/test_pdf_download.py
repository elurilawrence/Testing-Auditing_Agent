"""Download actual PDF bytes, recover lost readiness, and preserve loopback/session boundaries."""
import json,os,threading,urllib.parse
from pathlib import Path
import pytest
from pypdf import PdfReader
from test_core import local_data,browser_options
from model import Run
from report_task import build_bounded
from webserver import Worker,Server


def saved():
    r=Run({'url':'http://fixture.invalid/'});r.add('API','Records','Download test issue','HTTP 200','HTTP 500','Failed',severity='High',evidence='POST /records returned HTTP 500');r.save();build_bounded(r.path);return r


def test_disk_readiness_wins_over_stale_event_list_and_ids_are_scoped(local_data):
    r=saved();w=Worker();w.folder=r.path;w.state['files']=[]
    info=w.snapshot()['report'];assert info['ready'] and info['run_id']==r.id
    assert 'AuditPilot_Report.pdf' in w.snapshot()['files']
    old=info['run_id'];other=Run({});w.folder=other.path
    assert w.report_folder(old)==r.path.resolve()
    for invalid in ('../private','a/b','C:\\folder','%2e%2e','x'*101):
        with pytest.raises(ValueError):w.report_folder(invalid)


def test_explicit_restore_loads_saved_report_and_recovery_never_runs_tests(local_data):
    r=saved();before=(r.path/'checks.jsonl').read_bytes()
    server=Server(0)
    try:
        w=server.worker;assert w.folder is None and w.restore_latest();assert w.folder==r.path.resolve() and w.proc is None and w.snapshot()['report']['ready']
        (r.path/'AuditPilot_Report.pdf').write_bytes(b'partial')
        result=w.prepare_report(r.id);assert result['ready']
        assert (r.path/'checks.jsonl').read_bytes()==before and w.proc is None
        assert 'Download test issue' in '\n'.join(p.extract_text() for p in PdfReader(r.path/'AuditPilot_Report.pdf').pages)
    finally:server.server_close()


@pytest.mark.integration
@pytest.mark.parametrize('damaged',[False,True])
def test_button_downloads_after_restart_and_rebuilds_missing_pdf(local_data,browser_options,damaged):
    from playwright.sync_api import sync_playwright,expect
    r=saved();journal=(r.path/'checks.jsonl').read_bytes();server=Server(0)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(headless=True,executable_path=os.environ['AUDITPILOT_CHROMIUM'],args=browser_options['extra_browser_args'])
            page=browser.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
            page.goto(f'http://127.0.0.1:{server.server_port}/')
            page.locator('#restore-saved').click();button=page.get_by_role('link',name='Download report.pdf',exact=True);expect(button).to_be_visible()
            if damaged:(r.path/'AuditPilot_Report.pdf').unlink()
            with page.expect_download() as event:button.click()
            download=event.value;assert download.suggested_filename=='AuditPilot_Report.pdf'
            pdf=Path(download.path());assert pdf.read_bytes()==(r.path/'AuditPilot_Report.pdf').read_bytes()
            assert 'Download test issue' in '\n'.join(p.extract_text() for p in PdfReader(pdf).pages)
            expect(page.locator('#toast')).to_contain_text('PDF download requested')
            assert (r.path/'checks.jsonl').read_bytes()==journal and server.worker.proc is None and not errors
            browser.close()
    finally:server.shutdown();server.server_close()


@pytest.mark.integration
def test_expired_local_session_recovers_download_only(local_data,browser_options):
    from playwright.sync_api import sync_playwright,expect
    r=saved();w=Worker();w.folder=r.path;server=Server(0,w);threading.Thread(target=server.serve_forever,daemon=True).start()
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(headless=True,executable_path=os.environ['AUDITPILOT_CHROMIUM'],args=browser_options['extra_browser_args']);page=browser.new_page()
            page.goto(f'http://127.0.0.1:{server.server_port}/');page.locator('#restore-saved').click();button=page.get_by_role('link',name='Download report.pdf',exact=True);expect(button).to_be_visible()
            server.key='rotated-local-session-for-test'
            with page.expect_download() as event:button.click()
            assert Path(event.value.path()).read_bytes().startswith(b'%PDF-') and w.proc is None
            browser.close()
    finally:server.shutdown();server.server_close()


@pytest.mark.integration
@pytest.mark.parametrize('failure',['storage','http-error'])
def test_failed_download_has_visible_persistent_error_not_a_fake_pdf(local_data,browser_options,failure):
    from playwright.sync_api import sync_playwright,expect
    r=saved();w=Worker();w.folder=r.path;server=Server(0,w);threading.Thread(target=server.serve_forever,daemon=True).start()
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(headless=True,executable_path=os.environ['AUDITPILOT_CHROMIUM'],args=browser_options['extra_browser_args']);page=browser.new_page();downloads=[];page.on('download',lambda d:downloads.append(d))
            page.goto(f'http://127.0.0.1:{server.server_port}/');page.locator('#restore-saved').click();button=page.get_by_role('link',name='Download report.pdf',exact=True);expect(button).to_be_visible()
            if failure=='storage':
                def denied(*a,**kw):raise PermissionError('Fixture lock')
                w.prepare_report=denied;expected='Windows denied'
            else:
                page.route('**/api/report?*',lambda route:route.fulfill(status=500,content_type='application/json',body='{"error":"Download fixture failure"}'));expected='Download fixture failure'
            button.click();expect(page.locator('#error')).to_contain_text(expected)
            page.wait_for_timeout(1200);expect(page.locator('#error')).to_contain_text(expected)
            assert not downloads;browser.close()
    finally:server.shutdown();server.server_close()


def test_report_route_requires_session_csrf_and_rejects_traversal(local_data):
    import urllib.request,urllib.error,http.cookiejar,re
    r=saved();w=Worker();w.folder=r.path;server=Server(0,w);threading.Thread(target=server.serve_forever,daemon=True).start();url=f'http://127.0.0.1:{server.server_port}'
    opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    try:
        with pytest.raises(urllib.error.HTTPError) as e:opener.open(url+'/api/report?run='+r.id)
        assert e.value.code==401
        with opener.open(url+'/') as response:key=re.search(r'name="csrf" content="([^"]+)"',response.read().decode()).group(1)
        with pytest.raises(urllib.error.HTTPError) as e:opener.open(url+'/api/report?run=..%2fprivate')
        assert e.value.code==400
        req=urllib.request.Request(url+'/api/report/prepare',data=b'{}',headers={'Content-Type':'application/json'})
        with pytest.raises(urllib.error.HTTPError) as e:opener.open(req)
        assert e.value.code==403
        with opener.open(url+'/api/report?run='+r.id) as response:
            assert response.headers['Content-Type']=='application/pdf' and 'attachment' in response.headers['Content-Disposition']
            data=response.read();assert len(data)==int(response.headers['Content-Length']) and data==(r.path/'AuditPilot_Report.pdf').read_bytes()
    finally:server.shutdown();server.server_close()
