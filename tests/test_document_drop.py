import shutil,subprocess
from pathlib import Path
import pytest

def test_drop_events_share_upload_path_and_guard_running():
    if not shutil.which('node'):pytest.skip('Node runtime unavailable')
    source=(Path(__file__).resolve().parents[1]/'web'/'app.js').read_text()
    block=source[source.index('const documentDrop='):source.index("$('project').addEventListener('change'")]
    harness='''
const assert=require('node:assert/strict');
const handlers={},globalHandlers={},classes=new Set(),calls=[],messages=[];
const drop={addEventListener:(n,f)=>handlers[n]=f,classList:{add:n=>classes.add(n),remove:n=>classes.delete(n)},contains:()=>false};
const input={value:'old'},$=id=>id==='document-drop'?drop:input;
const window={addEventListener:(n,f)=>globalHandlers[n]=f};
const state={running:false};let uploading=0,dashboardInitializing=false,restoringSaved=false,starting=false;
const upload=(...args)=>calls.push(args),toast=m=>messages.push(m);
function event(files){return {dataTransfer:{files,types:['Files']},preventDefault(){this.prevented=true},stopPropagation(){this.stopped=true}}}
'''+block+'''
let e=event([{name:'test.docx'}]);handlers.dragover(e);assert(e.prevented);assert(classes.has('drag-active'));handlers.drop(e);assert(!classes.has('drag-active'));assert.equal(calls.length,1);assert.equal(calls[0][2][0].name,'test.docx');assert.equal(input.value,'');
state.running=true;handlers.drop(event([{name:'blocked.docx'}]));assert.equal(calls.length,1);state.running=false;uploading=1;handlers.drop(event([{name:'busy.docx'}]));assert.equal(calls.length,1);uploading=0;
handlers.drop(event([{name:'one.docx'},{name:'two.docx'}]));assert.equal(calls.length,2);assert.equal(calls[1][2].length,2);assert.equal(messages.length,0);let outside=event([{name:'outside.docx'}]);globalHandlers.drop(outside);assert(outside.prevented);
'''
    subprocess.run(['node','-e',harness],check=True,timeout=10)
