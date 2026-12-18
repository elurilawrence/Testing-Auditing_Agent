"""Read-only project inspection, dependency inventory, and grounded test planning."""
from __future__ import annotations
import ast, json, os, re, sqlite3, tomllib
from pathlib import Path
from model import safe_url, redact

IGNORE={'.git','node_modules','vendor','.venv','venv','dist','build','__pycache__','.next','.angular','coverage','release','runtime'}
EXT={'.py','.js','.jsx','.ts','.tsx','.php','.java','.cs','.dart','.go','.rb','.json','.yaml','.yml','.toml','.md','.sql','.html','.vue','.env','.ini','.config','.xml','.txt','.lock'}
FRAMEWORKS={'@angular/core':'Angular','react':'React','next':'Next.js','vue':'Vue','express':'Express','fastify':'Fastify','@nestjs/core':'NestJS','django':'Django','fastapi':'FastAPI','flask':'Flask','laravel/framework':'Laravel','spring-boot':'Spring Boot','flutter':'Flutter','Microsoft.AspNetCore':'ASP.NET Core'}
PATTERNS=[
 ('SQL construction with interpolation',re.compile(r'(?i)(?:execute|executemany|raw|query)\s*\(\s*(?:f[\"\']|[\"\'][^\n]{0,180}(?:%s|\{\w+\}|\$\{))'), 'High','CWE-89','Use parameterized queries; verify the data flow before concluding exploitability.'),
 ('Dynamic HTML assignment',re.compile(r'(?i)(?:innerHTML\s*=|dangerouslySetInnerHTML|v-html\s*=|\[innerHTML\]\s*=)'), 'Medium','CWE-79','Review whether untrusted data reaches this rendering sink; use safe rendering and appropriate sanitization.'),
 ('Dynamic code execution',re.compile(r'\b(?:eval|exec)\s*\('),'High','CWE-95','Avoid evaluating untrusted strings; use a restricted parser or explicit operations.'),
 ('Shell invocation enabled',re.compile(r'(?i)shell\s*=\s*True'),'High','CWE-78','Use an argument array without a shell and validate arguments.'),
 ('Debug configuration enabled',re.compile(r'(?i)\b(?:DEBUG|debug)\s*[:=]\s*(?:True|true|1)\b'),'Medium','CWE-489','Disable development/debug features in deployed environments.'),
 ('TLS verification disabled',re.compile(r'(?i)(?:verify\s*=\s*False|rejectUnauthorized\s*:\s*false|NODE_TLS_REJECT_UNAUTHORIZED\s*=\s*[\"\']?0)'),'High','CWE-295','Enable certificate validation with the correct trust store.'),
]
SECRET=re.compile(r'''(?i)\b(?:password|passwd|api[_-]?key|client[_-]?secret|access[_-]?token|private[_-]?key)\b\s*[:=]\s*["']([^"'\n]{8,})["']''')
PLACEHOLDER=re.compile(r'(?i)example|placeholder|your[_ -]|changeme|test|dummy|process\.env|os\.environ|\$\{|^<|^\*+$')
ROUTES=[re.compile(r'''\.(?:get|post|put|patch|delete|route)\(\s*["']([^"']+)["']'''),re.compile(r'''(?:path|url|Route|Get|Post|RequestMapping|GetMapping|PostMapping)\s*\(\s*["']([^"']+)["']'''),re.compile(r'''\bpath\s*:\s*["']([^"']+)["']''')]

def bounded_files(root, limit=15000, inventory=None):
    count=0; root=Path(root)
    for current,dirs,files in os.walk(root,followlinks=False):
        retained=[]
        for d in dirs:
            path=Path(current,d)
            if d in IGNORE or path.is_symlink():
                if inventory is not None:inventory.append({'path':path.relative_to(root).as_posix()+'/', 'status':'Excluded','reason':'Generated/dependency directory or symbolic link; subtree not enumerated.'})
            else:retained.append(d)
        dirs[:]=retained
        for name in files:
            p=Path(current,name);rel=p.relative_to(root).as_posix()
            if inventory is not None and len(inventory)>=20000:
                inventory.append({'path':'[remaining tree]','status':'Blocked','reason':'20,000 inventory entry limit reached.'});return
            supported=p.suffix.lower() in EXT or name in {'Dockerfile','go.mod','go.sum','requirements.txt'} or name.startswith('.env')
            record={'path':rel,'status':'Queued' if supported else 'Excluded','reason':'' if supported else 'Unsupported/binary source format; not inspected.'}
            if p.is_symlink():record.update(status='Excluded',reason='Symbolic link not followed.');supported=False
            if inventory is not None:inventory.append(record)
            if supported:
                if count>=limit:
                    record.update(status='Blocked',reason='15,000 readable source file limit reached.');return
                count+=1;yield p

from parallel_work import ordered

def read_source(item):
    path,record=item
    try:
        with path.open('rb') as stream:
            raw=stream.read(512*1024+1)
        text=raw.decode('utf8','replace') if len(raw)<=512*1024 else None
    except OSError:
        text=None
    frameworks=set()
    routes=set()
    if text:
        folded=text.lower()
        frameworks={name for marker,name in FRAMEWORKS.items() if marker.lower() in folded}
        for pattern in ROUTES:
            for match in pattern.finditer(text):
                route=match.group(1)
                if len(route)<240:routes.add(route)
    return path,record,text,frameworks,routes

def inspect_source(run):
    value=run.config.get('source','').strip()
    if not value:
        run.add('Discovery','Source','Source and database model analysis','A project folder is available','No source folder supplied; runtime-only analysis remains available','Blocked')
        return
    root=Path(value).resolve()
    if not root.is_dir():raise ValueError('Source folder does not exist.')
    run.discovery['source_available']=True
    frameworks=set(); routes=set(); modules=set(); files=0; content_budget=0; findings=0
    run.progress('Discovery','Inspecting project files without executing project code',5)
    inventory=run.discovery.setdefault('inventory',[])
    def candidates():
        nonlocal files,content_budget
        for p in bounded_files(root,inventory=inventory):
            record=inventory[-1]
            if run.cancel.is_set():break
            files+=1
            if files>=15000:run.discovery['truncated']=True
            try:size=p.stat().st_size
            except OSError:
                record.update(status='Blocked',reason='Unable to stat file.');continue
            if size>1024*512:
                record.update(status='Blocked',reason='File exceeds 512 KB analysis limit.');continue
            content_budget+=size
            if content_budget>60*1024*1024:
                record.update(status='Blocked',reason='60 MB source reading budget reached; remaining tree not enumerated.');run.discovery['truncated']=True;break
            yield p,record

    for p,record,text,found_frameworks,found_routes in ordered(run,'source',read_source,candidates()):
        rel=p.relative_to(root).as_posix()
        if text is None:
            record.update(status='Blocked',reason='Unable to read file.');continue
        record.update(status='Reviewed',reason='Read-only lexical inspection; no universal semantic call graph claimed.')
        from documentation import index_file
        index_file(run,rel,text)
        if getattr(run,'quality',None):run.quality.source(rel,text)
        if len(p.relative_to(root).parts)>1:modules.add(p.relative_to(root).parts[0])
        frameworks.update(found_frameworks)
        routes.update(found_routes)
        if p.suffix in {'.md','.txt'} and len(run.documents)<30:
            # Relevant documentation is indexed locally and never executed.
            run.documents.append({'path':rel,'text':redact(text[:10000])})
        if p.name=='package-lock.json':
            try:
                data=json.loads(text)
                for key,info in data.get('packages',{}).items():
                    name=key.rsplit('node_modules/',1)[-1]
                    if key and info.get('version'):run.packages.append({'ecosystem':'npm','name':name,'version':info['version']})
                def olddeps(items):
                    for name,info in items.items():
                        if info.get('version'):run.packages.append({'ecosystem':'npm','name':name,'version':info['version']})
                        olddeps(info.get('dependencies',{}))
                if not data.get('packages'):olddeps(data.get('dependencies',{}))
            except (ValueError,TypeError):pass
        elif p.name.startswith('requirements') and p.suffix=='.txt':
            for name,version in re.findall(r'(?m)^\s*([\w.-]+)==([\w.+-]+)',text):run.packages.append({'ecosystem':'PyPI','name':name,'version':version})
        elif p.name=='composer.lock':
            try:
                data=json.loads(text)
                for info in data.get('packages',[])+data.get('packages-dev',[]):run.packages.append({'ecosystem':'Packagist','name':info['name'],'version':info['version'].lstrip('v')})
            except (ValueError,KeyError):pass
        elif p.name in {'poetry.lock','Cargo.lock'}:
            try:
                data=tomllib.loads(text)
                for info in data.get('package',[]):run.packages.append({'ecosystem':'PyPI' if p.name=='poetry.lock' else 'crates.io','name':info['name'],'version':info['version']})
            except (ValueError,KeyError):pass
        elif p.name=='pubspec.lock':
            try:
                import yaml
                for name,info in (yaml.safe_load(text) or {}).get('packages',{}).items():
                    if info.get('version'):run.packages.append({'ecosystem':'Pub','name':name,'version':str(info['version'])})
            except (ImportError,ValueError,AttributeError):pass
        elif p.name=='go.sum':
            for name,version in re.findall(r'(?m)^(\S+) (v\S+) h1:',text):
                if not version.endswith('/go.mod'):run.packages.append({'ecosystem':'Go','name':name,'version':version})
        is_code=p.suffix in {'.py','.js','.ts','.jsx','.tsx','.php','.java','.cs','.go','.rb','.vue','.html','.dart','.ini','.yaml','.yml','.env'} or p.name.startswith('.env')
        if is_code and findings<150:
            for title,pattern,severity,cwe,fix in PATTERNS:
                for m in list(pattern.finditer(text))[:3]:
                    line=text.count('\n',0,m.start())+1
                    run.add('Security / Source',rel,title,'Security-sensitive constructs are reviewed for safe data flow',f'Pattern matched at line {line}. Runtime reachability and exploitability are not established.','Needs Review',severity=severity,confidence='Probable',evidence=[f'{rel}:{line}; matched construct only; source values omitted'],remediation=fix,classification=cwe)
                    findings+=1
            for m in list(SECRET.finditer(text))[:4]:
                if PLACEHOLDER.search(m.group(1)):continue
                line=text.count('\n',0,m.start())+1
                run.add('Security / Secrets',rel,'Potential hardcoded secret','Credentials are not hardcoded',f'Secret-like assignment at line {line}; value withheld. Validity was not tested.','Needs Review',severity='High',confidence='Probable',classification='CWE-798',remediation='Verify privately, rotate if real, and use a secret store. Never paste the value into a report.',evidence=[f'{rel}:{line}'])
                findings+=1
            if '-----BEGIN PRIVATE KEY-----' in text or '-----BEGIN RSA PRIVATE KEY-----' in text:
                run.add('Security / Secrets',rel,'Private key material in source','Private signing keys are not distributed in source','A private-key PEM marker was found; key contents withheld.','Needs Review',severity='High',confidence='Probable',classification='CWE-321',remediation='Confirm the key purpose and rotate/remove if it is an active private key.')
        # Grounded validation plans are metadata, not executable project code.
        if is_code:
            for m in re.finditer(r'(?i)(?:minlength|maxlength|minLength|maxLength|minimum|maximum|Validators\.(?:min|max))\s*[:=(]\s*(\d{1,6})',text):
                run.discovery.setdefault('constraints',[])
                if len(run.discovery['constraints'])<80:run.discovery['constraints'].append({'file':rel,'value':int(m.group(1)),'line':text.count('\n',0,m.start())+1})
        if p.suffix=='.py':
            try:ast.parse(text,filename=rel)
            except SyntaxError as e:
                run.add('Source',rel,'Python parse compatibility','Source can be parsed with the bundled Python version',f'Parser rejected line {e.lineno}; may be a version/dialect mismatch.','Needs Review',confidence='Probable')
    if any(x['status'] in ('Blocked','Queued') for x in inventory):run.discovery['truncated']=True
    if len(modules)>100 or len(routes)>500:
        run.discovery['truncated']=True;run.discovery['index_limit_reason']='Module/route index capped at 100 modules / 500 routes; remaining candidates are not fully mapped.'
    run.stack=sorted(frameworks);run.modules=sorted(modules)[:100];run.routes=sorted(routes)[:500]
    unique={(p['ecosystem'],p['name'],p['version']):p for p in run.packages}
    run.packages=list(unique.values())
    run.discovery['enumerated_supported_files']=files
    files=sum(item['status']=='Reviewed' for item in inventory)
    run.discovery.update(files=files,api_candidates=len(run.routes),resolved_dependencies=len(run.packages))
    run.add('Discovery',root.name,'Read-only project inventory','Project structure is inspected within bounded limits',f'{files} files; {len(run.routes)} route candidates; {len(run.packages)} resolved dependencies. Stack evidence: {", ".join(run.stack) or "Unknown / generic analysis"}.','Passed' if not run.discovery['truncated'] else 'Needs Review',expectation_source='Read-only manifests, source patterns and lockfiles')
    if not run.packages:run.add('Dependencies','Project','Resolved dependency inventory','Pinned dependencies are available','No supported resolved lockfile/pinned requirements found; package manifest ranges are not treated as installed versions.','Blocked')

def inspect_sqlite(run):
    """Only SQLite snapshots in the selected project. No discovered remote DB connection."""
    if not run.config.get('source'):return
    root=Path(run.config['source']).resolve(); snapshots=[]
    for current,dirs,files in os.walk(root,followlinks=False):
        dirs[:]=[d for d in dirs if d not in IGNORE and not Path(current,d).is_symlink()]
        for f in files:
            p=Path(current,f)
            if p.suffix in {'.sqlite','.sqlite3','.db'} and not p.is_symlink():snapshots.append(p)
        if len(snapshots)>5:break
    if not snapshots:
        run.add('Database','Database','Database integrity inspection','An accessible SQLite project database is available','No SQLite snapshot found. Remote MySQL/PostgreSQL/MongoDB integration is not included in this build.','Blocked')
    def inspect_one(p):
        rel=str(p.relative_to(root))
        checks=[];names=[];db=None
        def add(*args,**kwargs):
            checks.append((args,kwargs))
        try:
            db=sqlite3.connect(p.as_uri()+'?mode=ro',uri=True,timeout=2)
            db.execute('PRAGMA query_only=ON');db.set_progress_handler(lambda:1 if run.cancel.is_set() else 0,10000)
            # quick_check is bounded by a progress-call budget as well as cancellation.
            counter=[0]
            def budget():counter[0]+=1;return int(counter[0]>1000 or run.cancel.is_set())
            db.set_progress_handler(budget,10000)
            integrity=db.execute('PRAGMA quick_check(20)').fetchmany(20)
            ok=integrity==[('ok',)]
            add('Database',rel,'SQLite integrity','quick_check returns ok','ok' if ok else 'Database reports structural integrity problems (row data omitted).','Passed' if ok else 'Failed',severity='Informational' if ok else 'High')
            fk=db.execute('PRAGMA foreign_key_check').fetchmany(20)
            add('Database',rel,'Foreign-key consistency','No declared foreign-key violations',f'{len(fk)} sampled violations; record contents omitted.','Failed' if fk else 'Passed',severity='Medium' if fk else 'Informational')
            tables=db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchall()
            names=[str(x[0]) for x in tables[:100]]
        except (sqlite3.Error,OSError) as e:
            add('Database',rel,'Database inspection','Read-only inspection can finish',type(e).__name__+': database unavailable, unsupported or inspection budget exceeded','Blocked')
        finally:
            if db is not None:db.close()
        return checks,names

    for checks,names in ordered(run,'sqlite',inspect_one,snapshots[:5],limit=2):
        for args,kwargs in checks:run.add(*args,**kwargs)
        run.discovery.setdefault('database_tables',[]).extend(names)


def make_plan(run):
    constraints=run.discovery.get('constraints',[])
    cases=[{'id':'PLAN-LOGIN','area':'Authentication','strategy':'Discover login and pause for user-supplied credentials/OTP','requirements':['Running URL']},
        {'id':'PLAN-UI','area':'UI','strategy':'Viewport sweep, declared field boundaries, overflow and asset checks','requirements':['Accessible page']},
        {'id':'PLAN-API','area':'API','strategy':'Observe requests; validate discovered OpenAPI response contracts','requirements':['Runtime traffic or schema']},
        {'id':'PLAN-SEC','area':'Security','strategy':'Passive configuration, source patterns, secrets and dependency advisory matching','requirements':['Evidence appropriate to each rule']},
        {'id':'PLAN-WRITE','area':'Workflow','strategy':'Block state-changing flows on non-isolated targets','requirements':['Verified isolation, unavailable in this build']}]
    for c in constraints:
        v=c['value'];cases.append({'id':f'PLAN-BOUNDARY-{len(cases)}','area':'Validation','file':c['file'],'line':c['line'],'candidates':[max(0,v-1),v,v+1],'expectation_source':'Declared source constraint; control binding requires runtime evidence'})
    from model import atomic_json
    atomic_json(run.path/'test-plan.json',cases)
    run.event('plan',count=len(cases))
