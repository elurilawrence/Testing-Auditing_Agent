import asyncio,threading,zipfile,xml.etree.ElementTree as ET
from test_core import local_data
from model import Run
from casebook import Case
from functional_report import functional_rows
from execution_diagnostics import analyze
from excel_report import generate,recover
from control_recovery import unique_visible,ControlUnavailable
import pytest

def fixture():
    r=Run({'url':'https://fixture.invalid'})
    c=Case(r,'Excel export','https://fixture.invalid/reports',template='TC-001',inputs={'filter':'Active'})
    c.step('Click Download Excel',expected='File downloads',actual='HTTP 500',status='Failed')
    c.check('Functional / Download','Excel export fails','File downloads','HTTP 500','Failed')
    r.add('Functional / Document controls','/reports','Field unavailable','Field ready','Control not uniquely visible: Filter','Blocked')
    r.add('Accessibility','/reports','Color contrast','Readable','Too low','Failed')
    r.add('Functional / Download','/reports','Legacy export','File downloads','File did not download.','Failed')
    r.add('Functional / Document controls','/reports','Import','Upload','Requires disposable authorization','Blocked')
    r.save();return r

def test_diagnostics_does_not_hide_real_bugs(local_data):
    r=fixture();d=analyze(r.checks)
    assert d['counts']=={'Application bug':1,'Agent execution failure':1,'Other failed check':1,'Needs verification':1,'Blocked / skipped':1}
    assert r.summary()['Failed']==3 and len(functional_rows(r.checks))==1
    assert d['agent_failure_count']==1 and len(d['cases'])==5

def test_native_checkbox_conditional_format_and_formulas(local_data):
    r=fixture();p=generate(r.result(),r.path)
    with zipfile.ZipFile(p) as z:
        assert z.testzip() is None
        sheet=z.read('xl/worksheets/sheet1.xml').decode();styles=z.read('xl/styles.xml').decode();strings=z.read('xl/sharedStrings.xml').decode()
        assert 'xl/featurePropertyBag/featurePropertyBag.xml' in z.namelist()
        assert 'Checkbox' in z.read('xl/featurePropertyBag/featurePropertyBag.xml').decode()
        assert 'COUNTIF(E8:E8,TRUE)' in sheet and sheet.count('$E8=TRUE')==5
        assert '9ED8B2' in styles and 'Color contrast' in strings
        assert 'Click Download Excel' in strings and 'TC-001' in strings
        assert 'File did not download.' in strings
        from test_stage2_report_coverage import sheet_rows
        first=' '.join(' '.join(row) for row in sheet_rows(p,1))
        assert 'Color contrast' not in first and 'File did not download.' not in first
        assert 'r="E8"' in sheet and 't="b"' in sheet
    first=p.read_bytes();assert recover(r.path)==p and first==p.read_bytes()

def test_empty_report(local_data):
    r=Run({});p=generate(r.result(),r.path)
    with zipfile.ZipFile(p) as z:assert 'No functional errors identified' in z.read('xl/sharedStrings.xml').decode()

class MockLocator:
    def __init__(self,counts):self.counts=list(counts);self.n=0
    async def count(self):v=self.counts[min(self.n,len(self.counts)-1)];self.n+=1;return v
    def nth(self,i):return self
    async def is_visible(self):return True

def test_delayed_binding_and_ambiguity():
    async def go():
        attempts=[];loc=MockLocator([0,0,1]);got=await unique_visible([('Exact',loc)],'Name',timeout=1,record=attempts.append)
        assert got is loc and attempts[0]['attempts']==3
        other=MockLocator([1]);
        with pytest.raises(ControlUnavailable):await unique_visible([('Exact',MockLocator([2])),('Fallback',other)],'Name',timeout=.1)
        assert other.n==0
    asyncio.run(go())

def test_saved_download_endpoints(local_data):
    import urllib.request,urllib.error,http.cookiejar,json
    from webserver import Server,Worker
    r=fixture();worker=Worker();worker.folder=r.path;worker.state.update(checks=r.checks,summary=r.summary(),run_id=r.id)
    server=Server(0,worker);threading.Thread(target=server.serve_forever,daemon=True).start()
    base=f'http://127.0.0.1:{server.server_port}'
    try:
        opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        with pytest.raises(urllib.error.HTTPError) as error:opener.open(base+'/api/report/excel')
        assert error.value.code==401
        opener.open(base+'/').close()
        with opener.open(base+'/api/report/excel?run='+r.id) as res:
            assert res.headers['Content-Type'].endswith('spreadsheetml.sheet') and res.read(2)==b'PK'
        with opener.open(base+'/api/report/diagnostics?run='+r.id) as res:
            assert json.load(res)['agent_failure_count']==1
        worker.state['running']=True
        with pytest.raises(urllib.error.HTTPError) as error:opener.open(base+'/api/report/excel?run='+r.id)
        assert error.value.code==409
    finally:server.shutdown();server.server_close()


def test_pdf_and_excel_share_verified_functional_cases(local_data):
    from pypdf import PdfReader
    from report_task import build_bounded

    run = fixture()
    pdf = build_bounded(run.path)
    workbook = generate(run.result(), run.path)
    with zipfile.ZipFile(workbook) as archive:
        strings = archive.read("xl/sharedStrings.xml").decode()
    report = " ".join(page.extract_text() for page in PdfReader(pdf).pages)
    for output in (strings, report):
        assert "TC-001" in output and "Click Download Excel" in output
        assert "Legacy export" in output and "Color contrast" in output
