"""Reproducible Windows payload assembly. Build on Linux; no target code is run."""
from __future__ import annotations
import email, hashlib, json, os, pathlib, re, shutil, subprocess, tarfile, zipfile
from packaging.utils import parse_wheel_filename

ROOT=pathlib.Path(__file__).resolve().parent.parent
V=ROOT/'vendor';BUILD=ROOT/'build'/'windows';RELEASE=ROOT/'release'

def extract_zip(archive,destination,select=None,strip=0):
    with zipfile.ZipFile(archive) as z:
        for info in z.infolist():
            if info.is_dir() or (select and not select(info.filename)):continue
            parts=pathlib.PurePosixPath(info.filename).parts[strip:]
            if not parts or '..' in parts:continue
            p=destination.joinpath(*parts);p.parent.mkdir(parents=True,exist_ok=True)
            with z.open(info) as src,p.open('wb') as out:shutil.copyfileobj(src,out)

def build():
    BUILD.mkdir(parents=True,exist_ok=True);RELEASE.mkdir(exist_ok=True)
    runtime=BUILD/'runtime';runtime.mkdir(exist_ok=True)
    extract_zip(V/'python-embed.zip',runtime)
    site=runtime/'Lib'/'site-packages';site.mkdir(parents=True,exist_ok=True)
    selected={}
    for wheel in (V/'wheels').glob('*.whl'):
        name,version,_,tags=parse_wheel_filename(wheel.name)
        if name not in selected or version>selected[name][0]:selected[name]=(version,wheel)
    manifest=[]
    for name,(version,wheel) in sorted(selected.items()):
        extract_zip(wheel,site)
        manifest.append({'package':name,'version':str(version),'wheel':wheel.name,'sha256':hashlib.sha256(wheel.read_bytes()).hexdigest()})
    # Do not execute .pth files or import site automatically. All paths are explicit.
    (runtime/'python312._pth').write_text('python312.zip\n.\nLib/site-packages\n../app\n',encoding='utf-8')
    shutil.copytree(ROOT/'app',BUILD/'app',dirs_exist_ok=True,ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
    for directory in ('web','resources','runtime'):
        shutil.copytree(ROOT/directory,BUILD/directory,dirs_exist_ok=True)
    shutil.copytree(ROOT/'tools',BUILD/'tools',dirs_exist_ok=True)
    extract_zip(V/'chromium-current.zip',BUILD/'browsers')
    # Keep ZAP core and only the passive-scanning dependencies; no webdriver payloads.
<<<<<<< HEAD
    keep={'network','commonlib','database','pscan','pscanrules','alertFilters','callhome','exim'}
=======
    keep={'network','commonlib','database','pscan','pscanrules','alertFilters','callhome'}
>>>>>>> origin/main
    def zapfile(name):
        if '/plugin/' not in name:return True
        stem=name.rsplit('/',1)[-1].split('-')[0]
        return stem in keep
    extract_zip(V/'zap.zip',BUILD/'tools'/'zap',select=zapfile)
    extract_zip(V/'java.zip',BUILD/'tools'/'java',strip=1)
    extract_zip(V/'gitleaks.zip',BUILD/'tools'/'gitleaks')
    extract_zip(V/'llama-win.zip',BUILD/'tools'/'llama')
    models=BUILD/'models';models.mkdir(exist_ok=True)
    shutil.copy2(V/'qwen-coder-0.5b-q4.gguf',models/'qwen2.5-coder-0.5b-instruct-q4_k_m.gguf')
    notices=BUILD/'licenses';notices.mkdir(exist_ok=True)
<<<<<<< HEAD
    for name in ['LICENSE.txt','THIRD_PARTY_NOTICES.md','README.md','FEATURE_MATRIX.md','RECOVER_REPORT.cmd','UPDATE_v2.0.0.md']:
=======
    for name in ['LICENSE.txt','THIRD_PARTY_NOTICES.md','README.md','FEATURE_MATRIX.md','RECOVER_REPORT.cmd','UPDATE_v1.8.4.md']:
>>>>>>> origin/main
        if (ROOT/name).exists():shutil.copy2(ROOT/name,BUILD/name)
    for name in ['LICENSE','AUTHORS','CONTRIBUTORS']:
        if (V/'go'/name).exists():shutil.copy2(V/'go'/name,notices/('Go_'+name+'.txt'))
    for name in ['QWEN_LICENSE.txt','QWEN_MODEL_CARD.md','LLAMA_LICENSE.txt']:
        if (V/name).exists():shutil.copy2(V/name,notices/name)
    for p in BUILD.rglob('__pycache__'):shutil.rmtree(p,ignore_errors=True)
    # Tests and source for the launcher are supplied in the separate source archive.
<<<<<<< HEAD
    (BUILD/'BUILD_MANIFEST.json').write_text(json.dumps({'version':'2.0.0','python':'3.12.10','packages':manifest,'tool_release_assets':{name:json.loads((V/name).read_text()).get('tag_name') for name in ['zaproxy-release.json','temurin17-binaries-release.json','gitleaks-release.json','llama-binaries.json']}},indent=2))
=======
    (BUILD/'BUILD_MANIFEST.json').write_text(json.dumps({'version':'1.8.4','python':'3.12.10','packages':manifest,'tool_release_assets':{name:json.loads((V/name).read_text()).get('tag_name') for name in ['zaproxy-release.json','temurin17-binaries-release.json','gitleaks-release.json','llama-binaries.json']}},indent=2))
>>>>>>> origin/main
    payload=ROOT/'packaging'/'payload.zip'
    print('Compressing standalone payload',flush=True)
    with zipfile.ZipFile(payload,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in sorted(BUILD.rglob('*')):
            if p.is_file():z.write(p,p.relative_to(BUILD).as_posix())
<<<<<<< HEAD
    buildid='2.0.0-'+hashlib.sha256(payload.read_bytes()).hexdigest()[:12]
=======
    buildid='1.8.4-'+hashlib.sha256(payload.read_bytes()).hexdigest()[:12]
>>>>>>> origin/main
    env={**os.environ,'GOOS':'windows','GOARCH':'amd64','CGO_ENABLED':'0','GOTOOLCHAIN':'local','GOCACHE':str(V/'go-cache')}
    exe=RELEASE/'AuditPilot.exe'
    command=[str(V/'go'/'bin'/'go'),'build','-trimpath','-ldflags',f'-s -w -H windowsgui -X main.buildID={buildid}','-o',str(exe),str(ROOT/'packaging'/'launcher_windows.go')]
    print('Building Windows x64 executable',flush=True)
    subprocess.run(command,env=env,check=True,cwd=ROOT/'packaging')
    digest=hashlib.sha256(exe.read_bytes()).hexdigest()
    (RELEASE/'SHA256SUMS.txt').write_text(digest+'  AuditPilot.exe\n')
    print('WINDOWS EXE READY',exe,exe.stat().st_size,digest,flush=True)

if __name__=='__main__':build()
