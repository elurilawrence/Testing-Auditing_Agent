import json, sys, threading
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'app'))
from ai_manager import read_config, public_status, safe_context, cloud_analysis, validated_analysis, ORDER, KEYS
from ai_providers import complete, ProviderError, MODELS, NoRedirect

VALID=json.dumps({'modules':['api'],'suggested_scenarios':[{'title':'Check response status','evidence_ids':['E001','E999'],'limitation':'Manual verification required'}],'possible_causes':[{'evidence_ids':['E001'],'explanation':'Possible upstream failure'}]})
def cfg():
    c={'AUDITPILOT_AI_ENABLED':'true','AUDITPILOT_AI_FREE_ONLY':'true','CLOUDFLARE_ACCOUNT_ID':'a'*32}
    for p in ORDER:c.update({KEYS[p]:'test-secret-'+p,p.upper()+'_FREE_ACCOUNT_CONFIRMED':'true'})
    return c

def run(tmp):
    return SimpleNamespace(path=tmp,checks=[{'id':'TC-00001','category':'API private-company','status':'Failed','title':'Customer abc@example.com','actual':'HTTP 500 at https://internal.example/secret?token=hidden-secret; password=secret123; source code: private_function()'}],config={},cancel=threading.Event(),tool_versions={},progress=lambda *args:None,documents=[{'text':'PRIVATE SOURCE'}])

@pytest.mark.parametrize('provider',ORDER)
def test_provider_contract(provider):
    def mock(url,headers,body):
        assert url.startswith('https://') and 'test-key' not in url
        assert 'test-key' in str(headers) and 'test-key' not in json.dumps(body)
        assert 'tools' not in body and 'model' not in body or body.get('model')==MODELS[provider][0]
        if provider=='gemini':
            assert headers['x-goog-api-key']=='test-key' and ':generateContent' in url
            return {'candidates':[{'content':{'parts':[{'text':VALID}]}}]}
        if provider=='openrouter':assert body['model']=='openrouter/free' and body['provider']['max_price']=={'prompt':0,'completion':0}
        return {'choices':[{'message':{'content':VALID}}]}
    assert complete(provider,MODELS[provider][0],'test-key','a'*32,'system','evidence',mock)==VALID

@pytest.mark.parametrize('provider',ORDER)
def test_disallow_non_allowlisted_model(provider):
    with pytest.raises(ProviderError):complete(provider,'paid-model','test-key','a'*32,'system','evidence',lambda *a:pytest.fail('network must not run'))

def test_privacy_and_evidence_alias(tmp_path):
    data,known=safe_context(run(tmp_path));text=json.dumps(data)
    for value in ('abc@example.com','private-company','internal.example','hidden-secret','secret123','private_function','PRIVATE SOURCE','TC-00001'):assert value not in text
    assert 'http_5xx' in text and known=={'E001':'TC-00001'}
    result=validated_analysis(VALID,known)
    assert result['suggested_scenarios'][0]['evidence_ids']==['TC-00001']

def test_full_fallback_chain_and_no_verdict_changes(tmp_path):
    r=run(tmp_path);original=json.dumps(r.checks);calls=[]
    def fake(p,*args):
        calls.append(p)
        if p!='cloudflare':raise ProviderError('HTTP 429')
        return VALID
    cloud_analysis(r,cfg(),fake)
    assert calls==list(ORDER) and json.dumps(r.checks)==original
    result=json.loads((tmp_path/'ai-analysis.json').read_text());assert result['provider']=='cloudflare' and result['advisory_only']
    assert json.loads((tmp_path/'ai-usage.json').read_text())['requests']==4

def test_budget_and_no_paid_fallback(tmp_path):
    c=cfg();c['AUDITPILOT_AI_MAX_REQUESTS']='2';calls=[]
    def bad(p,*a):calls.append(p);raise ProviderError('HTTP 402')
    cloud_analysis(run(tmp_path),c,bad)
    assert calls==['groq','openrouter'] and not (tmp_path/'ai-analysis.json').exists()
    assert json.loads((tmp_path/'ai-usage.json').read_text())['requests']==2

@pytest.mark.parametrize('case',['offline','cancel','disabled','unconfirmed','zero','free_only_false'])
def test_no_requests_when_not_allowed(tmp_path,case):
    c=cfg();r=run(tmp_path)
    if case=='offline':r.config['offline']=True
    elif case=='cancel':r.cancel.set()
    elif case=='disabled':c['AUDITPILOT_AI_ENABLED']='false'
    elif case=='unconfirmed':
        for p in ORDER:c[p.upper()+'_FREE_ACCOUNT_CONFIRMED']='false'
    elif case=='zero':c['AUDITPILOT_AI_MAX_REQUESTS']='0'
    else:c['AUDITPILOT_AI_FREE_ONLY']='false'
    cloud_analysis(r,c,lambda *a:pytest.fail('must not contact provider'))

def test_fallback_disabled_and_invalid_response(tmp_path):
    c=cfg();c['AUDITPILOT_AI_FALLBACK']='false';calls=[]
    def bad(p,*a):calls.append(p);return '{"possible_causes":[{"evidence_ids":["unknown"],"explanation":"bad"}]}'
    cloud_analysis(run(tmp_path),c,bad)
    assert calls==['groq'] and not (tmp_path/'ai-analysis.json').exists()

def test_config_secrets_not_returned(tmp_path):
    f=tmp_path/'.env';f.write_text('GROQ_API_KEY=private-key\nGROQ_FREE_ACCOUNT_CONFIRMED=true\nAUDITPILOT_AI_ENABLED=true\nUNRELATED=ignore\n')
    c=read_config(f,{'GROQ_API_KEY':'environment-secret'})
    assert c['GROQ_API_KEY']=='environment-secret' and 'UNRELATED' not in c
    status=json.dumps(public_status(c));assert 'environment-secret' not in status and 'private-key' not in status and 'Ready to try' in status

def test_redirects_disabled():
    assert NoRedirect().redirect_request(None,None,302,'redirect',{},'https://other.example') is None
