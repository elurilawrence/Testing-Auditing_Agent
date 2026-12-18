"""Optional cloud QA advisory. Only fixed-vocabulary, anonymized signals leave the machine."""
from __future__ import annotations
from collections import Counter
from pathlib import Path
import json, os, re
from ai_providers import MODELS, NAMES, KEYS, ProviderError, complete
from model import atomic_json

ROOT=Path(__file__).resolve().parent.parent
ORDER=('groq','openrouter','gemini','cloudflare')
SETTINGS={'AUDITPILOT_AI_ENABLED','AUDITPILOT_AI_MODE','AUDITPILOT_AI_PRIMARY','AUDITPILOT_AI_FALLBACK','AUDITPILOT_AI_MAX_REQUESTS','AUDITPILOT_AI_FREE_ONLY','CLOUDFLARE_ACCOUNT_ID'} | set(KEYS.values()) | {p.upper()+suffix for p in ORDER for suffix in ('_MODEL','_FREE_ACCOUNT_CONFIRMED','_ENABLED')}

def read_config(path=None, environ=None):
    """Read just known variables from the local .env. No shell evaluation or global env mutation."""
    values={}
    path=Path(path) if path is not None else ROOT/'.env'
    try:
        if path.stat().st_size<=65536:
            for line in path.read_text(encoding='utf-8-sig').splitlines():
                name,sep,value=line.strip().partition('=')
                if sep and name.strip() in SETTINGS:
                    value=value.strip()
                    if len(value)>=2 and value[0]==value[-1] and value[0] in ('"',"'"):value=value[1:-1]
                    values[name.strip()]=value
    except (OSError,UnicodeError):pass
    source=os.environ if environ is None else environ
    values.update({k:source[k] for k in SETTINGS if k in source})
    return values

def flag(c,key,default=False):return str(c.get(key,'true' if default else 'false')).lower() in ('1','true','yes','on')
def budget(c):
    try:return max(0,min(50,int(c.get('AUDITPILOT_AI_MAX_REQUESTS','50'))))
    except (TypeError,ValueError):return 0

def provider_state(c,p):
    model=c.get(p.upper()+'_MODEL') or MODELS[p][0]
    status='Ready to try'
    if not flag(c,p.upper()+'_ENABLED',True):status='Disabled'
    elif model not in MODELS[p]:status='Model not allowlisted'
    elif not c.get(KEYS[p]) or any(ch.isspace() for ch in c[KEYS[p]]):status='Key missing or invalid'
    elif p=='cloudflare' and not re.fullmatch(r'[0-9a-fA-F]{32}',c.get('CLOUDFLARE_ACCOUNT_ID','')):status='Account ID missing or invalid'
    elif not flag(c,p.upper()+'_FREE_ACCOUNT_CONFIRMED'):status='Confirm free account in .env'
    return {'name':NAMES[p], 'model':model if model in MODELS[p] else 'Not allowlisted','status':status}

def public_status(c=None):
    c=read_config() if c is None else c
    enabled=flag(c,'AUDITPILOT_AI_ENABLED') and flag(c,'AUDITPILOT_AI_FREE_ONLY',True) and c.get('AUDITPILOT_AI_MODE','cloud')=='cloud'
    primary=c.get('AUDITPILOT_AI_PRIMARY','groq')
    return {'enabled':enabled,'primary':NAMES.get(primary,'Invalid primary'),'fallback':flag(c,'AUDITPILOT_AI_FALLBACK',True),'max_requests':budget(c),'providers':[provider_state(c,p) for p in ORDER]}

# All transmitted strings below come from fixed constants, not project data.
AREAS={'browser':'browser','api':'api','authentication':'authentication','login':'authentication','security':'security','performance':'performance','accessibility':'accessibility','database':'database','functional':'functional','ui':'ui','layout':'ui','dependencies':'dependencies','document':'document','navigation':'navigation','report':'report'}
SIGNALS={'timeout':r'\btimeout\b|timed out','http_401':r'\b401\b','http_403':r'\b403\b','http_404':r'\b404\b','http_429':r'\b429\b','http_5xx':r'\b5\d\d\b','validation':r'validat','network':r'network|connection','javascript':r'javascript|typeerror|referenceerror','missing':r'missing|not found','overflow':r'overflow|clipp','permission':r'permission|unauthori','contrast':r'contrast','slow':r'\bslow\b|latency'}
STATUSES=('Passed','Failed','Needs Review','Blocked','Skipped')
def safe_context(run):
    counts=Counter(); observations=[]; known={}
    for i,c in enumerate(run.checks):
        category=str(c.get('category','')).lower()
        area=next((v for k,v in AREAS.items() if category.startswith(k)),'other')
        status=c.get('status')
        if status not in STATUSES:continue
        counts[(area,status)]+=1
        if status not in ('Failed','Needs Review','Blocked') or len(observations)>=35:continue
        # Classify locally; never transmit the original title, module, path, URL or actual text.
        local=str(c.get('title',''))[:500]+' '+str(c.get('actual',''))[:2000]
        alias=f'E{len(observations)+1:03d}'
        observations.append({'id':alias,'area':area,'status':status,'signals':[k for k,p in SIGNALS.items() if re.search(p,local,re.I)]})
        known[alias]=str(c.get('id',''))
    return {'counts':[{'area':a,'status':s,'count':n} for (a,s),n in sorted(counts.items())], 'observations':observations},known

PROMPT=('You are a QA triage assistant. Input is anonymized observation categories and signals only, not raw evidence. '
        'Return a JSON object with modules (array of generic area names), suggested_scenarios (array of objects: title, evidence_ids, limitation), '
        'possible_causes (array of objects: evidence_ids, explanation). Use observation IDs exactly as provided. '
        'All suggestions are hypotheses, never test verdicts. No code, commands, URLs, credentials, personal data or specific business rules. '
        'Do not invent details; say what needs manual verification. Keep each explanation short.')

def validated_analysis(text,known):
    from intelligence import parse_analysis
    result=parse_analysis(text)
    clean={'modules':[],'suggested_scenarios':[],'possible_causes':[]}
    for item in result['modules'][:15]:
        if isinstance(item,str) and item.lower() in set(AREAS.values())|{'other'}:clean['modules'].append(item.lower())
    for section,fields in [('suggested_scenarios',('title','limitation')),('possible_causes',('explanation',))]:
        for item in result[section][:12]:
            if not isinstance(item,dict) or not isinstance(item.get('evidence_ids'),list):continue
            ids=list(dict.fromkeys(known[x] for x in item['evidence_ids'] if isinstance(x,str) and x in known and re.fullmatch(r'TC-\d+',known[x])))[:8]
            if not ids:continue
            row={'evidence_ids':ids}
            for field in fields:
                value=item.get(field)
                if isinstance(value,str):row[field]=value[:400]
            if not all(row.get(f) for f in fields):continue
            clean[section].append(row)
    if not clean['suggested_scenarios'] and not clean['possible_causes']:raise ValueError('no evidence-linked suggestions')
    from model import redact
    return redact(clean)

def cloud_analysis(run,c=None,completion=None):
    c=read_config() if c is None else c
    if run.cancel.is_set() or run.config.get('offline'):return
    status=public_status(c)
    if not status['enabled']:return
    primary=c.get('AUDITPILOT_AI_PRIMARY','groq')
    order=[primary]+([p for p in ORDER if p!=primary] if status['fallback'] else []) if primary in ORDER else []
    context,known=safe_context(run)
    attempts=[];limit=budget(c);call=completion or complete
    if not known:
        run.progress('Cloud AI','No failed, review or blocked observations to analyze; no AI request made.',85);return
    for p in order:
        if run.cancel.is_set():return
        if len(attempts)>=limit:break
        state=provider_state(c,p)
        if state['status']!='Ready to try':continue
        model=state['model']
        run.progress('Cloud AI',f'Analyzing anonymized testing signals with {NAMES[p]}.',85)
        attempts.append({'provider':p,'model':model,'status':'Attempted'})
        try:
            text=call(p,model,c[KEYS[p]],c.get('CLOUDFLARE_ACCOUNT_ID',''),PROMPT,json.dumps(context,separators=(',',':')))
            if run.cancel.is_set():return
            result=validated_analysis(text,known)
            attempts[-1]['status']='Success'
            atomic_json(run.path/'ai-analysis.json',{**result,'provider':p,'model':model,'advisory_only':True,'attempts':attempts})
            run.tool_versions['Cloud AI provider']=NAMES[p]+' / '+model
            run.progress('Cloud AI',f'Advisory saved using {NAMES[p]}. Test verdicts are unchanged.',86)
            atomic_json(run.path/'ai-usage.json',{'requests':len(attempts),'limit':limit,'attempts':attempts})
            return
        except ProviderError as exc:
            # Only our own controlled HTTP/error labels can appear in the persisted usage record.
            reason=str(exc);attempts[-1]['status']=reason if re.fullmatch(r'HTTP \d{3}',reason) else 'Provider unavailable'
        except Exception:attempts[-1]['status']='No valid evidence-linked response'
    atomic_json(run.path/'ai-usage.json',{'requests':len(attempts),'limit':limit,'attempts':attempts})
    run.progress('Cloud AI','Optional AI unavailable or not configured; deterministic tests and PDF reporting continue.',86)

if __name__=='__main__':
    print(json.dumps(public_status(),indent=2))
