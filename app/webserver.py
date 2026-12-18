"""Loopback-only browser frontend for the existing subprocess testing engine."""
from __future__ import annotations
import hmac,http.cookies,json,re,mimetypes,os,secrets,subprocess,sys,threading,time,urllib.parse,tempfile,uuid,shutil
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from wording import present,area
from model import redact

ROOT=Path(__file__).resolve().parent.parent
WEB=ROOT/'web'

class Worker:
    def __init__(self):
        self.lock=threading.RLock();self.proc=None;self.folder=None;self.report_folders={};self.api_index={};self.errors_done=threading.Event();self.errors_done.set()
        self.state=self.idle_state()
    @staticmethod
    def idle_state():
        return {'running':False,'phase':'Ready to test','message':'Enter a URL or source folder to begin.','percent':0,'checks':[],'logs':[],'phase_activity':{},'auth':False,'summary':{},'files':[],'error':'','coverage':{},'api_results':[],'network_blocks':[],'browser_status':{'status':'Not started','message':'Start a new test to open Testing Chrome.'}}

    def reset_dashboard(self):
        """Clear the idle dashboard, never the saved runs or an active worker."""
        with self.lock:
            if self.state.get('running') or self.state.get('report_retrying') or (self.proc is not None and self.proc.poll() is None):
                return False
            if self.folder:
                folder=Path(self.folder).resolve();self.report_folders[folder.name]=folder
            self.folder=None;self.proc=None;self.api_index={}
            self.state=self.idle_state()
            return True
    def snapshot(self):
        with self.lock:
            report=self.report_info()
            data=json.loads(json.dumps(self.state));data['report']=report
            from quality import initial_rows,summary as quality_summary
            if 'quality_checks' not in data:data['quality_checks']=initial_rows()
            data['quality_summary']=quality_summary(data['quality_checks'])
            from functional_report import functional_rows
            data['functional_issues']=functional_rows(data.get('checks',[]))
            from execution_diagnostics import analyze,classify
            diagnostics=analyze(data.get('checks',[]))
            data['execution_diagnostics']={k:v for k,v in diagnostics.items() if k!='cases'}
            for c in data.get('checks',[]):
                c['execution_class'],c['execution_reason'],c['execution_next_action']=classify(c)
            data['checks']=[present(c) for c in data.get('checks',[])]
            from defects import confirmed_issues
            data['developer_issues']=confirmed_issues(data.get('checks',[]))
            data['issue_summary']={'unique':len(data['developer_issues']),'occurrences':sum(x['occurrences'] for x in data['developer_issues'])}
            from advanced import consolidate
            data['consolidated_findings']=consolidate(data.get('checks',[]))
            data['areas']=sorted({c['display_category'] for c in data['checks']})
            from report_coverage import gaps,counts
            data['summary']=counts(data)
            data['coverage_gaps']=gaps(data,running=bool(data.get('running'))) if data.get('run_id') or data.get('running') or data.get('checks') else []
            return data
    def report_folder(self,run_id=''):
        run_id=str(run_id or '')
        if run_id and not re.fullmatch(r'[A-Za-z0-9_-]{1,100}',run_id):raise ValueError('Invalid report identifier.')
        with self.lock:
            if self.folder:
                current=Path(self.folder).resolve()
                self.report_folders[current.name]=current
                if not run_id or run_id in (current.name,self.state.get('run_id')):return current
            if run_id in self.report_folders:return self.report_folders[run_id]
        if run_id:
            from model import data_root
            root=(data_root()/'runs').resolve();candidate=(root/run_id).resolve()
            if candidate.parent==root and candidate.is_dir() and any((candidate/n).is_file() for n in ('results.json','checks.jsonl','AuditPilot_Report.pdf')):return candidate
        raise FileNotFoundError('No saved report is available. Finish an assessment or recover a saved run.')

    def report_info(self):
        from report_task import report_is_current
        try:folder=self.report_folder()
        except (OSError,ValueError):return {'ready':False,'recoverable':False,'run_id':''}
        ready=report_is_current(folder/'AuditPilot_Report.pdf')
        recoverable=not self.state.get('running') and any((folder/n).is_file() for n in ('results.json','checks.jsonl'))
        files=[name for name in self.state.get('files',[]) if name!='AuditPilot_Report.pdf']
        files.extend(name for name in ('ai-analysis.json','ai-usage.json','scenario-plan.json') if (folder/name).is_file())
        if ready:files.append('AuditPilot_Report.pdf')
        self.state['files']=list(dict.fromkeys(files))
        return {'ready':ready,'recoverable':recoverable,'run_id':folder.name,
                'url':'/api/report?run='+urllib.parse.quote(folder.name),'filename':'AuditPilot_Report.pdf'}

    def restore_latest(self,run_id=''):
        """Discover only this app's saved run root, without launching a test worker."""
        from model import data_root
        from report_task import read_results,report_is_current,valid_pdf
        with self.lock:
            if self.folder or self.state.get('running') or self.state.get('report_retrying'):return False
            root=(data_root()/'runs').resolve()
            try:candidates=sorted(root.iterdir(),key=lambda p:p.name,reverse=True) if root.is_dir() else []
            except OSError:
                self.state.update(message='Saved reports could not be read. Check the AuditPilot data folder permissions.');return False
            for item in candidates:
                if run_id and item.name!=run_id:continue
                folder=item.resolve()
                if folder.parent!=root or not folder.is_dir():continue
                ready=report_is_current(folder/'AuditPilot_Report.pdf')
                try:result=read_results(folder)
                except (OSError,ValueError,TypeError):
                    if not valid_pdf(folder/'AuditPilot_Report.pdf'):continue
                    result={'checks':[],'application':'Saved assessment'}
                checks=result.get('checks',[])
                discovery=result.get('discovery',{})
                self.state.update(document=discovery.get('testing_document',{}),discovery=discovery,scenario_inventory=result.get('scenario_inventory',{}),single_pass_cases=discovery.get('single_pass',{}).get('document_cases',[]),document_execution=discovery.get('document_execution',[]),executed_cases=discovery.get('executed_cases',[]),data_activity=discovery.get('data_activity',[]),regression=discovery.get('regression',{}))
                self.folder=folder;self.report_folders[folder.name]=folder
                self.state.update(run_id=folder.name,running=False,auth=False,auth_pending=False,checks=checks,
                    summary={status:sum(c.get('status')==status for c in checks) for status in ('Passed','Failed','Needs Review','Blocked','Skipped')},
                    application=result.get('application','Saved assessment'),quality_checks=result.get('quality_checks') or __import__('quality').initial_rows(),logs=result.get('logs',[]),phase_activity={str(entry.get('phase','Testing')):entry for entry in result.get('logs',[])},network_blocks=result.get('network_blocks',[]),phase='Saved assessment restored',message='Saved assessment '+folder.name+'. Download its report without retesting.',
                    percent=100,files=['AuditPilot_Report.pdf'] if ready else [],error='',restored=True,
                    coverage=result.get('coverage',{}),api_results=result.get('api_results',[]),tool_runs=result.get('tool_runs',{}),
                    browser_status={'status':'Not running','message':'Saved assessment restored; no browser or tests were started.'})
                return True
        return False

    def history(self):
        from model import data_root
        from report_task import read_results,report_is_current
        root=(data_root()/'runs').resolve();rows=[]
        with self.lock:
            active=self.folder.name if self.folder and self.state.get('running') else ''
        if not root.is_dir():return rows
        for item in sorted(root.iterdir(),key=lambda p:p.name,reverse=True)[:100]:
            folder=item.resolve()
            if folder.parent!=root or not folder.is_dir() or folder.name==active:continue
            try:
                result=read_results(folder)
                rows.append(redact({'run_id':folder.name,'application':result.get('application','Saved assessment'),'started':result.get('started',''),'finished':result.get('finished',''),'state':result.get('state','Saved results'),'summary':{status:sum(c.get('status')==status for c in result.get('checks',[])) for status in ('Passed','Failed','Needs Review','Blocked','Skipped')},'pdf_ready':report_is_current(folder/'AuditPilot_Report.pdf')}))
            except (OSError,ValueError,TypeError):continue
        return rows

    def prepare_report(self,run_id=''):
        from report_task import report_is_current,build_bounded
        with self.lock:
            folder=self.report_folder(run_id);path=folder/'AuditPilot_Report.pdf'
            if report_is_current(path):return {'ready':True,'run_id':folder.name,'url':'/api/report?run='+urllib.parse.quote(folder.name)}
            if self.state.get('running'):raise ValueError('The PDF is not ready yet. Wait for the assessment to finish.')
            if self.state.get('report_retrying'):raise ValueError('PDF recovery is already running. Try again when it finishes.')
            if not any((folder/n).is_file() for n in ('results.json','checks.jsonl')):raise FileNotFoundError('No saved results are available to rebuild this PDF.')
            self.state['report_retrying']=True
        try:
            path=build_bounded(folder)
            with self.lock:
                if self.folder and Path(self.folder).resolve()==folder:
                    self.state.update(phase='Report ready',message='PDF is ready to download.',percent=100,error='')
                    self.state['files']=list(dict.fromkeys(self.state.get('files',[])+[path.name]))
            return {'ready':True,'run_id':folder.name,'url':'/api/report?run='+urllib.parse.quote(folder.name)}
        finally:
            with self.lock:self.state['report_retrying']=False

    def start(self,config):
        with self.lock:
            if self.state['running'] or self.state.get('report_retrying'):raise ValueError('An assessment or report recovery is already running.')
            url=str(config.get('url','')).strip();source=str(config.get('source','')).strip()
            if not url and not source:raise ValueError('Provide a URL or source project folder.')
            if url:
                from policy import validate_url
                validate_url(url)
            if source and not Path(source).is_dir():raise ValueError('Source folder was not found on this computer. Enter its full local path.')
            self.folder=None;self.api_index={};self.errors_done.clear()
            self._last_progress=self._last_heartbeat=self._started=time.monotonic();self._cancel_at=None;self._watchdog_reason='';self._finished_event=False
            self.state={'running':True,'phase':'Starting','message':'Starting automatic checks','percent':0,'application':__import__('model').safe_url(url) if url else Path(source).name,'checks':[],'logs':[],'phase_activity':{},'auth':False,'summary':{},'files':[],'error':'','coverage':{},'api_results':[],'network_blocks':[],'browser_status':{'status':'Waiting' if url else 'Not requested','message':'Preparing a visible, separate Testing Chrome session.' if url else 'No URL supplied: source-only analysis does not open a browser.'},'worker_errors':[]}
            try:
                self.proc=subprocess.Popen([sys.executable,'-u',str(ROOT/'app'/'engine.py')],cwd=str(ROOT),stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,encoding='utf-8',bufsize=1,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                proc=self.proc
                proc.stdin.write(json.dumps({'url':url,'source':source,'brief_path':config.get('brief_path',''),'brief_sources':config.get('brief_sources',[]),'archive_gaps':config.get('archive_gaps',[]),'allow_active':config.get('allow_active',False),'include_ai_suggestions':config.get('include_ai_suggestions',False),'full_audit':config.get('full_audit',False),'show_browser':bool(url)})+'\n');proc.stdin.flush()
                threading.Thread(target=self.read_errors,args=(proc,),daemon=True).start()
                threading.Thread(target=self.read,args=(proc,),daemon=True).start()
                threading.Thread(target=self.watchdog,args=(proc,),daemon=True).start()
            except Exception:
                self.state.update(running=False,error='Could not launch the Python testing worker. Check the virtual environment.')
                raise
    def watchdog(self,proc):
        """Independent of worker event loop, including native/browser/report deadlocks."""
        from execution_recovery import terminate_worker
        while proc.poll() is None:
            time.sleep(1)
            with self.lock:
                if self.proc is not proc:return
                current=time.monotonic()
                phase=self.state.get('phase','')
                waiting=self.state.get('auth') or self.state.get('paused')
                reporting=phase in ('Reporting','Report ready','Report generation failed') or self._finished_event
                idle_limit=1050 if waiting else 900 if reporting else 420
                reason=''
                if current-self._started>=7200:reason='Maximum worker runtime (2 hours) exceeded.'
                elif current-self._last_heartbeat>=90:reason='Testing worker heartbeat was lost.'
                elif current-self._last_progress>=idle_limit:reason='Testing worker made no execution progress within its deadline ('+phase+').'
                if self._cancel_at is not None and current-self._cancel_at> (300 if reporting else 45):
                    reason=self._watchdog_reason or 'Stop request exceeded its graceful shutdown deadline.'
                if not reason:continue
                self._watchdog_reason=reason
                self.state.update(message=reason+' Recovering saved results.',error=reason)
            # Do not wait while holding the dashboard lock. Only descendants of this worker are stopped.
            terminate_worker(proc)
            return

    def read_errors(self,proc):
        try:
            for line in proc.stderr:
                with self.lock:
                    self.state.setdefault('worker_errors',[]).append(redact(line.strip())[:600]);self.state['worker_errors']=self.state['worker_errors'][-8:]
        finally:
            self.errors_done.set()
            try:proc.stderr.close()
            except OSError:pass

    def read(self,proc):
        for line in proc.stdout:
            try:event=json.loads(line)
            except (ValueError,TypeError):continue
            with self.lock:
                kind=event.get('type')
                if kind=='heartbeat':
                    self._last_heartbeat=time.monotonic();self.state['heartbeat']=event.get('time');continue
                if kind in ('started','progress','check','check_updated','case_updated','workflow_progress','browser_status','report_ready','report_failed','finished','pause_status'):
                    self._last_progress=time.monotonic()
                if kind=='pause_status':self.state.update(paused=event.get('paused',False),pause_requested=event.get('paused',False),message=event.get('message',''))
                elif kind=='started':self.folder=Path(event['folder']).resolve();self.state['run_id']=event.get('run_id')
                elif kind=='progress':
                    self.state.update(phase=event['phase'],message=event['message'])
                    if event.get('percent') is not None:self.state['percent']=max(self.state['percent'],int(event['percent']))
                    entry={k:event[k] for k in ('time','phase','message')}
                    self.state['logs'].append(entry);self.state['logs']=self.state['logs'][-250:]
                    self.state.setdefault('phase_activity',{})[entry['phase']]=entry
                elif kind=='check':
                    self.state['checks'].append(event['check'])
                    self.state['summary']={status:sum(c['status']==status for c in self.state['checks']) for status in ('Passed','Failed','Needs Review','Blocked','Skipped')}
                elif kind=='check_updated':
                    for i,c in enumerate(self.state['checks']):
                        if c['id']==event['check']['id']:self.state['checks'][i]=event['check'];break
                elif kind=='case_updated':
                    rows=self.state.setdefault('executed_cases',[]);case=event['case']
                    old=next((i for i,c in enumerate(rows) if c['id']==case['id']),None)
                    if old is None:rows.append(case)
                    else:rows[old]=case
                elif kind=='workflow_progress':self.state.update(phase='Workflow testing',message=event['scenario']+' — '+event['action']+' ('+event['status']+')')
                elif kind=='data_activity':self.state['data_activity']=event['records']
                elif kind=='regression':self.state['regression']=event['result']
                elif kind=='quality_baseline':self.state['quality_checks']=event['checks'];self.state['quality_summary']=event['summary']
                elif kind=='quality_update':
                    rows=self.state.setdefault('quality_checks',[])
                    for i,row in enumerate(rows):
                        if row['id']==event['check']['id']:rows[i]=event['check'];break
                    self.state['quality_summary']=event['summary']
                elif kind=='quality_finished':self.state['quality_summary']=event['summary']
                elif kind=='coverage':self.state['coverage']=event.get('coverage',{})
                elif kind=='network_block':self.state.setdefault('network_blocks',[]).append(event['request'])
                elif kind=='api':
                    request=event['request'];key=request['id'];rows=self.state.setdefault('api_results',[])
                    if key in self.api_index:rows[self.api_index[key]]=request
                    elif len(rows)<5000:self.api_index[key]=len(rows);rows.append(request)
                elif kind=='browser_status':self.state['browser_status']={k:v for k,v in event.items() if k!='type'}
                elif kind=='tool':self.state.setdefault('tool_runs',{})[event['tool']['tool']]=event['tool']
                elif kind=='findings':self.state['consolidated_findings']=event.get('findings',[])
                elif kind=='document':self.state['document']=event.get('document',{})
                elif kind=='document_tasks':self.state['document_tasks']=event.get('tasks',[])
                elif kind=='document_execution':self.state['document_execution']=event.get('cases',[])
                elif kind=='single_pass_cases':self.state['single_pass_cases']=event.get('cases',[])
                elif kind=='auth':self.state.update(auth=True,auth_message=event.get('message','Complete login in the browser.'),auth_details={k:v for k,v in event.items() if k!='type'},auth_pending=bool(event.get('busy')))
                elif kind=='auth_done':self.state.update(auth=False,auth_details={},auth_pending=False)
                elif kind=='report_ready':
                    path=Path(event['file'])
                    if self.folder and path.is_file() and path.parent.resolve()==self.folder and path.name=='AuditPilot_Report.pdf':
                        self.state['files']=list(dict.fromkeys(self.state.get('files',[])+[path.name]))
                        self.state.update(phase='Report ready',message='PDF report is ready to download.',percent=99)
                elif kind=='report_failed':
                    self.state.update(phase='Report generation failed',message='Testing results are saved. Recover the PDF without retesting.',error=event.get('message','PDF could not be generated.'))
                elif kind=='finished':
                    self._finished_event=True
                    if self.state.get('browser_status',{}).get('status') in ('Waiting','Preparing','Opening'):
                        self.state['browser_status']={'status':'Not started','message':'Browser stage never opened. Inspect the blocked execution/startup checks; source-only checks are listed separately.'}
                    report_error=event.get('report_error','')
                    self.state.update(phase=event['state'] if not report_error else 'Report generation failed',message='PDF report is ready.' if not report_error else 'Testing results are saved. Recover the PDF without retesting.',percent=100,auth=False,summary=event.get('summary',{}),error=report_error)
                    self.state['files']=[Path(name).name for name in event.get('files',[]) if Path(name).is_file()]
                    if self.folder:
                        self.state['files'] += [name for name in ('coverage.json','api-results.json','blocked-requests.json','security-details.json','results.json','tool-runs.json','consolidated-findings.json','generated-api-tests.json','load-probe.json','lighthouse.json','visual-snapshots.json','defectdojo-generic.json') if (self.folder/name).is_file()]
        proc.wait()
        self.errors_done.wait(.5)
        with self.lock:
            interrupted=not getattr(self,'_finished_event',False)
            folder=self.folder
            reason=getattr(self,'_watchdog_reason','') or 'Testing worker exited before publishing completion (exit code '+str(getattr(proc,'returncode','unknown'))+').'
            if interrupted and folder:self.state.update(phase='Recovering partial results',message=reason,error=reason)
        recovered=[]
        if interrupted and folder:
            try:
                from execution_recovery import recover_worker_outputs
                recovered=recover_worker_outputs(folder,reason)
            except Exception:pass
        with self.lock:
            for pipe in (proc.stdin,proc.stdout):
                try:pipe.close()
                except OSError:pass
            self.state['auth']=False;self.state['auth_pending']=False;self.state['paused']=False;self.state['pause_requested']=False
            self.state['running']=False
            if folder:
                try:
                    from report_task import read_results
                    final=read_results(folder);d=final.get('discovery',{})
                    self.state.update(checks=final['checks'],summary=final.get('summary',{}),coverage=final.get('coverage',{}),discovery=d,scenario_inventory=final.get('scenario_inventory',{}),quality_checks=final.get('quality_checks',[]),document=d.get('testing_document',{}),document_execution=d.get('document_execution',[]),single_pass_cases=d.get('single_pass',{}).get('document_cases',[]),executed_cases=d.get('executed_cases',[]))
                except (OSError,ValueError,TypeError):pass
            if interrupted and folder:
                self.state['files']=list(dict.fromkeys(self.state.get('files',[])+recovered))
                try:
                    from report_task import read_results
                    partial=read_results(folder);self.state.update(checks=partial['checks'],coverage=partial.get('coverage',{}),executed_cases=partial.get('discovery',{}).get('executed_cases',[]),summary=partial.get('summary',{}))
                except (OSError,ValueError,TypeError):pass
                self.state.update(phase='Interrupted — partial results',message=reason+' Saved evidence retained; unexecuted tests are not passed.',error=reason,percent=100,browser_status={'status':'Interrupted','message':reason})
            elif self.state['percent']<100 and 'AuditPilot_Report.pdf' in self.state.get('files',[]):
                self.state.update(phase='Report ready',message='PDF is ready. Some additional records may be incomplete.',percent=100)
            elif self.state['percent']<100 and self.folder and any((self.folder/name).is_file() for name in ('results.json','checks.jsonl')) and self.state.get('phase')=='Reporting':
                self.state.update(phase='Report generation failed',message='Saved results are available. Retry PDF without retesting.',error='The report worker exited before publishing the PDF.')
            elif self.state['percent']<100:
                diagnostic=' '.join(self.state.get('worker_errors',[]))
                self.state['error']='WORKER_START_OR_RUNTIME_FAILED: '+(diagnostic or 'Worker exited before completing; check Python dependencies and browser installation. Saved journals may be recoverable.')
                self.state['browser_status']={'status':'Failed','message':self.state['error']}
    def command(self,action,value='',identity=''):
        if action not in ('identity','secret','credentials','continue','cancel','skip_login','show_browser','pause','resume'):raise ValueError('Unknown command')
        if len(value)>2048 or len(identity)>2048:raise ValueError('Input is too long')
        with self.lock:
            if not self.proc or self.proc.poll() is not None:raise ValueError('No assessment is running.')
            if action not in ('cancel','show_browser','pause','resume') and not self.state.get('auth'):raise ValueError('The worker is not waiting for authentication.')
            if action not in ('cancel','skip_login','show_browser','pause','resume') and self.state.get('auth_pending'):raise ValueError('The current sign-in request is still being checked.')
            if action not in ('cancel','skip_login','show_browser','pause','resume'):self.state['auth_pending']=True
            payload={'action':action,'value':value}
            if identity:payload['identity']=identity
            try:
                self.proc.stdin.write(json.dumps(payload)+'\n');self.proc.stdin.flush()
                if action=='cancel':self._cancel_at=time.monotonic();self.state.update(message='Stopping safely and saving available results.',pause_requested=False)
                elif action=='pause':self.state.update(pause_requested=True,message='Pause requested; current page will finish safely.')
                elif action=='resume':self.state.update(pause_requested=False,paused=False,message='Resume requested.')
            except (OSError,ValueError,AttributeError):
                self.state['auth_pending']=False
                raise ValueError('The testing worker could not receive the sign-in command. Restart the assessment.')
    def retry_report(self):
        # Only the current local assessment folder is eligible. Never accept a
        # caller-provided path or restart an assessment just to regenerate a PDF.
        with self.lock:
            if self.state.get('running') or self.state.get('report_retrying'):raise ValueError('Wait for the current operation to finish.')
            folder=self.folder
            if not folder or not any((folder/name).is_file() for name in ('results.json','checks.jsonl')):raise ValueError('No saved results are available for PDF recovery.')
            self.state.update(report_retrying=True,phase='Reporting',message='Recovering the PDF from saved results.',error='')
        def work():
            try:
                from report_task import build_bounded
                path=build_bounded(folder)
                with self.lock:
                    self.state['files']=list(dict.fromkeys(self.state.get('files',[])+[path.name]))
                    self.state.update(phase='Report ready',message='PDF report is ready to download.',percent=100,error='')
            except Exception as e:
                with self.lock:self.state.update(phase='Report generation failed',message='Saved results are retained. PDF recovery failed.',error=redact(str(e))[:600])
            finally:
                with self.lock:self.state['report_retrying']=False
        threading.Thread(target=work,daemon=True).start()
    def file(self,name):
        with self.lock:folder=self.folder
        if not folder:raise FileNotFoundError('No assessment output is available.')
        path=(folder/name).resolve()
        if not path.is_relative_to(folder) or path.suffix.lower() not in ('.pdf','.docx','.png','.json','.jsonl','.csv','.md','.xlsx') or not path.is_file():raise FileNotFoundError('Output file is unavailable.')
        return path
    def close(self):
        if self.proc and self.proc.poll() is None:
            try:self.command('cancel');self.proc.wait(timeout=15)
            except (OSError,ValueError,subprocess.TimeoutExpired):
                try:
                    import psutil
                    process=psutil.Process(self.proc.pid)
                    children=process.children(recursive=True)
                    for child in reversed(children):
                        try:child.terminate()
                        except psutil.Error:pass
                except Exception:pass
                if self.proc.poll() is None:self.proc.terminate()

class Server(ThreadingHTTPServer):
    daemon_threads=True
    def __init__(self,port=8899,worker=None):
        self.worker=worker or Worker();self.key=secrets.token_urlsafe(32)
        self.upload_dir=Path(tempfile.mkdtemp(prefix='auditpilot_uploads_'));self.uploads={};self.upload_lock=threading.Lock();self.upload_bytes=0
        super().__init__(('127.0.0.1',port),Handler)
        self.allowed_hosts={f'127.0.0.1:{self.server_port}',f'localhost:{self.server_port}'}
        self.allowed_origins={'http://'+host for host in self.allowed_hosts}

    def server_close(self):
        super().server_close()
        # Worker normally closes first; close before removing files it may be reading.
        self.worker.close()
        shutil.rmtree(self.upload_dir,ignore_errors=True)

    def parse_upload(self,data,name):
        from briefs import MAX_UPLOAD
        with self.upload_lock:
            if self.worker.snapshot().get('running'):raise ValueError('Wait until the current assessment finishes before uploading.')
            if self.upload_bytes+len(data)>64*1024*1024:raise ValueError('Session upload limit is 64 MB. Restart the local server to clear temporary uploads.')
            if not data or len(data)>MAX_UPLOAD:raise ValueError('Upload must be between 1 byte and 16 MB.')
            ext=Path(name).suffix.lower()
            if len(ext)>15:raise ValueError('Unsupported extension.')
            uid=uuid.uuid4().hex;folder=self.upload_dir/uid;folder.mkdir();path=folder/('upload'+ext);path.write_bytes(data)
            try:
                mode='extract' if ext=='.zip' else 'parse'
                args=[sys.executable,str(ROOT/'app'/'briefs.py'),mode,str(path)]
                if mode=='extract':args.append(str(folder/'project'))
                proc=subprocess.run(args,capture_output=True,text=True,encoding='utf-8',timeout=25,cwd=str(ROOT))
                try:parsed=json.loads(proc.stdout)
                except ValueError:raise ValueError('Document parser could not read this file. Convert it to a supported text format.')
                if proc.returncode or parsed.get('error'):raise ValueError(parsed.get('error','Document parsing failed.'))
                info={'id':uid,'name':name[:180],'kind':'source' if mode=='extract' else 'document',**parsed}
                info['path']=str(folder/'project') if mode=='extract' else str(path)
                self.uploads[uid]=info;self.upload_bytes+=len(data)
                return {k:v for k,v in info.items() if k not in ('path','text')}
            except subprocess.TimeoutExpired:shutil.rmtree(folder,ignore_errors=True);raise ValueError('Document parser exceeded 25 seconds. Split or convert the file.')
            except Exception:shutil.rmtree(folder,ignore_errors=True);raise

class Handler(BaseHTTPRequestHandler):
    server_version='AuditPilotLocal'
    def log_message(self,*args):pass # Do not log auth payloads, URLs or cookies.
    def handle(self):
        # A cancelled browser poll can disconnect before headers or body are sent.
        try:super().handle()
        except (BrokenPipeError,ConnectionResetError,ConnectionAbortedError):self.close_connection=True
    def send(self,status,data,content_type='application/json',cookie=False,filename=None):
        if isinstance(data,(dict,list)):data=json.dumps(data,ensure_ascii=True).encode()
        if isinstance(data,str):data=data.encode()
        try:
            self.send_response(status);self.send_header('Content-Type',content_type);self.send_header('Content-Length',str(len(data)))
            self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Referrer-Policy','no-referrer')
            self.send_header('Cross-Origin-Resource-Policy','same-origin')
            self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self'; font-src 'self' data:; img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'")
            if cookie:self.send_header('Set-Cookie',f'auditpilot={self.server.key}; Path=/; HttpOnly; SameSite=Strict')
            if filename:self.send_header('Content-Disposition','attachment; filename="'+filename+'"')
            self.end_headers()
            self.wfile.write(data)
        except (BrokenPipeError,ConnectionResetError,ConnectionAbortedError):self.close_connection=True
    def send_pdf(self,path):
        # Open once and stream from that handle; never load a whole PDF into RAM.
        with path.open('rb') as source:
            try:
                self.send_response(200);self.send_header('Content-Type','application/pdf')
                self.send_header('Content-Length',str(os.fstat(source.fileno()).st_size))
                self.send_header('Content-Disposition','attachment; filename="AuditPilot_Report.pdf"')
                self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff')
                self.send_header('Cross-Origin-Resource-Policy','same-origin');self.send_header('Referrer-Policy','no-referrer')
                self.end_headers()
                shutil.copyfileobj(source,self.wfile,256*1024)
            except (BrokenPipeError,ConnectionResetError,ConnectionAbortedError):self.close_connection=True

    def scope(self):
        if self.headers.get('Host','') not in self.server.allowed_hosts:return False
        if self.headers.get('Sec-Fetch-Site')=='cross-site':return False
        origin=self.headers.get('Origin')
        return not origin or origin in self.server.allowed_origins
    def authenticated(self):
        try:
            cookie=http.cookies.SimpleCookie();cookie.load(self.headers.get('Cookie',''))
            value=cookie['auditpilot'].value
            return hmac.compare_digest(value,self.server.key)
        except (KeyError,http.cookies.CookieError):return False
    def do_GET(self):
        if not self.scope():self.send(403,{'error':'Loopback origin required'});return
        parts=urllib.parse.urlsplit(self.path);path=parts.path
        if path=='/':
            page=(WEB/'index.html').read_text(encoding='utf-8').replace('{{CSRF}}',self.server.key)
            self.send(200,page,'text/html; charset=utf-8',cookie=True);return
        if path in ('/app.js','/workspace.js','/style.css','/live.css'):
            p=WEB/path[1:];self.send(200,p.read_bytes(),'text/javascript' if p.suffix=='.js' else 'text/css');return
        if path=='/api/health':self.send(200,{'status':'ready','application':'AuditPilot','scope':'loopback'});return
        if not self.authenticated():self.send(401,{'error':'Open the local dashboard first'});return
        if path in ('/api/report/excel','/api/report/diagnostics'):
            try:
                worker=self.server.worker
                run_id=urllib.parse.parse_qs(parts.query).get('run',[''])[0]
                with worker.lock:
                    if worker.state.get('running') or worker.state.get('report_retrying'):raise ValueError('Wait until testing and report recovery finish.')
                    folder=worker.report_folder(run_id)
                    from report_task import read_results
                    result=read_results(folder)
                    if path.endswith('/excel'):
                        from excel_report import generate,FILENAME,workbook_current
                        output=folder/FILENAME
                        if not workbook_current(output,result):output=generate(result,folder)
                        mime='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
                    else:
                        from execution_diagnostics import save
                        output=save(result,folder);mime='application/json'
                    self.send(200,output.read_bytes(),mime,filename=output.name)
            except (ValueError,OSError,ImportError) as error:self.send(409,{'error':'Saved report unavailable: '+str(error)[:250]})
            except Exception as error:self.send(500,{'error':'Report could not be generated: '+type(error).__name__})
            return
        if path=='/api/report':
            try:
                from report_task import report_is_current
                run_id=urllib.parse.parse_qs(parts.query).get('run',[''])[0]
                folder=self.server.worker.report_folder(run_id);report=folder/'AuditPilot_Report.pdf'
                if not report_is_current(report):self.send(409,{'error':'PDF is missing or incomplete. Use Download report.pdf to rebuild it from saved results.','code':'REPORT_NOT_READY'});return
                self.send_pdf(report)
            except ValueError as error:self.send(400,{'error':str(error),'code':'REPORT_ID_INVALID'})
            except FileNotFoundError as error:self.send(404,{'error':str(error),'code':'REPORT_NOT_FOUND'})
            except PermissionError:self.send(403,{'error':'Windows denied access to the PDF. Check the saved run folder permissions.','code':'REPORT_STORAGE_DENIED'})
            except OSError:self.send(500,{'error':'The PDF could not be read from the saved run folder.','code':'REPORT_READ_FAILED'})
            return
        if path=='/api/ai/status':
            from ai_manager import public_status
            self.send(200,public_status());return
        if path=='/api/history':
            self.send(200,{'runs':self.server.worker.history()});return
        if path=='/api/state':
            snapshot=self.server.worker.snapshot()
            if snapshot.get('document') and not snapshot.get('document_tasks'):
                from documentation import document_tasks
                snapshot['document_tasks']=document_tasks(snapshot['document'],snapshot.get('checks',[]),not snapshot.get('running'))
            self.send(200,snapshot);return
        if path=='/api/issues':
            from documentation import csv_value
            from model import redact
            import csv,io
            from defects import confirmed_issues,COLUMNS
            rows=confirmed_issues(self.server.worker.snapshot().get('checks',[]))
            rows=redact(rows)
            if urllib.parse.parse_qs(parts.query).get('format',['csv'])[0]=='json':self.send(200,rows,filename='issues.json')
            else:
                columns=COLUMNS
                out=io.StringIO(newline='');writer=csv.DictWriter(out,fieldnames=columns,extrasaction='ignore');writer.writeheader()
                for row in rows:writer.writerow({k:csv_value(row.get(k,'')) for k in columns})
                self.send(200,('\ufeff'+out.getvalue()).encode('utf-8'),'text/csv; charset=utf-8',filename='issues.csv')
            return
        if path=='/api/prompt':
            # Stable source-analysis instructions; uploaded workflow documents are test inputs, not the clipboard prompt.
            text=(ROOT/'resources'/'Testing_Prompt.md').read_text(encoding='utf-8-sig').strip()
            self.send(200,{'text':text});return
        if path.startswith('/api/file/'):
            try:
                name=urllib.parse.unquote(path[len('/api/file/'):]);p=self.server.worker.file(name)
                if p.name=='AuditPilot_Report.pdf':self.send_pdf(p)
                else:self.send(200,p.read_bytes(),mimetypes.guess_type(p.name)[0] or 'application/octet-stream',filename=p.name)
            except (FileNotFoundError,OSError,ValueError):self.send(404,{'error':'File unavailable'})
            return
        self.send(404,{'error':'Not found'})
    def do_POST(self):
        if not self.scope() or not self.authenticated() or not hmac.compare_digest(self.headers.get('X-AuditPilot-Key',''),self.server.key):self.send(403,{'error':'Local session and request key required'});return
        try:
            size=int(self.headers.get('Content-Length','0'))
            if self.path=='/api/upload':
                from briefs import MAX_UPLOAD
                if not 0<size<=MAX_UPLOAD:raise ValueError('Upload must be between 1 byte and 16 MB.')
                name=urllib.parse.unquote(self.headers.get('X-AuditPilot-Filename','document.txt'))
                name=name.replace('\\','/').rsplit('/',1)[-1]
                if not name or any(ord(c)<32 for c in name):raise ValueError('Invalid filename.')
                raw=self.rfile.read(size)
                if len(raw)!=size:raise ValueError('Incomplete upload.')
                self.send(200,self.server.parse_upload(raw,name));return
            if not 0<size<=65536:raise ValueError('Request size out of bounds')
            if self.headers.get('Content-Type','').split(';')[0]!='application/json':raise ValueError('JSON request required')
            data=json.loads(self.rfile.read(size))
            if not isinstance(data,dict):raise ValueError('JSON object required')
            if self.path=='/api/dashboard/reset':
                self.send(200,{'reset':self.server.worker.reset_dashboard()});return
            elif self.path=='/api/dashboard/restore':
                run_id=data.get('run_id','')
                if run_id:
                    if not isinstance(run_id,str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,100}',run_id):raise ValueError('Invalid report identifier.')
                    with self.server.worker.lock:
                        self.server.worker.report_folder(run_id)
                        restored=self.server.worker.reset_dashboard() and self.server.worker.restore_latest(run_id)
                else:restored=self.server.worker.restore_latest()
                self.send(200,{'restored':restored});return
            elif self.path=='/api/start':
                # Client cannot select private parser paths or inject worker options.
                config={k:str(data[k]) for k in ('url','source') if k in data}
                if 'allow_active' in data:
                    if not isinstance(data['allow_active'],bool):raise ValueError('Active-environment authorization must be a boolean.')
                    config['allow_active']=data['allow_active']
                if 'include_ai_suggestions' in data:
                    if not isinstance(data['include_ai_suggestions'],bool):raise ValueError('AI consent must be a boolean.')
                    config['include_ai_suggestions']=data['include_ai_suggestions']
                if 'full_audit' in data:
                    if not isinstance(data['full_audit'],bool):raise ValueError('Audit mode must be a boolean.')
                    config['full_audit']=data['full_audit']
                for field,kind in (('document_id','document'),('project_id','source')):
                    uid=data.get(field)
                    if uid:
                        item=self.server.uploads.get(uid)
                        if not item or item['kind']!=kind:raise ValueError('Uploaded file no longer available. Upload again.')
                        if kind=='document':config['brief_path']=item['path']
                        else:config.update(source=item['path'],archive_gaps=item.get('gaps',[]))
                if 'document_ids' in data:
                    ids=data['document_ids']
                    if not isinstance(ids,list) or len(ids)>20 or any(not isinstance(x,str) for x in ids):raise ValueError('Provide at most 20 uploaded documents.')
                    if len(set(ids))!=len(ids):raise ValueError('Duplicate uploaded document.')
                    with self.server.upload_lock:
                        items=[self.server.uploads.get(uid) for uid in ids]
                        if any(not item or item['kind']!='document' for item in items):raise ValueError('Uploaded document no longer available. Upload again.')
                        if len(items)==1:config['brief_path']=items[0]['path']
                        elif items:
                            from briefs import MAX_TEXT,outline
                            text='\n\n'.join(('```json\n'+item['text']+'\n```') if Path(item['path']).suffix.lower()=='.json' else item['text'] for item in items)
                            if len(text)>MAX_TEXT:raise ValueError('Combined extracted text exceeds 1 million characters.')
                            outline(text)
                            folder=self.server.upload_dir/uuid.uuid4().hex;folder.mkdir();path=folder/'Combined_Test_Requirements.md';path.write_text(text,encoding='utf-8')
                            config['brief_path']=str(path)
                            config['brief_sources']=[item['path'] for item in items]
                # Preserve the existing simple start contract for clients without uploads.
                self.server.worker.start(config)
            elif self.path=='/api/baseline':
                snapshot=self.server.worker.snapshot()
                if snapshot.get('running'):raise ValueError('Wait for the assessment to finish before approving screenshots.')
                if not self.server.worker.folder:raise ValueError('No assessment screenshots are available.')
                from visual import approve
                count=approve(self.server.worker.folder);self.send(200,{'ok':True,'approved':count});return
            elif self.path=='/api/report/prepare':
                try:prepared=self.server.worker.prepare_report(str(data.get('run_id','')))
                except FileNotFoundError as error:self.send(404,{'error':str(error),'code':'REPORT_NOT_FOUND'});return
                except PermissionError:self.send(403,{'error':'Windows denied writing the PDF. Close any locked report or check folder permissions.','code':'REPORT_STORAGE_DENIED'});return
                except OSError:self.send(500,{'error':'PDF recovery could not write to the saved run folder.','code':'REPORT_STORAGE_FAILED'});return
                except RuntimeError:self.send(500,{'error':'PDF preparation did not produce a complete report. Saved results are retained.','code':'REPORT_PREPARATION_FAILED'});return
                self.send(200,prepared);return
            elif self.path=='/api/retry-report':self.server.worker.retry_report()
            elif self.path=='/api/command':
                if data.get('identity'):self.server.worker.command(str(data.get('action','')),str(data.get('value','')),str(data['identity']))
                else:self.server.worker.command(str(data.get('action','')),str(data.get('value','')))
            else:self.send(404,{'error':'Not found'});return
            self.send(200,{'ok':True})
        except (ValueError,OSError,TypeError,json.JSONDecodeError) as e:self.send(400,{'error':str(e)[:250]})

def serve(port=8899):
    try:server=Server(port)
    except OSError as e:raise SystemExit(f'Cannot bind port {port}: {e}. Try: python run.py serve --port 8766')
    print(f'AuditPilot is serving at http://127.0.0.1:{server.server_port}',flush=True)
    print('Open this URL in your browser. Ctrl+C stops the local server. Do not expose it through a public tunnel.',flush=True)
    try:server.serve_forever(poll_interval=.2)
    except KeyboardInterrupt:print('\nStopping the current assessment and saving available results...',flush=True)
    finally:server.worker.close();server.server_close()
