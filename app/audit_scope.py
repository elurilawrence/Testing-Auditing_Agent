"""Explicit target scope, owner-declared test environment and bounded read transport."""
from __future__ import annotations
import datetime as dt,secrets,time,urllib.parse
from policy import origin,validate_url,request_policy

CAPABILITIES={'generated-read-api','bounded-load','discovery','nuclei-read-checks','document-crud','functional-controls','functional-download','functional-upload'}

def validate_attestation(document,target,enabled):
    if not enabled:raise ValueError('Active checks were not authorized for an isolated test environment.')
    if not isinstance(document,dict) or document.get('schema')!=1 or document.get('environment')!='isolated-testing':raise ValueError('Target did not declare an isolated test environment.')
    if origin(document.get('origin',''))!=origin(target):raise ValueError('Test-environment declaration belongs to a different origin.')
    expiry=dt.datetime.fromisoformat(str(document.get('expires','')).replace('Z','+00:00'))
    now=dt.datetime.now(dt.timezone.utc)
    if expiry.tzinfo is None or not now<expiry<=now+dt.timedelta(hours=24):raise ValueError('Test-environment declaration must expire within the next 24 hours.')
    allowed=document.get('allow',[])
    if not isinstance(allowed,list) or not all(isinstance(x,str) for x in allowed):raise ValueError('Invalid target capability declaration.')
    crud_paths=document.get('crud_paths',[])
    if not isinstance(crud_paths,list) or len(crud_paths)>20 or any(not isinstance(p,str) or not __import__('re').fullmatch(r'/[A-Za-z0-9_-]+(?:/[A-Za-z0-9_-]+)+',p) or any(x in p.split('/') for x in ('.','..')) for p in crud_paths):raise ValueError('CRUD requires exact disposable collection paths, never the site root.')
    functional_paths=document.get('functional_paths',[])
    if not isinstance(functional_paths,list) or len(functional_paths)>50 or any(not isinstance(p,str) or not __import__('re').fullmatch(r'/[A-Za-z0-9_-]+(?:/[A-Za-z0-9_.-]+)*',p) or any(x in ('.','..') for x in p.split('/')) for p in functional_paths):raise ValueError('Functional transfers require exact endpoint paths.')
    return {'functional_paths':functional_paths,'crud_paths':crud_paths,'origin':urllib.parse.urlunsplit((*urllib.parse.urlsplit(target)[:2],'','','')),'expires':expiry.isoformat(),'allow':sorted(CAPABILITIES.intersection(allowed)),'evidence':'Target-hosted owner declaration plus user authorization; actual infrastructure isolation is not independently proven.'}

def permits(permission,target,capability):
    try:return capability in permission['allow'] and origin(permission['origin'])==origin(target) and dt.datetime.now(dt.timezone.utc)<dt.datetime.fromisoformat(permission['expires'])
    except (KeyError,TypeError,ValueError):return False

def allowed_read(method,url,target):
    try:
        validate_url(url)
        return method.upper() in ('GET','HEAD') and origin(url)==origin(target) and len(url)<4096 and request_policy(method,url,'fetch',target)[0]
    except Exception:return False

class ScopedSession:
    """Requests Session wrapper; redirects, generated writes and scope escapes cannot pass."""
    def __init__(self,target,permission,capability,maximum=24,rps=2,auth=None):
        import requests
        self.target=target;self.permission=permission;self.capability=capability;self.maximum=maximum;self.rps=rps;self.sent=0;self.last=0
        self.session=requests.Session();self.session.trust_env=False;self.authorization=(auth or {}).get('authorization','')
        if auth:
            value=auth.get('authorization','')
            if value:self.session.headers['Authorization']=value
            for c in auth.get('cookies',[]):
                if c.get('domain','').lstrip('.') in {urllib.parse.urlsplit(target).hostname}:
                    self.session.cookies.set(c['name'],c['value'],domain=c['domain'],path=c.get('path','/'),secure=bool(c.get('secure')))
    def request(self,method,url,**kwargs):
        if not permits(self.permission,self.target,self.capability):raise ValueError('Test-environment permission is missing or expired.')
        if not allowed_read(method,url,self.target):raise ValueError('Generated request escaped same-origin read-only policy.')
        if self.sent>=self.maximum:raise ValueError('Request budget exhausted.')
        if kwargs.get('data') or kwargs.get('json'):raise ValueError('Generated request bodies are disabled.')
        headers=kwargs.get('headers') or {}
        for name in list(headers):
            if name.lower() in ('host','cookie','authorization','proxy-authorization'):headers.pop(name,None)
        # This wrapper, never generated schema headers, owns the login context.
        if self.authorization:headers['Authorization']=self.authorization
        kwargs.pop('auth',None)
        kwargs.update(headers=headers,allow_redirects=False,timeout=4,verify=True,stream=True)
        time.sleep(max(0,1/self.rps-(time.monotonic()-self.last)))
        self.sent+=1;self.last=time.monotonic();started=time.monotonic();response=self.session.request(method,url,**kwargs)
        limit=2*1024*1024;body=b''
        for chunk in response.iter_content(65536):
            body+=chunk
            if len(body)>limit:response.close();raise ValueError('Response exceeded 2 MB read budget.')
        response._content=body;response._content_consumed=True;response.audit_elapsed_ms=(time.monotonic()-started)*1000;response.close();return response
    @property
    def adapters(self):return self.session.adapters
    @property
    def cookies(self):return self.session.cookies
    @property
    def headers(self):return self.session.headers
    @headers.setter
    def headers(self,value):self.session.headers=value
    @property
    def auth(self):return self.session.auth
    @auth.setter
    def auth(self,value):self.session.auth=value
    def prepare_request(self,*args,**kwargs):return self.session.prepare_request(*args,**kwargs)
    def get(self,url,**kwargs):return self.request('GET',url,**kwargs)
    def close(self):self.session.close()
