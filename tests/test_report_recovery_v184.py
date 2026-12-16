import json,subprocess,time
from pathlib import Path
from test_core import local_data
from model import Run
from report_task import build_bounded,read_results
from pypdf import PdfReader
from webserver import Worker

<<<<<<< HEAD
def test_pdf_does_not_require_reportlab_or_a_child_process(local_data,monkeypatch):
    r=Run({'url':'http://fixture.invalid/'});r.add('API','Users','Failed operation','Success','HTTP 500 '+('Long detail '*500),'Failed',severity='High');r.add('API','Users','PASS-MARKER','Success','Success','Passed');r.save()
    import builtins
    original=builtins.__import__
    def guarded(name,*args,**kwargs):
        if name.split('.')[0] in ('reportlab','docx','PIL'):raise ImportError('Optional renderer dependency unavailable')
        return original(name,*args,**kwargs)
    monkeypatch.setattr(builtins,'__import__',guarded)
    def blocked(*args,**kwargs):raise AssertionError('Unexpected child process')
    monkeypatch.setattr(subprocess,'run',blocked)
    path=build_bounded(r.path,timeout=.00001)
    text='\n'.join(p.extract_text() for p in PdfReader(path).pages)
    assert 'Failed operation' in text and 'HTTP 500' in text and 'PASS-MARKER' not in text
    assert json.loads((r.path/'report-status.json').read_text())['renderer']=='streaming-standard-library'

=======
def test_primary_failure_produces_independent_pdf(local_data,monkeypatch):
    r=Run({'url':'http://fixture.invalid/'});r.add('API','Users','Failed operation','Success','HTTP 500 '+('Long detail '*500),'Failed',severity='High');r.add('API','Users','PASS-MARKER','Success','Success','Passed');r.save()
    import report_task
    original=subprocess.run
    def runner(command,**kwargs):
        if '--fallback' not in command:raise subprocess.CalledProcessError(1,command,stderr='renderer dependency unavailable')
        return original(command,**kwargs)
    monkeypatch.setattr(report_task.subprocess,'run',runner)
    path=build_bounded(r.path,timeout=10)
    text='\n'.join(p.extract_text() for p in PdfReader(path).pages)
    assert 'Failed operation' in text and 'HTTP 500' in text and 'PASS-MARKER' not in text
    assert (r.path/'report-recovery.txt').exists()
>>>>>>> origin/main

def test_journal_only_and_corrupt_json_recovery(local_data):
    r=Run({});r.add('API','Users','Recorded failure','Success','HTTP 500','Failed',severity='High');(r.path/'results.json').write_text('{broken')
    result=read_results(r.path);assert result['state'].startswith('Recovered')
    path=build_bounded(r.path,timeout=15)
    text='\n'.join(p.extract_text() for p in PdfReader(path).pages)
    assert 'Recorded failure' in text and 'partial coverage' in text

def test_retry_report_from_dashboard_worker(local_data):
    r=Run({});r.add('API','Users','Recorded failure','Success','HTTP 500','Failed',severity='High');r.save();w=Worker();w.folder=r.path.resolve();w.state.update(phase='Report generation failed',error='fixture failure')
    w.retry_report();deadline=time.monotonic()+15
    while w.state.get('report_retrying') and time.monotonic()<deadline:time.sleep(.05)
    assert w.state['phase']=='Report ready' and w.state['error']=='' and 'AuditPilot_Report.pdf' in w.state['files']
