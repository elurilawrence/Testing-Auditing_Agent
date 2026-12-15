"""Every browser request is checked, including redirects, popups and fetches."""
import re, urllib.parse
from page_reads import page_read_post

MUTATION = re.compile(r'(?:^|[/_?&=#-])(delete|remove|destroy|logout|signout|unsubscribe|checkout|purchase|payment|pay|send|resend|invite|approve|reject|publish|transfer|reset|update|create|save|submit|upload|book|cancel|activate|deactivate|export|download)(?:$|[/_?&=#.-])',re.I)
READ_POST = re.compile(r'(?:get|list|search|filter|fetch|query|count|summary|report|overview|dashboard|analytics)',re.I)
READ_CUES = re.compile(r'^(search|filter|apply|next|previous|prev|sort|clear filters|reset filters|view|details|close|menu|open menu|expand|collapse)(\b|$)',re.I)
AUTH_PATH=re.compile(r'login|log-in|signin|sign-in|oauth|authenticate|authentication|session|token|otp|verify-code|verifyotp|request-code|send-code',re.I)
HARD_MUTATION=re.compile(r'(?:^|[/_?&=#-])(delete|remove|destroy|pay|payment|purchase|transfer|book|publish|approve|reject|checkout|upload)(?:$|[/_?&=#.-])',re.I)

def origin(url):
    p=urllib.parse.urlsplit(url)
    port=p.port or (443 if p.scheme=='https' else 80)
    return (p.scheme.lower(),(p.hostname or '').lower(),port)

def validate_url(url):
    p=urllib.parse.urlsplit(url)
    if p.scheme not in ('http','https') or not p.hostname:raise ValueError('Enter an http:// or https:// URL, including localhost if needed.')
    if p.username or p.password:raise ValueError('Enter credentials only in the secure login prompt, not inside a URL.')
    if len(url)>4096:raise ValueError('URL is too long.')
    return url

def navigation_allowed(url, root):
    try:return origin(url)==origin(root) and not MUTATION.search(urllib.parse.unquote(url))
    except Exception:return False

def request_policy(method,url,resource_type,root,auth=False,auth_endpoint=False,*,page_url='',content_type='',post_data=None,trusted_api_origins=()):
    method=method.upper()
    if url.startswith(('data:','blob:','about:')):return True,'browser-local resource'
    if not url.startswith(('http:','https:','ws:','wss:')):return False,'unsupported protocol'
    path=urllib.parse.unquote(urllib.parse.urlsplit(url).path)
    decoded=urllib.parse.unquote(url)
    if HARD_MUTATION.search(decoded):return False,'potential destructive or transactional endpoint blocked'
    if method in ('PUT','PATCH','DELETE'):return False,'state-changing method blocked'
    if auth and method=='POST' and (AUTH_PATH.search(path) or auth_endpoint):
        return True,'user-assisted authentication endpoint'
    if auth and method in ('GET','HEAD','OPTIONS') and AUTH_PATH.search(path):
        return True,'authentication navigation or resource'
    if method=='POST':
        if resource_type in ('fetch','xhr') and page_url:
            return page_read_post(url,root,page_url,content_type,post_data,trusted_api_origins)
        return False,'POST without a classified target-page read or interactive login is blocked'
    if resource_type=='document':return navigation_allowed(url,root),'navigation scope and side-effect policy'
    if method in ('GET','HEAD','OPTIONS'):
        if MUTATION.search(decoded):return False,'potential side-effect URL blocked'
        return True,'normal resource request'
    return False,'unknown request semantics'

def safe_control(text):return bool(READ_CUES.search(text.strip())) and not bool(MUTATION.search('/'+text.replace(' ','/')))
