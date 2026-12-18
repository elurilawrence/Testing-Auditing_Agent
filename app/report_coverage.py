"""One evidence-led report projection. Coverage inventories are not extra test outcomes."""
from collections import Counter
from functional_report import plain, route
from execution_diagnostics import classify
from model import STATUSES


def text(v):
    if isinstance(v,(list,tuple)):return '; '.join(text(x) for x in v)
    return plain(v)


def check_rows(result):
    for c in result.get('checks',[]):
        kind,reason,action=classify(c)
        case=c.get('test_case') or {}
        steps='; '.join(text(step.get('action'))+' — '+text(step.get('target'))+' — '+text(step.get('status')) for step in case.get('steps',[]) if isinstance(step,dict))
        yield [text(c.get('id')),text(c.get('category')),route(c.get('page_url') or c.get('module','')),text(c.get('title')),text(c.get('status')),text(c.get('severity')),text(c.get('expected')),text(c.get('actual')),text(kind),text(reason),text(action),text(c.get('evidence',[])),text(c.get('confidence')),text(c.get('expectation_source')),text(c.get('steps_to_reproduce') or steps),text(c.get('remediation'))]

CHECK_HEADERS=['Check ID','Category','Route / Page','Check','Outcome','Severity','Expected result','Actual result / reason','Classification','Cause category','Next action','Evidence references','Confidence','Expectation source','Recorded reproduction / steps','Recommended fix']
GAP_HEADERS=['Inventory','ID','Item','Route / Scope','Status','Reason / remaining work','Evidence / linked IDs']


def coverage_rows(result, *, running=False):
    d=result.get('discovery',{});cov=result.get('coverage',{});rows=[]
    def add(kind,ident,title,scope,status,reason,refs=()):
        if status in ('Waiting','Queued','Running','Checking','Planned','Not run') and not running:
            status='Not tested' if status!='Planned' else 'Planned / unverified'
        rows.append([text(kind),text(ident),text(title),route(scope),text(status),text(reason),text(refs)])
    for p in cov.get('pages',[]):
        status=p.get('status','Unknown');why=p.get('reason') or ''
        if status!='Duplicate':
            add('Page / module',p.get('id'),p.get('name'),p.get('url',''), 'Partial coverage' if status=='Checked' and why else status,why or ('Page sampled; complete business coverage is not established.' if status=='Checked' else 'No complete page execution recorded.'))
            layout=p.get('screen_sizes','Not run');counts=p.get('screen_size_counts') or {}
            add('Responsive sweep',p.get('id'),p.get('name'),p.get('url',''),'Checked' if layout=='Done' else 'Partial coverage' if layout=='Not completed' else layout,
                f"{counts.get('checked',0)} / {counts.get('planned',0)} viewport checks recorded; {layout}." if counts else f'{layout}; no complete sweep evidence.' if layout!='Done' else 'Viewport sweep recorded.')
            for v in p.get('viewport_details',[]):
                add('Individual viewport',p.get('id'),f"{p.get('name','')} — {v.get('width')} × {v.get('height')}",p.get('url',''),v.get('status','Unknown'),v.get('reason',''))
    for q in result.get('quality_checks',[]):
        status=q.get('verdict','Not assessed') if q.get('execution')=='Completed' else q.get('execution','Not assessed')
        add('Fixed quality',q.get('id'),q.get('title'),q.get('scope',''),status,q.get('reason',''),q.get('related_checks',[]))
    # Structured cases and prose requirements deliberately remain distinct inventories.
    for r in d.get('single_pass',{}).get('document_cases',result.get('single_pass_cases',[])):
        add('Document workflow',r.get('id') or r.get('key'),r.get('name'),r.get('page',''),r.get('status','Unknown'),r.get('reason') or 'No verified workflow outcome recorded.',r.get('case_ids',[]))
    for r in d.get('document_execution',result.get('document_execution',[])):
        add('Document API / reference',r.get('id'),r.get('name') or r.get('path'),r.get('path') or r.get('collection',''),r.get('status','Unknown'),r.get('reason') or 'No verified outcome recorded.',r.get('related_checks',[]))
    # Planned cases without exact execution ledger links are not treated as passed.
    for r in d.get('executed_cases',result.get('executed_cases',[])):
        add('Recorded workflow',r.get('id'),r.get('scenario'),r.get('page_url',''),r.get('status','Unknown'),r.get('verification_scope') or 'See recorded workflow steps; full business coverage is not established.')
    brief=d.get('testing_document',result.get('document',{}))
    for s in brief.get('sections',[]):
        reqs=s.get('requirements') or [s.get('title','')]
        for i,req in enumerate(reqs,1):
            add('Document requirement',f"{s.get('id','DOC')}-{i}",req,s.get('title',''),'Unverified','No exact requirement-to-result assertion link. Related observations do not prove this requirement.')
    for t in result.get('tool_runs',{}).values():
        add('Tool execution',t.get('tool'),t.get('tool'),'Managed tool',t.get('status','Unknown'),t.get('detail',''))
    for i,r in enumerate(result.get('network_blocks',[]),1):
        add('Blocked network request',i,r.get('method','')+' '+route(r.get('url','')),r.get('page',''),'Blocked',r.get('reason') or 'Request held by safe testing policy.')
    # The published scenario plan is advisory, not an execution ledger.
    plan=result.get('scenario_inventory',{})
    names={m.get('id'):m.get('name') for m in plan.get('modules',[])}
    for r in plan.get('cases',[]):
        add('Suggested scenario',r.get('id'),r.get('action') or r.get('scenario'),names.get(r.get('module_id'),r.get('module_id','')),'Planned / unverified','Requires: '+str(r.get('requires',''))+'. No exact execution link; related checks may exist.')
    # If browser never started, expose declared fixtures instead of silently losing them.
    docplan=d.get('document_plan',{})
    workflows=d.get('single_pass',{}).get('document_cases',result.get('single_pass_cases',[]))
    docruns=d.get('document_execution',result.get('document_execution',[]))
    # Exact structured keys on new runs, conservative legacy matching for older saved runs.
    workflow_keys={r.get('key') for r in workflows if r.get('key')}
    legacy=Counter((r.get('kind'),r.get('name'),route(r.get('page',''))) for r in workflows)
    for key in ('functional','ui_crud'):
        for i,r in enumerate(docplan.get(key,[]),1):
            match=(key,r.get('name'),route(r.get('page','')))
            if r.get('key') in workflow_keys:continue
            if not r.get('key') and legacy[match]:legacy[match]-=1;continue
            add('Declared '+key,r.get('id') or i,r.get('name'),r.get('page',''),'Unverified','No execution ledger link available for this declaration.')
    executed_keys={r.get('plan_key') for r in docruns if r.get('plan_key')}
    old_crud=Counter(r.get('name') for r in docruns if r.get('kind')=='crud' and not r.get('plan_key'))
    endpoints={(r.get('method'),route(r.get('path',''))) for r in docruns if r.get('kind')=='endpoint'}
    references={r.get('id') for r in docruns if r.get('kind')=='reference'}
    for key in ('crud','endpoints','reference_cases'):
        for i,r in enumerate(docplan.get(key,[]),1):
            if key=='crud':
                if r.get('key') in executed_keys:continue
                if not r.get('key') and old_crud[r.get('name')]:old_crud[r.get('name')]-=1;continue
            if key=='endpoints' and (r.get('method'),route(r.get('path',''))) in endpoints:continue
            if key=='reference_cases' and r.get('id') in references:continue
            add('Declared '+key,r.get('id') or i,r.get('name') or r.get('scenario') or r.get('method'),r.get('path') or r.get('collection',''),'Unverified','No document execution ledger link available.')
    return rows


def gaps(result,**kw):
    return [r for r in coverage_rows(result,**kw) if (r[4] not in ('Passed','Failed','Checked','Duplicate','Completed') or (r[0]=='Page / module' and r[4]=='Failed'))]


def counts(result):
    c=Counter(r.get('status','Unknown') for r in result.get('checks',[]))
    return {**{s:c.pop(s,0) for s in STATUSES},**dict(c)}


def workflow_outcome(cases):
    if not cases:return 'Blocked','No executable case result recorded.'
    statuses=[c.get('status') for c in cases]
    rank=('Failed','Blocked','Needs Review','Skipped','Passed')
    statuses=[s if s in rank else 'Blocked' for s in statuses]
    outcome=min(statuses,key=rank.index)
    reasons=[]
    for c,status in zip(cases,statuses):
        if status=='Passed':continue
        for step in c.get('steps',[]):
            if step.get('status') not in ('Passed',None):reasons.append(text(step.get('actual') or step.get('action')))
        reasons.extend(text(x) for x in c.get('verification_scope',[]))
    detail='; '.join(dict.fromkeys(r for r in reasons if r))[:1800]
    return outcome,', '.join(f'{n} {s}' for s,n in Counter(statuses).items())+('. '+detail if detail else '. See recorded workflow evidence.')
