"""Explicitly approved visual baselines. A first screenshot is never auto-approved."""
from __future__ import annotations
import hashlib,json,shutil
from pathlib import Path
from model import atomic_json,data_root,safe_url
from scanner_runtime import ROOT,node,invoke
from advanced import blocked,state

def snapshot_key(url,slug,width,height):
    # Task key captures navigation state; viewport dimensions separate responsive baselines.
    return hashlib.sha256((safe_url(url)+'|'+slug+'|'+str(width)+'x'+str(height)).encode()).hexdigest()[:32]

def compare(run,path,url,slug,width,height):
    key=snapshot_key(url,slug,width,height);record={'key':key,'image':'evidence/'+Path(path).name,'url':safe_url(url),'state':slug,'width':width,'height':height}
    run.visual_snapshots.append(record);atomic_json(run.path/'visual-snapshots.json',run.visual_snapshots)
    base=data_root()/'baselines'/key/'approved.png'
    if not base.is_file():
        if not run.tool_runs.get('Visual baseline'):blocked(run,'Visual baseline','No approved baseline for this page/state/viewport. Review captured screenshots, then use Approve visual baseline after the run.')
        return
    executable=node()
    if not executable:return blocked(run,'Pixelmatch','Managed Node runtime missing. Run setup_advanced.py.')
    try:
        from PIL import Image
        for image in (base,Path(path)):
            with Image.open(image) as im:
                if im.width*im.height>16_000_000:raise ValueError('Visual comparison exceeds 16 million pixels.')
        diff=run.path/'evidence'/('visual-diff-'+key+'.png')
        result=json.loads(invoke([executable,ROOT/'runtime/node_worker.mjs'],run,{'action':'compare','baseline':str(base),'current':str(path),'diff':str(diff)},timeout=15))
        if result.get('blocked'):raise ValueError('Comparator unavailable.')
        changed=result.get('dimensions_changed') or result.get('ratio',0)>.005
        run.add('Visual / Pixelmatch',safe_url(url),'Approved-baseline screenshot comparison','Changes from the approved baseline are reviewed',('Screenshot dimensions changed.' if result.get('dimensions_changed') else f"{result['pixels']} changed pixels ({result['ratio']*100:.3f}%).")+' Dynamic content/font/OS changes may be legitimate; a difference is not automatically a UI defect.','Needs Review' if changed else 'Passed',severity='Low' if changed else 'Informational',confidence='Image comparison',evidence=[record['image']]+(['evidence/'+diff.name] if diff.is_file() else []),remediation='Inspect the difference and approve a new baseline only after design review.')
        state(run,'Pixelmatch','Completed','Compared available approved page/state/viewport baselines.')
    except Exception as e:blocked(run,'Pixelmatch',type(e).__name__+': visual comparison unavailable or over its budget.')

def approve(folder):
    folder=Path(folder).resolve();manifest=folder/'visual-snapshots.json'
    if not manifest.is_file():raise ValueError('No completed screenshot manifest is available.')
    rows=json.loads(manifest.read_text());count=0
    if len(rows)>2500:raise ValueError('Screenshot manifest exceeds baseline budget.')
    for row in rows:
        key=str(row.get('key',''))
        if len(key)!=32 or any(c not in '0123456789abcdef' for c in key):raise ValueError('Invalid baseline identity.')
        image=(folder/row['image']).resolve()
        if not image.is_relative_to(folder/'evidence') or image.suffix!='.png' or not image.is_file():raise ValueError('Screenshot is outside the assessment evidence folder.')
        target=data_root()/'baselines'/key;target.mkdir(parents=True,exist_ok=True);shutil.copyfile(image,target/'approved.png');atomic_json(target/'provenance.json',{'run':folder.name,'key':key,'approved_by':'Explicit local dashboard approval','url':row['url'],'state':row['state']});count+=1
    return count
