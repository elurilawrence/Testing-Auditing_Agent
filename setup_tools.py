"""Install managed Windows components. Python dependencies come from requirements.txt."""
from __future__ import annotations
import concurrent.futures,hashlib,json,os,shutil,sys,urllib.request,zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parent
CACHE=ROOT/'.downloads'
HASHES={
 'zap.zip':'128968bed4afebc7bc4d6170d34d31927f69e2b52913b164450c8567eef7100e',
 'java.zip':'739d8f2fd286dc2736d55cc8c9260980baefd275ad48cda242335bb0f08e0795',
 'gitleaks.zip':'d29144deff3a68aa93ced33dddf84b7fdc26070add4aa0f4513094c8332afc4e',
 'llama.zip':'5d91f747a77f5418ba825ec7f6b7a51c31fdbada720a51ad6ba3c3982525fbef',
 'qwen-model.gguf':'1d9614638d18024d0fbb36575a15f1302a3adf044df10345688ec4f6e1c4ff32',
}

def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()

def download(url,name,expected=None):
    CACHE.mkdir(exist_ok=True);path=CACHE/name
    if path.exists():
        if not expected or digest(path)==expected:return path
        path.unlink()
    temp=path.with_suffix(path.suffix+'.part')
    print('Downloading '+name+' ...',flush=True)
    req=urllib.request.Request(url,headers={'User-Agent':'AuditPilot-Source-Setup/1.1'})
    with urllib.request.urlopen(req,timeout=180) as r,temp.open('wb') as out:
        total=int(r.headers.get('Content-Length','0'));received=0;last=-1
        while b:=r.read(1024*1024):
            out.write(b);received+=len(b)
            percent=received*100//total if total else 0
            if percent//20>last:last=percent//20;print(f'  {name}: {received//1048576} MiB'+(f' / {total//1048576} MiB' if total else ''),flush=True)
    actual=digest(temp)
    if expected and actual!=expected:
        temp.unlink(missing_ok=True);raise ValueError('Checksum mismatch for '+name+'. The unverified file was removed.')
    temp.replace(path);print('Verified '+name,flush=True);return path

def extract(archive,destination,strip=0,select=None):
    destination=Path(destination).resolve()
    with zipfile.ZipFile(archive) as z:
        for entry in z.infolist():
            if entry.is_dir() or select and not select(entry.filename):continue
            parts=Path(entry.filename.replace('\\','/')).parts[strip:]
            if not parts:continue
            target=destination.joinpath(*parts).resolve()
            if not target.is_relative_to(destination):raise ValueError('Unsafe archive member')
            if (entry.external_attr>>16)&0o170000==0o120000:raise ValueError('Archive symlinks are not accepted')
            target.parent.mkdir(parents=True,exist_ok=True)
            with z.open(entry) as src,target.open('wb') as out:shutil.copyfileobj(src,out)

def release_asset(receipt,predicate):
    metadata=json.loads((ROOT/'vendor'/receipt).read_text(encoding='utf-8'))
    asset=next(a for a in metadata['assets'] if predicate(a['name']))
    return asset['browser_download_url']

def install(name,url,target,strip=0,select=None):
    # Marker is written only after an archive is verified and fully extracted.
    marker=ROOT/'tools'/('.installed-'+name)
    if marker.exists():print('Already installed: '+name,flush=True);return
    file=download(url,name,HASHES.get(name))
    try:extract(file,target,strip,select)
    except zipfile.BadZipFile:
        file.unlink(missing_ok=True)
        raise ValueError('Archive is corrupt; its cache was removed. Re-run setup.')
    marker.parent.mkdir(exist_ok=True);marker.write_text(digest(file))

<<<<<<< HEAD
def install_passive_import():
    """Add the offline HAR importer to an existing ZAP installation, reusing verified cache."""
    if list((ROOT/'tools/zap').glob('**/plugin/exim-*.zap')):
        print('Offline ZAP Import/Export add-on is already installed.',flush=True);return
    url=release_asset('zaproxy-release.json',lambda name:name.endswith('Crossplatform.zip'))
    archive=download(url,'zap.zip',HASHES['zap.zip'])
    extract(archive,ROOT/'tools/zap',select=lambda name:'/plugin/' in name and name.rsplit('/',1)[-1].startswith('exim-'))
    if not list((ROOT/'tools/zap').glob('**/plugin/exim-*.zap')):raise ValueError('Pinned ZAP archive does not include exim. Install the official Import/Export add-on in ZAP; browser testing remains available without it.')
    print('Offline ZAP Import/Export add-on installed. No application requests were made.',flush=True)

def main():
    if os.name!='nt':raise SystemExit('This components installer targets Windows x64. On Linux/macOS use: python -m playwright install chromium; Windows-only scanner/model components will be reported Blocked.')
    if '--zap-passive-import' in sys.argv:
        install_passive_import();return
=======
def main():
    if os.name!='nt':raise SystemExit('This components installer targets Windows x64. On Linux/macOS use: python -m playwright install chromium; Windows-only scanner/model components will be reported Blocked.')
>>>>>>> origin/main
    if sys.maxsize<=2**32:raise SystemExit('Use 64-bit Python 3.12.')
    try:
        import playwright
        descriptor=json.loads((Path(playwright.__file__).parent/'driver/package/browsers.json').read_text())
        browser=next(x for x in descriptor['browsers'] if x['name']=='chromium')
    except ImportError:raise SystemExit('First install dependencies: python -m pip install -r requirements.txt')
    print('AuditPilot first-time Windows components setup. Internet and about 4 GB free disk space are required.',flush=True)
    print('Existing downloads are reused. No target application is scanned during setup.',flush=True)
<<<<<<< HEAD
    keep={'network','commonlib','database','pscan','pscanrules','alertFilters','callhome','exim'}
=======
    keep={'network','commonlib','database','pscan','pscanrules','alertFilters','callhome'}
>>>>>>> origin/main
    def zap_member(name):return '/plugin/' not in name or name.rsplit('/',1)[-1].split('-')[0] in keep
    tasks=[
        ('browser.zip',f"https://storage.googleapis.com/chrome-for-testing-public/{browser['browserVersion']}/win64/chrome-win64.zip",ROOT/'browsers',0,None),
        ('zap.zip',release_asset('zaproxy-release.json',lambda n:n.endswith('Crossplatform.zip')),ROOT/'tools/zap',0,zap_member),
        ('java.zip',release_asset('temurin17-binaries-release.json',lambda n:'jre_x64_windows_hotspot' in n and n.endswith('.zip')),ROOT/'tools/java',1,None),
        ('gitleaks.zip',release_asset('gitleaks-release.json',lambda n:n.endswith('windows_x64.zip')),ROOT/'tools/gitleaks',0,None),
        ('llama.zip',release_asset('llama-binaries.json',lambda n:'bin-win-cpu-x64.zip' in n),ROOT/'tools/llama',0,None),
    ]
    failures=[]
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        jobs={pool.submit(install,*task):task[0] for task in tasks}
        for job in concurrent.futures.as_completed(jobs):
            try:job.result()
            except Exception as e:failures.append(jobs[job]);print('FAILED '+jobs[job]+': '+str(e),flush=True)
    try:
        p=download('https://huggingface.co/Qwen/Qwen2.5-Coder-0.5B-Instruct-GGUF/resolve/main/qwen2.5-coder-0.5b-instruct-q4_k_m.gguf','qwen-model.gguf',HASHES['qwen-model.gguf'])
        target=ROOT/'models/qwen2.5-coder-0.5b-instruct-q4_k_m.gguf';target.parent.mkdir(exist_ok=True)
        if not target.exists() or target.stat().st_size!=p.stat().st_size:shutil.copy2(p,target)
        for remote,name in [('LICENSE','QWEN_LICENSE.txt'),('README.md','QWEN_MODEL_CARD.md')]:
            (ROOT/'licenses').mkdir(exist_ok=True)
            license_path=download('https://huggingface.co/Qwen/Qwen2.5-Coder-0.5B-Instruct-GGUF/raw/main/'+remote,name)
            shutil.copy2(license_path,ROOT/'licenses'/name)
    except Exception as e:failures.append('local model');print('FAILED local model: '+str(e),flush=True)
    if failures:
        print('Incomplete components: '+', '.join(failures)+'. Re-run this command to retry. Available checks can still run; missing components are Blocked.',flush=True)
        raise SystemExit(1)
    print('\nSetup completed. Start the browser dashboard with: python run.py serve',flush=True)

if __name__=='__main__':main()
