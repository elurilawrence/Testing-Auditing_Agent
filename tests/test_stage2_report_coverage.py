import json,zipfile,xml.etree.ElementTree as ET
from test_core import local_data
from model import Run
from excel_report import generate,write_tracker,workbook_current,existing_rows
from report_coverage import coverage_rows,gaps,counts,workflow_outcome
from report_task import read_results,build_bounded
from webserver import Worker

NS={'s':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
def sheet_rows(path,index):
    with zipfile.ZipFile(path) as z:
        strings=[''.join(x.itertext()) for x in ET.fromstring(z.read('xl/sharedStrings.xml'))]
        root=ET.fromstring(z.read(f'xl/worksheets/sheet{index}.xml'))
        return [[strings[int(c.find('s:v',NS).text)] if c.get('t')=='s' else (c.findtext('s:v','',NS)) for c in r] for r in root.findall('.//s:sheetData/s:row',NS)]

def fixture():
    r=Run({'url':'https://fixture.invalid/'})
    for status in ('Passed','Failed','Needs Review','Blocked','Skipped'):
        r.add('Accessibility' if status=='Failed' else 'Functional','/products','Fixture '+status,'Expected result','Actual '+status,status,severity='High' if status=='Failed' else 'Informational')
    r.coverage={'pages':[{'id':'P1','name':'Unreached cart','url':'https://fixture.invalid/cart','status':'Queued','reason':'Scan limit reached','screen_sizes':'Not run'}, {'id':'P2','name':'Products','url':'https://fixture.invalid/products','status':'Checked','reason':'Some checks incomplete','screen_sizes':'Not completed','screen_size_counts':{'planned':2,'checked':1},'viewport_details':[{'width':360,'height':800,'status':'Blocked','reason':'Resize timed out'}]}]}
    r.discovery['testing_document']={'sections':[{'id':'DOC-001','title':'Checkout','requirements':['Verify order totals']}]}
    r.discovery['single_pass']={'document_cases':[{'id':'D1','key':'k1','kind':'functional','name':'Read cart','page':'/cart','status':'Blocked','reason':'Not reached'}]}
    r.discovery['document_plan']={'functional':[{'id':'D1','key':'k1','name':'Read cart','page':'/cart'},{'id':'D2','key':'k2','name':'Check tax','page':'/checkout'}],'endpoints':[{'method':'GET','path':'/missing'}]}
    r.state='Completed — coverage limits apply';r.save();return r

def test_export_all_outcomes_and_coverage(local_data):
    r=fixture();result=read_results(r.path)
    path=generate(result,r.path);assert workbook_current(path)
    assert len(sheet_rows(path,2))==6
    assert len(sheet_rows(path,3))==2
    assert len(sheet_rows(path,4))==4
    assert {row[4] for row in sheet_rows(path,2)[1:]}=={'Passed','Failed','Needs Review','Blocked','Skipped'}
    assert any('Unreached cart' in row and 'Not tested' in row for row in sheet_rows(path,5))
    assert any('Resize timed out' in row for row in sheet_rows(path,5))
    assert any('Verify order totals' in row for row in sheet_rows(path,5))
    assert any('Check tax' in row for row in sheet_rows(path,5))
    assert sum('Read cart' in row for row in sheet_rows(path,5))==1
    assert 'No functional errors identified' in ' '.join(sheet_rows(path,1)[-1])
    from pypdf import PdfReader
    pdf=' '.join(' '.join(p.extract_text() for p in PdfReader(build_bounded(r.path)).pages).split())
    for word in ['Fixture Failed','Fixture Blocked','Fixture Skipped','Fixture Needs Review','Unreached cart','Verify order totals','Resize timed out']:
        assert word in pdf,word
    assert 'Fixture Passed' not in pdf
    w=Worker();assert w.restore_latest(r.id);data=w.snapshot()
    assert data['summary']==counts(result)
    assert any('Verify order totals' in row for row in data['coverage_gaps'])
    assert any('Check tax' in row for row in data['coverage_gaps'])

def test_legacy_workbook_upgrade_keeps_checked_defect(local_data):
    r=Run({});r.add('Functional','/products','Save failed','Success','HTTP 500','Failed',severity='High',evidence=['REQ-1']);r.save()
    from functional_report import functional_rows
    rows=functional_rows(r.checks);assert len(rows)==1
    path=r.path/'AuditPilot_Report.xlsx';write_tracker([rows[0]+[True]],path)
    assert not workbook_current(path)
    generate(r.result(),r.path);assert workbook_current(path);assert existing_rows(path)[0][4] is True

def test_latest_journal_and_ledger_recovery(local_data):
    r=fixture();r.add('API','/late','Late check','200','timeout','Blocked');(r.path/'single-pass.json').write_text(json.dumps({'document_cases':[{'id':'D1','name':'Recovered case','status':'Blocked','reason':'Interrupted'}]}))
    result=read_results(r.path);assert result['summary']['Blocked']==2
    assert any('Recovered case' in row for row in gaps(result))

def test_workflow_later_failure_and_blocked_not_hidden():
    assert workflow_outcome([{'status':'Passed'},{'status':'Failed','steps':[{'status':'Failed','actual':'Server rejected'}]}])==('Failed','1 Passed, 1 Failed. Server rejected')
    assert workflow_outcome([{'status':'Passed'},{'status':'Running'}])[0]=='Blocked'
    assert workflow_outcome([])[0]=='Blocked'
