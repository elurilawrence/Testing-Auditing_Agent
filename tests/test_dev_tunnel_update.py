import asyncio, io, queue
from types import SimpleNamespace
from unittest.mock import Mock, AsyncMock
import pytest
from test_core import local_data
from model import Run
from policy import request_policy
from browser import BrowserAudit
from dev_tunnels import is_dev_tunnel, navigation_headers, WARNING_HEADER, entry_warning, external_redirect
from webserver import Handler
from functional_report import functional_rows

ROOT='https://fixture-4200.inc1.devtunnels.ms/'

@pytest.mark.parametrize('url,method,kind,expected',[(ROOT,'GET','document',True),(ROOT+'projects','GET','document',True),(ROOT,'POST','document',False),(ROOT,'GET','xhr',False),('https://other-4200.inc1.devtunnels.ms/','GET','document',False),('https://fixture-4200.inc1.devtunnels.ms.evil.invalid/','GET','document',False)])
def test_header_scope(url,method,kind,expected):
    h=navigation_headers(ROOT,url,method,kind,{'accept':'text/html'})
    assert bool(h)==expected
    if h:assert h[WARNING_HEADER]=='true' and h['accept']=='text/html'
    assert not navigation_headers('https://ordinary.invalid/',url,method,kind,{})

def test_safety_scope_unchanged():
    assert is_dev_tunnel(ROOT)
    assert not is_dev_tunnel('https://devtunnels.ms.evil.invalid')
    assert not request_policy('DELETE',ROOT+'delete/1','xhr',ROOT)[0]
    assert not request_policy('GET','https://other-4200.inc1.devtunnels.ms/','document',ROOT)[0]
    assert external_redirect(ROOT,ROOT,'https://login.microsoftonline.com/authorize')
    assert not external_redirect(ROOT,ROOT,'/projects')
    assert not entry_warning('Invest Kadapa','Login Search projects')
    assert entry_warning('Microsoft Dev Tunnel','Only continue if you trust the person')

@pytest.mark.parametrize('status,expected',[(200,True),(401,False),(403,False),(502,False),(503,False),(504,False),(500,True)])
def test_entry_status(local_data,status,expected):
    a=BrowserAudit(Run({'url':ROOT}),queue.Queue())
    page=SimpleNamespace(url=ROOT,goto=AsyncMock(return_value=SimpleNamespace(status=status)),evaluate=AsyncMock(return_value={'title':'Application','text':'Projects'}))
    assert asyncio.run(a.open_entry(page))==expected
    assert not a.tunnel_entry_opening
    if not expected:
        assert a.run.checks[-1]['status']=='Blocked'
        assert not functional_rows(a.run.checks)


def test_private_redirect(local_data):
    a=BrowserAudit(Run({'url':ROOT}),queue.Queue())
    page=SimpleNamespace(url='https://login.microsoftonline.com/',goto=AsyncMock(return_value=SimpleNamespace(status=200)))
    assert not asyncio.run(a.open_entry(page))
    assert 'outside' in a.run.checks[-1]['actual']

@pytest.mark.parametrize('where',['header','body','pdf'])
@pytest.mark.parametrize('error',[ConnectionAbortedError(10053,'aborted'),ConnectionResetError(10054,'reset'),BrokenPipeError(32,'broken')])
def test_disconnect_during_response(tmp_path,where,error):
    h=object.__new__(Handler);h.close_connection=False;h.send_response=Mock();h.send_header=Mock();h.end_headers=Mock();h.wfile=Mock()
    if where=='header':h.end_headers.side_effect=error
    else:h.wfile.write.side_effect=error
    if where=='pdf':
        p=tmp_path/'test.pdf';p.write_bytes(b'%PDF-test');h.send_pdf(p)
    else:h.send(200,{'status':'ok'})
    assert h.close_connection


def test_other_write_error_not_hidden():
    h=object.__new__(Handler);h.close_connection=False;h.send_response=Mock();h.send_header=Mock();h.end_headers=Mock();h.wfile=Mock();h.wfile.write.side_effect=PermissionError('fixture')
    with pytest.raises(PermissionError):h.send(200,{})


def test_real_route_callback_header_and_blocked_write(local_data):
    a=BrowserAudit(Run({'url':ROOT}),queue.Queue())
    page=SimpleNamespace(url=ROOT)
    def request(method,kind,url):
        q=Mock();q.method=method;q.resource_type=kind;q.url=url;q.headers={'accept':'text/html'};q.frame=SimpleNamespace(url=ROOT,page=page);q.post_data='{}';return q
    async def check():
        r=SimpleNamespace(request=request('GET','document',ROOT),continue_=AsyncMock(),abort=AsyncMock());await a.route(r)
        assert r.continue_.await_args.kwargs['headers'][WARNING_HEADER]=='true'
        r=SimpleNamespace(request=request('GET','script','https://example.invalid/app.js'),continue_=AsyncMock(),abort=AsyncMock());await a.route(r);r.continue_.assert_awaited_once_with()
        r=SimpleNamespace(request=request('DELETE','xhr',ROOT+'delete/1'),continue_=AsyncMock(),abort=AsyncMock());await a.route(r);r.abort.assert_awaited_once();r.continue_.assert_not_awaited()
    asyncio.run(check())
