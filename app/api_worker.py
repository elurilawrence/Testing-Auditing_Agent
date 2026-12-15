"""Real Schemathesis/Hypothesis execution. Only bounded, same-origin GET/HEAD cases."""
from __future__ import annotations
import contextlib,io,json,sys,time,urllib.parse
from audit_scope import ScopedSession,allowed_read,permits

def external_ref(value):
    if isinstance(value,dict):return any((k=='$ref' and (not isinstance(v,str) or not v.startswith('#/'))) or external_ref(v) for k,v in value.items())
    if isinstance(value,list):return any(external_ref(v) for v in value)
    return False

def execute(config):
    import schemathesis
    from hypothesis import given,settings,Phase,HealthCheck
    from schemathesis.generation import GenerationMode
    from schemathesis.core.transport import Response
    from schemathesis.core.failures import FailureGroup
    from schemathesis.checks import not_a_server_error
    from schemathesis.specs.openapi.checks import status_code_conformance,content_type_conformance,response_schema_conformance,response_headers_conformance
    response_checks=[not_a_server_error,status_code_conformance,content_type_conformance,response_schema_conformance,response_headers_conformance]
    target=config['target'];permission=config.get('permission',{});result={'tests':[],'requests':0,'operations':0,'limited':False}
    if not permits(permission,target,'generated-read-api'):return {**result,'blocked':'No current generated-read-api permission.'}
    session=ScopedSession(target,permission,'generated-read-api',maximum=24,rps=2,auth=config.get('auth'))
    started=time.monotonic();schemas=config.get('schemas',[])[:3]
    try:
        for raw in schemas:
            if external_ref(raw):result['tests'].append({'method':'—','path':'API schema','status':'Blocked','message':'External/file schema references are not fetched.'});continue
            schema=schemathesis.openapi.from_dict(raw);schema.config.update(base_url=target,request_timeout=4,max_redirects=0)
            for operation_result in schema.get_all_operations():
                if time.monotonic()-started>35 or result['operations']>=6 or session.sent>=24:result['limited']=True;break
                try:operation=operation_result.ok()
                except Exception:operation=None
                if operation is None:result['tests'].append({'method':'—','path':'API schema','status':'Blocked','message':'Unsupported operation definition.'});continue
                method=operation.method.upper();path=operation.path
                base=urllib.parse.urlunsplit((*urllib.parse.urlsplit(target)[:2],'','',''))
                server=raw.get('servers',[{}])[0].get('url','') if raw.get('servers') else raw.get('basePath','')
                base=urllib.parse.urljoin(base+'/',server) if server else base
                if not allowed_read('GET',base,target):
                    result['tests'].append({'method':method,'path':path,'status':'Blocked','message':'Declared API server is outside the target origin.'});continue
                if not allowed_read(method,base.rstrip('/')+path.replace('{','').replace('}',''),target):
                    result['tests'].append({'method':method,'path':path,'status':'Blocked','message':'Operation is outside generated read-only testing policy.'});continue
                result['operations']+=1
                for mode in (GenerationMode.POSITIVE,GenerationMode.NEGATIVE):
                    count=[0]
                    @settings(max_examples=2,deadline=None,database=None,derandomize=True,phases=[Phase.generate],suppress_health_check=list(HealthCheck))
                    @given(operation.as_strategy(generation_mode=mode,headers={},cookies={}))
                    def exercise(case):
                        if time.monotonic()-started>35 or session.sent>=24:return
                        count[0]+=1
                        record={'method':method,'path':path,'mode':mode.value,'status':'Passed','message':'Generated request satisfied selected response checks; business correctness is not established.'}
                        try:
                            response=case.call(base_url=base,session=session,allow_redirects=False)
                            record['http_status']=response.status_code
                            if response.status_code in (401,403,429) or 300<=response.status_code<400:
                                record.update(status='Blocked',message='Authentication/rate-limit/redirect response; business test outcome not established.')
                            else:
                                try:case.validate_response(response,checks=response_checks)
                                except (FailureGroup,AssertionError) as e:
                                    # Failure strings can include response data; export rule class names only.
                                    failures=getattr(e,'exceptions',[e]);names=sorted({type(f).__name__ for f in failures})
                                    record.update(status='Failed',message='Schemathesis response checks failed: '+', '.join(names)+'. Reproduce with pinned generator, method, operation and generation mode; values/bodies withheld.')
                        except Exception as e:record.update(status='Blocked',message=type(e).__name__+': request could not complete within scope/budget/transport constraints.')
                        result['tests'].append(record)
                    try:
                        with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):exercise()
                    except Exception as e:result['tests'].append({'method':method,'path':path,'mode':mode.value,'status':'Blocked','message':type(e).__name__+': no supported bounded input could be generated.'})
                    if not count[0] and mode==GenerationMode.NEGATIVE:result['tests'].append({'method':method,'path':path,'mode':mode.value,'status':'Skipped','message':'No negative case could be generated for this operation.'})
        result['requests']=session.sent;return result
    finally:session.close()

if __name__=='__main__':
    try:print(json.dumps(execute(json.loads(sys.stdin.read(8*1024*1024))),ensure_ascii=True))
    except Exception as e:print(json.dumps({'blocked':type(e).__name__+': API worker did not complete.'}))
