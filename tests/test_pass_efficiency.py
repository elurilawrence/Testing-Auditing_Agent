import asyncio
from types import SimpleNamespace
from test_core import local_data
from functional_reads import ReadChecks
from navigation import wait_ready
from model import Run


def test_only_new_read_controls_run_on_second_update():
    first=dict(table='table',filters=['one','one'],sort=[])
    second=dict(first,filters=['one','two'])
    seen=[]
    class Page:
        async def evaluate(self,script):
            return states.pop(0)
    class Probe(ReadChecks):
        def allowed(self):return True
        async def filter(self,d):seen.append(d['filter'])
    probe=Probe.__new__(Probe)
    probe.page=Page()
    states=[first,second]
    asyncio.run(probe.execute())
    assert seen==['one','two']
    states=[first,dict(second,table='another')]
    seen.clear()
    asyncio.run(probe.execute())
    assert seen==['one']


def test_ready_restarts_after_activity(local_data):
    samples=[]
    class Page:
        async def evaluate(self,script):
            samples.append(1)
            return dict(signature='before' if len(samples)<4 else 'after',busy=len(samples)==1,static=True)
    audit=SimpleNamespace(run=Run({}),api_busy=lambda page:len(samples)==2)
    asyncio.run(wait_ready(audit,Page()))
    assert len(samples)==5

