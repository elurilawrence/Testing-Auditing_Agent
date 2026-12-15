"""Bounded report generation and independent emergency PDF renderer."""
from pathlib import Path
import json, subprocess, sys, time

REPORT_TIMEOUT=90

def valid_pdf(path):
    try:
        with Path(path).open('rb') as f:
            if f.read(5)!=b'%PDF-':return False
            f.seek(0,2);f.seek(max(0,f.tell()-1024))
            return b'%%EOF' in f.read()
    except OSError:return False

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

if __name__=='__main__':main()
