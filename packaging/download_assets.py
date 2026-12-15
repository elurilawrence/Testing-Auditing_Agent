"""Fetch pinned build assets; this script is not executed by the end-user app."""
import concurrent.futures, hashlib, json, pathlib, tarfile, urllib.request, zipfile

ROOT=pathlib.Path(__file__).resolve().parent.parent
V=ROOT/'vendor';V.mkdir(exist_ok=True)

def get(url,name,expected=None):
    p=V/name
    if not p.exists():
        print('Downloading',name,flush=True)
        with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'AuditPilot-Build'}),timeout=180) as r,p.with_suffix(p.suffix+'.part').open('wb') as f:
            while b:=r.read(1024*1024):f.write(b)
        p.with_suffix(p.suffix+'.part').replace(p)
    digest=hashlib.sha256(p.read_bytes()).hexdigest()
    if expected and digest!=expected:raise ValueError('Checksum mismatch: '+name)
    print(name,p.stat().st_size,digest,flush=True)
    return p

def browser():
    w=max((V/'wheels').glob('playwright-*.whl'),key=lambda x:tuple(map(int,x.name.split('-')[1].split('.'))))
    with zipfile.ZipFile(w) as z:
        d=json.loads(z.read('playwright/driver/package/browsers.json'))
        descriptor=next(b for b in d['browsers'] if b['name']=='chromium')
        rev=descriptor['revision'];version=descriptor['browserVersion']
    get(f'https://storage.googleapis.com/chrome-for-testing-public/{version}/win64/chrome-win64.zip','chromium-current.zip')
    (V/'chromium-revision.txt').write_text(rev)

def github_asset(repo_file,predicate,name):
    d=json.loads((V/repo_file).read_text())
    a=next(a for a in d['assets'] if predicate(a['name']))
    expected=a.get('digest','')
    return get(a['browser_download_url'],name,expected.removeprefix('sha256:') if expected.startswith('sha256:') else None)

def zap():github_asset('zaproxy-release.json',lambda n:n.endswith('Crossplatform.zip'),'zap.zip')
def java():github_asset('temurin17-binaries-release.json',lambda n:'jre_x64_windows_hotspot' in n and n.endswith('.zip'),'java.zip')
def gitleaks():github_asset('gitleaks-release.json',lambda n:n.endswith('windows_x64.zip'),'gitleaks.zip')
def axe():
    d=json.load(urllib.request.urlopen('https://registry.npmjs.org/axe-core/4.10.3',timeout=30))
    p=get(d['dist']['tarball'],'axe.tar.gz')
    (V/'axe-metadata.json').write_text(json.dumps(d))

if __name__=='__main__':
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        futures={pool.submit(f):f.__name__ for f in [browser,zap,java,gitleaks,axe]}
        for future in concurrent.futures.as_completed(futures):
            try:future.result()
            except Exception as e:print('ASSET FAILED',futures[future],repr(e),flush=True)
