"""Regression tests for persistent phase activity and observed check counts."""
import io,json
from pathlib import Path
from unittest.mock import Mock
from test_core import local_data
from model import Run
from webserver import Worker

ROOT=Path(__file__).resolve().parents[1]

def event(phase,message):
    return dict(type='progress',time='2026-12-18T07:00:00+00:00',phase=phase,message=message,percent=None)

def test_phase_activity_survives_rolling_log_eviction():
    w=Worker()
    events=[event('Authentication','Signed in'),event('Functional controls','Checked a form'),event('API testing','Observed endpoint')]
    events += [event('Screen sizes',str(i)) for i in range(300)]
    events += [dict(type='finished',state='Completed',summary={},files=[])]
    proc=Mock();proc.stdout=io.StringIO('\n'.join(map(json.dumps,events)));proc.stdin=io.StringIO();proc.returncode=0
    w.read(proc)
    assert len(w.state['logs'])==250
    assert set(w.state['phase_activity'])=={'Authentication','Functional controls','API testing','Screen sizes'}
    assert w.state['phase_activity']['Screen sizes']['message']=='299'
    assert w.reset_dashboard()
    assert w.state['phase_activity']=={}

def test_restore_phase_activity(local_data):
    run=Run({'url':'https://example.test'})
    run.progress('Authentication','Signed in')
    run.progress('Screen sizes','First size')
    run.progress('Screen sizes','Last size')
    run.save()
    w=Worker();assert w.restore_latest(run.id)
    assert w.snapshot()['phase_activity']['Authentication']['message']=='Signed in'
    assert w.snapshot()['phase_activity']['Screen sizes']['message']=='Last size'

def test_no_overall_progress_element():
    html=(ROOT/'web/index.html').read_text();app=(ROOT/'web/app.js').read_text();workspace=(ROOT/'web/workspace.js').read_text()
    assert '<progress' not in html and 'id="progressText"' not in html
    assert "$('progress')" not in app+workspace
    assert '.slice(-7)' not in workspace
    assert 'Pages checked / discovered' in html
