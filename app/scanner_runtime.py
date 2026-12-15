"""Bounded subprocess runner. Raw outputs live in automatically removed OS temp files."""
from __future__ import annotations
import json,os,subprocess,sys,tempfile,time
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent

def tool(name):
    suffix='.exe' if os.name=='nt' else ''
    base=ROOT/'tools'/name
    for candidate in (base/(name+suffix),*sorted(base.glob('**/'+name+suffix))):
        if candidate.is_file():return candidate
    return None

def node():
    return tool('node')

def stop_tree(proc):
    try:
        import psutil
        parent=psutil.Process(proc.pid)
        for child in reversed(parent.children(recursive=True)):
            try:child.kill()
            except psutil.Error:pass
    except Exception:pass
    if proc.poll() is None:proc.kill()

def invoke(args,run=None,payload=None,timeout=60,env=None,cwd=None,accepted=(0,)):
    data=json.dumps(payload,ensure_ascii=True).encode() if payload is not None else b''
    if len(data)>8*1024*1024:raise ValueError('Worker input exceeds 8 MB.')
    with tempfile.TemporaryFile() as output:
        process=subprocess.Popen([str(a) for a in args],stdin=subprocess.PIPE,stdout=output,stderr=subprocess.DEVNULL,cwd=str(cwd or ROOT),env={**os.environ,**(env or {})},creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        try:
            # All shipped workers read stdin immediately; do not pass login values in command arguments.
            import threading
            def feed():
                try:process.stdin.write(data);process.stdin.close()
                except (BrokenPipeError,OSError):pass
            writer=threading.Thread(target=feed,daemon=True);writer.start()
            end=time.monotonic()+timeout
            while process.poll() is None:
                if run and run.cancel.is_set():raise TimeoutError('Run cancelled.')
                if time.monotonic()>end:raise TimeoutError('Scanner time budget exceeded.')
                time.sleep(.05)
            writer.join(timeout=1)
            if process.returncode not in accepted:raise ValueError('Scanner exited unsuccessfully ('+str(process.returncode)+').')
            if output.tell()>5*1024*1024:raise ValueError('Scanner output exceeds 5 MB.')
            output.seek(0);return output.read().decode('utf-8',errors='replace')
        finally:
            if process.poll() is None:stop_tree(process);process.wait(timeout=5)
            if process.stdin:
                try:process.stdin.close()
                except OSError:pass

def worker(name,payload,run=None,timeout=60):
    return json.loads(invoke([sys.executable,ROOT/'app'/name],run,payload,timeout))
