import asyncio,csv,io,json,threading,zipfile
from pathlib import Path
from unittest.mock import AsyncMock
from types import SimpleNamespace
import pytest
from test_core import local_data,browser_options
from briefs import decode_document,outline,extract_project
from documentation import document_tasks,export_bundle
from model import Run
from discovery import inspect_source
from webserver import Worker,Server

ROOT=Path(__file__).resolve().parents[1]

def archive(path,files):
    with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as z:
        for name,data in files.items():z.writestr(name,data)
    return path

def test_default_prompt_outline_exact_sections():
    text=decode_document(ROOT/'resources'/'Testing_Prompt.md');rows=outline(text)
<<<<<<< HEAD
    assert len(rows)==8
    assert rows[0]['title']=='Application overview' and rows[-1]['title']=='Execution prerequisites and unsupported flows'
=======
    assert len(rows)==25
    assert rows[0]['title']=='Role and Objective' and rows[-1]['title']=='Mandatory Analysis Instructions'
>>>>>>> origin/main

def test_text_encodings_html_and_unsupported(tmp_path):
    p=tmp_path/'test.txt';p.write_text('1. Login\n- Valid identity',encoding='utf-16')
    assert 'Valid identity' in decode_document(p)
    h=tmp_path/'test.html';h.write_text('<h2>1. Login</h2><script>steal()</script><p>Check this</p>')
    assert 'steal' not in decode_document(h)
    p=tmp_path/'test.doc';p.write_bytes(b'oldbinary')
    with pytest.raises(ValueError,match='Unsupported'):decode_document(p)

@pytest.mark.parametrize('ext,name,xml',[
 ('.docx','word/document.xml','<document><p>1. Authentication</p><p>2. APIs</p></document>'),
 ('.pptx','ppt/slides/slide1.xml','<slide><p>1. Authentication</p><p>2. APIs</p></slide>'),
 ('.odt','content.xml','<document><p>1. Authentication</p><p>2. APIs</p></document>')])
def test_office_formats(tmp_path,ext,name,xml):
    p=archive(tmp_path/('brief'+ext),{name:xml})
    assert len(outline(decode_document(p)))==2

def test_xlsx_resolves_shared_strings(tmp_path):
    p=archive(tmp_path/'brief.xlsx',{'xl/sharedStrings.xml':'<sst><si><t>1. Authentication</t></si></sst>','xl/worksheets/sheet1.xml':'<worksheet><row><c t="s"><v>0</v></c></row></worksheet>'})
    assert decode_document(p)=='1. Authentication'

def test_pdf_text_and_locked_and_rtf(tmp_path):
    from reportlab.pdfgen import canvas
    p=tmp_path/'text.pdf';c=canvas.Canvas(str(p));c.drawString(20,700,'1. Authentication');c.save()
    assert 'Authentication' in decode_document(p)
    from pypdf import PdfWriter
    locked=tmp_path/'locked.pdf';w=PdfWriter();w.add_blank_page(width=100,height=100);w.encrypt('fixture');w.write(locked)
    with pytest.raises(ValueError,match='Password-protected'):decode_document(locked)
    p=tmp_path/'brief.rtf';p.write_text(r'{\rtf1\ansi 1. Authentication\par 2. APIs}')
    assert 'Authentication' in decode_document(p)

def test_safe_archive_nested_limits_and_no_execution(tmp_path):
    nested=archive(tmp_path/'nested.zip',{'app.py':'raise RuntimeError("must not execute")'})
    source=archive(tmp_path/'source.zip',{'nested.zip':nested.read_bytes(),'routes.js':'app.get("/users", handler)'})
    out=tmp_path/'project';assert extract_project(source,out)==[]
    assert (out/'nested.zip.contents'/'app.py').is_file()
    unsafe=archive(tmp_path/'unsafe.zip',{'../escape.txt':'no'})
    with pytest.raises(ValueError,match='unsafe'):extract_project(unsafe,tmp_path/'unsafe')
    assert not (tmp_path/'escape.txt').exists()
    collision=archive(tmp_path/'collision.zip',{'a.txt':'1','A.txt':'2'})
    with pytest.raises(ValueError,match='colliding'):extract_project(collision,tmp_path/'collision')

def test_inventory_and_exports_are_grounded(local_data):
    source=local_data/'project';source.mkdir();(source/'routes.js').write_text('app.get("/users", handler);\nfunction lookup() {}')
    (source/'binary.dat').write_bytes(b'\x00')
    r=Run({'source':str(source)});inspect_source(r)
    assert any(x['path']=='binary.dat' and x['status']=='Excluded' for x in r.discovery['inventory'])
    features=r.discovery['features'];assert any(f['name']=='/users' and f['line']==1 for f in features)
    r.add('API','/users','=unsafe title','HTTP success','HTTP 500','Failed',severity='High',remediation='Fix service')
    r.add('API','/roles','Role oracle missing','Access rule defined','No role fixtures','Blocked')
    r.add('Security','routes.js','Potential issue','Safe flow','Pattern only','Needs Review')
    brief={'sections':[{'id':'DOC-001','title':'API Testing','requirements':['All endpoints and roles'],'line':1}]}
    files,tasks=export_bundle(r.result(),r.path,brief)
    assert files and (r.path/'Testing_Handbook.pdf').read_bytes().startswith(b'%PDF')
    assert (r.path/'Testing_Handbook.docx').read_bytes().startswith(b'PK')
    assert not tasks[0]['checked'] and tasks[0]['status']=='Partially checked'
    assert not next(t for t in tasks if t['title']=='Role oracle missing')['checked']
    assert next(t for t in tasks if t['title']=='=unsafe title')['checked']
    issues=json.loads((r.path/'issues.json').read_text());assert len(issues)==1
    rows=list(csv.DictReader((r.path/'issues.csv').open(encoding='utf-8-sig')))
    assert rows[0]['title'].startswith("'=")
    plans=json.loads((r.path/'test-cases.json').read_text());assert all(p['status']=='Not Executed' and not p['actual'] for p in plans)
    assert all(p['source_reference'] for p in plans)

def test_browser_focus_does_not_reload(local_data):
    from authentication import AuthController
    page=SimpleNamespace(bring_to_front=AsyncMock())
    controller=AuthController(SimpleNamespace(run=Run({})),page)
    asyncio.run(controller.show_browser());page.bring_to_front.assert_awaited_once()

@pytest.mark.integration
def test_document_workspace_upload_copy_toast_issues_and_mobile(local_data,browser_options):
    from playwright.sync_api import sync_playwright,expect
    import os
<<<<<<< HEAD
    worker=Worker();worker.state.update(checks=[{'id':'TC-1','category':'API','module':'Users','title':'Endpoint fails','expected':'Success','actual':'HTTP 500','status':'Failed','confidence':'Confirmed','severity':'High','remediation':'Fix API'}],summary={'Failed':1})
=======
    worker=Worker();worker.state.update(checks=[{'id':'TC-1','category':'API','module':'Users','title':'Endpoint fails','expected':'Success','actual':'HTTP 500','status':'Failed','severity':'High','remediation':'Fix API'}],summary={'Failed':1})
>>>>>>> origin/main
    server=Server(0,worker);threading.Thread(target=server.serve_forever,daemon=True).start()
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(headless=True,executable_path=os.environ['AUDITPILOT_CHROMIUM'],args=browser_options['extra_browser_args'])
            context=browser.new_context(permissions=['clipboard-read','clipboard-write'],viewport={'width':1512,'height':1000});page=context.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
            page.goto(f'http://127.0.0.1:{server.server_port}/')
<<<<<<< HEAD
            page.locator('#copy-prompt').click();expect(page.locator('#toast')).to_have_text('Prompt copied to clipboard.')
            expected_prompt=(ROOT/'resources/Testing_Prompt.md').read_text().strip()
            assert page.evaluate('navigator.clipboard.readText()')==expected_prompt
            page.locator('#document').set_input_files({'name':'requirements.md','mimeType':'text/markdown','buffer':b'## 1. API Testing\n- Verify users endpoint'})
            expect(page.locator('#upload-note')).to_contain_text('requirements.md ready')
            page.locator('#copy-prompt').click();expect(page.locator('#toast')).to_have_text('Prompt copied to clipboard.')
            assert page.evaluate('navigator.clipboard.readText()')==(ROOT/'resources/Testing_Prompt.md').read_text().strip()
            page.locator('.tabs [data-tab=issues]').click();expect(page.locator('#issues')).to_contain_text('Endpoint fails')
            assert page.get_by_role('link',name='Download issues CSV',exact=True).count()==0
            response=page.request.get(f'http://127.0.0.1:{server.server_port}/api/issues');assert response.status==200 and 'Endpoint fails' in response.text()
            # The endpoint remains stable even for legacy clients with a document query.
            response=page.request.get(f'http://127.0.0.1:{server.server_port}/api/prompt?document=legacy-id');assert response.json()['text']==expected_prompt
=======
            page.locator('#document').set_input_files({'name':'requirements.md','mimeType':'text/markdown','buffer':b'## 1. API Testing\n- Verify users endpoint'})
            expect(page.locator('#upload-note')).to_contain_text('requirements.md ready')
            page.locator('#copy-prompt').click();expect(page.locator('#toast')).to_have_text('Prompt copied to clipboard.')
            assert page.evaluate('navigator.clipboard.readText()')=='## 1. API Testing\n- Verify users endpoint'
            page.locator('.tabs [data-tab=issues]').click();expect(page.locator('#issues')).to_contain_text('Confirmed check failure')
            with page.expect_download() as dl:page.get_by_role('link',name='Download issues CSV',exact=True).click()
            assert dl.value.suggested_filename=='issues.csv'
            text=Path(dl.value.path()).read_text(encoding='utf-8-sig');assert 'Endpoint fails' in text
            # Default prompt remains exact for a fresh client without a selected upload.
            response=page.request.get(f'http://127.0.0.1:{server.server_port}/api/prompt');assert 'Mandatory Analysis Instructions' in response.json()['text']
>>>>>>> origin/main
            page.set_viewport_size({'width':390,'height':844});assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            assert not errors
            browser.close()
    finally:server.shutdown();server.server_close()

def test_upload_guards_and_session_cleanup(tmp_path):
    worker=Worker();server=Server(0,worker);upload_root=server.upload_dir
    try:
        good=server.parse_upload(b'## 1. API Testing\n- Verify status', 'check.md')
        assert good['kind']=='document' and 'path' not in good and 'text' not in good
        assert server.uploads[good['id']]['text'].startswith('## 1.')
        with pytest.raises(ValueError,match='Unsupported'):server.parse_upload(b'abc','old.doc')
        assert len(server.uploads)==1
        worker.state['running']=True
        with pytest.raises(ValueError,match='current assessment'):server.parse_upload(b'test','next.txt')
        worker.state['running']=False
        server.upload_bytes=64*1024*1024
        with pytest.raises(ValueError,match='Session upload'):server.parse_upload(b'test','next.txt')
    finally:server.server_close()
    assert not upload_root.exists()

def test_upload_http_guards_and_config_boundary(local_data):
    import urllib.request,urllib.error,http.cookiejar,re
    from test_webserver import FakeWorker
    worker=FakeWorker();server=Server(0,worker);threading.Thread(target=server.serve_forever,daemon=True).start()
    base=f'http://127.0.0.1:{server.server_port}';opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    try:
        with opener.open(base+'/') as r:key=re.search('name="csrf" content="([^"]+)"',r.read().decode()).group(1)
        def post(path,payload,headers):return opener.open(urllib.request.Request(base+path,data=payload,headers=headers))
        headers={'X-AuditPilot-Key':key,'X-AuditPilot-Filename':'..%2Fbrief.md','Content-Type':'application/octet-stream'}
        with pytest.raises(urllib.error.HTTPError) as err:post('/api/upload',b'1. API tests',{**headers,'X-AuditPilot-Key':'bad'})
        assert err.value.code==403 and not server.uploads
        with pytest.raises(urllib.error.HTTPError) as err:post('/api/upload',b'1. API tests',{**headers,'Origin':'https://other.invalid'})
        assert err.value.code==403
        with post('/api/upload',b'## 1. API tests',headers) as r:uploaded=json.load(r)
        assert uploaded['name']=='brief.md'
        config={'source':'fixture','document_id':uploaded['id'],'brief_path':'/must/not/be-used','offline':True}
        with post('/api/start',json.dumps(config).encode(),{'X-AuditPilot-Key':key,'Content-Type':'application/json'}) as r:assert r.status==200
        assert worker.starts[0]['brief_path']==server.uploads[uploaded['id']]['path'] and 'offline' not in worker.starts[0]
        with pytest.raises(urllib.error.HTTPError) as err:post('/api/start',json.dumps({'document_id':'missing'}).encode(),{'X-AuditPilot-Key':key,'Content-Type':'application/json'})
        assert err.value.code==400
    finally:server.shutdown();server.server_close()

def test_focus_allowed_while_auth_submission_is_pending():
    worker=Worker();worker.state.update(auth=True,auth_pending=True)
    worker.proc=SimpleNamespace(stdin=io.StringIO(),poll=lambda:None)
    worker.command('show_browser');assert json.loads(worker.proc.stdin.getvalue())['action']=='show_browser'
    assert worker.state['auth_pending']

@pytest.mark.parametrize('name',['CON.txt','a./file.txt','COM1.log','dir/../file.py','C:/file.py'])
def test_archive_rejects_windows_paths(tmp_path,name):
    p=archive(tmp_path/'invalid.zip',{name:'must not extract'})
    with pytest.raises(ValueError,match='unsafe'):extract_project(p,tmp_path/'destination')

def test_unstructured_document_overflow_is_explicit():
    with pytest.raises(ValueError,match='unstructured lines'):outline('\n'.join('A plain row' for _ in range(201)))
    with pytest.raises(ValueError,match='500 requested items'):outline('## 1. Tasks\n'+'\n'.join('- Check rule' for _ in range(501)))

def test_source_file_counts_only_reviewed_files(local_data):
    source=local_data/'inventory_fixture';source.mkdir()
    (source/'read.py').write_text('value=1')
    (source/'large.js').write_text('x'*600000)
    r=Run({'source':str(source)});inspect_source(r)
    assert r.discovery['files']==1 and r.discovery['enumerated_supported_files']==2
    assert r.discovery['truncated'] and any(i['path']=='large.js' and i['status']=='Blocked' for i in r.discovery['inventory'])

def test_desktop_workspace_service_lifecycle():
    import urllib.request
    from workspace_host import WorkspaceService
    service=WorkspaceService();url=service.start();directory=service.server.upload_dir
    try:
        with urllib.request.urlopen(url+'api/health') as response:
            assert json.load(response)['application']=='AuditPilot'
        assert service.thread.is_alive()
    finally:service.close();service.close()
    assert not directory.exists() and not service.thread.is_alive()
