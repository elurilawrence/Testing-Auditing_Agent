"""Bounded pre-action recovery; never repeats a click, submission or mutation."""
import asyncio,time,re

class ControlUnavailable(ValueError):pass

async def unique_visible(candidates,description,timeout=5.0,cancel=None,record=None,include_hidden=False):
    deadline=time.monotonic()+timeout;attempts=0
    while True:
        if cancel and cancel.is_set():raise ValueError('Run cancelled.')
        attempts+=1
        for name,loc in candidates:
            try:
                count=await asyncio.wait_for(loc.count(),timeout=max(.001,deadline-time.monotonic()))
                if count>100:continue
                visible=[]
                for i in range(count):
                    if time.monotonic()>=deadline:break
                    candidate=loc.nth(i)
                    if include_hidden or await asyncio.wait_for(candidate.is_visible(),timeout=max(.001,deadline-time.monotonic())):visible.append(candidate)
                    if len(visible)>1:break
                if time.monotonic()>=deadline:break
                if len(visible)==1:
                    if record and (attempts>1 or name!=candidates[0][0]):record({'control':description,'strategy':name,'attempts':attempts,'outcome':'Recovered'})
                    return visible[0]
                if len(visible)>1:break # Do not resolve ambiguity with a weaker binding.
            except Exception:continue
        if time.monotonic()>=deadline:
            if record:record({'control':description,'attempts':attempts,'outcome':'Control unavailable'})
            raise ControlUnavailable('Control not uniquely visible: '+description)
        await asyncio.sleep(min(.2,max(0,deadline-time.monotonic())))

def exact_pattern(label):return re.compile(r'^\s*'+r'\s+'.join(re.escape(x) for x in label.split())+r'\s*$',re.I)
