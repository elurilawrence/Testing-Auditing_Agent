"""Portable loopback/server tests; no Windows runtimes or target website required."""
import http.cookiejar,json,os,re,sys,tempfile,threading,time,unittest,urllib.error,urllib.request
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'app'))
from webserver import Server,Worker

class FakeWorker:
    def __init__(self):self.starts=[];self.commands=[]
    def snapshot(self):return {'running':False,'checks':[],'logs':[],'phase':'Ready','message':'fixture','summary':{},'files':[]}
    def start(self,data):self.starts.append(data)
    def command(self,*args):self.commands.append(args)
    def file(self,name):raise FileNotFoundError()
    def close(self):pass

class ServerTests(unittest.TestCase):
    def setUp(self):
        self.worker=FakeWorker();self.server=Server(0,self.worker)
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
        self.base='http://127.0.0.1:'+str(self.server.server_port)
        self.opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    def tearDown(self):self.server.shutdown();self.server.server_close();self.thread.join(timeout=2)
    def login(self):
        with self.opener.open(self.base+'/') as r:
            text=r.read().decode();self.assertIn('HttpOnly',r.headers['Set-Cookie']);self.assertIn('SameSite=Strict',r.headers['Set-Cookie'])
        self.key=re.search(r'name="csrf" content="([^"]+)"',text).group(1)
    def post(self,path,data,headers=None):
        req=urllib.request.Request(self.base+path,data=json.dumps(data).encode(),headers={'Content-Type':'application/json','X-AuditPilot-Key':self.key,**(headers or {})})
        return self.opener.open(req)
    def test_bootstrap_static_headers(self):
        self.login()
        with self.opener.open(self.base+'/app.js') as r:
            self.assertEqual(r.status,200);self.assertEqual(r.headers['X-Content-Type-Options'],'nosniff');self.assertIsNone(r.headers.get('Access-Control-Allow-Origin'))
            self.assertIn("frame-ancestors 'none'",r.headers['Content-Security-Policy'])
    def test_state_requires_session(self):
        with self.assertRaises(urllib.error.HTTPError) as caught:self.opener.open(self.base+'/api/state')
        self.assertEqual(caught.exception.code,401)
    def test_authenticated_state(self):
        self.login()
        with self.opener.open(self.base+'/api/state') as r:self.assertEqual(json.load(r)['phase'],'Ready')
    def test_start_requires_csrf(self):
        self.login()
        with self.assertRaises(urllib.error.HTTPError) as caught:self.post('/api/start',{'url':'http://localhost:4200'},{'X-AuditPilot-Key':'wrong'})
        self.assertEqual(caught.exception.code,403);self.assertFalse(self.worker.starts)
    def test_cross_origin_denied(self):
        self.login()
        with self.assertRaises(urllib.error.HTTPError) as caught:self.post('/api/start',{'url':'http://localhost:4200'},{'Origin':'https://external.invalid'})
        self.assertEqual(caught.exception.code,403);self.assertFalse(self.worker.starts)
    def test_rebinding_host_denied(self):
        req=urllib.request.Request(self.base+'/',headers={'Host':'external.invalid'})
        with self.assertRaises(urllib.error.HTTPError) as caught:self.opener.open(req)
        self.assertEqual(caught.exception.code,403)
    def test_valid_start_and_command(self):
        self.login()
        with self.post('/api/start',{'source':'D:\\Project'}) as r:self.assertEqual(json.load(r),{'ok':True})
        self.assertEqual(self.worker.starts,[{'source':'D:\\Project'}])
        with self.post('/api/command',{'action':'secret','value':'fixture-code'}) as r:self.assertEqual(r.status,200)
        self.assertEqual(self.worker.commands,[('secret','fixture-code')])
    def test_cross_site_resource_denied(self):
        req=urllib.request.Request(self.base+'/app.js',headers={'Sec-Fetch-Site':'cross-site'})
        with self.assertRaises(urllib.error.HTTPError) as caught:self.opener.open(req)
        self.assertEqual(caught.exception.code,403)

class WorkerTests(unittest.TestCase):
    def test_output_path_is_scoped(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);folder=root/'run';folder.mkdir();(folder/'report.pdf').write_bytes(b'%PDF-fixture');(root/'secret.json').write_text('{}')
            worker=Worker();worker.folder=folder
            self.assertEqual(worker.file('report.pdf'),folder/'report.pdf')
            with self.assertRaises(FileNotFoundError):worker.file('../secret.json')
    def test_invalid_target_rejected(self):
        worker=Worker()
        with self.assertRaises(ValueError):worker.start({'url':'file:///private'})
        self.assertFalse(worker.snapshot()['running'])
    def test_source_worker_and_reports(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);source=root/'source';source.mkdir();(source/'example.py').write_text('value = 1\n')
            old=os.environ.get('AUDITPILOT_DATA');os.environ['AUDITPILOT_DATA']=str(root/'results')
            worker=Worker()
            try:
                worker.start({'source':str(source)})
                end=time.monotonic()+30
                while worker.snapshot()['running'] and time.monotonic()<end:time.sleep(.1)
                result=worker.snapshot();self.assertFalse(result['running']);self.assertEqual(result['percent'],100,result)
                self.assertIn('AuditPilot_Report.pdf',result['files']);self.assertNotIn('AuditPilot_Report.docx',result['files'])
                self.assertFalse((worker.folder/'Testing_Handbook.pdf').exists())
                self.assertTrue((worker.folder/'results.json').exists())
                self.assertTrue(worker.file('AuditPilot_Report.pdf').read_bytes().startswith(b'%PDF'))
                self.assertTrue(result['checks'])
            finally:
                worker.close()
                if old is None:os.environ.pop('AUDITPILOT_DATA',None)
                else:os.environ['AUDITPILOT_DATA']=old

if __name__=='__main__':unittest.main()
