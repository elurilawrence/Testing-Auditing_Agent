"""Bounded local jobs. Workers return data; the owner publishes in input order."""
from concurrent.futures import ThreadPoolExecutor
from itertools import islice
import os
import time


def capacity(limit):
    cores = os.cpu_count() or 1
    if cores < 2 or limit < 2:
        return 1
    try:
        import psutil
        available = psutil.virtual_memory().available
        busy = psutil.cpu_percent(interval=0.02)
    except (ImportError, OSError, RuntimeError):
        return 1
    if busy >= 85 or available < 768 * 1024**2:
        return 1
    return min(limit, cores, 2 if busy >= 60 or available < 2 * 1024**3 else 4)


def width(run, stage, limit):
    try:
        configured = int(os.environ.get('AUDITPILOT_MAX_WORKERS','4'))
    except ValueError:
        configured = 1
    n = capacity(min(limit,max(1,configured)))
    stats = run.discovery.setdefault('parallel_work',{}).setdefault(stage,{'min_workers':n,'max_workers':n})
    stats['min_workers'] = min(stats['min_workers'],n)
    stats['max_workers'] = max(stats['max_workers'],n)
    return n


def ordered(run, stage, function, inputs, limit=4):
    """No unbounded submission or retries. Stop starting jobs on cancellation."""
    items = iter(inputs)
    pool = None
    count = 1
    next_sample = 0
    try:
        while not run.cancel.is_set():
            batch = list(islice(items,limit*2))
            if not batch:
                return
            if len(batch)>1 and time.monotonic()>=next_sample:
                count = width(run,stage,limit)
                next_sample = time.monotonic()+1
            if len(batch)==1 or count==1:
                for item in batch:
                    if run.cancel.is_set():return
                    yield function(item)
                continue
            if pool is None:
                pool = ThreadPoolExecutor(max_workers=limit,thread_name_prefix='audit-'+stage)
            for offset in range(0,len(batch),count):
                if run.cancel.is_set():return
                jobs = [pool.submit(function,item) for item in batch[offset:offset+count]]
                for job in jobs:
                    if run.cancel.is_set():return
                    yield job.result()
    finally:
        if pool is not None:
            pool.shutdown(wait=True,cancel_futures=True)

