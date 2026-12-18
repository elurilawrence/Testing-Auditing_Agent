"""Read-only inventory for the existing bounded navigation queue."""
import asyncio
import logging
from collections import Counter
from scenario_planner import propose
from model import atomic_json, redact, safe_url

# Do not return text, selectors, field values or HTML to the report.
STRUCTURE = r"""() => {
 const features = new Set();
 const counts = {};
 const groups = {
   forms:'form,[role=form]', tables:'table,[role=table],[role=grid]',
   buttons:'button,[role=button],input[type=submit],input[type=button]',
   fields:'input:not([type=hidden],[type=submit],[type=button]),textarea,select,[contenteditable=true]',
   menus:'nav,[role=menu],[role=menubar],[aria-haspopup=menu]',
   submenus:'nav ul ul,[role=menu] [role=menu],[role=menuitem][aria-haspopup]',
   tabs:'[role=tab]', links:'a[href],[role=link]', dialogs:'dialog,[role=dialog]'
 };
 let truncated=false;
 for(const [kind,selector] of Object.entries(groups)){
   counts[kind]=0;
   const nodes=document.querySelectorAll(selector);
   if(nodes.length>500) truncated=true;
   for(let i=0;i<Math.min(nodes.length,500);i++){
     const e=nodes[i];
     if(!e.getClientRects().length || getComputedStyle(e).visibility==='hidden') continue;
     counts[kind]++;
     if(kind==='fields'){
       if(e.required || e.getAttribute('aria-required')==='true') features.add('required');
       if(e.matches('[min],[max],[maxlength],[minlength]')) features.add('boundary');
       if(e.matches('[pattern],[min],[max],[maxlength],[minlength],input[type=email],input[type=url],input[type=number]')) features.add('negative');
       if(e.type==='file') features.add('upload');
       if(e.type==='search' || e.matches('[role=searchbox]')) features.add('search');
     }
     if(kind==='tables' && e.querySelector('[aria-sort],th button')) features.add('sort');
     if(e.hasAttribute('download')) features.add('download');
     if(['buttons','links','fields','menus'].includes(kind)){
       const label=(e.getAttribute('aria-label')||e.getAttribute('placeholder')||e.title||
                   (kind==='buttons'||kind==='links'?e.innerText:'')||'').trim().slice(0,80);
       const cues={search:/^search\b/i,filter:/^filter\b/i,sort:/^sort\b/i,
         pagination:/^(next page|previous page|pagination|page \d+)\b/i,
         download:/^(download|export)\b/i,upload:/^upload\b/i,
         create:/^(create|add|new)\b/i,update:/^(edit|update)\b/i,delete:/^(remove|delete)\b/i};
       for(const [key,pattern] of Object.entries(cues)) if(pattern.test(label)) features.add(key);
     }
   }
 }
 return {counts,truncated,features:[...features]};
}"""


class ApplicationMap:
    def __init__(self):
        self.entry_id = None
        self.entry_login = False
        self.plans = {}
        self.edges = set()
        self.snapshots = {}
        self.login = set()
        self.repeated = 0
        self.failures = 0
        self.truncated = False

    def connect(self, source, target, kind):
        if not target:
            return
        edge = (source, target, kind)
        if edge in self.edges:
            self.repeated += 1
        elif len(self.edges) < 10000:
            self.edges.add(edge)
        else:
            self.truncated = True

    async def observe(self, page, key):
        try:
            data = await asyncio.wait_for(page.evaluate(STRUCTURE), timeout=2)
            if isinstance(data,dict) and 'counts' in data:
                self.snapshots.setdefault(key,[]).append(data)
                self.plans.setdefault(key,set()).update(propose(data.get('features',[]),data['counts']))
        except Exception:
            self.failures += 1

    def export(self, explorer):
        run = explorer.run
        nodes = []
        for task in explorer.tasks.values():
            samples = self.snapshots.get(task.key,[])
            changes = {}
            if len(samples)>1:
                first = samples[0]['counts']
                changes = {k:v-first[k] for k,v in samples[-1]['counts'].items() if v!=first[k]}
            nodes.append(dict(id=task.key, planned_types=sorted(self.plans.get(task.key,())), name=task.label, kind=task.kind,
                              url=safe_url(task.final_url or task.url).split('#',1)[0], status=task.state,
                              login_prompt_observed=task.key in self.login,
                              snapshots=len(samples), visible_counts=samples[-1]['counts'] if samples else None,
                              count_changes=changes, truncated=any(s['truncated'] for s in samples)))
        stats = dict(modules=len(nodes),edges=len(self.edges),repeated_edges=self.repeated,
                     duplicate_states=sum(n['status']=='Duplicate' for n in nodes),
                     login_prompts=len(self.login),changed_modules=sum(bool(n['count_changes']) for n in nodes),
                     snapshot_errors=self.failures,edge_limit_reached=self.truncated,
                     statuses=dict(Counter(n['status'] for n in nodes)))
        run.discovery['application_map']=stats
        try:
            atomic_json(run.path/'application-map.json',redact(dict(schema=1,run_id=run.id,
                        entry_id=self.entry_id, entry_login_observed=self.entry_login,
                        session_login_observed=bool(getattr(explorer.audit,'auth_urls',())),
                        summary=stats,nodes=nodes,edges=[{'from':a,'to':b,'kind':k}
                        for a,b,k in sorted(self.edges)])))
        except OSError as exc:
            stats['export_error']=type(exc).__name__
            logging.getLogger(__name__).warning('Application map export failed (%s)',type(exc).__name__)

