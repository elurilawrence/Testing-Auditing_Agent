"""Run a reproducible local AuditPilot benchmark with isolated run history."""
import argparse
import json
import os
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'app'))
from model import atomic_json, data_root

STARTUP = """
import threading, time, urllib.request
from webserver import Server
with Server(0) as server:
    thread=threading.Thread(target=server.handle_request,daemon=True)
    thread.start()
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(
            f'http://127.0.0.1:{server.server_port}/api/health',timeout=5) as response:
        assert response.status==200
        response.read()
    print(time.perf_counter())
"""


class Site(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        routes = {'/':'Overview', '/reports':'Reports', '/records':'Records'}
        if self.path not in routes:
            self.send_response(204)
            self.end_headers()
            return
        links = ''.join(f'<a href="{path}">{title}</a> ' for path,title in routes.items())
        body = f'<title>{routes[self.path]}</title><h1>{routes[self.path]}</h1><nav>{links}</nav><p>Local benchmark data</p>'.encode()
        self.send_response(200)
        self.send_header('Content-Type','text/html')
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def trial(url):
    start = time.perf_counter()
    ready = subprocess.run([sys.executable,'-B','-c',STARTUP],cwd=ROOT/'app',
                           capture_output=True,text=True,check=True,timeout=30)
    startup = round((float(ready.stdout.strip())-start)*1000,2)
    from engine import Engine
    engine = Engine(dict(url=url,headless=True,offline=True,skip_external_workers=True,
                         max_pages=3,max_scan_seconds=60))
    engine.execute()
    folder = engine.run.path
    metrics = json.loads((folder/'performance.json').read_text(encoding='utf8'))
    metrics['startup_ms'] = startup
    metrics['valid'] = (metrics['state'].startswith('Completed')
                        and metrics['navigation']['pages_checked']==3
                        and len(metrics['pages'])==3
                        and all(p['status']=='Checked' for p in metrics['pages'])
                        and all(k in metrics['stages_ms'] for k in ('browser_launch','pdf','excel'))
                        and (folder/'AuditPilot_Report.pdf').is_file()
                        and any(folder.glob('*.xlsx')))
    return metrics


def summarize(rows):
    valid = [r for r in rows if r.get('valid')]
    summary = {}
    for key in ('startup_ms','elapsed_ms','peak_tree_rss_mb','peak_engine_cpu_pct',
                'browser_launch','browser_session','reporting','pdf','excel'):
        values = [r.get(key,r['stages_ms'].get(key)) for r in valid]
        values = [v for v in values if v is not None]
        if values:
            label = key if key in valid[0] else key+'_ms'
            summary[label] = dict(median=statistics.median(values),min=min(values),max=max(values))
    return dict(attempts=len(rows),valid=len(valid),summary=summary,runs=rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runs',type=int,default=3)
    args = parser.parse_args()
    if not 1 <= args.runs <= 20:
        parser.error('Choose 1 to 20 trials')
    output = data_root()/'benchmarks'/time.strftime('%Y%m%d-%H%M%S')
    output.mkdir(parents=True,exist_ok=False)
    rows = []
    with tempfile.TemporaryDirectory() as tmp, ThreadingHTTPServer(('127.0.0.1',0),Site) as site:
        threading.Thread(target=site.serve_forever,daemon=True).start()
        try:
            for i in range(args.runs):
                env = dict(os.environ,AUDITPILOT_DATA=str(Path(tmp)/str(i)))
                try:
                    proc = subprocess.run([sys.executable,'-B',__file__,'--trial',str(site.server_port)],
                                          env=env,timeout=180,check=True,capture_output=True,text=True)
                    row = json.loads(proc.stdout.splitlines()[-1])
                except (subprocess.SubprocessError,ValueError,IndexError) as exc:
                    row = dict(valid=False,error=type(exc).__name__)
                rows.append(row)
                atomic_json(output/'baseline.json',summarize(rows))
                print('Trial',i+1,'valid' if row['valid'] else 'incomplete',flush=True)
        finally:
            site.shutdown()
    print(output/'baseline.json')
    print(json.dumps(summarize(rows)['summary']))
    return int(any(not r['valid'] for r in rows))


if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[1]=='--trial':
        print(json.dumps(trial(f'http://127.0.0.1:{int(sys.argv[2])}/')))
    else:
        sys.exit(main())

