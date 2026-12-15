"""Constrained compatibility for ordinary page-generated JSON/form POST reads.

This infers read intent; endpoint names cannot prove server implementation.
Unknown calls, write instructions, uploads and third-party callers remain blocked.
"""
import json,re,urllib.parse

WRITE_WORDS=re.compile(r'delete|destroy|remove|create|update|insert|upsert|save|submit|upload|purchase|checkout|payment|transfer|approve|reject|publish|invite|unsubscribe|logout|signout|export|download|execute|generate|reset|activate|deactivate',re.I)
READ_PREFIX=re.compile(r'^(?:get|fetch|list|read|search|filter|count)(?:[a-z0-9_-]+)$',re.I)
READ_NOUNS={'dashboard','overview','summary','stats','statistics','analytics','metrics','counts'}
READ_ACTIONS={'get','read','list','search','filter','fetch','query','count','view','summary','overview','dashboard','select'}
COMMAND_KEYS={'action','actionname','actiontype','operation','operationname','operationtype','op','command','cmd','method','httpmethod','intent','task','event'}

def page_read_post(url,root,page_url,content_type,post_data,trusted_api_origins=()):
    try:
        target=urllib.parse.urlsplit(url);base=urllib.parse.urlsplit(root);caller=urllib.parse.urlsplit(page_url)
        def host(p):return (p.hostname or '').lower().removeprefix('www.')
        if (caller.scheme,caller.hostname,caller.port or (443 if caller.scheme=='https' else 80))!=(base.scheme,base.hostname,base.port or (443 if base.scheme=='https' else 80)):
            return False,'request did not originate in a target-site page'
        api_origin=(target.scheme,(target.hostname or '').lower(),target.port or (443 if target.scheme=='https' else 80))
        if not host(base) or not (host(target)==host(base) or host(target).endswith('.'+host(base)) or api_origin in trusted_api_origins):
            return False,'unverified external API host'
        if target.scheme!=base.scheme:return False,'API protocol differs from the target page'
        path=urllib.parse.unquote(target.path)
        if WRITE_WORDS.search(path):return False,'write or transactional operation in the API path'
        parts=[p for p in path.rstrip('/').split('/') if p]
        leaf=parts[-1] if parts else ''
        if not (READ_PREFIX.fullmatch(leaf) or leaf.lower() in READ_NOUNS or leaf.lower() in {'get','fetch','list','read','search','filter','count'}):
            return False,'API name does not clearly indicate a data read'
        raw=post_data or ''
        if len(raw.encode('utf-8'))>65536:return False,'request body exceeds the page-read limit'
        kind=content_type.split(';')[0].strip().lower()
        if kind=='application/json' or kind.endswith('+json'):
            data=json.loads(raw) if raw.strip() else {}
        elif kind=='application/x-www-form-urlencoded':data=urllib.parse.parse_qs(raw,keep_blank_values=True,max_num_fields=200)
        elif not raw and not kind:data={}
        else:return False,'uploads or unsupported request-body type'
        nodes=0
        def safe(value,depth=0):
            nonlocal nodes
            nodes+=1
            if depth>8 or nodes>1000:return False
            if isinstance(value,dict):
                for key,item in value.items():
                    name=re.sub(r'[^a-z]','',str(key).lower())
                    if name in ('sql','statement','script','commandtext','where','function','out','merge'):return False
                    if WRITE_WORDS.search(str(key)):return False
                    if name in COMMAND_KEYS:
                        values=item if isinstance(item,list) else [item]
                        if not values or any(not isinstance(v,str) or v.lower().strip() not in READ_ACTIONS for v in values):return False
                    if not safe(item,depth+1):return False
            elif isinstance(value,list):return all(safe(v,depth+1) for v in value)
            elif isinstance(value,str):
                if value.lstrip().startswith(('{','[')):
                    try:return safe(json.loads(value),depth+1)
                    except (ValueError,TypeError):return False
                if re.match(r'^\s*(?:mutation\b|(?:SELECT|INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|TRUNCATE|EXEC)\s)',value,re.I):return False
            return True
        if not isinstance(data,(dict,list)) or not safe(data):return False,'request body contains write instructions or cannot be classified safely'
        query=urllib.parse.parse_qs(target.query,keep_blank_values=True,max_num_fields=200)
        if query and not safe(query):return False,'URL query contains an unverified operation'
        return True,'ordinary target-page POST read inferred from endpoint and request body; server semantics are not proven'
    except (ValueError,TypeError,UnicodeError,RecursionError):return False,'request body could not be classified as a page read'
