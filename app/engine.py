from __future__ import annotations
import asyncio, importlib.metadata, json, os, queue, sqlite3, sys, threading, time, traceback, subprocess
from pathlib import Path
from model import Run, now, data_root, atomic_json
from discovery import inspect_source, inspect_sqlite, make_plan
from security import dependencies, bandit_scan, gitleaks_scan, blocked_capabilities, transport, Zap
from report_task import build_bounded

class Engine:
    def __init__(self,config,emit=None,commands=None):
        self.run=Run(config,emit)
        from quality import ensure_quality
        ensure_quality(self.run)
        self.commands=commands or queue.Queue();self.finished=threading.Event()
    def monitor(self):
        try:
            import psutil
            p=psutil.Process();p.cpu_percent()
            while not self.finished.wait(2):
                children=p.children(recursive=True)
                samples=[p]+children;rss=0
                for q in samples:
                    try:rss+=q.memory_info().rss
                    except psutil.Error:pass
                self.run.resources.append({'time':now(),'client_rss_mb':round(rss/1024/1024,1),'engine_cpu_percent':p.cpu_percent(),'child_processes':len(children)})
                if len(self.run.resources)>1000:self.run.resources=self.run.resources[-1000:]
        except ImportError:pass
    def execute(self):
        run=self.run;zap=Zap(run)
        threading.Thread(target=self.monitor,daemon=True).start()
        run.event('started',run_id=run.id,folder=str(run.path))
        try:
            if not run.config.get('source') and not run.config.get('url'):raise ValueError('Provide a URL or source project folder.')
            for name in ['playwright','PySide6-Essentials','reportlab','python-docx','bandit','pytest','hypothesis','schemathesis','locust']:
                try:run.tool_versions[name]=importlib.metadata.version(name)
                except importlib.metadata.PackageNotFoundError:pass
            from briefs import decode_document,outline
            brief_path=Path(run.config.get('brief_path') or Path(__file__).resolve().parent.parent/'resources'/'Testing_Prompt.md')
            brief_text=decode_document(brief_path);brief={'name':brief_path.name,'sections':outline(brief_text)}
            run.event('document',document=brief)
            from reference_cases import extract_cases
            run.discovery['reference_cases']=extract_cases(brief_path)
            run.discovery['testing_document']=brief
            atomic_json(run.path/'reference-cases.json',run.discovery['reference_cases'])
<<<<<<< HEAD
            from document_flow import analyze_document,public_plan
            run.document_plan=analyze_document(brief_path,brief_text,run.discovery['reference_cases'])
            run.discovery['document_plan']=public_plan(run.document_plan)
            atomic_json(run.path/'document-plan.json',run.discovery['document_plan'])
=======
>>>>>>> origin/main
            run.progress('Document analysis',f"Read testing document: {len(brief['sections'])} sections; unsupported business requirements remain explicitly untested",3)
            run.add('Document analysis','Testing document','Testing guide text read','Uploaded or built-in testing guide is decoded',f"{len(brief['sections'])} sections indexed. Reading the guide is not execution of its requested tests.",'Passed')
            if run.config.get('archive_gaps'):run.discovery['archive_gaps']=run.config['archive_gaps']
            inspect_source(run);run.save();make_plan(run)
            if run.config.get('url') and not run.cancel.is_set():
                from browser import BrowserAudit
<<<<<<< HEAD
                run.event('browser_status',status='Preparing',message='Preparing the testing session. Use View testing flow to open its window. Browser traffic goes directly to the application.')
                transport(run)
                from passive_capture import PassiveCapture
                capture=PassiveCapture(run.config['url'])
                run.save()
                try:asyncio.run(BrowserAudit(run,self.commands,passive_capture=capture).execute())
=======
                run.event('browser_status',status='Preparing',message='Preparing visible testing Chrome. Passive proxy startup, when installed, may take up to 40 seconds.')
                transport(run)
                proxy=None
                if not run.config.get('skip_external_workers'):proxy=zap.start()
                run.save()
                try:asyncio.run(BrowserAudit(run,self.commands,proxy).execute())
>>>>>>> origin/main
                except Exception as e:
                    message=f'{type(e).__name__}: {str(e)[:800]}'
                    run.event('browser_status',status='Failed',message=message)
                    run.add('Browser','Runtime','Browser execution','Testing Chrome launches before runtime checks',message,'Blocked',remediation='If no browser was found, run: python -m playwright install chromium. Check the Browser status panel before retrying.')
<<<<<<< HEAD
                if not run.config.get('skip_external_workers') and not run.cancel.is_set() and capture.entries:
                    if zap.start() and zap.import_capture(capture):zap.collect()
=======
                zap.collect()
>>>>>>> origin/main
            elif not run.config.get('url'):
                run.event('browser_status',status='Not requested',message='No website/dashboard URL was supplied. Source-only analysis does not open Chrome or execute page/API checks.')
                run.add('Browser','Runtime','Runtime testing availability','Running application URL is available','Source-only analysis ran. The project was not executed, installed, imported or automatically deployed.','Blocked')
            if not run.cancel.is_set() and run.config.get('source'):
                bandit_scan(run)
                if not run.config.get('skip_external_workers'):
                    gitleaks_scan(run)
                    from advanced import opengrep
                    opengrep(run)
                inspect_sqlite(run)
                if run.packages and not run.config.get('offline'):dependencies(run)
                elif run.packages:run.add('Dependencies','OSV','Online advisory feed','A current advisory database is available','Offline execution requested; dependency advisories were not queried.','Blocked')
<<<<<<< HEAD
            if (run.config.get('include_ai_suggestions',False) or __import__('os').environ.get('AUDITPILOT_OLLAMA_MODEL')) and not run.cancel.is_set() and not run.config.get('skip_external_workers'):
=======
            if run.config.get('include_ai_suggestions',False) and not run.cancel.is_set() and not run.config.get('skip_external_workers'):
>>>>>>> origin/main
                from intelligence import analyze
                analyze(run)
            blocked_capabilities(run)
            from advanced import consolidate,record_existing_tools
            record_existing_tools(run)
            run.consolidated_findings=consolidate(run.checks);run.event('findings',findings=run.consolidated_findings)
            run.state='Cancelled — partial results' if run.cancel.is_set() else 'Completed — coverage limits apply'
        except Exception as e:
            run.state='Interrupted — partial results'
            run.add('Execution','Engine','Run completion','Available scan stages complete',f'{type(e).__name__}: {str(e)[:500]}','Blocked')
        finally:
            self.finished.set();run.finished=now()
<<<<<<< HEAD
            try:
                from regression import compare
                compare(run)
            except Exception as exc:run.progress('Regression','Comparison unavailable: '+type(exc).__name__,None)
=======
>>>>>>> origin/main
            files=[];report_error=''
            run.progress('Reporting','Testing finished. Saving results and preparing the PDF report.',94)
            try:
                try:run.quality.finalize()
                except Exception as e:
                    run.add('Reporting','Quality summary','Finalize quality checks','Quality summary finalized',type(e).__name__,'Blocked')
                try:run.save()
                except OSError:
                    # The append-only check journal is independently recoverable.
                    pass
                run.progress('Reporting','Generating the failed-only PDF report.',97)
                report=build_bounded(run.path)
                files.append(str(report))
                run.event('report_ready',file=str(report))
            except Exception as e:
                report_error=f'{type(e).__name__}: {str(e)[:400]}'
                run.add('Reporting','Report','Report generation','PDF report is generated',report_error,'Blocked')
                run.event('report_failed',message=report_error)
            # The PDF is already downloadable. Only inexpensive structured records
            # are written in the normal run; no handbook, chart or Word rendering.
            try:
                from documentation import document_tasks
                tasks=document_tasks(locals().get('brief',{'sections':[]}),run.checks,True)
                atomic_json(run.path/'document-tasks.json',tasks)
                run.event('document_tasks',tasks=tasks)
                from quality import export_quality
                files.extend(export_quality(run))
                from advanced import defectdojo
                from defects import confirmed_issues
                result=run.result()
                for name,data in [('issues.json',confirmed_issues(run.checks)),('tool-runs.json',run.tool_runs),('consolidated-findings.json',run.consolidated_findings),('generated-api-tests.json',run.generated_api),('load-probe.json',run.load_probe),('lighthouse.json',run.lighthouse),('coverage.json',run.coverage),('api-results.json',run.api_results),('blocked-requests.json',run.network_blocks),('defectdojo-generic.json',defectdojo(result))]:
                    atomic_json(run.path/name,data)
            except Exception as e:
                run.add('Reporting','Internal records','Save additional records','Structured records are saved',f'{type(e).__name__}: {str(e)[:200]}','Blocked')
            try:run.save()
            except Exception as e:
                if not report_error and not files:report_error=str(e)[:400]
            try:
                with sqlite3.connect(data_root()/'history.sqlite',timeout=2) as db:
                    db.execute('CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY,started TEXT,application TEXT,status TEXT,folder TEXT,summary TEXT)')
                    db.execute('INSERT OR REPLACE INTO runs VALUES(?,?,?,?,?,?)',(run.id,run.started,run.config.get('url') or Path(run.config.get('source') or 'Application').name,run.state,str(run.path),json.dumps(run.summary())))
            except sqlite3.Error:pass
            run.event('finished',folder=str(run.path),files=files,summary=run.summary(),state=run.state,report_error=report_error)
            # Cleanup must not hide an already completed PDF.
            try:zap.stop()
            except Exception:pass
        return run.result()

def worker():
    import queue
    first=sys.stdin.readline()
    config=json.loads(first)
    commands=queue.Queue()
    output_lock=threading.Lock()
    def emit(event):
        with output_lock:
            sys.stdout.write(json.dumps(event,ensure_ascii=True)+'\n');sys.stdout.flush()
    engine=Engine(config,emit,commands)
    def read_commands():
        for line in sys.stdin:
            try:
                cmd=json.loads(line)
                if cmd.get('action')=='cancel':engine.run.cancel.set()
                elif cmd.get('action')=='show_browser':engine.run.browser_focus.set()
                else:commands.put(cmd)
            except (ValueError,TypeError):pass
    threading.Thread(target=read_commands,daemon=True).start()
    engine.execute()

if __name__=='__main__':worker()
