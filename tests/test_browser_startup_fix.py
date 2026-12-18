"""Ensure the browser import works for ordinary HTTPS targets and failures are visible."""
import sys,json,io
from pathlib import Path
from unittest.mock import Mock
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'app'))
from engine import Engine
from webserver import Worker
from browser import BrowserAudit
from dev_tunnels import is_dev_tunnel,navigation_headers


def test_ordinary_https_and_tunnel_import():
    assert BrowserAudit is not None
    root='https://admin.andhrataxi.live/'
    assert not is_dev_tunnel(root)
    assert navigation_headers(root,root,'GET','document',{}) is None
    tunnel='https://fixture-4200.inc1.devtunnels.ms/'
    assert navigation_headers(tunnel,tunnel,'GET','document',{}) == {'X-Tunnel-Skip-AntiPhishing-Page':'true'}
    assert navigation_headers(tunnel,root,'GET','document',{}) is None


def test_worker_requests_visible_chrome(monkeypatch):
    proc=Mock();proc.stdin=io.StringIO()
    monkeypatch.setattr('webserver.subprocess.Popen',Mock(return_value=proc))
    monkeypatch.setattr('webserver.threading.Thread',Mock())
    worker=Worker();worker.start({'url':'https://example.invalid/'})
    config=json.loads(proc.stdin.getvalue())
    assert config['show_browser'] is True and config['allow_active'] is False
    assert worker.state['browser_status']['status']=='Waiting'


def test_missing_browser_module_is_reported_not_completed(monkeypatch,tmp_path):
    monkeypatch.setenv('AUDITPILOT_DATA',str(tmp_path))
    monkeypatch.setitem(sys.modules,'browser',None)
    # This test exercises the failure path without external network or scanner calls.
    monkeypatch.setattr('engine.transport',Mock(side_effect=AssertionError('no network expected')))
    events=[]
    engine=Engine({'url':'https://example.invalid/','skip_external_workers':True,'offline':True},events.append)
    engine.execute()
    states=[e for e in events if e['type']=='browser_status']
    assert states[-1]['status']=='Failed' and 'ModuleNotFoundError' in states[-1]['message']
    assert engine.run.state=='Interrupted — partial results'
    assert engine.run.discovery['browser_stage_error']
    assert any(c['execution_failure'] and c['title']=='Browser execution' for c in engine.run.checks)
    assert (engine.run.path/'results.json').is_file()
