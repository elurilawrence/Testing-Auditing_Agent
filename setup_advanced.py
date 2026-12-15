"""Install pinned Windows scanner/Node components; never run uploaded project code."""
from __future__ import annotations
import json,os,shutil,subprocess,sys,urllib.request,hashlib
from pathlib import Path
from setup_tools import download,extract
ROOT=Path(__file__).resolve().parent

def main():
    if os.name!='nt':raise SystemExit('Managed installer targets Windows x64. Development/tests may use local native tools; missing tools are Blocked.')
    manifest=json.loads((ROOT/'resources/advanced-tools.json').read_text());failed=[]
    # A missing testing browser must not silently leave every runtime check blocked.
    try:
        sys.path.insert(0,str(ROOT/'app'))
        from browser_runtime import resolve_browser
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:resolve_browser(pw.chromium.executable_path)
        print('Testing browser found.',flush=True)
    except Exception:
        print('Installing testing Chromium (no normal Chrome profile is used)...',flush=True)
        try:subprocess.run([sys.executable,'-m','playwright','install','chromium'],check=True,timeout=300)
        except (OSError,subprocess.SubprocessError):failed.append('testing Chromium: run python -m playwright install chromium')
    for name,asset in manifest.items():
        try:
            marker=ROOT/'tools'/name/'auditpilot-installed.json'
            if marker.is_file() and json.loads(marker.read_text()).get('sha256')==asset['sha256'] and any((ROOT/'tools'/name).glob('**/'+name+'.exe')):print('Already installed: '+name,flush=True);continue
            path=download(asset['url'],asset['filename'],asset['sha256']);target=ROOT/'tools'/name
            target.mkdir(parents=True,exist_ok=True);extract(path,target,strip=asset.get('strip',0));marker.write_text(json.dumps(asset,indent=2));print('Installed '+name+' '+asset['version'],flush=True)
        except Exception as e:failed.append(name);print('FAILED '+name+': '+type(e).__name__,flush=True)
    node=ROOT/'tools/node/node.exe';npm=ROOT/'tools/node/node_modules/npm/bin/npm-cli.js'
    if node.is_file() and npm.is_file():
        try:subprocess.run([str(node),str(npm),'ci','--ignore-scripts','--no-audit','--no-fund'],cwd=ROOT/'runtime',check=True,timeout=240)
        except (OSError,subprocess.SubprocessError):failed.append('Node packages')
    else:failed.append('Node packages')
    # Local advisory repository: explicit refresh during setup, never silently fetched during a target scan.
    try:
        receipt=json.loads((ROOT/'resources/retire-repository.json').read_text())
        path=download(receipt['url'],'retire-repository.json',receipt['sha256']);target=ROOT/'tools/retirejs';target.mkdir(parents=True,exist_ok=True);shutil.copyfile(path,target/'repository.json');shutil.copyfile(ROOT/'resources/retire-repository.json',target/'receipt.json')
    except Exception:failed.append('Retire.js advisory repository')
    if failed:raise SystemExit('Incomplete optional tools: '+', '.join(failed)+'. Other checks still run. Re-run setup to retry.')
    print('Advanced tools ready. Staging eligibility and visual baseline approval are checked by the application.',flush=True)
if __name__=='__main__':main()
