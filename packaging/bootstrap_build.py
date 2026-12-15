"""Recreate build inputs in Linux x64. End users do not run this script."""
import hashlib,json,pathlib,subprocess,sys,tarfile,urllib.request
from download_assets import get,github_asset,browser,zap,java,gitleaks,axe,ROOT,V

def run():
    req=ROOT/'packaging'/'requirements-windows-build.txt'
    subprocess.run([sys.executable,'-m','pip','download','--dest',str(V/'wheels'),'--platform','win_amd64','--python-version','312','--implementation','cp','--abi','cp312','--only-binary=:all:','-r',str(req)],check=True)
    releases={'zaproxy-release.json':'zaproxy/zaproxy','temurin17-binaries-release.json':'adoptium/temurin17-binaries','gitleaks-release.json':'gitleaks/gitleaks','llama-binaries.json':'ggml-org/llama.cpp'}
    for name,repo in releases.items():
        if (V/name).exists():continue
        if name=='llama-binaries.json':
            items=json.load(urllib.request.urlopen('https://api.github.com/repos/'+repo+'/releases?per_page=12'))
            data=next(d for d in items if any('bin-win-cpu-x64.zip' in a['name'] for a in d['assets']))
        else:data=json.load(urllib.request.urlopen('https://api.github.com/repos/'+repo+'/releases/latest'))
        (V/name).write_text(json.dumps(data))
    get('https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip','python-embed.zip')
    release=json.load(urllib.request.urlopen('https://go.dev/dl/?mode=json'))[0]
    asset=next(a for a in release['files'] if a['os']=='linux' and a['arch']=='amd64' and a['kind']=='archive')
    archive=get('https://go.dev/dl/'+asset['filename'],asset['filename'],asset['sha256'])
    if not (V/'go/bin/go').exists():
        with tarfile.open(archive) as t:t.extractall(V,filter='data')
    for fn in [browser,zap,java,gitleaks,axe]:fn()
    github_asset('llama-binaries.json',lambda n:'bin-win-cpu-x64.zip' in n,'llama-win.zip')
    get('https://huggingface.co/Qwen/Qwen2.5-Coder-0.5B-Instruct-GGUF/resolve/main/qwen2.5-coder-0.5b-instruct-q4_k_m.gguf','qwen-coder-0.5b-q4.gguf')
    for url,name in [('https://huggingface.co/Qwen/Qwen2.5-Coder-0.5B-Instruct-GGUF/raw/main/LICENSE','QWEN_LICENSE.txt'),('https://huggingface.co/Qwen/Qwen2.5-Coder-0.5B-Instruct-GGUF/raw/main/README.md','QWEN_MODEL_CARD.md'),('https://raw.githubusercontent.com/ggml-org/llama.cpp/master/LICENSE','LLAMA_LICENSE.txt')]:get(url,name)
    (ROOT/'tools').mkdir(exist_ok=True)
    with tarfile.open(V/'axe.tar.gz') as t:
        (ROOT/'tools/axe.min.js').write_bytes(t.extractfile('package/axe.min.js').read())
        (ROOT/'tools/AXE_LICENSE.txt').write_bytes(t.extractfile('package/LICENSE').read())
    print('Build assets ready. Run python packaging/build_release.py')

if __name__=='__main__':run()
