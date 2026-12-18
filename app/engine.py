from __future__ import annotations
import logging
import asyncio, importlib.metadata, json, os, queue, sqlite3, sys, threading, time, traceback, subprocess
from pathlib import Path
from model import Run, now, data_root, atomic_json
from discovery import inspect_source, inspect_sqlite, make_plan
from security import dependencies, bandit_scan, gitleaks_scan, blocked_capabilities, transport, Zap
from report_task import build_bounded

def workbook_outputs(snapshot,folder):
    from excel_report import generate
    from execution_diagnostics import save
    diagnostics=save(snapshot,folder)
    started=time.perf_counter()
    workbook=generate(snapshot,folder)
    return [str(diagnostics),str(workbook)],round((time.perf_counter()-started)*1000,2)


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
            while not self.finished.wait(0.5):
                children=p.children(recursive=True)
                samples=[p]+children;rss=0
                for q in samples:
                    try:rss+=q.memory_info().rss
                    except psutil.Error:pass
                self.run.resources.append({'time':now(),'client_rss_mb':round(rss/1024/1024,1),'engine_cpu_percent':p.cpu_percent(),'child_processes':len(children)})
                sample=self.run.resources[-1]
                self.run.performance.sample(sample['client_rss_mb'],sample['engine_cpu_percent'])
                if len(self.run.resources)>1000:self.run.resources=self.run.resources[-1000:]
        except ImportError:logging.getLogger(__name__).debug("Resource monitor unavailable")
    def heartbeat(self):
        while not self.finished.wait(5):
            self.run.event('heartbeat',time=now(),paused=self.run.paused)

    def execute(self):
        threading.Thread(target=self.heartbeat,daemon=True).start()
        try:
            return self._execute()
        finally:
            self.finished.set()

    def _execute(self):
        run=self.run;zap=Zap(run)
        started=time.perf_counter()
        monitor=threading.Thread(target=self.monitor,daemon=True)
        monitor.start()
        run.event('started',run_id=run.id,folder=str(run.path))
        run.progress('Testing scope','Functional-first: browser controls and APIs before optional visual/security sweeps.' if not run.config.get('full_audit') else 'Comprehensive audit: functional checks plus visual and accessibility scans.',None)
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
            run.discovery['reference_cases']=extract_cases(brief_path) if not run.config.get('brief_sources') else [case for source in run.config['brief_sources'] for case in extract_cases(Path(source))]
            run.discovery['testing_document']=brief
            atomic_json(run.path/'reference-cases.json',run.discovery['reference_cases'])
            from document_flow import analyze_document,public_plan
            run.document_plan=analyze_document(brief_path,brief_text,run.discovery['reference_cases'])
            run.discovery['document_plan']=public_plan(run.document_plan)
            atomic_json(run.path/'document-plan.json',run.discovery['document_plan'])
            run.progress('Document analysis',f"Read testing document: {len(brief['sections'])} sections; unsupported business requirements remain explicitly untested",3)
            run.add('Document analysis','Testing document','Testing guide text read','Uploaded or built-in testing guide is decoded',f"{len(brief['sections'])} sections indexed. Reading the guide is not execution of its requested tests.",'Passed')
            if run.config.get('archive_gaps'):run.discovery['archive_gaps']=run.config['archive_gaps']
            with run.performance.measure('discovery'):
                inspect_source(run);run.save();make_plan(run)
            if run.config.get('url') and not run.cancel.is_set():
                run.event('browser_status',status='Preparing',message='Preparing the testing session. Browser traffic goes directly to the application.')
                audit=None;capture=None
                try:
                    from browser import BrowserAudit
                    from passive_capture import PassiveCapture
                    transport(run)
                    capture=PassiveCapture(run.config['url'])
                    run.save()
                    audit=BrowserAudit(run,self.commands,passive_capture=capture)
                    with run.performance.measure('browser_session'):
                        asyncio.run(audit.execute())
                except Exception as e:
                    from browser_lifecycle import target_closed, BrowserInterrupted
                    if audit is not None and (target_closed(e) or isinstance(e,BrowserInterrupted)):
                        if not run.cancel.is_set():audit.mark_interrupted('Testing Chrome closed or crashed before or during execution. Partial results are retained.')
                    else:
                        message=f'{type(e).__name__}: {str(e)[:800]}'
                        if isinstance(e,ModuleNotFoundError):
                            message += '. Restore missing AuditPilot source modules or install the required Python dependencies in the project virtual environment.'
                        run.discovery['browser_stage_error']={'reason':message}
                        run.event('browser_status',status='Failed',message=message)
                        run.add('Browser / Execution','Runtime','Browser execution','Testing Chrome launches before runtime checks',message,'Blocked',execution_failure=True,execution_reason='Browser startup or runtime',remediation='Check the browser status message. Verify source modules and Python dependencies; if Chromium is missing run: python -m playwright install chromium.')
                    run.event('auth_done')
                if capture is not None and not run.discovery.get('browser_stage_error') and not run.discovery.get('browser_interruption') and run.config.get('full_audit',False) and not run.config.get('skip_external_workers') and not run.cancel.is_set() and capture.entries:
                    if zap.start() and zap.import_capture(capture):zap.collect()
            elif not run.config.get('url'):
                run.event('browser_status',status='Not requested',message='No website/dashboard URL was supplied. Source-only analysis does not open Chrome or execute page/API checks.')
                run.add('Browser','Runtime','Runtime testing availability','Running application URL is available','Source-only analysis ran. The project was not executed, installed, imported or automatically deployed.','Blocked')
            if not run.cancel.is_set() and run.config.get('source') and (run.config.get('full_audit') or not run.config.get('url')):
                bandit_scan(run)
                if not run.config.get('skip_external_workers'):
                    gitleaks_scan(run)
                    from advanced import opengrep
                    opengrep(run)
                inspect_sqlite(run)
                if run.packages and not run.config.get('offline'):dependencies(run)
                elif run.packages:run.add('Dependencies','OSV','Online advisory feed','A current advisory database is available','Offline execution requested; dependency advisories were not queried.','Blocked')
            if run.config.get('include_ai_suggestions',False) and not run.cancel.is_set() and not run.config.get('skip_external_workers') and not run.config.get('offline'):
                from intelligence import analyze
                try:analyze(run)
                except Exception:run.progress('AI','Optional AI could not complete; testing and reporting continue.',86)
            blocked_capabilities(run)
            from advanced import consolidate,record_existing_tools
            record_existing_tools(run)
            run.consolidated_findings=consolidate(run.checks);run.event('findings',findings=run.consolidated_findings)
            run.state='Cancelled — partial results' if run.cancel.is_set() else 'Interrupted — partial results' if (run.discovery.get('browser_interruption') or run.discovery.get('browser_stage_error')) else 'Completed — coverage limits apply'
        except Exception as e:
            run.state='Interrupted — partial results'
            run.add('Execution','Engine','Run completion','Available scan stages complete',f'{type(e).__name__}: {str(e)[:500]}','Blocked')
        finally:
            run.finished=now()
            from execution_recovery import finalize_cases
            try:finalize_cases(run)
            except OSError:logging.getLogger(__name__).warning("Could not finalize case journal; attempting report recovery.")
            reporting_started=time.perf_counter()
            try:
                from regression import compare
                compare(run)
            except Exception as exc:run.progress('Regression','Comparison unavailable: '+type(exc).__name__,None)
            files=[];report_error=''
            try:
                from scenario_planner import publish
                with run.performance.measure('scenario_planning'):
                    publish(run)
                files.append(str(run.path/'scenario-plan.json'))
            except Exception as exc:
                logging.getLogger(__name__).warning('Scenario plan unavailable (%s)',type(exc).__name__)
            run.progress('Reporting','Testing finished. Saving results and preparing the PDF report.',94)
            try:
                try:run.quality.finalize()
                except Exception as e:
                    run.add('Reporting','Quality summary','Finalize quality checks','Quality summary finalized',type(e).__name__,'Blocked')
                try:run.save()
                except OSError:
                    logging.getLogger(__name__).warning("Results snapshot unavailable. Attempting recovery from the check journal.")
            except Exception as exc:
                logging.getLogger(__name__).warning('Snapshot preparation failed (%s)',type(exc).__name__)
            from parallel_work import width
            from concurrent.futures import ThreadPoolExecutor
            # Workers never mutate live checks. Both formats use the completed snapshot.
            pending=None
            snapshot=None
            with ThreadPoolExecutor(max_workers=1,thread_name_prefix='audit-report') as pool:
                try:
                    if width(run,'reports',2)>1:
                        from report_task import read_results
                        snapshot=read_results(run.path)
                        pending=pool.submit(workbook_outputs,snapshot,run.path)
                except Exception as exc:
                    logging.getLogger(__name__).warning('Using sequential reporting (%s)',type(exc).__name__)
                try:
                    run.progress('Reporting','Generating the findings and coverage PDF report.',97)
                    with run.performance.measure('pdf'):
                        report=build_bounded(run.path)
                    files.append(str(report))
                    run.event('report_ready',file=str(report))
                except Exception as e:
                    report_error=f'{type(e).__name__}: {str(e)[:400]}'
                    run.add('Reporting','Report','Report generation','PDF report is generated',report_error,'Blocked')
                    run.event('report_failed',message=report_error)
                try:
                    if snapshot is None:snapshot=__import__('report_task').read_results(run.path)
                    outputs,elapsed=pending.result() if pending else workbook_outputs(snapshot,run.path)
                    files.extend(outputs)
                    run.performance.stages['excel']=elapsed
                except Exception as e:
                    run.add('Reporting','Excel report','Excel generation','Excel report is generated',type(e).__name__+': '+str(e)[:250],'Blocked')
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
            if (run.path/'application-map.json').is_file():
                files.append(str(run.path/'application-map.json'))
            self.finished.set()
            monitor.join(timeout=1)
            run.performance.stages['reporting']=round((time.perf_counter()-reporting_started)*1000,2)
            try:
                metrics=run.performance.summary(run,time.perf_counter()-started)
                atomic_json(run.path/'performance.json',metrics)
                files.append(str(run.path/'performance.json'))
            except Exception as exc:
                logging.getLogger(__name__).warning("Performance export unavailable (%s)",type(exc).__name__)
            try:
                run.save()
                # Late reporting failures are real outcomes. Refresh both exports if checks changed.
                if snapshot is not None and snapshot.get('checks') != run.result().get('checks'):
                    from report_task import read_results
                    from excel_report import generate
                    final=read_results(run.path)
                    generate(final,run.path)
                    build_bounded(run.path)
            except Exception as e:
                if not report_error and not files:report_error=str(e)[:400]
            try:
                with sqlite3.connect(data_root()/'history.sqlite',timeout=2) as db:
                    db.execute('CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY,started TEXT,application TEXT,status TEXT,folder TEXT,summary TEXT)')
                    db.execute('INSERT OR REPLACE INTO runs VALUES(?,?,?,?,?,?)',(run.id,run.started,run.config.get('url') or Path(run.config.get('source') or 'Application').name,run.state,str(run.path),json.dumps(run.summary())))
            except sqlite3.Error as exc:logging.getLogger(__name__).warning("Run history write failed (%s)",type(exc).__name__)
            run.event('finished',folder=str(run.path),files=files,summary=run.summary(),state=run.state,report_error=report_error)
            # Cleanup must not hide an already completed PDF.
            try:zap.stop()
            except Exception as exc:logging.getLogger(__name__).warning("ZAP cleanup failed (%s)",type(exc).__name__)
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
                if cmd.get('action')=='cancel':engine.run.cancel.set();engine.run.pause.clear()
                elif cmd.get('action')=='pause':engine.run.pause.set()
                elif cmd.get('action')=='resume':engine.run.pause.clear()
                elif cmd.get('action')=='show_browser':engine.run.browser_focus.set()
                else:commands.put(cmd)
            except (ValueError,TypeError):pass
    threading.Thread(target=read_commands,daemon=True).start()
    engine.execute()

if __name__=='__main__':worker()
