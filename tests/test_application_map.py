import asyncio, json, queue
import pytest
from test_core import local_data, browser_options
from test_navigation import navigation_site
from browser import BrowserAudit
from navigation import Explorer
from model import Run


def test_graph_reuses_routes_and_rejects_external_targets(local_data):
    url='https://example.org/'
    run=Run({'url':url})
    explorer=Explorer(BrowserAudit(run,queue.Queue()))
    start=explorer.add_url(url)
    links=[dict(url=url+'reports?x=private123',label='Reports',kind='Link')]*2
    explorer.record_links(explorer.tasks[start],url,links+[dict(url='https://other.invalid/',label='Outside',kind='Link')])
    explorer.app_map.login.add(start)
    explorer.app_map.export(explorer)
    raw=(run.path/'application-map.json').read_text(encoding='utf8')
    data=json.loads(raw)
    assert len(data['nodes'])==2 and len(data['edges'])==1
    assert data['summary']['repeated_edges']==1 and data['nodes'][0]['login_prompt_observed']
    assert 'private123' not in raw and 'other.invalid' not in raw


@pytest.mark.integration
def test_dynamic_inventory_and_late_link(local_data,browser_options,navigation_site,monkeypatch):
    from functional_reads import ReadChecks
    run=Run(dict(url=navigation_site+'/page/16',max_pages=3,skip_external_workers=True,**browser_options))
    audit=BrowserAudit(run,queue.Queue())
    async def reveal(self):
        if audit.page.url.endswith('/page/16'):
            await audit.page.evaluate("""() => document.body.insertAdjacentHTML('beforeend',
            '<form><input value="private123"><button>Save</button></form><table><tr><td>A</td></tr></table><a href="/page/15">Previous page</a>')""")
    monkeypatch.setattr(ReadChecks,'execute',reveal)
    asyncio.run(audit.execute())
    raw=(run.path/'application-map.json').read_text(encoding='utf8')
    data=json.loads(raw)
    start=next(n for n in data['nodes'] if n['url'].endswith('/page/16'))
    target=next(n for n in data['nodes'] if n['url'].endswith('/page/15'))
    assert target['status']=='Checked'
    assert any(e['from']==start['id'] and e['to']==target['id'] for e in data['edges'])
    assert all(start['count_changes'][key]==1 for key in ('fields','forms','buttons','tables','links'))
    assert 'private123' not in raw

