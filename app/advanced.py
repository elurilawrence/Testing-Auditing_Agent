"""Optional adapters with auditable execution states and normalized findings."""
from __future__ import annotations
import hashlib,json,re,shutil,tempfile,urllib.parse
from pathlib import Path
from model import atomic_json,redact,safe_url
from audit_scope import permits
from scanner_runtime import ROOT,invoke,tool,node,worker


def state(run,name,status,detail,**extra):
    record={'tool':name,'status':status,'detail':detail,**extra}
    run.tool_runs[name]=record;run.event('tool',tool=record)
    if status=='Running':run.progress('Tools / '+name,detail)
    return record

def blocked(run,name,reason):
    state(run,name,'Blocked',reason)
    run.add('Coverage / Tools',name,name+' coverage','Applicable tool and safe prerequisites are available',reason,'Blocked')

def rule_file(name):
    path=ROOT/'resources'/name
    hashes=json.loads((ROOT/'resources/rule-hashes.json').read_text())
    if name not in hashes or hashlib.sha256(path.read_bytes()).hexdigest()!=hashes[name]:raise ValueError('Managed rules changed. Restore the shipped, reviewed rule files.')
    return path

def opengrep(run):
    if not run.config.get('source'):return blocked(run,'Opengrep','Source project is required for static code analysis.')
    exe=tool('opengrep')
    if not exe:return blocked(run,'Opengrep','Managed Opengrep executable is missing. Run setup_advanced.py; Python Bandit and built-in patterns still run.')
    state(run,'Opengrep','Running','Reading a bounded source snapshot with bundled local rules; no registry or project-supplied rules.')
    from discovery import bounded_files
    suffixes={'.js','.ts','.jsx','.tsx','.py','.php','.java'}
    selected=[];budget=0
    try:
        with tempfile.TemporaryDirectory(prefix='auditpilot_source_') as directory:
            source=Path(run.config['source']).resolve();snapshot=Path(directory)
            for p in bounded_files(source):
                if run.cancel.is_set():break
                if p.suffix.lower() not in suffixes or p.stat().st_size>512*1024:continue
                if len(selected)>=500 or budget+p.stat().st_size>20*1024*1024:break
                rel=p.relative_to(source);target=snapshot/rel;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,target);selected.append(rel.as_posix());budget+=p.stat().st_size
            if not selected:return blocked(run,'Opengrep','No supported source files within the scanner file/byte budget.')
            rules=rule_file('opengrep-rules.yaml')
            output=invoke([exe,'scan','--config',rules,'--json','--quiet','--jobs','1','--max-target-bytes','524288',snapshot],run,timeout=75,env={'OPENGREP_SEND_METRICS':'off','SEMGREP_SEND_METRICS':'off','SEMGREP_ENABLE_VERSION_CHECK':'0'})
            data=json.loads(output);findings=data.get('results',[])
            if data.get('version'):run.tool_versions['Opengrep']=str(data['version'])
            for f in findings[:150]:
                path=Path(f['path']);rel=path.relative_to(snapshot).as_posix();line=f.get('start',{}).get('line',0);extra=f.get('extra',{});meta=extra.get('metadata',{});cwe=meta.get('cwe','')
                run.add('Security / Opengrep',rel,'Static rule '+f.get('check_id','unknown'),'Security-sensitive code paths are reviewed',f'Pattern at line {line}. Matched code and values withheld; exploitability is unverified.','Needs Review',severity='High' if cwe in ('CWE-89','CWE-78','CWE-95') else 'Medium',confidence='Static pattern',classification=str(cwe),evidence=[f'{rel}:{line}'],remediation=str(meta.get('fix','Review source data flow and apply safe APIs.')))
            errors=len(data.get('errors',[]))
            state(run,'Opengrep','Partial' if errors else 'Completed',f'{len(selected)} files; {len(findings)} findings; {errors} parser/tool errors. Five bundled rules cover selected JS/TS, PHP, Java and Python constructs.',files=len(selected),findings=len(findings))
            run.add('Security / Opengrep','Source snapshot','Static scanner execution','Managed local rules inspect supported source',run.tool_runs['Opengrep']['detail'],'Needs Review' if errors else 'Passed',confidence='Tool execution only')
    except Exception as e:blocked(run,'Opengrep',type(e).__name__+': scanner did not complete safely; other source checks remain available.')

def parse_nuclei(run,text,base):
    count=0
    for line in text.splitlines():
        if not line.strip():continue
        item=json.loads(line);info=item.get('info',{});identifier=item.get('template-id','unknown');name=info.get('name','Template match')
        if not identifier.startswith('auditpilot-'):continue
        severity=str(info.get('severity','low')).title();severity=severity if severity in ('Critical','High','Medium','Low','Informational') else 'Informational'
        path=urllib.parse.urlsplit(item.get('matched-at','/')).path
        affected=urllib.parse.urljoin(base,path)
        cwe=info.get('classification',{}).get('cwe-id','');cwe=', '.join(cwe) if isinstance(cwe,list) else str(cwe)
        run.add('Security / Nuclei',safe_url(affected),name,'Configuration/exposure match is reviewed',f'Curated read-only template {identifier} matched. Raw request/response bodies and extracted values are excluded. This is not proof of exploitability.','Needs Review',severity=severity,confidence='Template matcher',classification=cwe,evidence=['Tool: Nuclei; template '+identifier],remediation='Review whether this resource should be public; restrict access/remove exposed configuration and rotate active leaked values if applicable.')
        count+=1
    return count

def network_scanners(run):
    from read_bridge import ReadBridge
    target=run.config.get('url','');permission=run.active_policy;discover=[]
    for name,cap in [('Katana','discovery'),('ffuf','discovery'),('Nuclei','nuclei-read-checks')]:
        if not permits(permission,target,cap):blocked(run,name,'Requires user-authorized, target-declared isolated testing with current '+cap+' permission.');continue
        exe=tool(name.lower())
        if not exe:blocked(run,name,'Managed executable missing. Run setup_advanced.py.');continue
        try:
            state(run,name,'Running','Bounded public read checks through private same-origin bridge. Login values are not passed to external CLI tools.')
            with ReadBridge(target,permission,cap,maximum=60) as bridge:
                header='X-AuditPilot-Bridge: '+bridge.key
                config=rule_file('scanner-config.yaml')
                if name=='Nuclei':
                    for p in (ROOT/'resources/nuclei').glob('*.yaml'):rule_file('nuclei/'+p.name)
                    args=[exe,'-config',config,'-dashboard=false','-u',bridge.url,'-t',ROOT/'resources/nuclei','-H',header,'-jsonl','-silent','-omit-raw','-omit-template','-ni','-duc','-dr','-rl','2','-c','1','-retries','0','-timeout','4']
                    text=invoke(args,run,timeout=45,env={'DISABLE_NUCLEI_TEMPLATES_PUBLIC_DOWNLOAD':'true','DISABLE_NUCLEI_TEMPLATES_GITHUB_DOWNLOAD':'true','DISABLE_NUCLEI_TEMPLATES_GITLAB_DOWNLOAD':'true','DISABLE_NUCLEI_TEMPLATES_AWS_DOWNLOAD':'true','DISABLE_NUCLEI_TEMPLATES_AZURE_DOWNLOAD':'true'});count=parse_nuclei(run,text,target)
                elif name=='Katana':
                    text=invoke([exe,'-config',config,'-u',bridge.url,'-H',header,'-d','2','-jc','-rl','2','-c','1','-p','1','-ct','20s','-duc','-silent','-jsonl'],run,timeout=35)
                    for line in text.splitlines():
                        item=json.loads(line);url=item.get('request',{}).get('endpoint','')
                        if url.startswith(bridge.url):discover.append(urllib.parse.urlunsplit((*urllib.parse.urlsplit(target)[:2],urllib.parse.urlsplit(url).path,urllib.parse.urlsplit(url).query,'')))
                    count=len(discover)
                else:
                    with tempfile.TemporaryDirectory(prefix='auditpilot_paths_') as directory:
                        output=Path(directory)/'results.json'
                        invoke([exe,'-config',rule_file('ffuf-config.toml'),'-u',bridge.url+'/FUZZ','-w',rule_file('discovery-paths.txt'),'-H',header,'-rate','2','-t','1','-timeout','4','-maxtime','20','-mc','200,204,301,302,307,308,401,403','-of','json','-o',output,'-s'],run,timeout=25)
                        candidates=json.loads(output.read_text()).get('results',[])
                        for item in candidates:
                            url=item.get('url','')
                            if url.startswith(bridge.url):discover.append(urllib.parse.urlunsplit((*urllib.parse.urlsplit(target)[:2],urllib.parse.urlsplit(url).path,'','')))
                        count=len(candidates)
                sent=bridge.session.sent
            state(run,name,'Completed',f'{sent} bounded upstream reads; {count} matches/candidates. Discovery candidates require browser verification.',requests=sent,findings=count)
            run.add('Discovery / Tools' if name!='Nuclei' else 'Security / Nuclei',name,name+' bounded execution','Applicable managed tool completes within scope',run.tool_runs[name]['detail'],'Passed',confidence='Tool execution only')
        except Exception as e:blocked(run,name,type(e).__name__+': scanner could not finish within scope/time/output budgets.')
    return sorted(set(discover))[:50]

def retire(run,directory,source_urls=None):
    executable=node();entry=ROOT/'runtime/node_modules/retire/lib/cli.js';repository=ROOT/'tools/retirejs/repository.json'
    if not executable or not entry.is_file() or not repository.is_file():return blocked(run,'Retire.js','Node/Retire.js/local vulnerability repository missing. Run setup_advanced.py.')
    try:
        state(run,'Retire.js','Running','Inspecting captured same-origin JavaScript with the managed local advisory repository.')
        text=invoke([executable,entry,'--path',directory,'--outputformat','json','--exitwith','0','--jsrepo',repository,'--nocache'],run,timeout=45)
        data=json.loads(text);rows=data.get('data',[]) if isinstance(data,dict) else data;count=0
        for row in rows:
            for result in row.get('results',[]):
                for vulnerability in result.get('vulnerabilities',[]):
                    severity=str(vulnerability.get('severity','medium')).title();severity=severity if severity in ('Critical','High','Medium','Low') else 'Medium'
                    component=str(result.get('component','library'));version=str(result.get('version','unknown'))
                    run.add('Security / Retire.js',(source_urls or {}).get(Path(row.get('file','script')).name,Path(row.get('file','script')).name),'Vulnerable JavaScript library: '+component,'Known vulnerable library versions are reviewed',f'Fingerprint matched {component} {version}. Reachability and exploitability need verification.','Needs Review',severity=severity,confidence='Library fingerprint/advisory match',evidence=['Retire.js local vulnerability repository'],remediation='Review the advisory and update the dependency to a compatible fixed release.')
                    count+=1
        state(run,'Retire.js','Completed',f'{len(rows)} JavaScript result entries; {count} advisory matches.',findings=count)
        run.add('Security / Retire.js','Captured JavaScript','JavaScript library analysis completed','Captured files are scanned against the managed repository',run.tool_runs['Retire.js']['detail'],'Passed',confidence='Tool execution only')
    except Exception as e:blocked(run,'Retire.js',type(e).__name__+': JavaScript library scanner did not produce a complete result.')

def consolidate(checks):
    groups={}
    for c in checks:
        if c['status'] not in ('Failed','Needs Review'):continue
        classification=re.sub(r'CWE[- :]*','',str(c.get('classification','')),flags=re.I)
        location=next((m.group(1) for e in c.get('evidence',[]) if (m:=re.search(r'^(.*?:\d+)(?:;|$)',e))),None)
        module=c['module'].replace('\\','/')
        key=(classification,module,location) if classification and location else (c['category'],c['module'],c['title'])
        if key not in groups:groups[key]={**c,'related_checks':[c['id']],'tools':[c['category']],'issue_type':'Confirmed check failure' if c['status']=='Failed' else 'Potential issue — verify'}
        else:
            entry=groups[key];entry['related_checks'].append(c['id']);entry['tools']=sorted(set(entry['tools']+[c['category']]));entry['evidence']=list(dict.fromkeys(entry.get('evidence',[])+c.get('evidence',[])))
            if c['status']=='Failed':entry.update(status='Failed',issue_type='Confirmed check failure')
            ranking=['Critical','High','Medium','Low','Informational']
            if ranking.index(c['severity'])<ranking.index(entry['severity']):entry['severity']=c['severity']
    return list(groups.values())

def record_existing_tools(run):
    mappings={'Bandit':lambda c:c['category']=='Security / Bandit','Gitleaks':lambda c:c['category']=='Security / Gitleaks' or 'Gitleaks' in c['title'],'OSV':lambda c:c['category'] in ('Dependencies','Security / Dependencies'),'axe-core':lambda c:c['category']=='Accessibility' and ('axe' in c['actual'] or c['title'] in ('Automated accessibility scan','axe-core scan')),'ZAP':lambda c:'ZAP' in c['category'] or 'Passive scanner' in c['title']}
    for name,predicate in mappings.items():
        rows=[c for c in run.checks if predicate(c)]
        if not rows:state(run,name,'Not applicable','No applicable input or scan execution was recorded for this tool.');continue
<<<<<<< HEAD
        complete=any(c['status']!='Blocked' for c in rows);incomplete=any(c['status']=='Blocked' or c['title']=='Offline header scan partial' for c in rows)
        state(run,name,'Partial' if incomplete and complete else 'Completed' if complete else 'Blocked',f'{len(rows)} observations; inspect the individual checks for scanner limits, missing access and actual findings.'+(' ZAP scope: sanitized headers only; no bodies, cookies or credential replay.' if name=='ZAP' else ''))
=======
        complete=any(c['status']!='Blocked' for c in rows);incomplete=any(c['status']=='Blocked' for c in rows)
        state(run,name,'Partial' if incomplete and complete else 'Completed' if complete else 'Blocked',f'{len(rows)} observations; inspect the individual checks for scanner limits, missing access and actual findings.')
>>>>>>> origin/main

def defectdojo(result):
    findings=[]
    for c in result.get('consolidated_findings',[]):
        if not c['category'].startswith('Security'):continue
        classification=re.search(r'(?:CWE-)?(\d+)',c.get('classification',''))
        item={'title':c['title'],'severity':'Info' if c['severity']=='Informational' else c['severity'],'description':c['actual']+'\nAffected module: '+c['module']+'\nConfidence: '+c['confidence'],'mitigation':c.get('remediation',''),'date':result['started'][:10],'verified':False,'active':True,'unique_id_from_tool':hashlib.sha256((c['category']+'|'+c['module']+'|'+c['title']+'|'+str(c.get('evidence',[]))).encode()).hexdigest(),'references':'\n'.join(c.get('evidence',[])),'static_finding':not c['module'].startswith(('https://','http://')),'dynamic_finding':c['module'].startswith(('https://','http://'))}
        if classification:item['cwe']=int(classification.group(1))
        findings.append(item)
    return {'findings':findings,'name':'AuditPilot security observations; verify before accepting as vulnerabilities','version':result.get('application_version')}
