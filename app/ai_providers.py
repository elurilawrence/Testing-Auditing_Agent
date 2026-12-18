"""Hosted inference: fixed HTTPS endpoints, no SDK, redirects, tools or paid router."""
from __future__ import annotations
import json, re, urllib.request, urllib.error

MODELS = {
    'groq': ('openai/gpt-oss-120b', 'openai/gpt-oss-20b'),
    'openrouter': ('openrouter/free',),
    'gemini': ('gemini-3.5-flash-lite', 'gemini-3.1-flash-lite'),
    'cloudflare': ('@cf/meta/llama-3.1-8b-instruct',),
}
NAMES = {'groq':'GroqCloud', 'openrouter':'OpenRouter', 'gemini':'Google Gemini', 'cloudflare':'Cloudflare Workers AI'}
KEYS = {'groq':'GROQ_API_KEY', 'openrouter':'OPENROUTER_API_KEY', 'gemini':'GEMINI_API_KEY', 'cloudflare':'CLOUDFLARE_API_TOKEN'}

class ProviderError(Exception):
    """Only sanitized error codes, never server bodies or authentication details."""

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def post_json(url, headers, payload, timeout=18):
    request = urllib.request.Request(url, data=json.dumps(payload).encode('utf-8'), headers={'Content-Type':'application/json', **headers}, method='POST')
    # Avoid ambient proxy configuration and never follow cross-host redirects with credentials.
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    try:
        with opener.open(request, timeout=timeout) as response:
            raw = response.read(1024*1024+1)
            if len(raw)>1024*1024: raise ProviderError('response too large')
            return json.loads(raw)
    except urllib.error.HTTPError as exc:
        code=exc.code; exc.close()
        raise ProviderError(f'HTTP {code}') from None
    except (OSError, ValueError) as exc:
        raise ProviderError('network or response error') from None

def complete(provider, model, key, account_id, system, evidence, transport=None):
    if provider not in MODELS or model not in MODELS[provider]: raise ProviderError('model not allowlisted')
    if not key or any(c.isspace() for c in key): raise ProviderError('missing or invalid key')
    send=transport or post_json
    messages=[{'role':'system','content':system},{'role':'user','content':evidence}]
    headers={'Authorization':'Bearer '+key}
    if provider=='gemini':
        url=f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent'
        headers={'x-goog-api-key':key}
        body={'systemInstruction':{'parts':[{'text':system}]},'contents':[{'role':'user','parts':[{'text':evidence}]}], 'generationConfig':{'temperature':0,'maxOutputTokens':2048,'responseMimeType':'application/json'}}
        # Gemini 3.x uses thinkingLevel rather than thinkingBudget.
        body['generationConfig']['thinkingConfig']={'thinkingLevel':'minimal'}
    else:
        body={'model':model,'messages':messages,'temperature':0,'max_tokens':1200,'stream':False}
        if provider=='groq':
            url='https://api.groq.com/openai/v1/chat/completions'
            body.pop('max_tokens');body.update(max_completion_tokens=1600,reasoning_effort='low',response_format={'type':'json_object'})
        elif provider=='openrouter':
            url='https://openrouter.ai/api/v1/chat/completions'
            # The router itself is zero-priced. No paid fallback model is supplied.
            body['provider']={'max_price':{'prompt':0,'completion':0},'data_collection':'deny'}
        else:
            if not re.fullmatch(r'[0-9a-fA-F]{32}',account_id or ''):raise ProviderError('invalid account ID')
            url=f'https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/v1/chat/completions'
            body['response_format']={'type':'json_object'}
    answer=send(url,headers,body)
    try:
        if provider=='gemini':
            return '\n'.join(p['text'] for p in answer['candidates'][0]['content']['parts'] if not p.get('thought') and isinstance(p.get('text'),str))
        return answer['choices'][0]['message']['content']
    except (KeyError,IndexError,TypeError,AttributeError):raise ProviderError('unreadable completion') from None
