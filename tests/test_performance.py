import json
import sys
from pathlib import Path
from types import SimpleNamespace
import pytest
from test_core import local_data
from engine import Engine
from performance import Performance

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from benchmark import summarize


def test_measurements_survive_exceptions_and_drop_sensitive_fields():
    perf = Performance()
    with pytest.raises(ValueError):
        with perf.measure('browser_launch'):
            raise ValueError('sensitive')
    perf.page(SimpleNamespace(key='abc',state='Blocked',label='sensitive'),0)
    run = SimpleNamespace(id='fixture',state='Interrupted',coverage={},resources=[])
    result = perf.summary(run,1)
    assert result['stages_ms']['browser_launch'] >= 0
    assert result['peak_tree_rss_mb'] is None
    assert result['slowest_pages'][0]['status']=='Blocked'
    assert 'sensitive' not in json.dumps(result)


def test_full_run_peaks_outlive_sample_buffer():
    p = Performance()
    p.sample(101, 22)
    p.sample(50, 30)
    run = SimpleNamespace(id='fixture',state='Completed',coverage={},resources=[])
    result = p.summary(run,1)
    assert result['resource_samples']==2
    assert result['peak_tree_rss_mb']==101
    assert result['peak_engine_cpu_pct']==30


def test_benchmark_excludes_invalid_attempts():
    rows = [dict(valid=True,elapsed_ms=v,stages_ms={'pdf':1}) for v in (10,20,40)]
    rows.append(dict(valid=False))
    stats = summarize(rows)
    assert stats['valid']==3 and stats['attempts']==4
    assert stats['summary']['elapsed_ms']['median']==20
    assert summarize([rows[-1]])['summary']=={}


def test_source_only_metrics_and_reports(local_data):
    source=local_data/'source'
    source.mkdir()
    (source/'demo.txt').write_text('fixture')
    engine=Engine(dict(source=str(source),offline=True,skip_external_workers=True))
    engine.execute()
    result=json.loads((engine.run.path/'performance.json').read_text())
    assert result['run_id']==engine.run.id
    assert result['pages']==[]
    assert {'discovery','pdf','excel','reporting'} <= result['stages_ms'].keys()
    assert 'browser_launch' not in result['stages_ms']
    assert engine.finished.is_set()

