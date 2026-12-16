<<<<<<< HEAD
"""Direct, streaming issues PDF generation and saved-result recovery.
The public build_bounded name/timeout parameter remain for caller compatibility.
No subprocess or hard 90-second report timer is used by this path.
"""
from pathlib import Path
import json,sys,time

REPORT_TIMEOUT=None
=======
"""Bounded report generation and independent emergency PDF renderer."""
from pathlib import Path
import json, subprocess, sys, time

REPORT_TIMEOUT=90
>>>>>>> origin/main

def valid_pdf(path):
    try:
        with Path(path).open('rb') as f:
            if f.read(5)!=b'%PDF-':return False
            f.seek(0,2);f.seek(max(0,f.tell()-1024))
            return b'%%EOF' in f.read()
    except OSError:return False

<<<<<<< HEAD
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
        atomic_json(folder/'report-status.json',{'renderer':'streaming-standard-library','layout_version':2,
            'read_seconds':round(read_seconds,4),'total_seconds':round(time.monotonic()-started,4),
            'source_checks':len(result['checks']),'pdf_bytes':path.stat().st_size,'status':'Ready'})
    except OSError:pass
    for name in ('report-error.txt','report-recovery.txt'):
        try:(folder/name).unlink(missing_ok=True)
        except OSError:pass
    return path
=======
def build_bounded(folder,timeout=REPORT_TIMEOUT):
    folder=Path(folder).resolve();path=folder/'AuditPilot_Report.pdf'
    interpreter=Path(sys.executable)
    if interpreter.name.lower()=='pythonw.exe' and interpreter.with_name('python.exe').is_file():interpreter=interpreter.with_name('python.exe')
    started=time.monotonic();errors=[]
    for fallback in (False,True):
        remaining=timeout-(time.monotonic()-started)
        if remaining<=0:break
        budget=remaining if fallback else min(remaining,timeout*0.72)
        command=[str(interpreter),'-u',str(Path(__file__).resolve())]+(['--fallback'] if fallback else [])+[str(folder)]
        try:
            subprocess.run(command,check=True,timeout=budget,capture_output=True,text=True,encoding='utf-8',errors='replace',cwd=str(Path(__file__).resolve().parent),creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            if not valid_pdf(path):raise RuntimeError('PDF worker did not publish a complete report.')
            if fallback:
                try:(folder/'report-recovery.txt').write_text('Primary renderer failed; independent text PDF generated successfully. Original results retained.\n',encoding='utf-8')
                except OSError:pass
            return path
        except subprocess.TimeoutExpired:errors.append('renderer timed out')
        except subprocess.CalledProcessError as e:errors.append((e.stderr or e.stdout or 'PDF worker exited unsuccessfully').strip()[-600:])
        except (OSError,RuntimeError) as e:errors.append(str(e)[:400])
        finally:
            for p in folder.glob('.report-*.pdf'):
                try:p.unlink()
                except OSError:pass
    diagnostic='; '.join(errors)[-1200:]
    try:(folder/'report-error.txt').write_text(diagnostic,encoding='utf-8')
    except OSError:pass
    if errors and all(e=='renderer timed out' for e in errors):raise TimeoutError(f'PDF generation exceeded its {timeout:g}-second budget. Saved results can be recovered without retesting.')
    raise RuntimeError('PDF generation failed. Saved results can be recovered without retesting. '+diagnostic)
>>>>>>> origin/main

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
    result['checks']=list(rows.values());return result

<<<<<<< HEAD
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
=======
def main():
    folder=Path(sys.argv[-1]).resolve()
    if len(sys.argv)>2 and sys.argv[1]=='--recover':
        print(build_bounded(folder))
    elif len(sys.argv)>2 and sys.argv[1]=='--fallback':
        from fallback_pdf import generate
        generate(read_results(folder),folder)
    else:
        from reports import generate_pdf
        generate_pdf(read_results(folder),folder)
>>>>>>> origin/main

if __name__=='__main__':main()
