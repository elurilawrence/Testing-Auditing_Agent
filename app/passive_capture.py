"""Bounded, sanitized header-only HAR for offline passive analysis. No request replay."""
from __future__ import annotations
import datetime as dt,json,threading
from model import safe_url
from policy import origin

HEADERS={'content-type','content-security-policy','content-security-policy-report-only','strict-transport-security',
'x-frame-options','x-content-type-options','referrer-policy','permissions-policy','cache-control','pragma','expires',
'access-control-allow-origin','access-control-allow-credentials','access-control-allow-methods','access-control-allow-headers',
'access-control-expose-headers','cross-origin-opener-policy','cross-origin-embedder-policy','cross-origin-resource-policy',
'server','x-powered-by'}

class PassiveCapture:
    def __init__(self,target,maximum=300,max_bytes=1024*1024):
        self.target=target;self.maximum=maximum;self.max_bytes=max_bytes;self.entries=[];self.bytes=0;self.limited=False;self.lock=threading.Lock()
    def observe(self,url,method,status,headers,kind):
        try:
            if origin(url)!=origin(self.target) or kind not in ('document','fetch','xhr','script','stylesheet'):return
            clean=[]
            for name,value in headers.items():
                name=str(name).lower()
                if name not in HEADERS:continue
                value=str(value).replace('\r',' ').replace('\n',' ')[:2048]
                # CSP nonces and report URLs may contain per-session values.
                import re
                value=re.sub(r"(?i)nonce-[^\s;'\"]+",'nonce-REDACTED',value)
                value=re.sub(r'https?://[^\s;\"\']+',lambda m:safe_url(m.group()),value)
                value=re.sub(r'([?&][^=\s&;]+)=([^&\s;]*)',r'\1=REDACTED',value)
                clean.append({'name':name,'value':value})
            # Cookies, Authorization, request/response bodies, Location and custom headers are excluded.
            entry={'startedDateTime':dt.datetime.now(dt.timezone.utc).isoformat(),'time':0,
                'request':{'method':str(method),'url':safe_url(url),'httpVersion':'HTTP/1.1','headers':[],
                           'queryString':[],'cookies':[],'headersSize':-1,'bodySize':0},
                'response':{'status':int(status),'statusText':'','httpVersion':'HTTP/1.1','headers':clean,'cookies':[],
                            'content':{'size':0,'mimeType':next((x['value'].split(';')[0] for x in clean if x['name']=='content-type'),'application/octet-stream'),'text':''},
                            'redirectURL':'','headersSize':-1,'bodySize':0},'cache':{},'timings':{'send':0,'wait':0,'receive':0}}
            size=len(json.dumps(entry).encode())
            with self.lock:
                if len(self.entries)>=self.maximum or self.bytes+size>self.max_bytes:self.limited=True;return
                self.entries.append(entry);self.bytes+=size
        except (TypeError,ValueError):return
    def har(self):
        with self.lock:return {'log':{'version':'1.2','creator':{'name':'AuditPilot header-only capture','version':'1.9.3'},'entries':list(self.entries)}}
