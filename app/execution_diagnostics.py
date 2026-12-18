"""Conservative classification of recorded checks; never changes the original verdict."""
import collections,re
from functional_report import functional_rows,plain,route

RULES=[
 ('Authorization or prerequisites',r'authoriz|permission|safety policy|held back|disposable|fixture required|requires.*(?:scope|access)|not permitted|not supplied|not installed|unsupported|limit reached|cancelled|no .*contract|missing.*(?:binding|fixture|specification)|source-only', 'Provide approved scope, documented prerequisites or supported fixture; do not bypass policy.'),
 ('Control discovery',r'not uniquely visible|not unique|ambiguous|field binding|control.*not found|expected exactly one visible|locator|selector|option label', 'Wait for the exact visible control; use an unambiguous label or documented binding.'),
 ('Authentication/session',r'login or target scope|session expired|sign.in required|authentication continuation|login could not|otp', 'Resume through the existing guided authentication flow; never replay credentials or writes.'),
 ('Timing or transport',r'timeout|timed out|did not complete|could not be completed|request could not complete|could not open page|no matching response|not become visible|interaction could not|operation could not|no file download.*within', 'Check readiness, network response and exact target; retry only safe preparation/read operations.'),
 ('Insufficient evidence',r'not verified|could not be verified|not established|needs verification|cannot be verified|could not be matched|could not be made|still changing|no explicit.*assertion|needs review', 'Provide expected result, read-back or an explicit business assertion.'),
]

def classify(c):
    status=c.get('status','Unknown');title=str(c.get('title',''));actual=str(c.get('actual',''));text=title+' '+actual
    if status=='Passed':return ('Passed','Verified observation','')
    if c.get('category')=='Functional / Download' and actual=='File did not download.':
        return ('Needs verification','Legacy download timeout','Confirm click and response; do not infer a product bug from timeout alone.')
    # Explicit execution markers take precedence over wording inference.
    if c.get('execution_failure'):
        return ('Agent execution failure',c.get('execution_reason') or 'Execution incomplete','Review recorded attempts; recover safe preparation, never replay an uncertain write.')
    for reason,pattern,fix in RULES:
        if not re.search(pattern,text,re.I):continue
        if status not in ('Blocked','Skipped','Needs Review'):break
        kind='Blocked / skipped' if reason=='Authorization or prerequisites' else 'Agent execution failure' if reason in ('Control discovery','Timing or transport') else 'Needs verification'
        if status=='Skipped':kind='Blocked / skipped'
        return kind,reason,fix
    if status=='Failed':
        if functional_rows([c]):return ('Application bug','Confirmed functional failure','Fix the application and retest.')
        return ('Other failed check','Non-functional or insufficient functional evidence','Inspect original evidence; not included in developer bug report.')
    if status in ('Blocked','Skipped'):return ('Blocked / skipped','Prerequisite or coverage gap','Inspect recorded reason and provide the required prerequisites.')
    return ('Needs verification','Unresolved evidence','Add a source-grounded assertion or verify manually.')

def analyze(checks):
    rows=[];counts=collections.Counter();causes=collections.Counter()
    for c in checks:
        kind,reason,fix=classify(c);counts[kind]+=1
        if kind=='Passed':continue
        causes[(kind,reason)]+=1
        rows.append({'id':c.get('id'),'status':c.get('status'),'classification':kind,'reason':reason,'page':route(c.get('page_url') or c.get('module','')),'check':plain(c.get('title','')),'observed':plain(c.get('actual','')),'next_action':fix,'attempts':c.get('recovery_attempts',[])})
    return {'counts':dict(counts),'causes':[{'classification':k,'reason':r,'count':n} for (k,r),n in causes.most_common()], 'agent_failure_target':25,'agent_failure_count':counts['Agent execution failure'],'total_checks':len(checks),'cases':rows,'note':'Classification of recorded evidence, not a new execution or guaranteed root cause. Historical classifications are provisional. Genuine failures are never capped.'}

def save(result,folder):
    from pathlib import Path
    from model import atomic_json
    data=analyze(result.get('checks',[]));path=Path(folder)/'agent-diagnostics.json';atomic_json(path,data);return path
