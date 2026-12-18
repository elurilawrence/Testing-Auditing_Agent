import asyncio, json, queue, sqlite3, threading
from types import SimpleNamespace
import pytest
import psutil
from test_core import local_data
import engine
import parallel_work as workers
from discovery import inspect_source, inspect_sqlite
from model import Run
from browser import BrowserAudit


def test_adaptive_limits(monkeypatch):
    monkeypatch.setattr(workers.os,'cpu_count',lambda:8)
    monkeypatch.setattr(psutil,'virtual_memory',lambda:SimpleNamespace(available=3*1024**3))
    for cpu,expected in [(10,4),(75,2),(98,1)]:
        monkeypatch.setattr(psutil,'cpu_percent',lambda interval:cpu)
        assert workers.capacity(4)==expected
    monkeypatch.setattr(psutil,'virtual_memory',lambda:SimpleNamespace(available=10))
    monkeypatch.setattr(psutil,'cpu_percent',lambda interval:0)
    assert workers.capacity(4)==1


def test_overlapping_tasks_and_cancellation(monkeypatch,local_data):
    run=Run({})
    monkeypatch.setattr(workers,'capacity',lambda n:2)
    barrier=threading.Barrier(2,timeout=3)
    def job(i):
        barrier.wait()
        return i
    assert list(workers.ordered(run,'proof',job,range(6)))==list(range(6))
    run.cancel.set()
    assert not list(workers.ordered(run,'proof',job,range(6)))


def test_sqlite_and_source_equivalence(monkeypatch,local_data):
    source=local_data/'project'
    source.mkdir()
    for n in range(4):
        (source/f'm{n}.py').write_text(f"app.get('/module/{n}')")
        db=sqlite3.connect(source/f'{n}.db')
        db.execute(f'CREATE TABLE t{n}(id integer primary key)')
        db.close()
    (source/'bad.db').write_bytes(b'not sqlite')
    results=[]
    for n in (1,4):
        monkeypatch.setattr(workers,'capacity',lambda limit:min(n,limit))
        run=Run({'source':str(source)})
        inspect_source(run)
        inspect_sqlite(run)
        results.append((run.routes,run.discovery['database_tables'],
                        [(c['id'],c['title'],c['status'],c['actual']) for c in run.checks]))
    assert results[0]==results[1]
    assert len(results[0][0])==4 and len(results[0][1])==4
    assert any(c[2]=='Blocked' for c in results[0][2])


def test_observed_contracts_order(monkeypatch,local_data):
    monkeypatch.setattr(workers,'capacity',lambda n:2)
    run=Run({'url':'http://fixture.invalid/'})
    audit=BrowserAudit(run,queue.Queue())
    audit.schemas=[('local',{'paths':{'/items/{id}':{'get':{'responses':{'200':{'schema':{'type':'integer'}}}}}}})]
    audit.responses=[('GET',f'http://fixture.invalid/items/{i}',200,'application/json',v)
                     for i,v in enumerate([1,'bad',3])]
    asyncio.run(audit.schemas_check())
    assert [c['status'] for c in run.checks]==['Passed','Failed','Passed']


def test_pdf_overlaps_excel_failure(local_data,monkeypatch):
    monkeypatch.setattr(workers,'capacity',lambda n:2)
    gate=threading.Barrier(2,timeout=4)
    original=engine.build_bounded
    def build(folder):
        gate.wait()
        return original(folder)
    def workbook(*args):
        gate.wait()
        raise OSError('fixture')
    monkeypatch.setattr(engine,'build_bounded',build)
    monkeypatch.setattr(engine,'workbook_outputs',workbook)
    source=local_data/'empty'
    source.mkdir()
    e=engine.Engine(dict(source=str(source),offline=True,skip_external_workers=True))
    e.execute()
    assert (e.run.path/'AuditPilot_Report.pdf').is_file()
    assert any(c['title']=='Excel generation' and c['status']=='Blocked' for c in e.run.checks)
    assert json.loads((e.run.path/'performance.json').read_text())['parallel_work']['reports']['max_workers']==2

