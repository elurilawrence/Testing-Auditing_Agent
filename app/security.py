from __future__ import annotations
import json, os, re, shutil, socket, ssl, subprocess, time, urllib.parse, urllib.request
from pathlib import Path
from model import atomic_json, safe_url

ROOT=Path(__file__).resolve().parent.parent
NO_WINDOW=getattr(subprocess,'CREATE_NO_WINDOW',0)

def json_request(url, data=None, timeout=20, headers=None):
    payload=json.dumps(data).encode() if data is not None else None
    h={'User-Agent':'AuditPilot/1.0 local security audit','Accept':'application/json',**(headers or {})}
    if payload:h['Content-Type']='application/json'
    with urllib.request.urlopen(urllib.request.Request(url,data=payload,headers=h),timeout=timeout) as r:
        return json.loads(r.read(8*1024*1024))

def transport(run):
    p=urllib.parse.urlsplit(run.config.get('url',''))
    if p.scheme=='http':
        local=p.hostname in ('localhost','127.0.0.1','::1')
        run.add('Security / Transport',safe_url(run.config['url']),'Observed HTTP transport','Deployed sensitive applications use authenticated TLS','Local HTTP development endpoint; production transport is not assessed.' if local else 'The supplied target uses unencrypted HTTP. Data sensitivity and deployment context need review.','Skipped' if local else 'Needs Review',severity='Informational' if local else 'Medium',remediation='Use HTTPS with a valid certificate for deployed sensitive applications.')
    elif p.scheme=='https':
        try:
            ctx=ssl.create_default_context()
            with socket.create_connection((p.hostname,p.port or 443),timeout=6) as raw:
                with ctx.wrap_socket(raw,server_hostname=p.hostname) as tls:
                    version=tls.version()
            run.add('Security / Transport',safe_url(run.config['url']),'Direct TLS certificate validation','Certificate validates against this client trust store',f'Certificate validation succeeded; negotiated {version}. Full cipher/protocol enumeration was not performed.','Passed')
        except ssl.SSLCertVerificationError:
            run.add('Security / Transport',safe_url(run.config['url']),'Direct TLS certificate validation','Certificate validates against this client trust store','Certificate validation failed. Custom enterprise trust or a certificate problem may explain this; no trust settings were modified.','Needs Review',severity='High',confidence='Confirmed client validation failure',remediation='Check hostname, expiry, certificate chain and the intended enterprise trust store.')
        except (OSError,ValueError):
            run.add('Security / Transport',safe_url(run.config['url']),'Direct TLS certificate validation','Direct TLS handshake can be measured','Network or handshake unavailable from this client. Browser/proxy traffic may still work.','Blocked')

def dependencies(run):
    packages=run.packages[:500]
    if not packages:return
    run.progress('Dependencies',f'Checking {len(packages)} resolved dependency versions against OSV',20)
    queried=0
    for offset in range(0,len(packages),50):
        if run.cancel.is_set():break
        batch=packages[offset:offset+50]
        try:
            result=json_request('https://api.osv.dev/v1/querybatch',{'queries':[{'package':{'name':p['name'],'ecosystem':p['ecosystem']},'version':p['version']} for p in batch]})
            responses=result.get('results',[])
            if len(responses)!=len(batch):raise ValueError('Incomplete advisory response')
            for package,item in zip(batch,responses):
                queried+=1; vulns=item.get('vulns',[])
                for v in vulns[:10]:
                    run.add('Security / Dependencies',package['name'],'Known vulnerability advisory match','Resolved dependency has no matching known advisory',f"{package['ecosystem']} {package['name']} {package['version']} matches {v.get('id','unknown advisory')}. Runtime reachability and exploitability are not established.",'Needs Review',severity='Medium',confidence='Confirmed advisory match',evidence=[f"https://osv.dev/vulnerability/{v.get('id','')}"],remediation='Review the advisory and upgrade to a compatible fixed version; verify affected code paths.',expectation_source='OSV package/version advisory data')
            run.progress('Dependencies',f'Advisory lookup completed for {queried}/{len(packages)} packages',22)
        except Exception as e:
            run.add('Security / Dependencies','OSV','Dependency advisory lookup','Advisory service can be queried',f'{type(e).__name__}; remaining dependency checks are incomplete. Package identifiers/versions only are sent; source is not uploaded.','Blocked')
            break
    run.discovery['advisory_packages_checked']=queried
    if queried:run.add('Dependencies','Inventory','Advisory lookup coverage','Resolved dependency versions are checked',f'{queried}/{len(run.packages)} package versions checked at this run time. An advisory match is not proof of exploitation.','Passed' if queried==len(run.packages) else 'Needs Review')

def bandit_scan(run):
    if not run.config.get('source'):return
    try:
        from bandit.core import config as bc, manager as bm
        cfg=bc.BanditConfig()
        manager=bm.BanditManager(cfg,'file',False)
        from discovery import bounded_files
        paths=[]
        for p in bounded_files(run.config['source']):
            if p.suffix=='.py' and p.stat().st_size<=512*1024:paths.append(str(p))
            if len(paths)>=500 or run.cancel.is_set():break
        manager.discover_files(paths,recursive=False)
        manager.run_tests()
        issues=manager.get_issue_list()
        for issue in issues[:100]:
            d=issue.as_dict();sev={'HIGH':'High','MEDIUM':'Medium','LOW':'Low'}.get(d.get('issue_severity'),'Informational')
            path=Path(d['filename'])
            try:path=path.relative_to(Path(run.config['source']))
            except ValueError:pass
            run.add('Security / Bandit',str(path),d.get('test_name','Python security finding'),'Security-sensitive Python code is reviewed',f"Rule {d.get('test_id')}, line {d.get('line_number')}: {d.get('issue_text')}. Static finding; runtime exploitability is unverified.",'Needs Review',severity=sev,confidence=d.get('issue_confidence','Probable'),evidence=[f"{path}:{d.get('line_number')}"],remediation='Review the rule explanation and data flow before remediation.',classification=str(d.get('issue_cwe',{}).get('id','')))
        run.add('Security / Bandit','Python','Python static analysis completed','Available Python files are scanned',f'{len(issues)} rule findings; static-analysis coverage is limited to supported Python syntax.','Passed')
    except ImportError:
        run.add('Security / Bandit','Python','Python static analyzer','Bandit runtime is available','Bandit adapter unavailable in this runtime. Built-in source checks still ran.','Blocked')
    except Exception as e:
        run.add('Security / Bandit','Python','Python static analyzer','Static scan completes',type(e).__name__+'; static scan incomplete.','Blocked')

def gitleaks_scan(run,source_override=None,label='Project',source_urls=None):
    source=source_override or run.config.get('source')
    if not source:return
    exe=ROOT/'tools'/'gitleaks'/'gitleaks.exe'
    if not exe.exists():
        run.add('Security / Secrets','Runtime','Gitleaks availability','Bundled Gitleaks is available','Gitleaks component unavailable; built-in secret-pattern checks still ran.','Blocked');return
    output=run.path/'private-gitleaks.json'
    try:
        proc=subprocess.Popen([str(exe),'dir',source,'--report-format','json','--report-path',str(output),'--redact=100','--no-banner','--exit-code','0','--max-target-megabytes','1','--log-level','error'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=NO_WINDOW)
        deadline=time.monotonic()+60
        while proc.poll() is None:
            if run.cancel.is_set() or time.monotonic()>deadline:proc.kill();raise TimeoutError('Secret scanner budget exceeded')
            time.sleep(.2)
        if proc.returncode not in (0,1):raise RuntimeError('Secret scanner did not complete')
        findings=json.loads(output.read_text(encoding='utf-8')) if output.exists() else []
        for item in findings[:100]:
            name=str(item.get('File','source'))
            try:name=str(Path(name).relative_to(Path(source)))
            except ValueError:pass
            run.add('Security / Gitleaks',(source_urls or {}).get(Path(name).name,name),'Secret scanner: '+item.get('Description',item.get('RuleID','pattern')),'Potential credentials are reviewed and kept out of source',f"Rule {item.get('RuleID')}, line {item.get('StartLine')}. Secret and matched text omitted; credential validity is not tested.",'Needs Review',severity='High',confidence='Probable',evidence=[name+':'+str(item.get('StartLine'))],classification='CWE-798',remediation='Verify privately; rotate active leaked credentials and remove them from source/history.')
        run.add('Security / Gitleaks',label,'Secret pattern scan completed','Source is scanned within its file and time budgets',f'{len(findings)} potential secret findings; current project files only, not full Git history.','Passed')
    except Exception as e:run.add('Security / Gitleaks','Runtime','Secret scanner completion','Scanner finishes within its budget',type(e).__name__+'; Gitleaks coverage incomplete.','Blocked')
    finally:output.unlink(missing_ok=True)

def group_passive_alerts(alerts):
    """Group site-wide header problems; keep affected locations in evidence."""
    groups={}
    for alert in alerts:
        title=alert.get('alert','Security observation');url=safe_url(alert.get('url',''))
        p=urllib.parse.urlsplit(url);plugin=str(alert.get('pluginId','unknown'))
        code=str(alert.get('riskcode',''))
        risk={'0':'Informational','1':'Low','2':'Medium','3':'High'}.get(code)
        if not risk:
            text=str(alert.get('risk','Informational')).lower()
            risk=next((r for r in ('High','Medium','Low','Informational') if r.lower() in text),'Informational')
        sitewide='header' in title.lower() or title.startswith('CSP:') or plugin in ('10035','10021','10038','10049')
        scope=p.scheme+'://'+p.netloc if sitewide else url
        key=(plugin,title,scope)
        if key not in groups:groups[key]={'title':title,'scope':scope,'plugin':plugin,'risk':risk,'description':alert.get('description',''),'solution':alert.get('solution',''),'confidence':alert.get('confidence','Scanner observation'),'cwe':str(alert.get('cweid','')),'urls':[],'affected_count':0}
        g=groups[key]
        if url not in g['urls']:
            g['affected_count']+=1
            if len(g['urls'])<500:g['urls'].append(url)
    return list(groups.values())

class Zap:
<<<<<<< HEAD
    """Offline header-only ZAP; never a proxy for browser/login/CRUD traffic."""
    def __init__(self,run):self.run=run;self.proc=None;self.port=None;self.key=os.urandom(24).hex();self.root=None;self.deadline=None;self.ready=False;self.imported=0;self.partial=False
    def call(self,component,kind,name,**args):
        remaining=(self.deadline-time.monotonic()) if self.deadline else 1.5
        if remaining<=0:raise TimeoutError('Local ZAP stage budget reached')
        url=f'http://127.0.0.1:{self.port}/JSON/{component}/{kind}/{name}/?'+urllib.parse.urlencode(args)
        req=urllib.request.Request(url,headers={'X-ZAP-API-Key':self.key,'Accept':'application/json'})
        # Local authenticated API calls must never inherit a corporate/environment proxy.
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(req,timeout=min(1.5,remaining)) as response:data=json.loads(response.read(8*1024*1024))
        if not isinstance(data,dict) or data.get('code'):raise RuntimeError('Local ZAP API rejected '+component+'/'+name)
        return data
    def start(self):
        """Start only after browsing. Never return a proxy for application traffic."""
        jars=list((ROOT/'tools'/'zap').glob('**/zap-*.jar'))
        java=ROOT/'tools'/'java'/'bin'/'java.exe'
        if not jars or not java.exists():
            self.run.add('Security / ZAP','Runtime','Passive scanner availability','ZAP, Java and offline import support are available','ZAP unavailable; direct browser and built-in security checks are unaffected.','Blocked');return False
        self.deadline=time.monotonic()+20
        with socket.socket() as sock:sock.bind(('127.0.0.1',0));self.port=sock.getsockname()[1]
        self.run.progress('Security','Starting offline ZAP header analysis; application traffic is not proxied',90)
        zdir=self.run.path/'private-zap';zdir.mkdir(exist_ok=True)
        try:
            with (self.run.path/'zap-process.log').open('wb') as log:
                self.proc=subprocess.Popen([str(java),'-Xmx384m','-jar',str(jars[0]),'-daemon','-silent','-notel','-host','127.0.0.1','-port',str(self.port),'-dir',str(zdir),'-config','api.key='+self.key,'-config','api.addrs.addr.name=127.0.0.1','-config','api.addrs.addr.regex=false','-config','autoupdate.checkOnStart=false'],stdout=log,stderr=log,creationflags=NO_WINDOW)
            while time.monotonic()<self.deadline and not self.run.cancel.is_set():
                if self.proc.poll() is not None:raise RuntimeError('ZAP exited before startup')
                try:
                    version=self.call('core','view','version');break
                except Exception:time.sleep(.15)
            else:raise TimeoutError('Offline ZAP startup did not complete')
            self.run.tool_versions['ZAP']=version.get('version')
            # Safe mode is an additional guard; recorded messages are imported, never resent.
            self.call('core','action','setMode',mode='safe')
            self.call('context','action','newContext',contextName='AuditPilot')
            p=urllib.parse.urlsplit(self.run.config['url'])
            self.call('context','action','includeInContext',contextName='AuditPilot',regex=re.escape(p.scheme+'://'+p.netloc)+r'/.*')
            self.call('context','action','setContextInScope',contextName='AuditPilot',booleanInScope='true')
            self.call('pscan','action','setScanOnlyInScope',onlyInScope='true')
            self.ready=True;return True
        except Exception as error:
            self.run.add('Security / ZAP','Runtime','Offline passive scanner startup','Offline scanner starts within its own budget',type(error).__name__+'; ZAP did not start. Browsing already ran directly and saved results remain available.','Blocked')
            return False
    def import_capture(self,capture):
        if not self.ready:return False
        self.deadline=time.monotonic()+10
        self.partial=capture.limited
        path=self.run.path/'private-zap'/'captured-headers.har'
        try:
            entries=capture.har()['log']['entries']
            if not entries:raise ValueError('No eligible same-origin responses were captured')
            atomic_json(path,capture.har())
            response=self.call('exim','action','importHar',filePath=str(path.resolve()),sendRequests='false',maxMessages=len(entries))
            if response.get('Result')!='OK':raise RuntimeError('HAR import API unavailable or rejected')
            self.imported=len(entries);return True
        except Exception as error:
            self.run.add('Security / ZAP','Runtime','Offline header import','Import/Export add-on imports recorded responses without sending requests',type(error).__name__+'; offline ZAP coverage unavailable. Run setup_tools.py --zap-passive-import if the exim add-on is missing. No requests were replayed.','Blocked');return False
        finally:
            if not self.imported:path.unlink(missing_ok=True)
            # Successful imports keep the sanitized file until scanner shutdown;
            # an add-on may finish reading it asynchronously.
    def collect(self):
        if not self.ready or not self.imported:return
        try:
            queue_left=0
            for _ in range(30):
                if self.run.cancel.is_set():self.partial=True;break
                queue_left=int(self.call('pscan','view','recordsToScan').get('recordsToScan',0))
                if queue_left==0:break
                time.sleep(.3)
            if self.run.cancel.is_set():
                self.run.add('Security / ZAP','Runtime','Offline header scan cancelled','Available scanner evidence is retained','Stop requested; passive header coverage is incomplete.','Blocked');return
            alerts=[]
            for offset in range(0,3000,500):
                parts=urllib.parse.urlsplit(self.run.config['url'])
                base=urllib.parse.urlunsplit((parts.scheme,parts.netloc,'/','',''))
                batch=self.call('core','view','alerts',baseurl=base,start=offset,count=500).get('alerts',[])
=======
    """A private, loopback-only ZAP process. No spider and no active scanner."""
    def __init__(self,run):self.run=run;self.proc=None;self.port=None;self.key=os.urandom(24).hex();self.root=None
    def call(self,component,kind,name,**args):
        url=f'http://127.0.0.1:{self.port}/JSON/{component}/{kind}/{name}/?'+urllib.parse.urlencode(args)
        return json_request(url,headers={'X-ZAP-API-Key':self.key},timeout=5)
    def start(self):
        jars=list((ROOT/'tools'/'zap').glob('**/zap-*.jar'))
        java=ROOT/'tools'/'java'/'bin'/'java.exe'
        if not jars or not java.exists():
            self.run.add('Security / ZAP','Runtime','Passive scanner availability','Bundled ZAP and Java are available','ZAP component unavailable; built-in passive checks still run.','Blocked');return None
        with socket.socket() as s:s.bind(('127.0.0.1',0));self.port=s.getsockname()[1]
        self.run.progress('Security','Starting private passive ZAP scanner; active scanning disabled',24)
        zdir=self.run.path/'private-zap';zdir.mkdir(exist_ok=True)
        log=(self.run.path/'zap-process.log').open('wb')
        self.proc=subprocess.Popen([str(java),'-Xmx384m','-jar',str(jars[0]),'-daemon','-silent','-notel','-host','127.0.0.1','-port',str(self.port),'-dir',str(zdir),'-config','api.key='+self.key,'-config','api.addrs.addr.name=127.0.0.1','-config','api.addrs.addr.regex=false','-config','autoupdate.checkOnStart=false'],stdout=log,stderr=log,creationflags=NO_WINDOW)
        for _ in range(100):
            if self.run.cancel.is_set():return None
            try:
                v=self.call('core','view','version');self.run.tool_versions['ZAP']=v.get('version')
                ctx=self.call('context','action','newContext',contextName='AuditPilot')['contextId']
                from policy import origin
                p=urllib.parse.urlsplit(self.run.config['url'])
                regex=re.escape(p.scheme+'://'+p.netloc)+r'/.*'
                self.call('context','action','includeInContext',contextName='AuditPilot',regex=regex)
                self.call('context','action','setContextInScope',contextName='AuditPilot',booleanInScope='true')
                self.call('pscan','action','setScanOnlyInScope',onlyInScope='true')
                return f'http://127.0.0.1:{self.port}'
            except Exception:time.sleep(.4)
        self.run.add('Security / ZAP','Runtime','Passive scanner startup','Scanner starts within its time budget','ZAP startup timed out; built-in passive checks continue.','Blocked');self.stop();return None
    def collect(self):
        if not self.proc or not self.port:return
        try:
            for _ in range(30):
                if self.run.cancel.is_set():break
                if int(self.call('pscan','view','recordsToScan').get('recordsToScan',0))==0:break
                time.sleep(.3)
            alerts=[]
            for offset in range(0,3000,500):
                batch=self.call('core','view','alerts',baseurl=self.run.config['url'],start=offset,count=500).get('alerts',[])
>>>>>>> origin/main
                alerts.extend(batch)
                if len(batch)<500:break
            groups=group_passive_alerts(alerts);atomic_json(self.run.path/'security-details.json',groups)
            reported=0
            for a in groups:
                # Browser-header checks may already report the same site-wide issue.
                duplicate_header={'10021':'x-content-type-options','10038':'content-security-policy'}.get(a['plugin'])
                if duplicate_header and any(c['category']=='Security / Headers' and c['title']==duplicate_header and c['status']=='Needs Review' for c in self.run.checks):continue
                info=a['risk']=='Informational'
                actual=(f"Seen on {a['affected_count']} responses. " if a['affected_count']>1 else 'Seen in an observed response. ')
                if info:actual+='Scanner information only; this is not a confirmed security problem.'
<<<<<<< HEAD
                else:actual+='Sanitized headers-only import; body, cookie and credential checks were not covered. Exploitability is unverified.'
                self.run.add('Security / ZAP',a['scope'],a['title'],'Applicable security settings are present',actual,'Skipped' if info else 'Needs Review',severity=a['risk'],confidence=a['confidence'],evidence=['security-details.json',f"Scanner rule {a['plugin']}; {a['affected_count']} affected locations"]+a['urls'][:4],remediation=a['solution'],classification='CWE-'+a['cwe'])
                reported+=1
            self.run.add('Security / ZAP','Target','Offline header scan '+('partial' if self.partial or queue_left else 'completed'),'Captured sanitized headers are inspected within the scanner budget',f'{self.imported} header-only records; {len(alerts)} observations grouped into {reported} review/information items. Capture limited: {self.partial}; queued records remaining: {queue_left}. No bodies/cookies scanned and no requests replayed.','Needs Review' if self.partial or queue_left else 'Passed',confidence='Offline sanitized header scope only')
        except Exception as e:self.run.add('Security / ZAP','Runtime','Collect passive findings','Scanner findings can be collected',type(e).__name__+'; passive findings may be incomplete.','Blocked')
    def stop(self):
        if self.proc:
            self.deadline=time.monotonic()+1
            try:self.call('core','action','shutdown')
            except Exception:pass
            try:self.proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                try:self.proc.wait(timeout=1)
                except subprocess.TimeoutExpired:pass
=======
                else:actual+='Review the server setting. The scanner has not proved that this can be exploited.'
                self.run.add('Security / ZAP',a['scope'],a['title'],'Applicable security settings are present',actual,'Skipped' if info else 'Needs Review',severity=a['risk'],confidence=a['confidence'],evidence=['security-details.json',f"Scanner rule {a['plugin']}; {a['affected_count']} affected locations"]+a['urls'][:4],remediation=a['solution'],classification='CWE-'+a['cwe'])
                reported+=1
            self.run.add('Security / ZAP','Target','Passive scan completed','Observed traffic is inspected',f'{len(alerts)} scanner observations grouped into {reported} review/information items. Repeated asset-header warnings are grouped. No attack payloads were sent.','Passed')
        except Exception as e:self.run.add('Security / ZAP','Runtime','Collect passive findings','Scanner findings can be collected',type(e).__name__+'; passive findings may be incomplete.','Blocked')
    def stop(self):
        if self.proc:
            try:self.call('core','action','shutdown')
            except Exception:pass
            try:self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:self.proc.kill()
>>>>>>> origin/main
        shutil.rmtree(self.run.path/'private-zap',ignore_errors=True)
        # Startup logs can contain target URLs. Keep the redacted execution log instead.
        try:(self.run.path/'zap-process.log').unlink(missing_ok=True)
        except OSError:pass

def blocked_capabilities(run):
    for area,title,reason in [
        ('Security','Active SQLi/XSS/upload verification','Active probes and uploaded files can modify application state. This build performs passive/source analysis and does not execute exploit payloads.'),
        ('Authorization','Cross-role and cross-user access testing','A second authenticated role and known-owned test fixtures are not provisioned automatically. One account cannot establish all role boundaries.'),
        ('Performance','Stress testing and capacity certification','Only a tiny authorized read-load probe can run; stress testing, production load and capacity certification are excluded.'),
<<<<<<< HEAD
        ('Database','Mutating CRUD validation','Direct database mutation is not supported. Document REST CRUD results are tracked separately for explicitly declared disposable test collections.'),
=======
        ('Database','Mutating CRUD validation','No disposable database fixture environment is provisioned; database writes and deletion are disabled.'),
>>>>>>> origin/main
        ('Functional','Complete business-rule and transactional workflow verification','Only explicit source/contract constraints and observable invariants can be grounded. Payment, booking, create/update/delete workflows require an isolated fixture environment.'),
        ('Compatibility','Native Android/iOS and full cross-browser coverage','This release includes desktop Chromium with viewport emulation. Native app/device adapters and Firefox/WebKit runners are not included.')]:
        run.add(area,'Coverage',title,'Required evidence and safe infrastructure are available',reason,'Blocked')
