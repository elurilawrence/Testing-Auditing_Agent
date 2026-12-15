"""Private credential-free scanner bridge with same-origin read-only forwarding."""
from __future__ import annotations
import secrets,threading,urllib.parse
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from audit_scope import ScopedSession

class ReadBridge:
    def __init__(self,target,permission,capability,maximum=60):
        self.target=target;self.key=secrets.token_urlsafe(24);self.lock=threading.Lock()
        self.session=ScopedSession(target,permission,capability,maximum=maximum,rps=2)
        owner=self
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args):pass
            def do_GET(self):self.forward('GET')
            def do_HEAD(self):self.forward('HEAD')
            def do_POST(self):self.reply(405,b'Writes disabled')
            do_PUT=do_PATCH=do_DELETE=do_POST
            def reply(self,status,body,content_type='text/plain'):
                self.send_response(status);self.send_header('Content-Type',content_type);self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store');self.send_header('Cross-Origin-Resource-Policy','same-origin');self.end_headers()
                if self.command!='HEAD':
                    try:self.wfile.write(body)
                    except OSError:pass
            def forward(self,method):
                if self.headers.get('Host')!=urllib.parse.urlsplit(owner.url).netloc or not secrets.compare_digest(self.headers.get('X-AuditPilot-Bridge',''),owner.key):self.reply(403,b'Private bridge');return
                path=urllib.parse.urlsplit(self.path)
                if path.scheme or path.netloc or not self.path.startswith('/') or self.path.startswith('//'):self.reply(403,b'Out of scope');return
                upstream=urllib.parse.urlunsplit((*urllib.parse.urlsplit(owner.target)[:2],path.path,path.query,''))
                try:
                    with owner.lock:response=owner.session.request(method,upstream)
                    if 300<=response.status_code<400:self.reply(409,b'Redirect held back');return
                    body=response.content
                    # Discovery remains on the bridge even when target HTML contains absolute same-origin links.
                    base=urllib.parse.urlunsplit((*urllib.parse.urlsplit(owner.target)[:2],'','',''))
                    ct=response.headers.get('content-type','application/octet-stream')
                    if any(x in ct for x in ('html','javascript','json','text/')):body=body.replace(base.encode(),owner.url.rstrip('/').encode())
                    self.reply(response.status_code,body,ct)
                except Exception:self.reply(502,b'Upstream unavailable or read policy/budget rejected the request')
        self.server=ThreadingHTTPServer(('127.0.0.1',0),Handler);self.server.daemon_threads=True
        self.url=f'http://127.0.0.1:{self.server.server_port}'
        self.thread=threading.Thread(target=self.server.serve_forever,kwargs={'poll_interval':.1},daemon=True)
    def __enter__(self):self.thread.start();return self
    def __exit__(self,*args):self.server.shutdown();self.thread.join(timeout=3);self.server.server_close();self.session.close()
