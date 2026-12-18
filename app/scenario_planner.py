"""Advisory scenarios derived from observed UI capabilities, never execution commands."""
import json
from collections import Counter
from model import atomic_json, redact

# priority, action, expected outcome, prerequisite
RULES = {
 'open': (1, 'Open the module using its discovered route.', 'The intended module loads without a blocking error.', 'read'),
 'positive': (1, 'Enter valid synthetic data and submit once.', 'The confirmation and stored values match the input.', 'sandbox'),
 'negative': (1, 'Try a malformed value for a constrained field.', 'The field explains the error and no invalid record is stored.', 'sandbox'),
 'required': (1, 'Leave each required field empty in turn.', 'Submission is blocked and the missing field is identified.', 'sandbox'),
 'boundary': (2, 'Try one permitted step below, at and above each declared limit.', 'Only values within the declared bounds are accepted.', 'sandbox'),
 'business_rule': (1, 'Compare one valid and one prohibited combination against the approved workflow.', 'Validation and persistence match the documented rule.', 'approved rule and sandbox'),
 'search': (2, 'Search for a known item and an absent term, then clear.', 'Results match the query, the empty state is clear and clearing restores the list.', 'read'),
 'filter': (2, 'Select a filter, verify each visible row and clear it.', 'Only matching rows appear until the filter is cleared.', 'read'),
 'sort': (2, 'Toggle a sortable column twice.', 'Rows follow the selected order without losing records.', 'read'),
 'pagination': (2, 'Move forward then back on a stable dataset.', 'Page identity changes and the original rows return without duplicates.', 'read'),
 'table': (2, 'Compare displayed columns and rows with the reference dataset.', 'Headers, row counts and cell values match the reference.', 'reference dataset'),
 'upload': (2, 'Try one permitted sample and one unsupported file type.', 'Only the permitted file is accepted and can be retrieved.', 'sandbox'),
 'download': (2, 'Request an authorized export and open the resulting file.', 'The file is readable and contains only the expected rows.', 'authorized sample'),
 'role': (1, 'Compare the same route under two approved roles.', 'Access and visible data follow the approved permission matrix.', 'approved accounts and role matrix'),
 'create': (1, 'Create a uniquely tagged disposable record.', 'Exactly one matching row persists after reopening.', 'sandbox'),
 'update': (1, 'Change one field on the owned fixture and reopen it.', 'The new value persists and other fields are unchanged.', 'sandbox'),
 'delete': (1, 'Remove only the disposable record created for this case.', 'The record follows the documented deletion policy and unrelated rows remain.', 'sandbox'),
 'workflow': (1, 'Follow the mapped path from the starting page to this module.', 'Each destination opens in sequence and retains the intended session.', 'read'),
 'dynamic': (2, 'Repeat the documented state transition and inspect newly visible controls.', 'New controls become usable without duplicates.', 'approved workflow'),
}


def propose(features, counts):
    kinds = {'open'} | (set(features) & RULES.keys())
    if counts.get('forms'):
        kinds.update(('positive','business_rule'))
    if counts.get('tables'):
        kinds.add('table')
    return kinds


def read(run, name, default):
    try:
        return json.loads((run.path/name).read_text(encoding='utf8'))
    except (OSError, ValueError):
        return default


def publish(run):
    graph=read(run,'application-map.json',{})
    nodes=graph.get('nodes',[])
    checks={c['id']:c for c in run.checks}
    risks={c.get('page_id') for c in checks.values() if c['status']=='Failed'}
    cases=[]
    parents={}
    # Use one shortest path per reachable module, even when menus contain cycles.
    from collections import defaultdict, deque
    adj=defaultdict(list)
    for edge in graph.get('edges',[]):
        adj[edge['from']].append(edge['to'])
    root=graph.get('entry_id')
    queue=deque([root] if root else [])
    if root:
        parents[root]=None
    while queue:
        src=queue.popleft()
        for dest in adj[src]:
            if dest not in parents:
                parents[dest]=src
                queue.append(dest)
    for node in nodes:
        key=node['id']
        kinds=set(node.get('planned_types',[])) or {'open'}
        if node.get('login_prompt_observed') or (key==root and graph.get('entry_login_observed')):
            kinds.add('role')
        if node.get('count_changes'):
            kinds.add('dynamic')
        if parents.get(key):
            kinds.add('workflow')
        for kind in sorted(kinds & RULES.keys()):
            priority,action,expected,gate=RULES[kind]
            cases.append(dict(id=f'{key}-{kind}',module_id=key,scenario=kind,
                              priority=1 if key in risks else priority,action=action,
                              expected=expected,requires=gate,status='Planned'))
    cases.sort(key=lambda c:(c['priority'],c['module_id'],c['scenario']))
    advice=[]
    ai=read(run,'ai-analysis.json',{}) if run.config.get('include_ai_suggestions') else {}
    for item in ai.get('suggested_scenarios',[])[:12]:
        if not isinstance(item,dict) or not isinstance(item.get('evidence_ids'),list):
            continue
        ids=[i for i in item['evidence_ids'] if isinstance(i,str) and i in checks]
        if ids and isinstance(item.get('title'),str):
            advice.append(dict(title=item['title'][:400], evidence_ids=ids,
                               module_ids=sorted({checks[i]['page_id'] for i in ids if checks[i].get('page_id')}),
                               limitation=str(item.get('limitation',''))[:400],status='Review required'))
    summary=dict(modules=len(nodes),planned=len(cases),by_type=dict(Counter(c['scenario'] for c in cases)),
                 suggestions=len(advice))
    result=dict(schema=1,run_id=run.id,advisory_only=True,summary=summary,
                sandbox='Requires explicit authorization, an isolated environment and disposable test data.',
                modules=[dict(id=n['id'],name=n['name'],observed_status=n['status']) for n in nodes],
                route_parent=parents,cases=cases,ai_suggestions=advice,
                source_plan=read(run,'test-plan.json',[]),
                document_cases=run.discovery.get('single_pass',{}).get('document_cases',[]))
    atomic_json(run.path/'scenario-plan.json',redact(result))
    run.discovery['scenario_plan']=summary
    return summary

