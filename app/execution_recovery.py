"""Bounded worker supervision and partial-report recovery; never replay writes."""
from pathlib import Path
import json, subprocess, sys
from model import atomic_json, now, redact


def terminate_worker(proc):
    """Stop only the worker and its descendants, not the user's normal browser."""
    try:
        import psutil
        parent=psutil.Process(proc.pid)
        children=parent.children(recursive=True)
        for item in [*reversed(children),parent]:
            try:item.terminate()
            except psutil.Error:pass
        _,alive=psutil.wait_procs([parent,*children],timeout=5)
        for item in alive:
            try:item.kill()
            except psutil.Error:pass
    except Exception:
        try:proc.kill()
        except OSError:pass


def mark_partial(result,reason):
    result['state']='Interrupted — partial results'
    result['finished']=result.get('finished') or now()
    discovery=result.setdefault('discovery',{})
    discovery['worker_interruption']={'reason':reason}
    for case in discovery.get('executed_cases',[]):
        if case.get('status')=='Running':
            case.update(status='Blocked',finished=now())
            case.setdefault('verification_scope',[]).append('Interrupted; outcome uncertain, do not replay automatically.')
    for row in discovery.get('single_pass',{}).get('document_cases',[]):
        if row.get('status') in ('Waiting','Running'):row.update(status='Blocked',reason='Worker interrupted; no verified result.')
    coverage=result.get('coverage',{})
    for row in coverage.get('pages',[]):
        if row.get('status')=='Checking':row.update(status='Blocked',reason=reason)
    if coverage.get('pages'):
        coverage['pages_pending']=sum(r.get('status')=='Queued' for r in coverage['pages'])
        coverage['pages_blocked']=sum(r.get('status')=='Blocked' for r in coverage['pages'])
    return result


def finalize_cases(run):
    cases=run.discovery.get('executed_cases',[])
    changed=False
    for case in cases:
        if case.get('status')=='Running':
            case.update(status='Blocked',finished=now());case.setdefault('verification_scope',[]).append('Execution stopped before verification; no automatic replay.')
            run.event('case_updated',case=case);changed=True
    if changed:
        atomic_json(run.path/'executed-cases.json',redact(cases))


def recover_worker_outputs(folder,reason):
    folder=Path(folder)
    atomic_json(folder/'worker-interrupted.json',{'reason':redact(reason),'time':now()})
    if not any((folder/n).is_file() for n in ('checks.jsonl','results.json')):return []
    # Isolate recovery in its own bounded process so a report hang cannot freeze the dashboard.
    try:
        subprocess.run([sys.executable,str(Path(__file__).resolve()),str(folder)],timeout=120,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=False,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    except (OSError,subprocess.TimeoutExpired):pass
    return [name for name in ('AuditPilot_Report.pdf','AuditPilot_Report.xlsx','results.json','agent-diagnostics.json','worker-interrupted.json') if (folder/name).is_file()]


def build_partial(folder):
    from report_task import read_results,build_bounded
    result=read_results(folder)
    # Merge latest execution ledger; check journal is already merged by read_results.
    try:
        cases=json.loads((folder/'executed-cases.json').read_text(encoding='utf-8'))
        if isinstance(cases,list):result.setdefault('discovery',{})['executed_cases']=cases
    except (OSError,ValueError):pass
    try:
        ledger=json.loads((folder/'single-pass.json').read_text(encoding='utf-8'))
        if isinstance(ledger,dict):result.setdefault('discovery',{})['single_pass']=ledger
    except (OSError,ValueError):pass
    marker=json.loads((folder/'worker-interrupted.json').read_text(encoding='utf-8'))
    mark_partial(result,marker['reason'])
    from collections import Counter
    result['summary']=dict(Counter(c.get('status') for c in result.get('checks',[])))
    atomic_json(folder/'results.json',redact(result))
    try:build_bounded(folder)
    except Exception:pass
    try:
        from excel_report import generate
        generate(result,folder)
    except Exception:pass
    try:
        from execution_diagnostics import save
        save(result,folder)
    except Exception:pass

if __name__=='__main__':build_partial(Path(sys.argv[1]))
