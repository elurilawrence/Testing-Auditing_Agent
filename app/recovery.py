import json
from pathlib import Path
from model import atomic_json,now,STATUSES
from reports import generate_reports

def recover(folder,pdf_only=False):
    folder=Path(folder)
    p=folder/'results.json'
    if p.exists():result=json.loads(p.read_text(encoding='utf-8'))
    else:
        result={'schema_version':1,'application_version':'1.0.0','run_id':folder.name,'application':'Recovered assessment','started':'Unknown','stack':[],'modules':[],'routes':[],'discovery':{},'tool_versions':{},'requests':[],'pages':[],'resources':[],'logs':[],'checks':[]}
    checks=[]
    journal=folder/'checks.jsonl'
    if journal.exists():
        for line in journal.read_text(encoding='utf-8').splitlines():
            try:checks.append(json.loads(line))
            except ValueError:pass
    if checks:result['checks']=checks
    if not result.get('checks'):raise ValueError('No recoverable test results in this folder.')
    result.update(state='Recovered — partial coverage',finished=now(),summary={s:sum(c['status']==s for c in result['checks']) for s in STATUSES})
    quality_journal=folder/'quality-journal.jsonl';initial=folder/'quality-initial.json'
    if quality_journal.exists() or initial.exists() or result.get('quality_checks'):
        from quality import initial_rows,summary as quality_summary,export_quality
        rows=result.get('quality_checks') or (json.loads(initial.read_text(encoding='utf-8')) if initial.exists() else initial_rows())
        by_id={r['id']:r for r in rows}
        if quality_journal.exists():
            for line in quality_journal.read_text(encoding='utf-8').splitlines():
                try:
                    row=json.loads(line)
                    if row.get('id') in by_id:by_id[row['id']]=row
                except (ValueError,TypeError):pass
        rows=list(by_id.values())
        for row in rows:
            if row['execution'] in ('Waiting','Running'):row.update(execution='Blocked',verdict='Not assessed',reason='Run was interrupted before applicable evidence completed. '+row['prerequisite'],scope='Recovered partial run')
        result.update(quality_checks=rows,quality_summary=quality_summary(rows))
        from types import SimpleNamespace
        export_quality(SimpleNamespace(quality_results=rows,path=folder,discovery=result.get('discovery',{})))
    atomic_json(folder/'results.json',result)
    if pdf_only:
        from report_task import build_bounded
        build_bounded(folder)
    else:generate_reports(result,folder)
    return result
