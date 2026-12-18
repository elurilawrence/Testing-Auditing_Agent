"""AuditPilot's versioned result contract. No credentials belong in this store."""
from __future__ import annotations
import dataclasses, datetime as dt, hashlib, json, os, re, threading, urllib.parse
from pathlib import Path

VERSION = '2.0.0'
STATUSES = ('Passed', 'Failed', 'Needs Review', 'Skipped', 'Blocked')
SENSITIVE = re.compile(r'password|passwd|secret|token|authorization|cookie|api.?key|otp|credential', re.I)

def now(): return dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')

def safe_url(value: str) -> str:
    try:
        p = urllib.parse.urlsplit(str(value))
        host = p.hostname or ''
        if ':' in host: host = '[' + host + ']'
        if p.port: host += ':' + str(p.port)
        query = urllib.parse.parse_qsl(p.query, keep_blank_values=True)
        # Query values can contain credentials and personal information.
        return urllib.parse.urlunsplit((p.scheme, host, p.path,
            urllib.parse.urlencode([(k, '[redacted]') for k, _ in query]),
            p.fragment if p.fragment.startswith(('/','!/')) else ''))
    except Exception: return '[invalid URL]'

def redact(value):
    if isinstance(value, dict):
        return {str(k): ('[redacted]' if SENSITIVE.search(str(k)) else redact(v)) for k,v in value.items()}
    if isinstance(value, (list,tuple)): return [redact(v) for v in value]
    if isinstance(value, str):
        value = re.sub(r'https?://[^\s<>"\']+', lambda m:safe_url(m.group()), value)
        value = re.sub(r'(?i)(bearer\s+)[a-z0-9._~+/=-]+', r'\1[redacted]', value)
        value = re.sub(r'(?i)((?:password|secret|token|api_key|otp)\s*[=:]\s*)[^\s,;]+', r'\1[redacted]',value)
        value=re.sub(r'\beyJ[A-Za-z0-9_-]{15,}\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\b','[redacted JWT]',value)
        return value[:12000]
    return value

def atomic_json(path: Path, obj):
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding='utf-8')
    os.replace(temp,path)

def data_root():
    base = os.environ.get('AUDITPILOT_DATA')
    if base: return Path(base)
    return Path(os.environ.get('LOCALAPPDATA',str(Path.home()/'.local/share')))/'AuditPilot'

@dataclasses.dataclass
class Check:
    id: str
    category: str
    module: str
    title: str
    expected: str
    actual: str
    status: str
    severity: str = 'Informational'
    confidence: str = 'Confirmed'
    evidence: list = dataclasses.field(default_factory=list)
    remediation: str = ''
    classification: str = ''
    duration_ms: float = 0
    expectation_source: str = 'Built-in observable invariant'
    module_name: str = ''
    page_id: str = ''
    quality_ids: list = dataclasses.field(default_factory=list)
    page_url: str = ''
    steps_to_reproduce: str = ''
    layer: str = ''
    issue_key: str = ''
    request_id: str = ''
    test_case: dict = dataclasses.field(default_factory=dict)
    regression_status: str = ''
    execution_failure: bool = False
    execution_reason: str = ''
    recovery_attempts: list = dataclasses.field(default_factory=list)
    timestamp: str = dataclasses.field(default_factory=now)

class Run:
    def __init__(self, config, emit=None):
        self.config=dict(config)
        if os.environ.get("AUDITPILOT_TEST_ROLE"):self.config.setdefault("test_role",os.environ["AUDITPILOT_TEST_ROLE"])
        self.id=dt.datetime.now().strftime('%Y%m%d_%H%M%S')+'_'+os.urandom(3).hex()
        self.path=data_root()/'runs'/self.id
        self.path.mkdir(parents=True,exist_ok=True)
        (self.path/'evidence').mkdir(exist_ok=True)
        self.emit=emit or (lambda event:None)
        self.checks=[]; self.requests=[]; self.pages=[]; self.log=[]
        self.stack=[]; self.modules=[]; self.routes=[]; self.documents=[]; self.packages=[]
        self.coverage={}; self.api_results=[];self.network_blocks=[];self.current_module='';self.current_page_id='';self.current_steps=[];self.current_viewport={}
        self.started=now(); self.finished=None; self.cancel=threading.Event()
        self.discovery={'files':0,'truncated':False,'source_available':False,'api_candidates':0}
        from performance import Performance
        self.performance=Performance()
        self.tool_versions={}; self.resources=[]
        self.tool_runs={};self.active_policy={};self.generated_api={};self.load_probe={};self.lighthouse={};self.visual_snapshots=[];self.consolidated_findings=[]
        self.quality=None;self.quality_results=[]
        self.state='Running'; self._lock=threading.RLock();self.browser_focus=threading.Event();self.pause=threading.Event();self.paused=False
    async def wait_if_paused(self):
        import asyncio,time
        if not self.pause.is_set():return 0
        started=time.monotonic();self.paused=True
        self.event('pause_status',paused=True,message='Paused at a safe page boundary.')
        self.progress('Paused','Testing paused between pages. Resume or stop to save partial results.',None)
        try:
            while self.pause.is_set() and not self.cancel.is_set():
                if time.monotonic()-started>=900:
                    self.cancel.set();self.progress('Paused','Pause limit reached. Saving partial results.',None);break
                await asyncio.sleep(.2)
        finally:
            self.paused=False;self.pause.clear();self.event('pause_status',paused=False,message='Testing continuing or stopping.')
        return time.monotonic()-started

    def event(self, kind, **fields):
        self.emit({'type':kind,**redact(fields)})
    def progress(self, phase, message, percent=None):
        entry={'time':now(),'phase':phase,'message':redact(message)}
        self.log.append(entry); self.event('progress',**entry,percent=percent)
        with (self.path/'execution.jsonl').open('a',encoding='utf-8') as f:f.write(json.dumps(entry)+'\n')
    def add(self, category, module, title, expected, actual, status, **kw):
        if status not in STATUSES: raise ValueError('Unknown status')
        kw.setdefault('module_name',self.current_module);kw.setdefault('page_id',self.current_page_id)
        with self._lock:
            check=Check(f'TC-{len(self.checks)+1:05d}',category,str(module),title,str(expected),str(actual),status,**kw)
            d=redact(dataclasses.asdict(check))
            from casebook import observation_case,layer_for
            if not d.get('test_case'):d['test_case']=redact(observation_case(d,self))
            d['layer']=layer_for(d);self.checks.append(d)
            with (self.path/'checks.jsonl').open('a',encoding='utf-8') as f:f.write(json.dumps(d,ensure_ascii=False)+'\n')
        self.event('check',check=d)
        if self.quality:self.quality.observe_check(d)
        return d
    def update_check(self,ident,**values):
        with self._lock:
            check=next((c for c in self.checks if c['id']==ident),None)
            if not check:return
            check.update(redact(values))
            with (self.path/'checks.jsonl').open('a',encoding='utf-8') as f:f.write(json.dumps(check,ensure_ascii=False)+'\n')
        self.event('check_updated',check=check)
    def summary(self):
        return {s:sum(c['status']==s for c in self.checks) for s in STATUSES}
    def result(self):
        return redact({'schema_version':1,'application_version':VERSION,'run_id':self.id,
            'application':self.config.get('url') or Path(self.config.get('source') or 'Application').name,
            'started':self.started,'finished':self.finished,'state':self.state,
            'summary':self.summary(),'quality_checks':self.quality_results,'quality_summary':__import__('quality').summary(self.quality_results),'stack':self.stack,'modules':self.modules,'routes':self.routes,
            'discovery':self.discovery,'tool_versions':self.tool_versions,
            'checks':self.checks,'requests':self.requests,'pages':self.pages,'coverage':self.coverage,'api_results':self.api_results,'network_blocks':self.network_blocks,'resources':self.resources,
            'policies':{'mode':'Observation by default; bounded generated GET/HEAD, discovery/exposure checks and a small read-load probe only with owner authorization plus target declaration. Document-defined CRUD is restricted to explicitly declared disposable test collections; other writes remain blocked.',
                'post_read_classification':'Endpoint/body heuristics infer intent; they do not prove server-side behavior',
                'zap_scope':'Offline sanitized same-origin headers only; no bodies, cookies or request replay','no_claim_of_complete_coverage':True,'screenshots':'Form inputs masked; screenshots may contain displayed application data'},
            'tool_runs':self.tool_runs,'active_policy':self.active_policy,'generated_api':self.generated_api,'load_probe':self.load_probe,'lighthouse':self.lighthouse,'visual_snapshots':self.visual_snapshots,'consolidated_findings':self.consolidated_findings,'logs':self.log})
    def save(self): atomic_json(self.path/'results.json',self.result())

def file_digest(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()
