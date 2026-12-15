"""Locust library runner in its own process; no monkey-patching of the main engine."""
import json,os,sys,time
os.environ['LOCUST_SKIP_MONKEY_PATCH']='1'

def execute(config):
    import gevent
    from locust import User,task,constant
    from locust.env import Environment
    from audit_scope import ScopedSession,permits,allowed_read
    target=config['target'];permission=config.get('permission',{})
    if not permits(permission,target,'bounded-load'):return {'blocked':'No current bounded-load permission.'}
    endpoint=config.get('endpoint',target)
    if not allowed_read('GET',endpoint,target):return {'blocked':'Load endpoint is not an allowed same-origin read.'}
    # Two virtual users, at most 12 total requests, ten seconds; blocking I/O is isolated in gevent's thread pool.
    samples=[];transports=[]
    class Reader(User):
        wait_time=constant(.5)
        def on_start(self):
            self.transport=ScopedSession(target,permission,'bounded-load',maximum=6,rps=1,auth=config.get('auth'));transports.append(self.transport)
        @task
        def read(self):
            started=time.monotonic()
            try:
                response=gevent.get_hub().threadpool.apply(self.transport.get,(endpoint,))
                elapsed=getattr(response,'audit_elapsed_ms',(time.monotonic()-started)*1000);samples.append({'ms':elapsed,'status':response.status_code})
                environment.events.request.fire(request_type='GET',name='Authorized read endpoint',response_time=elapsed,response_length=len(response.content),exception=None if response.status_code<400 else RuntimeError('HTTP failure'),context={})
            except Exception:
                gevent.sleep(.5)
    environment=Environment(user_classes=[Reader]);runner=environment.create_local_runner()
    try:
        runner.start(2,spawn_rate=2);gevent.sleep(10);runner.quit()
        if not samples:return {'blocked':'No authorized load samples completed.'}
        values=sorted(s['ms'] for s in samples)
        return {'users':2,'duration_seconds':10,'requests':len(samples),'failures':sum(s['status']>=400 for s in samples),'median_ms':round(values[len(values)//2],2),'p95_ms':round(values[min(len(values)-1,int(len(values)*.95))],2),'limitation':'Small bounded read probe; not a stress test or production capacity estimate.'}
    finally:
        runner.quit()
        for transport in transports:transport.close()

if __name__=='__main__':
    try:print(json.dumps(execute(json.loads(sys.stdin.read(2*1024*1024)))))
    except Exception as e:print(json.dumps({'blocked':type(e).__name__+': load worker did not complete.'}))
