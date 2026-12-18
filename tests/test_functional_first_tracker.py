import asyncio,zipfile,xml.etree.ElementTree as ET
from test_core import local_data
from model import Run
from browser import BrowserAudit
from navigation import Explorer,Task
from excel_report import write_tracker,existing_rows,reformat
from execution_diagnostics import analyze


def test_functional_first_and_explicit_comprehensive_mode(local_data):
    audit=BrowserAudit(Run({'url':'https://fixture.invalid'}),None)
    assert not audit.full_audit and audit.viewports==[]
    full=BrowserAudit(Run({'url':'https://fixture.invalid','full_audit':True}),None)
    assert full.full_audit and len(full.viewports)>=8
    explorer=Explorer(audit)
    explorer.add_url('https://fixture.invalid/other')
    action={'selector':'#tab','text':'Details','label':'Details','kind':'Tab'}
    base=Task('base','https://fixture.invalid/projects','Projects')
    explorer.add_action(base,action)
    assert explorer.queue[0].url.endswith('/other')
    nested=explorer.queue[-1]
    n=len(explorer.queue);explorer.add_action(nested,action)
    assert len(explorer.queue)==n
    assert explorer.snapshot()['layout_pages_pending']==0


def test_execution_markers_saved_and_not_counted_as_application_bug(local_data):
    run=Run({});c=run.add('Functional / Read controls','/projects','Read control exercise incomplete','Read checks complete','Timeout','Blocked',execution_failure=True,execution_reason='Timing or transport')
    assert c['execution_failure'] and analyze(run.checks)['agent_failure_count']==1


def test_checkbox_preservation_and_tracker_design(tmp_path):
    rows=[[1,'GET returned HTTP 500','/projects','TC-001: Open Projects. Expected data.',True],[2,'Missing download','/reports','TC-002: Click Download. Expected a file.',False]]
    old=write_tracker(rows,tmp_path/'old.xlsx');new=reformat(old,tmp_path/'new.xlsx')
    assert existing_rows(new)==existing_rows(old)
    with zipfile.ZipFile(new) as z:
        assert z.testzip() is None
        s=z.read('xl/worksheets/sheet1.xml').decode();styles=z.read('xl/styles.xml').decode()
        assert 'COUNTIF(E8:E9,TRUE)' in s and 'IFERROR(C4/A4,0)' in s
        assert s.count('$E8=TRUE')==5 and 'dataBar' in s
        assert '303432' in styles and '9ED8B2' in styles
        assert 'Checkbox' in z.read('xl/featurePropertyBag/featurePropertyBag.xml').decode()
