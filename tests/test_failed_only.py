from test_core import local_data
from model import Run
from defects import confirmed_issues
from reports import generate_reports
from reference_cases import extract_cases
from docx import Document
from pypdf import PdfReader
import json

def test_issue_projection_uses_only_confirmed_failure_and_deduplicates(local_data):
    r=Run({'url':'https://fixture.invalid/'})
    for status in ('Passed','Needs Review','Blocked','Skipped'):
        r.add('API','/users','PRIVATE-'+status,'Success','Not verified',status,severity='High')
    for _ in range(2):r.add('API','/users','Save error','HTTP 200','HTTP 500','Failed',severity='High',evidence=['REQ-1'])
    r.add('API','/users','Save error','HTTP 200','HTTP 503','Failed',severity='High',evidence=['REQ-2'])
    r.add('Execution','Runtime','AGENT ERROR','Launch works','Timeout','Failed',severity='High')
    r.add('API','/users','UNCONFIRMED','Success','Suspected failure','Failed',severity='High',confidence='Probable')
    rows=confirmed_issues(r.checks);assert len(rows)==2 and len(rows[0]['evidence'])==3
    generate_reports(r.result(),r.path)
    text='\n'.join(p.extract_text() for p in PdfReader(r.path/'AuditPilot_Report.pdf').pages)
    assert 'HTTP 500' in text and 'HTTP 503' in text and 'PRIVATE-' not in text and 'AGENT ERROR' not in text and 'UNCONFIRMED' not in text
    assert len(Document(r.path/'AuditPilot_Report.docx').tables[0].rows)==3
    assert len(r.checks)==9

def test_reference_table_keeps_expected_not_executed(local_data):
    d=Document();t=d.add_table(rows=2,cols=4)
    for row,values in zip(t.rows,[['Test ID','Scenario','Steps','Expected result'],['X-1','Read data','Open list','Correct records']]):
        for cell,value in zip(row.cells,values):cell.text=value
    p=local_data/'reference.docx';d.save(p)
    rows=extract_cases(p);assert len(rows)==1 and rows[0]['id']=='X-1' and rows[0]['expected']=='Correct records' and rows[0]['status']=='Not Executed'
