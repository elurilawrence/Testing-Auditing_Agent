"""Regression of the 90-second report failure with real outputs and crash-safe writes."""
import json,subprocess,sys,time
from pathlib import Path
import pytest
from pypdf import PdfReader
from test_core import local_data,browser_options
from model import Run
from report_task import build_bounded,valid_pdf


def test_large_report_keeps_every_issue_and_stale_diagnostic_is_cleared(local_data):
    r=Run({'url':'https://fixture.invalid/'})
    # Simulate a substantial saved application scan without a browser/network scan.
    checks=[]
    for i in range(2000):
        checks.append({'id':f'CASE-{i:05d}','category':'API','module':f'Endpoint /api/module-{i:05d}',
            'title':f'Operation error {i:05d}','expected':'HTTP 200 with valid data','actual':f'HTTP 500. Reproduction index {i:05d}.',
            'status':'Failed','confidence':'Confirmed','severity':'Medium','evidence':[f'REQ-{i}'],'remediation':'OMIT-SOLUTION'})
    checks.append({**checks[0],'id':'PASS','title':'OMIT-PASSED','status':'Passed'})
    result={'application':'Large saved scan','state':'Completed','checks':checks}
    (r.path/'results.json').write_text(json.dumps(result),encoding='utf-8')
    (r.path/'report-error.txt').write_text('PDF generation exceeded its 90-second budget.')
    started=time.monotonic();path=build_bounded(r.path,timeout=.00001);elapsed=time.monotonic()-started
    assert elapsed<15,elapsed
    reader=PdfReader(path);assert len(reader.pages)>100
    text='\n'.join(p.extract_text() for p in reader.pages)
    assert all(f'Operation error {i:05d}' in text for i in range(2000))
    assert 'OMIT-PASSED' not in text and 'OMIT-SOLUTION' not in text
    assert not (r.path/'report-error.txt').exists() and not list(r.path.glob('.report-*.pdf'))
    status=json.loads((r.path/'report-status.json').read_text());assert status['status']=='Ready' and status['pdf_bytes']==path.stat().st_size


def test_write_failure_keeps_saved_results_previous_pdf_and_other_writer_temp(local_data,monkeypatch):
    import fallback_pdf
    r=Run({});r.add('API','Example','Recorded error','Success','HTTP 500','Failed',severity='High');r.save()
    previous=build_bounded(r.path).read_bytes();saved=(r.path/'results.json').read_bytes()
    another=r.path/'.report-another-worker.pdf';another.write_bytes(b'other writer output')
    original=fallback_pdf.os.replace
    def locked(source,dest):
        if Path(dest).name=='AuditPilot_Report.pdf':raise PermissionError('PDF is locked by another application')
        return original(source,dest)
    monkeypatch.setattr(fallback_pdf.os,'replace',locked)
    with pytest.raises(PermissionError,match='locked'):build_bounded(r.path)
    assert (r.path/'AuditPilot_Report.pdf').read_bytes()==previous
    assert (r.path/'results.json').read_bytes()==saved and valid_pdf(r.path/'AuditPilot_Report.pdf')
    assert list(r.path.glob('.report-*.pdf'))==[another]
    error=(r.path/'report-error.txt').read_text();assert 'PermissionError' in error and '90-second' not in error


def test_recovery_cli_works_without_site_packages_or_retesting(local_data):
    r=Run({});r.add('API','Recovery','Journal error','Success','HTTP 500','Failed',severity='High')
    # Neither a full results snapshot nor optional Python packages are available.
    journal=(r.path/'checks.jsonl').read_bytes()
    script=Path(__file__).resolve().parents[1]/'app/report_task.py'
    process=subprocess.run([sys.executable,'-S',str(script),'--recover',str(r.path)],capture_output=True,text=True,timeout=10)
    assert process.returncode==0,process.stderr
    text='\n'.join(p.extract_text() for p in PdfReader(r.path/'AuditPilot_Report.pdf').pages)
    assert 'Journal error' in text and 'partial coverage' in text
    assert (r.path/'checks.jsonl').read_bytes()==journal and not (r.path/'results.json').exists()


def test_recover_latest_selects_newest_assessment_without_testing(local_data):
    r=Run({});r.add('API','Latest','Latest recorded error','Success','HTTP 500','Failed',severity='High');r.save()
    older=r.path.parent/'20000101_000000_000000';older.mkdir()
    (older/'results.json').write_text(json.dumps({'checks':[],'application':'Older run'}))
    script=Path(__file__).resolve().parents[1]/'app/report_task.py'
    result=subprocess.run([sys.executable,'-S',str(script),'--recover-latest'],capture_output=True,text=True,timeout=10)
    assert result.returncode==0,result.stderr
    assert str(r.path/'AuditPilot_Report.pdf') in result.stdout
    assert not (older/'AuditPilot_Report.pdf').exists()


@pytest.mark.integration
def test_dashboard_recovers_timeout_run_and_downloads_pdf_without_retesting(local_data,browser_options):
    import os,threading
    from playwright.sync_api import sync_playwright,expect
    from webserver import Worker,Server
    r=Run({});r.add('API','Records','Saved issue after timeout','Success','HTTP 500','Failed',severity='High',evidence=['GET /records returned HTTP 500']);r.save()
    before=(r.path/'checks.jsonl').read_bytes()
    w=Worker();w.folder=r.path.resolve();w.state.update(phase='Report generation failed',error='TimeoutError: PDF generation exceeded its 90-second budget.')
    server=Server(0,w);threading.Thread(target=server.serve_forever,daemon=True).start()
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(headless=True,executable_path=os.environ['AUDITPILOT_CHROMIUM'],args=browser_options['extra_browser_args'])
            page=browser.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
            page.goto(f'http://127.0.0.1:{server.server_port}/')
            page.locator('#restore-saved').click()
            link=page.get_by_role('link',name='Download report.pdf',exact=True);expect(link).to_be_visible()
            with page.expect_download() as downloaded:link.click()
            expect(page.locator('#error')).to_be_hidden()
            text='\n'.join(p.extract_text() for p in PdfReader(downloaded.value.path()).pages)
            assert 'Saved issue after timeout' in text
            assert not w.proc and (r.path/'checks.jsonl').read_bytes()==before and not errors
            browser.close()
    finally:server.shutdown();server.server_close()


def test_download_preparation_replaces_legacy_layout_from_saved_results(local_data):
    from webserver import Worker
    from report_task import report_is_current
    from fallback_pdf import PDF_LAYOUT_MARKER
    run=Run({})
    run.add('API','Records','Save failed','HTTP 200','HTTP 500','Failed',severity='High',evidence='POST /records returned HTTP 500')
    run.add('API','Records','Successful save excluded','HTTP 200','HTTP 200','Passed')
    run.save()
    pdf=build_bounded(run.path)
    # Simulate a valid cached PDF with the version marker absent.
    pdf.write_bytes(pdf.read_bytes().replace(PDF_LAYOUT_MARKER,b'%'+b' '*(len(PDF_LAYOUT_MARKER)-1)))
    assert valid_pdf(pdf) and not report_is_current(pdf)
    worker=Worker()
    worker.folder=run.path.resolve()
    assert worker.prepare_report()['ready']
    assert report_is_current(pdf)
    content='\n'.join(page.extract_text() for page in PdfReader(pdf).pages)
    assert 'Software Functional Testing Report' in content and 'Save failed' in content
    assert 'Successful save excluded' not in content and not worker.proc
