"""Direct, streaming issues PDF generation and saved-result recovery.
The public build_bounded name/timeout parameter remain for caller compatibility.
No subprocess or hard 90-second report timer is used by this path.
"""
from pathlib import Path
import json,sys,time

REPORT_TIMEOUT=None

def valid_pdf(path):
    try:
        with Path(path).open('rb') as f:
            if f.read(5)!=b'%PDF-':return False
            f.seek(0,2);f.seek(max(0,f.tell()-1024))
            return b'%%EOF' in f.read()
    except OSError:return False

def report_is_current(path):
    """Legacy PDFs can still be downloaded if their source results are unavailable."""
    path=Path(path)
    if not valid_pdf(path):return False
    if not any((path.parent/name).is_file() for name in ('results.json','checks.jsonl')):
        return True
    from fallback_pdf import PDF_LAYOUT_MARKER
    try:
        with path.open('rb') as file:return PDF_LAYOUT_MARKER in file.read(128)
    except OSError:return False

def build_bounded(folder,timeout=REPORT_TIMEOUT):
    """Write locally with standard-library code; timeout is a legacy ignored argument.
    Disk/permission/input failures are reported as such, never converted to a timeout.
    Temporary output is owned and cleaned by the writer, not by a folder-wide glob.
    """
    folder=Path(folder).resolve();started=time.monotonic()
    try:
        result=read_results(folder);read_seconds=time.monotonic()-started
        from fallback_pdf import generate
        path=generate(result,folder)
        if not valid_pdf(path):raise RuntimeError('PDF output is incomplete.')
    except Exception as error:
        message=f'{type(error).__name__}: {error}'
        try:(folder/'report-error.txt').write_text(message[:1200],encoding='utf-8')
        except OSError:pass
        raise
    # A valid published PDF must not be hidden by optional diagnostics failures.
    try:
        from model import atomic_json
        atomic_json(folder/'report-status.json',{'renderer':'streaming-standard-library','layout_version':4,
            'read_seconds':round(read_seconds,4),'total_seconds':round(time.monotonic()-started,4),
            'source_checks':len(result['checks']),'pdf_bytes':path.stat().st_size,'status':'Ready'})
    except OSError:pass
    for name in ('report-error.txt','report-recovery.txt'):
        try:(folder/name).unlink(missing_ok=True)
        except OSError:pass
    return path

def read_results(folder):
    """Merge saved checks with the append-only journal, including late checks."""
    folder=Path(folder);result={};saved=False
    try:
        result=json.loads((folder/'results.json').read_text(encoding='utf-8-sig'))
        saved=isinstance(result,dict) and isinstance(result.get('checks'),list)
    except (OSError,ValueError):pass
    if not saved:result={}
    rows={c.get('id'):c for c in result.get('checks',[]) if isinstance(c,dict) and c.get('id')}
    try:
        with (folder/'checks.jsonl').open(encoding='utf-8-sig') as f:
            for line in f:
                try:
                    c=json.loads(line)
                    if isinstance(c,dict) and c.get('id') and c.get('status'):rows[c['id']]=c
                except ValueError:continue
    except OSError:pass
    if not saved and not rows:raise ValueError('No readable saved results or check journal found.')
    if not saved:result.update(application='Recovered assessment',state='Recovered - partial coverage')
    result['checks']=list(rows.values())
    from report_coverage import counts
    result['summary']=counts(result)
    # Recover persisted coverage inventories even when a worker exits before the final snapshot.
    discovery=result.setdefault('discovery',{})
    for filename,key,typ in [('executed-cases.json','executed_cases',list),('single-pass.json','single_pass',dict),('document-execution.json','document_execution',list),('document-plan.json','document_plan',dict)]:
        try:
            value=json.loads((folder/filename).read_text(encoding='utf-8'))
            if isinstance(value,typ):discovery[key]=value
        except (OSError,ValueError):pass
    try:
        plan=json.loads((folder/'scenario-plan.json').read_text(encoding='utf-8'))
        if isinstance(plan,dict):result['scenario_inventory']=plan
    except (OSError,ValueError):pass
    if not result.get('coverage'):
        try:result['coverage']=json.loads((folder/'execution-checkpoint.json').read_text(encoding='utf-8')).get('coverage',{})
        except (OSError,ValueError,AttributeError):pass
    quality={r.get('id'):r for r in result.get('quality_checks',[])}
    if not quality:
        try:quality={r.get('id'):r for r in json.loads((folder/'quality-initial.json').read_text(encoding='utf-8'))}
        except (OSError,ValueError):pass
    try:
        for line in (folder/'quality-journal.jsonl').read_text(encoding='utf-8').splitlines():
            try:
                row=json.loads(line)
                if isinstance(row,dict) and row.get('id'):quality[row['id']]=row
            except ValueError:continue
    except OSError:pass
    result['quality_checks']=list(quality.values())
    try:marker=json.loads((folder/'worker-interrupted.json').read_text(encoding='utf-8'))
    except (OSError,ValueError):marker=None
    if marker:
        from execution_recovery import mark_partial
        mark_partial(result,marker.get('reason','Worker interrupted.'))
    return result

def latest_run():
    from model import data_root
    root=data_root()/'runs'
    folders=[p for p in root.iterdir() if p.is_dir() and any((p/n).is_file() for n in ('results.json','checks.jsonl'))] if root.is_dir() else []
    if not folders:raise ValueError('No saved assessments found. Use --recover with an existing run folder.')
    return max(folders,key=lambda p:p.name)

def main():
    args=sys.argv[1:]
    if args==['--recover-latest']:folder=latest_run()
    elif len(args)==2 and args[0] in ('--recover','--fallback'):folder=Path(args[1]).resolve()
    elif len(args)==1 and not args[0].startswith('--'):folder=Path(args[0]).resolve()
    else:raise SystemExit('Usage: python app/report_task.py --recover RUN_FOLDER | --recover-latest')
    print(build_bounded(folder))

if __name__=='__main__':main()
