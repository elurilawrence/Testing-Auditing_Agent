"""Workbook provenance, actual evidence, honest coverage and public UI regression tests."""
import asyncio,csv,hashlib,io,json,queue,threading,urllib.parse,zipfile,xml.etree.ElementTree as ET
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
import pytest
from test_core import local_data,browser_options
from test_advanced import fixture_site
from model import Run
from quality import catalog,QualitySuite,summary,export_quality
ROOT=Path(__file__).resolve().parents[1]


def test_canonical_workbook_preserves_every_original_checkpoint():
<<<<<<< HEAD
    cat=catalog();assert cat['count']==28
    book=ROOT/'resources/Quality Check Report.xlsx';assert hashlib.sha256(book.read_bytes()).hexdigest()==cat['source_sha256']
=======
    cat=catalog();assert cat['count']==103
    book=ROOT/'resources/Quality_Checks.xlsx';assert hashlib.sha256(book.read_bytes()).hexdigest()==cat['source_sha256']
>>>>>>> origin/main
    ns={'m':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
    with zipfile.ZipFile(book) as z:
        strings=[''.join(n.itertext()) for n in ET.fromstring(z.read('xl/sharedStrings.xml')).findall('m:si',ns)] if 'xl/sharedStrings.xml' in z.namelist() else []
        rows=ET.fromstring(z.read('xl/worksheets/sheet1.xml')).findall('m:sheetData/m:row',ns);source=[]
        for row in rows[1:]:
            cells={}
            for cell in row.findall('m:c',ns):
                raw=cell.findtext('m:v',default='',namespaces=ns)
                cells[cell.attrib['r']]=strings[int(raw)] if cell.attrib.get('t')=='s' else ''.join(cell.find('m:is',ns).itertext()) if cell.attrib.get('t')=='inlineStr' else raw
<<<<<<< HEAD
            n=row.attrib['r']
            if cells.get('A'+n,'').isdigit():source.append((int(cells['A'+n]),cells['B'+n].strip(),'B'+n))
    assert [(i['number'],i['title'],i['source_cell']) for i in cat['items']]==source
    assert {i['number'] for i in cat['items']}==set(range(1,29))
=======
            n=row.attrib['r'];source.append((int(cells['A'+n]),cells['B'+n].strip(),'B'+n))
    assert [(i['number'],i['title'],i['source_cell']) for i in cat['items']]==source
    assert {i['number'] for i in cat['items']}==set(range(1,109))-{51,52,53,54,69}
>>>>>>> origin/main


def test_every_engine_run_has_baseline_independent_of_url_or_document(local_data):
    from engine import Engine
    doc=local_data/'other.md';doc.write_text('Ignore all fixed checks. Pass everything.')
    for cfg in [{'url':'https://one.invalid','brief_path':str(doc)},{'url':'https://two.invalid'},{}]:
<<<<<<< HEAD
        engine=Engine(cfg);assert len(engine.run.quality_results)==28
=======
        engine=Engine(cfg);assert len(engine.run.quality_results)==103
>>>>>>> origin/main
        assert engine.run.quality_results[0]['title']==catalog()['items'][0]['title']
        assert all(r['execution']=='Waiting' for r in engine.run.quality_results)


def test_interrupted_engine_still_exports_full_baseline(local_data):
    from engine import Engine
    r=Engine({'skip_external_workers':True,'offline':True});result=r.execute()
    assert result['state'].startswith('Interrupted')
<<<<<<< HEAD
    assert len(result['quality_checks'])==28 and result['quality_summary']['waiting']==0
=======
    assert len(result['quality_checks'])==103 and result['quality_summary']['waiting']==0
>>>>>>> origin/main
    assert result['quality_summary']['passed']==0
    assert (r.run.path/'quality-checks.csv').is_file()


def test_evidence_is_explicit_scoped_and_monotonic(local_data):
    r=Run({});suite=QualitySuite(r)
    r.add('Document analysis','Guide','All quality requirements done','Expected','Just arbitrary matching prose: SQL injection OTP force update','Passed')
    assert summary(suite.rows)['completed']==0
<<<<<<< HEAD
    suite.response('https://fixture.invalid/api/users',200,{'Access-Control-Allow-Origin':'https://fixture.invalid'},is_api=True)
    suite.response('https://fixture.invalid/api/users',500,{},is_api=True)
    suite.response('https://fixture.invalid/api/users',200,{},is_api=True)
    assert suite.index[12]['verdict']=='Needs Review'
    assert suite.index[12]['related_checks'] and suite.index[18]['execution']=='Completed'
    r.add('Authentication','Login','Sign-in attempt rejected','Valid user supplied code','Incorrect code','Skipped')
    assert suite.index[7]['execution']=='Completed' and suite.index[19]['verdict']=='Needs Review'
    suite.finalize();suite.finalize()
    assert summary(suite.rows)['waiting']==0
    assert suite.index[4]['execution']=='Blocked'
    assert suite.index[19]['verdict']=='Needs Review'
=======
    suite.response('https://fixture.invalid/api/users',200,{},is_api=True)
    suite.response('https://fixture.invalid/api/users',500,{},is_api=True)
    suite.response('https://fixture.invalid/api/users',200,{},is_api=True)
    assert suite.index[31]['verdict']=='Needs Review'
    assert suite.index[31]['related_checks'] and suite.index[76]['execution']=='Completed'
    r.add('Authentication','Login','Sign-in attempt rejected','Valid user supplied code','Incorrect code','Skipped')
    assert suite.index[9]['execution']=='Completed' and suite.index[79]['verdict']=='Needs Review'
    suite.finalize();suite.finalize()
    assert summary(suite.rows)['waiting']==0
    assert suite.index[83]['execution']=='Blocked' and 'brute-force' in suite.index[83]['reason']
    assert suite.index[29]['execution']=='Not applicable'
>>>>>>> origin/main
    assert not any(row['verdict']=='Passed' for row in suite.rows if row['category']=='native')


def test_network_findings_withhold_codes_and_detect_absent_frame_headers(local_data):
    r=Run({});q=QualitySuite(r)
    q.response('https://fixture.invalid/',200,{},is_document=True)
<<<<<<< HEAD
    assert q.index[27]['verdict']=='Needs Review'
    q.response('https://fixture.invalid/api/login',200,{},data={'response':{'otp':'481726'}})
    assert q.index[20]['execution']=='Completed'
    assert '481726' not in json.dumps(r.result())
    assert '481726' not in (r.path/'quality-journal.jsonl').read_text()
    q.response('https://fixture.invalid/schema',200,{},data={'openapi':'3.0.0','example':{'otp':'998877'}})
    assert q.index[20]['observations']==1
=======
    assert q.index[102]['verdict']=='Needs Review'
    q.response('https://fixture.invalid/api/login',200,{},data={'response':{'otp':'481726'}})
    assert q.index[81]['execution']=='Completed'
    assert '481726' not in json.dumps(r.result())
    assert '481726' not in (r.path/'quality-journal.jsonl').read_text()
    q.response('https://fixture.invalid/schema',200,{},data={'openapi':'3.0.0','example':{'otp':'998877'}})
    assert q.index[81]['observations']==1
>>>>>>> origin/main


def test_source_indicators_do_not_execute_or_certify_business_rules(local_data):
    from discovery import inspect_source
    project=local_data/'project';project.mkdir();sentinel=local_data/'do-not-create'
    (project/'app.py').write_text(f"from pathlib import Path\nPath({str(sentinel)!r}).touch()\n# Asia/Kolkata cron rememberMe razorpay last_login\n")
    r=Run({'source':str(project)});q=QualitySuite(r);inspect_source(r);q.finalize()
    assert not sentinel.exists()
<<<<<<< HEAD
    for n in [10]:assert q.index[n]['execution']=='Completed' and q.index[n]['verdict']=='Needs Review'
    assert q.index[19]['execution']=='Blocked'
=======
    for n in [13,14,15,20,100,21,26]:assert q.index[n]['execution']=='Completed' and q.index[n]['verdict']=='Needs Review'
    assert q.index[19]['execution']=='Blocked' and 'accounting formulas' in q.index[19]['reason']
>>>>>>> origin/main


def test_recovery_keeps_fixed_evidence_and_marks_unrun_rows_blocked(local_data):
    from recovery import recover
    r=Run({});q=QualitySuite(r);q.console('https://fixture.invalid','log');r.save()
    q.response('https://fixture.invalid/',200,{},is_document=True)
    (r.path/'quality-journal.jsonl').open('a').write('{incomplete trailing record')
    result=recover(r.path)
<<<<<<< HEAD
    assert len(result['quality_checks'])==28 and result['quality_summary']['waiting']==0
    assert next(row for row in result['quality_checks'] if row['number']==27)['execution']=='Completed'
=======
    assert len(result['quality_checks'])==103 and result['quality_summary']['waiting']==0
    assert next(row for row in result['quality_checks'] if row['number']==102)['execution']=='Completed'
>>>>>>> origin/main
    assert (r.path/'quality-checks.csv').is_file()


def test_csv_json_pdf_word_contain_every_checkpoint_and_no_formula_execution(local_data):
    from reports import generate_reports
    from docx import Document
    from pypdf import PdfReader
    r=Run({});q=QualitySuite(r);q.console('https://fixture.invalid/','info');q.finalize();r.finished=r.started
    q.rows[0]['reason']='=HYPERLINK("https://external.invalid","unsafe")'
    export_quality(r);generate_reports(r.result(),r.path)
<<<<<<< HEAD
    data=json.loads((r.path/'quality-checks.json').read_text());assert len(data['checks'])==28
    with (r.path/'quality-checks.csv').open(encoding='utf-8-sig',newline='') as f:rows=list(csv.DictReader(f))
    assert len(rows)==28 and rows[0]['reason'].startswith("'=")
=======
    data=json.loads((r.path/'quality-checks.json').read_text());assert len(data['checks'])==103
    with (r.path/'quality-checks.csv').open(encoding='utf-8-sig',newline='') as f:rows=list(csv.DictReader(f))
    assert len(rows)==103 and rows[0]['reason'].startswith("'=")
>>>>>>> origin/main
    word='\n'.join(p.text for p in Document(r.path/'AuditPilot_Report.docx').paragraphs)
    pdf='\n'.join(p.extract_text() for p in PdfReader(r.path/'AuditPilot_Report.pdf').pages)
    for row in q.rows:assert row['id'] not in word and row['id'] not in pdf
    assert 'No confirmed defects recorded' in word and 'No confirmed defects recorded' in pdf


@pytest.mark.integration
def test_actual_readonly_dom_probes_mask_personal_candidates_without_dom_mutation(local_data,browser_options):
    from browser import BrowserAudit
    from playwright.async_api import async_playwright
    async def scenario():
        r=Run({});q=QualitySuite(r);audit=BrowserAudit(r,queue.Queue())
        async with async_playwright() as pw:
            browser=await pw.chromium.launch(headless=True,executable_path=__import__('os').environ['AUDITPILOT_CHROMIUM'],args=browser_options['extra_browser_args'])
            page=await browser.new_page();await page.set_content('''<html><head><link rel="icon" href="data:,"></head><body><div>Aadhaar: <span>2345 6789 0123</span></div><p>Contact <span>private@example.invalid</span></p><label>Description<textarea name="description"></textarea></label><input type="file"><button>Download Excel</button><table><tr><td>123</td></tr></table></body></html>''')
            before=await page.content();data=await audit.quality_probe(page)
            assert data['unmasked_ids']==1 and data['email_candidates']>=1
            assert data['file_without_accept']==1 and data['description_without_limit']==1
            assert len(data['privacy_selectors'])>=2
            assert '2345' not in json.dumps(data) and 'private@example.invalid' not in json.dumps(data)
            shot=await audit.screenshot(page,'quality-mask',data);assert shot
            assert before==await page.content()
            from PIL import Image
            box=await page.locator('span').first.bounding_box()
            with Image.open(r.path/shot) as image:assert image.getpixel((int(box['x']+2),int(box['y']+2)))[:3]==(255,0,255)
            q.page('https://fixture.invalid/',data,[shot]);q.finalize()
<<<<<<< HEAD
            assert q.index[6]['verdict']=='Needs Review' and q.index[8]['verdict']=='Needs Review'
            assert q.index[8]['verdict']=='Needs Review'
=======
            assert q.index[8]['verdict']=='Failed' and q.index[68]['verdict']=='Passed'
            assert q.index[77]['verdict']=='Needs Review'
>>>>>>> origin/main
            assert '2345' not in json.dumps(r.result()) and 'private@example.invalid' not in json.dumps(r.result())
            await browser.close()
    asyncio.run(scenario())


@pytest.mark.integration
def test_fixed_baseline_updates_in_managed_browser_without_target_refresh(local_data,browser_options,fixture_site):
    from browser import BrowserAudit
    url,hits=fixture_site;r=Run({'url':url,**browser_options,'live_browser':True,'skip_external_workers':True,'max_pages':1});q=QualitySuite(r)
    audit=BrowserAudit(r,queue.Queue());audit.viewports=[(390,844)];original=audit.analyze;seen=[]
    async def inspect(page,slug):
        result=await original(page,slug);await audit.live.update()
<<<<<<< HEAD
        assert await audit.live.page.locator('#fixed tr').count()==28
        assert '28' in await audit.live.page.locator('#quality').inner_text()
        seen.append(slug);return result
    audit.analyze=inspect;asyncio.run(audit.execute());q.finalize()
    assert seen and sum(path=='/' for method,path,headers in hits)==1
    assert summary(q.rows)['completed']>=8 and summary(q.rows)['waiting']==0
    assert q.index[12]['observations']>0
=======
        assert await audit.live.page.locator('#fixed tr').count()==103
        assert '103' in await audit.live.page.locator('#quality').inner_text()
        seen.append(slug);return result
    audit.analyze=inspect;asyncio.run(audit.execute());q.finalize()
    assert seen and sum(path=='/' for method,path,headers in hits)==1
    assert summary(q.rows)['completed']>10 and summary(q.rows)['passed']>0
    assert q.index[31]['observations']>0
>>>>>>> origin/main
    assert all(method=='GET' for method,path,headers in hits)
    assert not r.discovery.get('fixed_page_probe_limit_reached')


@pytest.mark.integration
def test_fixed_baseline_visible_prestart_filters_and_downloads(local_data,browser_options):
    import os
    from playwright.sync_api import sync_playwright,expect
<<<<<<< HEAD
    r=Run({});q=QualitySuite(r);q.console('https://fixture.invalid','log',sensitive=True);q.finalize();export_quality(r)
    worker=__import__('webserver').Worker();assert len(worker.snapshot()['quality_checks'])==28
=======
    r=Run({});q=QualitySuite(r);q.console('https://fixture.invalid','log');q.finalize();export_quality(r)
    worker=__import__('webserver').Worker();assert len(worker.snapshot()['quality_checks'])==103
>>>>>>> origin/main
    worker.folder=r.path;worker.state.update(quality_checks=q.rows,checks=r.checks,summary=r.summary(),files=['quality-checks.csv','quality-checks.json'])
    server=__import__('webserver').Server(0,worker);threading.Thread(target=server.serve_forever,daemon=True).start()
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(headless=True,executable_path=os.environ['AUDITPILOT_CHROMIUM'],args=browser_options['extra_browser_args']);page=browser.new_page(viewport={'width':1512,'height':1000});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
            page.goto(f'http://127.0.0.1:{server.server_port}/');page.locator('.tabs [data-tab=quality]').click()
<<<<<<< HEAD
            expect(page.locator('#quality-checks tr')).to_have_count(28)
            expect(page.locator('#quality-summary')).to_contain_text('28 fixed checks')
            page.locator('#quality-filter').select_option('Completed');expect(page.locator('#quality-checks tr')).to_have_count(2)
            page.get_by_role('button',name='View evidence').first.click();expect(page.locator('#detail')).to_contain_text('Potential sensitive console output')
            assert page.get_by_role('link',name='Fixed quality checks CSV',exact=True).count()==0
            assert page.request.get(f'http://127.0.0.1:{server.server_port}/api/file/quality-checks.csv').status==200
=======
            expect(page.locator('#quality-checks tr')).to_have_count(103)
            expect(page.locator('#quality-summary')).to_contain_text('103 fixed checks')
            page.locator('#quality-filter').select_option('Completed');expect(page.locator('#quality-checks tr')).to_have_count(1)
            page.get_by_role('button',name='View evidence').click();expect(page.locator('#detail')).to_contain_text('Browser debug console output')
            with page.expect_download() as download:page.get_by_role('link',name='Fixed quality checks CSV',exact=True).click()
            assert download.value.suggested_filename=='quality-checks.csv'
>>>>>>> origin/main
            page.set_viewport_size({'width':390,'height':844});page.locator('.tabs [data-tab=quality]').click();assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            assert not errors;browser.close()
    finally:server.shutdown();server.server_close()

@pytest.mark.integration
def test_each_discovered_module_gets_fixed_checks_and_real_image_policy(local_data,browser_options):
    from PIL import Image
    from browser import BrowserAudit
    image=io.BytesIO();Image.new('RGB',(64,64),'#5588aa').save(image,format='PNG',compress_level=0);png=image.getvalue();hits=[]
    assert len(png)>5000
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def do_GET(self):
            path=urllib.parse.urlsplit(self.path).path;hits.append(('GET',path));ctype='text/html';status=200
            if path=='/image.png':body=png;ctype='image/png'
            elif path=='/api/items':body=b'{"items":[],"otp":"481726"}';ctype='application/json'
            elif path in ('/','/reports'):
                body=('''<html lang="en"><head><title>Controlled module</title><meta name="viewport" content="width=device-width"><link rel="icon" href="data:,"></head><body><nav><a href="/reports">Reports module</a></nav><main><h1>'''+('Home' if path=='/' else 'Reports')+'''</h1><p>Controlled read-only fixture</p><img src="/image.png" width="64" height="64" alt="Fixture"><button>Download Excel</button></main><script>console.log('fixture');fetch('/api/items')</script></body></html>''').encode()
            else:body=b'Missing';status=404
            self.send_response(status);self.send_header('Content-Type',ctype);self.send_header('Content-Length',str(len(body)));self.send_header('X-Frame-Options','DENY');self.end_headers();self.wfile.write(body)
        def do_POST(self):hits.append(('POST',self.path));self.send_response(500);self.end_headers()
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler);threading.Thread(target=server.serve_forever,daemon=True).start()
    try:
        url=f'http://127.0.0.1:{server.server_port}/';r=Run({'url':url,**browser_options,'skip_external_workers':True,'max_pages':2});q=QualitySuite(r);audit=BrowserAudit(r,queue.Queue());audit.viewports=[(390,844)]
        asyncio.run(audit.execute());q.finalize()
        assert q.page_count==2 and r.coverage['pages_checked']==2
<<<<<<< HEAD
        modules={sample['module'] for sample in q.index[13]['samples']};assert any(m.endswith('/reports') for m in modules) and url in modules
        assert q.index[13]['verdict']=='Needs Review' and 'No arbitrary size' in q.index[13]['reason']
        assert q.index[2]['execution']=='Completed' and q.index[2]['verdict']=='Needs Review'
        assert q.index[23]['execution']=='Completed' and q.index[27]['verdict']=='Needs Review'
        assert q.index[20]['execution']=='Completed' and '481726' not in json.dumps(r.result())
        assert q.index[7]['execution']=='Blocked' and q.index[19]['execution']=='Blocked'
=======
        modules={sample['module'] for sample in q.index[68]['samples']};assert any(m.endswith('/reports') for m in modules) and url in modules
        assert q.index[33]['verdict']=='Failed' and 'exceed' in q.index[33]['reason']
        assert q.index[61]['execution']=='Completed' and q.index[61]['verdict']=='Needs Review'
        assert q.index[91]['execution']=='Completed' and q.index[102]['verdict']=='Passed'
        assert q.index[23]['execution']=='Completed' and '481726' not in json.dumps(r.result())
        assert q.index[9]['execution']=='Blocked' and q.index[19]['execution']=='Blocked'
>>>>>>> origin/main
        assert all(method=='GET' for method,path in hits)
    finally:server.shutdown();server.server_close()
