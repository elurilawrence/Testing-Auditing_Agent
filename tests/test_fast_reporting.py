import io,json,subprocess,time
from pathlib import Path
import pytest
from pypdf import PdfReader
from test_core import local_data
from model import Run
from report_task import build_bounded
from reports import generate_pdf
from webserver import Worker
from engine import Engine

def test_pdf_only_handles_long_rows_and_no_other_exports(local_data):
    r=Run({'url':'http://fixture.invalid/'})
    for i in range(60):
        r.add('API',f'Module {i}','Confirmed error','Success','HTTP 500 '+('X'*6000 if i==0 else 'failure'), 'Failed',severity='High')
    r.add('API','Ignored','PASS-MARKER','Success','Success','Passed')
    r.add('Reporting','Agent','BLOCKED-MARKER','Success','Error','Blocked')
    r.save();start=time.monotonic();path=build_bounded(r.path,timeout=30)
    assert time.monotonic()-start<30
    text='\n'.join(p.extract_text() for p in PdfReader(path).pages)
    assert 'Module 59' in text and 'Module 0' in text and 'HTTP 500' in text
    assert 'PASS-MARKER' not in text and 'BLOCKED-MARKER' not in text
    assert not (r.path/'AuditPilot_Report.docx').exists() and not (r.path/'outcomes.png').exists()
    assert not list(r.path.glob('.report-*.pdf'))

<<<<<<< HEAD
def test_old_timeout_and_blocked_subprocesses_do_not_prevent_pdf(local_data,monkeypatch):
    r=Run({});r.save()
    def unavailable(*args,**kwargs):raise AssertionError('PDF generation must not create subprocesses')
    monkeypatch.setattr(subprocess,'run',unavailable)
    monkeypatch.setattr(subprocess,'Popen',unavailable)
    path=build_bounded(r.path,timeout=.000001)
    assert PdfReader(path).pages and not list(r.path.glob('.report-*.pdf'))

=======
def test_timeout_cleans_temporary_output(local_data,monkeypatch):
    r=Run({});p=r.path/'.report-test.pdf';p.write_bytes(b'partial')
    def slow(*args,**kwargs):raise subprocess.TimeoutExpired('report',kwargs['timeout'])
    monkeypatch.setattr('report_task.subprocess.run',slow)
    with pytest.raises(TimeoutError,match='without retesting'):build_bounded(r.path,timeout=.01)
    assert not p.exists() and not (r.path/'AuditPilot_Report.pdf').exists()
>>>>>>> origin/main

def test_pdf_generation_error_is_visible_and_results_survive(local_data,monkeypatch):
    source=local_data/'source';source.mkdir();(source/'sample.py').write_text('x=1')
    events=[];engine=Engine({'source':str(source),'skip_external_workers':True,'offline':True},events.append)
    def fail(folder):raise TimeoutError('report timeout fixture')
    monkeypatch.setattr('engine.build_bounded',fail)
    engine.execute()
    assert (engine.run.path/'results.json').exists()
    finished=next(e for e in events if e['type']=='finished')
    assert 'report timeout fixture' in finished['report_error']
    assert not any(e['type']=='report_ready' for e in events)

def test_pdf_is_published_before_optional_records(local_data,monkeypatch):
    source=local_data/'source';source.mkdir();(source/'sample.py').write_text('x=1')
    events=[];engine=Engine({'source':str(source),'skip_external_workers':True,'offline':True},events.append)
    def fail(*args):
        assert (engine.run.path/'AuditPilot_Report.pdf').is_file()
        raise RuntimeError('optional export failure fixture')
    monkeypatch.setattr('documentation.document_tasks',fail)
    engine.execute()
    types=[e['type'] for e in events];assert types.index('report_ready')<types.index('finished')
    assert not next(e for e in events if e['type']=='finished')['report_error']

def test_worker_publishes_pdf_even_before_finished(local_data):
    r=Run({});r.save();generate_pdf(r.result(),r.path)
    w=Worker();w.folder=r.path.resolve();w.state['running']=True
    class Proc:
        stdin=io.StringIO();stdout=io.StringIO(json.dumps({'type':'report_ready','file':str(r.path/'AuditPilot_Report.pdf')})+'\n')
        def wait(self):
            assert 'AuditPilot_Report.pdf' in w.snapshot()['files']
            assert w.state['running']
            return 0
    w.read(Proc())

def test_recovery_from_existing_journal_without_rerun(local_data):
    from recovery import recover
    r=Run({'url':'http://fixture.invalid/'});r.add('API','Users','Recovered failure','Success','HTTP 500','Failed',severity='High');r.save()
    recover(r.path,pdf_only=True)
    assert 'Recovered failure' in '\n'.join(p.extract_text() for p in PdfReader(r.path/'AuditPilot_Report.pdf').pages)
    assert not (r.path/'AuditPilot_Report.docx').exists()
