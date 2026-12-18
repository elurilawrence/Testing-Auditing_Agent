import asyncio,datetime as dt,io,json,queue,threading
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import pytest
from test_core import local_data,browser_options
from model import Run
from casebook import Case
from functional_report import functional_rows
from fallback_pdf import generate
from functional_actions import excel_content,FunctionalActions
from audit_scope import validate_attestation
from pypdf import PdfReader
from openpyxl import Workbook

def workbook():
    w=Workbook();w.active.append(['Name','Status']);w.active.append(['Synthetic','Active']);out=io.BytesIO();w.save(out);return out.getvalue()

def test_simple_four_columns_and_recorded_steps(local_data):
    r=Run({'url':'https://fixture.invalid/'})
    c=Case(r,'Invalid email validation','https://fixture.invalid/records/add',template='TC-001',inputs={'Email':'invalid-email'})
    c.step('Enter field','Email','invalid-email',expected='Reject invalid email',actual='Entered')
    c.step('Click Save',expected='Reject invalid email',actual='Accepted',status='Failed')
    c.check('Validation / UI','Invalid email accepted','Reject invalid email','Form accepted invalid email. <input>','Failed')
    r.add('Accessibility','/records','Color contrast issue','Contrast','Too low','Failed',severity='High')
    r.add('API','/records','Pending request','HTTP 200','Not sent','Blocked')
    rows=functional_rows(r.checks);assert len(rows)==1 and len(rows[0])==4
    assert 'TC-001' in rows[0][3] and 'invalid-email' in rows[0][3] and 'Click Save' in rows[0][3] and '<input>' not in rows[0][1]
    p=generate(r.result(),r.path);text='\n'.join(x.extract_text() for x in PdfReader(p).pages)
    assert all(x in text for x in ('Sl. No.','Executed Test Case','Invalid email accepted','Click Save','/records/add'))
    assert 'Color contrast' not in text and 'Pending request' not in text

def test_spreadsheet_reader_and_declaration(local_data):
    p=local_data/'fixture.xlsx';p.write_bytes(workbook());assert excel_content(p)==[['Name','Status'],['Synthetic','Active']]
    p.write_bytes(b'not xlsx');with_error=False
    try:excel_content(p)
    except Exception:with_error=True
    assert with_error
    data={'schema':1,'environment':'isolated-testing','origin':'http://localhost:4200','expires':(dt.datetime.now(dt.timezone.utc)+dt.timedelta(hours=1)).isoformat(),'allow':['functional-download'],'functional_paths':['/api/export']}
    assert validate_attestation(data,data['origin'],True)['functional_paths']==['/api/export']
    data['functional_paths']=['/api/../export'];
    with pytest.raises(ValueError):validate_attestation(data,data['origin'],True)

@pytest.mark.integration
def test_real_browser_functional_controls_and_excel(local_data,browser_options):
    import os,base64
    from browser import BrowserAudit
    from navigation import Explorer
    from playwright.async_api import async_playwright
    root='http://fixture.invalid/'
    async def scenario():
        r=Run({'url':root});a=BrowserAudit(r,queue.Queue());r.active_policy=validate_attestation({'schema':1,'environment':'isolated-testing','origin':root,'expires':(dt.datetime.now(dt.timezone.utc)+dt.timedelta(hours=1)).isoformat(),'allow':['functional-controls','functional-download','functional-upload'],'functional_paths':['/api/export','/api/upload']},root,True)
        async with async_playwright() as pw:
            b=await pw.chromium.launch(executable_path=os.environ['AUDITPILOT_CHROMIUM'],headless=True,args=browser_options['extra_browser_args']);a.context=await b.new_context(accept_downloads=True,service_workers='block');a.page=await a.context.new_page();a.crawler=Explorer(a)
            data=base64.b64encode(workbook()).decode()
            body='<main><h1>Records</h1><label>Email<input type="email" required></label><a download="records.xlsx" href="data:application/vnd.openxmlformats-officedocument.spreadsheetml.sheet;base64,'+data+'">Get Template</a></main>'
            # Browser navigation to HTTP is blocked by the execution host. Use a local DOM
            # and data-URL download to exercise the actual control/file assertions.
            plan={'functional':[{'id':'TC-001','name':'Invalid email','page':'/','kind':'controls','steps':[{'action':'fill','label':'Email','value':'bad-email'},{'action':'assert_invalid','label':'Email'}]}, {'id':'TC-002','name':'Get Template','page':'/','kind':'download','button':'Get Template','endpoint':'/api/export','format':'xlsx','headers':['Name','Status'],'row_count':1},{'id':'TC-003','name':'Wrong template columns','page':'/','kind':'download','button':'Get Template','endpoint':'/api/export','format':'xlsx','headers':['Different']}]}
            runner=FunctionalActions(a,plan)
            async def fixture_open(item,case):
                await a.page.set_content(body);case.step('Open fixture page',expected='Module opens',actual='Module opened')
            runner.open=fixture_open
            await runner.execute();statuses={c['title']:c['status'] for c in r.checks if c['category'].startswith('Functional')};assert statuses=={'Invalid email':'Passed','Get Template':'Passed','Wrong template columns':'Failed'},r.checks
            assert len(functional_rows(r.checks))==1
            await b.close()
    asyncio.run(scenario())

def test_upload_gate_accepts_only_exact_synthetic_file(local_data):
    from types import SimpleNamespace
    from functional_actions import TransferGate
    root='http://fixture.invalid/';frame=object();r=Run({'url':root});r.active_policy=validate_attestation({'schema':1,'environment':'isolated-testing','origin':root,'expires':(dt.datetime.now(dt.timezone.utc)+dt.timedelta(hours=1)).isoformat(),'allow':['functional-upload'],'functional_paths':['/api/upload']},root,True)
    audit=SimpleNamespace(run=r,root=root,page=SimpleNamespace(main_frame=frame));data=workbook()
    def req(path='/api/upload',content=data):
        raw=b'--test\r\nContent-Disposition: form-data; name="file"; filename="auditpilot-fixture.xlsx"\r\nContent-Type: application/octet-stream\r\n\r\n'+content+b'\r\n--test--\r\n'
        return SimpleNamespace(method='POST',url=root.rstrip('/')+path,frame=frame,post_data_buffer=raw,headers={'content-type':'multipart/form-data; boundary=test'})
    gate=TransferGate(audit,'POST','/api/upload',data)
    assert not gate.allows(req('/api/other'));assert not gate.allows(req(content=b'other'));assert gate.allows(req());assert not gate.allows(req())
