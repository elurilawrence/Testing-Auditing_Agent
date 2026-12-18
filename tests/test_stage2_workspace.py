import json,re,threading,http.cookiejar,urllib.request,urllib.error
from pathlib import Path
from test_core import local_data
from webserver import Server,Worker
from model import Run

ROOT=Path(__file__).resolve().parents[1]

def test_stage2_has_external_assets_and_real_contracts():
    html=(ROOT/'web/index.html').read_text();live=(ROOT/'web/live.html').read_text()
    for page in (html,live):
        assert not re.search(r'<style\b|\sstyle\s*=',page,re.I)
    assert 'src="/app.js"' in html and 'src="/workspace.js"' in html
    assert 'name="csrf" content="{{CSRF}}"' in html
    ids=re.findall(r'\bid="([^"]+)"',html);assert len(ids)==len(set(ids))
    for name in ('app.js','workspace.js'):
        js=(ROOT/'web'/name).read_text()
        assert set(re.findall(r"\$\('([^']+)'\)",js))<=set(ids)|{'donutPassed','donutFailed'}
        assert not re.search(r'\.style\.|\sstyle=',js)
    assert 'AI testing mode' not in html
    assert 'const samples' not in (ROOT/'web/workspace.js').read_text()
    assert 'id="show-browser-current"' in html and 'id="excelExport"' in html

def test_history_assets_and_multidocument_request(local_data):
    run=Run({'url':'https://example.test'});run.add('API','Fixture','Read','200','200','Passed');run.save()
    worker=Worker();captured=[];worker.start=lambda config:captured.append(config)
    server=Server(0,worker);threading.Thread(target=server.serve_forever,daemon=True).start()
    base=f'http://127.0.0.1:{server.server_port}'
    client=urllib.request.build_opener(urllib.request.ProxyHandler({}),urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    try:
        with client.open(base+'/') as resp:
            html=resp.read().decode();key=re.search(r'name="csrf" content="([^"]+)"',html).group(1)
            assert "font-src 'self' data:" in resp.headers['Content-Security-Policy']
        with client.open(base+'/workspace.js') as r:assert r.status==200
        with client.open(base+'/style.css') as r:assert r.status==200
        with client.open(base+'/api/history') as r:assert json.load(r)['runs'][0]['run_id']==run.id
        def post(path,data):
            req=urllib.request.Request(base+path,data=json.dumps(data).encode(),headers={'Content-Type':'application/json','X-AuditPilot-Key':key})
            with client.open(req,timeout=10) as r:return json.load(r)
        ids=[]
        for name,text in [('one.txt','# First\n- Test navigation'),('two.txt','# Second\n- Check read endpoint')]:
            req=urllib.request.Request(base+'/api/upload',data=text.encode(),headers={'Content-Type':'application/octet-stream','X-AuditPilot-Key':key,'X-AuditPilot-Filename':name})
            with client.open(req,timeout=10) as r:ids.append(json.load(r)['id'])
        assert post('/api/start',{'url':'https://example.test','document_ids':ids,'full_audit':True,'include_ai_suggestions':True})['ok']
        cfg=captured[0];assert len(cfg['brief_sources'])==2;content=Path(cfg['brief_path']).read_text();assert 'Test navigation' in content and 'Check read endpoint' in content
        assert post('/api/dashboard/restore',{'run_id':run.id})['restored']
        assert worker.snapshot()['checks'][0]['status']=='Passed'
    finally:server.shutdown();server.server_close()
