'use strict';
<<<<<<< HEAD
const $=id=>document.getElementById(id);let key=document.querySelector('meta[name="csrf"]').content;
const labels={'Passed':'Passed','Failed':'Failed','Needs Review':'Check manually','Blocked':'Not tested','Skipped':'Skipped','All outcomes':'All checks'};
let state={checks:[],logs:[],coverage:{},api_results:[]},selected=null,lastCount=-1,lastRun='',fileSignature='',documentId='',projectId='',uploading=0,toastTimer,authSending=false,authLocalError='',downloadError='',downloading=false;
async function api(path,data){const r=await fetch(path,{method:data?'POST':'GET',credentials:'same-origin',headers:data?{'Content-Type':'application/json','X-AuditPilot-Key':key}:{},body:data?JSON.stringify(data):undefined});const json=await r.json();if(!r.ok){const e=new Error(json.error||'Request failed');e.status=r.status;e.code=json.code;throw e;}return json;}
=======
const $=id=>document.getElementById(id),key=document.querySelector('meta[name="csrf"]').content;
const labels={'Passed':'Passed','Failed':'Failed','Needs Review':'Check manually','Blocked':'Not tested','Skipped':'Skipped','All outcomes':'All checks'};
let state={checks:[],logs:[],coverage:{},api_results:[]},selected=null,lastCount=-1,lastRun='',fileSignature='',documentId='',projectId='',uploading=0,toastTimer,authSending=false,authLocalError='';
async function api(path,data){const r=await fetch(path,{method:data?'POST':'GET',credentials:'same-origin',headers:data?{'Content-Type':'application/json','X-AuditPilot-Key':key}:{},body:data?JSON.stringify(data):undefined});const json=await r.json();if(!r.ok)throw new Error(json.error||'Request failed');return json;}
>>>>>>> origin/main
function error(message){$('error').textContent=message;$('error').hidden=!message;}
function cell(row,text,cls){const td=document.createElement('td');td.textContent=text;if(cls)td.className=cls;row.append(td);return td;}
function empty(body,text,cols=5){const tr=document.createElement('tr');cell(tr,text,'empty').colSpan=cols;body.append(tr);}
function counter(id,value){const el=$(id),text=String(value);if(el.textContent!==text){el.textContent=text;el.classList.remove('bump');requestAnimationFrame(()=>el.classList.add('bump'));}}
function tab(name){for(const b of document.querySelectorAll('[data-tab]')){const active=b.dataset.tab===name;b.classList.toggle('selected',active);b.setAttribute('aria-selected',String(active));}for(const panel of document.querySelectorAll('.tab-panel'))panel.hidden=panel.id!=='tab-'+name;}
function highlightCards(){const status=$('filter').value;for(const card of document.querySelectorAll('[data-status]')){const active=card.dataset.status===status;card.classList.toggle('selected',active);card.setAttribute('aria-pressed',String(active));}}
function renderRows(){
 const query=$('search').value.toLowerCase(),status=$('filter').value,area=$('area').value,body=$('checks');body.replaceChildren();let count=0;
 for(const c of state.checks){
  const title=c.display_title||c.title,category=c.display_category||c.category;
  if(status!=='All outcomes'&&c.status!==status||area!=='All areas'&&category!==area||![c.module,c.module_name,title,category,c.actual].join(' ').toLowerCase().includes(query))continue;
  const row=document.createElement('tr');row.tabIndex=0;if(c.id===selected)row.className='selected';
  const cls={'Passed':'passed','Failed':'failed','Needs Review':'review','Blocked':'blocked'}[c.status]||'';
  cell(row,(c.display_status||labels[c.status]||c.status)+' · '+c.id,'outcome '+cls);cell(row,category);cell(row,c.display_module||c.module);cell(row,title);cell(row,c.severity);
  row.addEventListener('click',()=>details(c));row.addEventListener('keydown',e=>{if(e.key==='Enter')details(c)});body.append(row);count++;
 }
 if(!count)empty(body,state.checks.length?'No results match these filters.':'Results will appear as testing progresses.');
 $('result-hint').textContent=`Showing ${count} of ${state.checks.length} checks · ${labels[status]||status}`+(area!=='All areas'?' · '+area:'');highlightCards();
}
function details(c){
 selected=c.id;const box=$('detail');box.replaceChildren();const title=document.createElement('h3');title.textContent=c.id+' · '+(c.display_title||c.title);box.append(title);
<<<<<<< HEAD
 for(const [label,value]of[['Result',c.display_status||labels[c.status]],['What should happen',c.expected],['What happened',c.actual],['Page / endpoint',c.module],['How certain is this?',c.confidence],['Expected result came from',c.expectation_source]]){
  if(!value)continue;const p=document.createElement('p'),b=document.createElement('strong');b.textContent=label+': ';p.append(b,document.createTextNode(value));box.append(p);
 }
 renderCaseDetails(box,c.test_case,c.layer,c.regression_status);
=======
 for(const [label,value]of[['Result',c.display_status||labels[c.status]],['What should happen',c.expected],['What happened',c.actual],['How to investigate / fix',c.remediation],['Page / endpoint',c.module],['How certain is this?',c.confidence],['Expected result came from',c.expectation_source]]){
  if(!value)continue;const p=document.createElement('p'),b=document.createElement('strong');b.textContent=label+': ';p.append(b,document.createTextNode(value));box.append(p);
 }
>>>>>>> origin/main
 for(const item of c.evidence||[]){const p=document.createElement('p');if(item.startsWith('evidence/')){const a=document.createElement('a');a.href='/api/file/'+item.split('/').map(encodeURIComponent).join('/');a.textContent='View evidence: '+item;p.append(a)}else p.textContent='Evidence: '+item;box.append(p);}renderRows();
}
function renderAreas(){
 const areas=state.areas||[...new Set(state.checks.map(c=>c.display_category||c.category))],current=$('area').value;
 if(JSON.stringify(areas)!==$('area').dataset.areas){$('area').replaceChildren();for(const name of ['All areas',...areas]){const o=document.createElement('option');o.textContent=name;$('area').append(o)}$('area').value=areas.includes(current)?current:'All areas';$('area').dataset.areas=JSON.stringify(areas);}
 const box=$('area-summary');box.replaceChildren();
 for(const name of areas){const rows=state.checks.filter(c=>(c.display_category||c.category)===name),b=document.createElement('button');b.type='button';b.textContent=name+' · '+rows.length;b.title='Show results for '+name;b.className=$('area').value===name?'selected':'';b.addEventListener('click',()=>{$('area').value=name;renderRows();renderAreas()});box.append(b);}
}
<<<<<<< HEAD
let coverageSignature='';
function renderCoverage(){
 const signature=(state.run_id||'')+JSON.stringify([state.coverage,state.api_results,state.network_blocks,state.running]);if(signature===coverageSignature)return;coverageSignature=signature;
=======
function renderCoverage(){
>>>>>>> origin/main
 const cov=state.coverage||{};counter('pages-found',cov.pages_found||0);counter('pages-checked',cov.pages_checked||0);counter('pages-waiting',cov.pages_pending||0);counter('apis-found',cov.api_endpoints||0);
 $('coverage-summary').textContent=`${cov.pages_checked||0} checked · ${cov.pages_pending||0} waiting · ${cov.pages_blocked||0} could not open · ${cov.pages_failed||0} failed to open · ${cov.pages_refreshed||0} refreshed · ${cov.pages_recovered_after_refresh||0} opened after refresh · ${cov.layout_pages_checked||0} screen-size sweeps completed · ${cov.layout_pages_pending||0} screen-size sweeps waiting · ${cov.duplicates||0} duplicates ignored · ${cov.excluded_links||0} external/unsafe/download links excluded`;
 const body=$('pages'),query=$('page-search').value.toLowerCase();body.replaceChildren();let count=0;
 for(const p of cov.pages||[]){if(p.status==='Duplicate'||![p.name,p.url,p.reason].join(' ').toLowerCase().includes(query))continue;
  const row=document.createElement('tr'),status=p.status==='Blocked'?'Not tested':p.status==='Queued'?(state.running?'Waiting':'Not tested'):p.status;
  cell(row,p.name);cell(row,p.kind);cell(row,status);cell(row,p.url);cell(row,p.checks||0);cell(row,p.screen_sizes||'Not run');cell(row,p.reason||'—');body.append(row);count++;
 }if(!count)empty(body,'No matching page or module has been discovered yet.',7);
 const rows=state.api_results||[];const apis=$('api-calls');apis.replaceChildren();
 for(const request of rows){const row=document.createElement('tr');cell(row,request.method);cell(row,request.status||'No response');cell(row,Math.round(request.duration_ms||0)+' ms');cell(row,request.url);cell(row,request.page||'—');cell(row,request.status===401?'Sign in inside the testing browser':request.status===403?'Account permission / server rejection':'Response captured');apis.append(row);}
 const blocks=(state.network_blocks||[]).filter(r=>['fetch','xhr'].includes(r.type));
 for(const request of blocks){const row=document.createElement('tr');cell(row,request.method);cell(row,'Not sent');cell(row,'—');cell(row,request.url);cell(row,request.page||'—');cell(row,request.reason);apis.append(row);}
 if(!rows.length&&!blocks.length)empty(apis,'No backend API calls observed yet. Static assets are not counted as APIs.',6);
 $('api-summary').textContent=`${rows.length} API responses captured · ${cov.api_endpoints||0} distinct endpoints · ${cov.api_errors||0} error responses · ${cov.requests_blocked||0} requests held back by safe testing rules.`;
}
function render(){
 const summary=state.summary||{};counter('total',state.checks.length);for(const [id,status]of[['passed','Passed'],['failed','Failed'],['review','Needs Review'],['blocked','Blocked']])counter(id,summary[status]||0);
 $('skipped-note').textContent=summary.Skipped?summary.Skipped+' skipped · click to see all':'Click to see all results';
 $('phase').textContent=state.phase;$('message').textContent=state.message;
 if(state.running&&state.phase==='Pages & modules')$('progress').removeAttribute('value');else $('progress').value=state.percent||0;
 $('start').disabled=state.running;$('stop').disabled=!state.running;$('url').disabled=state.running;$('source').disabled=state.running;
<<<<<<< HEAD
 renderExecution();renderQuality();renderAuth();renderBrowser();renderTools();renderDocumentTasks();renderIssues();renderLiveOverview();error(downloadError||state.error||'');
 $('document').disabled=state.running||!!uploading;$('project').disabled=state.running||!!uploading;$('start').disabled=state.running||!!uploading||!!state.report_retrying;
 const run=state.run_id||'';if(run!==lastRun){lastRun=run;lastCount=-1;selected=null;$('detail').replaceChildren();$('filter').value='Failed';$('area').value='All areas';tab('issues');}
 renderAreas();if(lastCount!==state.checks.length){renderRows();lastCount=state.checks.length;}renderCoverage();
 $('tab-logs').textContent=state.logs.map(l=>`${l.time}  ${l.phase}  ${l.message}`).join('\n')||'No activity yet.';
 const ready=state.report?state.report.ready:(state.files||[]).includes('AuditPilot_Report.pdf');
 const recoverable=!state.running&&!!state.report?.recoverable&&state.phase!=='Report generation failed';
 const canRetry=!ready&&!state.running&&!state.report_retrying&&state.phase==='Report generation failed';
 const signature=String(ready)+String(canRetry)+String(recoverable)+lastRun+(state.report?.url||'');
 if(signature!==fileSignature){fileSignature=signature;$('reports').replaceChildren();if(ready||recoverable){const a=document.createElement('a');a.className='button primary';a.href=state.report?.url||'/api/report';a.textContent='Download report.pdf';a.setAttribute('download','AuditPilot_Report.pdf');a.addEventListener('click',event=>{if(event.ctrlKey||event.metaKey||event.shiftKey||event.altKey||event.button!==0)return;event.preventDefault();downloadReport();});$('reports').append(a);}else if(canRetry){const b=document.createElement('button');b.type='button';b.className='button primary';b.textContent='Retry PDF';b.onclick=async()=>{b.disabled=true;try{await api('/api/retry-report',{});state=await api('/api/state');render();}catch(e){error(e.message);b.disabled=false;}};$('reports').append(b);}}
 const downloadLink=$('reports').querySelector('a');if(downloadLink){downloadLink.textContent=downloading?'Preparing download…':'Download report.pdf';downloadLink.setAttribute('aria-disabled',String(downloading));}
 $('saved').textContent=downloading?'Checking the PDF and requesting its download…':ready?'Report ready.':state.error&&state.phase==='Report generation failed'?'PDF could not be generated. Saved results can be recovered without retesting.':(state.report_retrying||state.running&&state.phase==='Reporting')?'Generating PDF…':state.running?'Report will be available when testing finishes.':'PDF report will be available after testing.';
 $('document-drop').classList.toggle('drop-disabled',state.running||!!uploading);
}
async function refreshDownloadSession(){
 const response=await fetch('/',{credentials:'same-origin',cache:'no-store'});
 if(!response.ok)throw new Error('Could not restore the local dashboard session. Reopen this dashboard.');
 const doc=new DOMParser().parseFromString(await response.text(),'text/html'),next=doc.querySelector('meta[name="csrf"]')?.content;
 if(!next)throw new Error('The local server did not provide a dashboard session. Check its URL.');
 key=next;
}
async function downloadReport(){
 if(downloading)return;
 downloading=true;downloadError='';render();
 const runId=state.report?.run_id||state.run_id||'';
 try{
  let prepared;
  try{prepared=await api('/api/report/prepare',{run_id:runId});}
  catch(e){
   // Retry only this idempotent report request. Never replay login or OTP commands.
   if(e.status!==401&&!(e.status===403&&!e.code))throw e;
   await refreshDownloadSession();prepared=await api('/api/report/prepare',{run_id:runId});
  }
  const url=new URL(prepared.url,location.origin);
  if(url.origin!==location.origin||url.pathname!=='/api/report')throw new Error('Unexpected report download address.');
  const response=await fetch(url.href,{credentials:'same-origin',cache:'no-store'});
  if(!response.ok){let msg='PDF download failed (HTTP '+response.status+').';try{msg=(await response.json()).error||msg;}catch{}throw new Error(msg);}
  if(!(response.headers.get('Content-Type')||'').toLowerCase().startsWith('application/pdf'))throw new Error('The server returned an error page instead of a PDF.');
  const blob=await response.blob();
  if(await blob.slice(0,5).text()!=='%PDF-'||!(await blob.slice(-1024).text()).includes('%%EOF'))throw new Error('The PDF is incomplete. Use Retry PDF or recover the saved report.');
  const objectUrl=URL.createObjectURL(blob),link=document.createElement('a');link.href=objectUrl;link.download='AuditPilot_Report.pdf';link.hidden=true;document.body.append(link);link.click();link.remove();
  setTimeout(()=>URL.revokeObjectURL(objectUrl),60000);
  toast('PDF download requested. Check your browser Downloads.');
 }catch(e){downloadError=e.message;error(downloadError);toast('PDF download failed: '+e.message);}
 finally{downloading=false;try{state=await api('/api/state');}catch{}render();}
}

async function poll(){try{const next=await api('/api/state');if(!authSending){state=next;render()}}catch(e){error('Could not reach the local server: '+e.message)}finally{setTimeout(poll,1000)}}
$('target').addEventListener('submit',async e=>{e.preventDefault();downloadError='';error('');try{await api('/api/start',{url:$('url').value.trim(),source:$('source').value.trim(),document_id:documentId,project_id:projectId,allow_active:$('allow-active').checked});state=await api('/api/state');render()}catch(e){error(e.message)}});
=======
 renderQuality();renderAuth();renderBrowser();renderTools();renderDocumentTasks();renderIssues();renderLiveOverview();error(state.error||'');
 $('document').disabled=state.running||!!uploading;$('project').disabled=state.running||!!uploading;$('start').disabled=state.running||!!uploading||!!state.report_retrying;
 const run=state.run_id||'';if(run!==lastRun){lastRun=run;lastCount=-1;selected=null;$('detail').replaceChildren();$('filter').value='All outcomes';$('area').value='All areas';}
 renderAreas();if(lastCount!==state.checks.length){renderRows();lastCount=state.checks.length;}renderCoverage();
 $('tab-logs').textContent=state.logs.map(l=>`${l.time}  ${l.phase}  ${l.message}`).join('\n')||'No activity yet.';
 const ready=(state.files||[]).includes('AuditPilot_Report.pdf');
 const canRetry=!ready&&!state.running&&!state.report_retrying&&state.phase==='Report generation failed';
 const signature=String(ready)+String(canRetry)+lastRun;
 if(signature!==fileSignature){fileSignature=signature;$('reports').replaceChildren();if(ready){const a=document.createElement('a');a.className='button primary';a.href='/api/file/AuditPilot_Report.pdf';a.textContent='Download report.pdf';a.setAttribute('download','AuditPilot_Report.pdf');$('reports').append(a);}else if(canRetry){const b=document.createElement('button');b.type='button';b.className='button primary';b.textContent='Retry PDF';b.onclick=async()=>{b.disabled=true;try{await api('/api/retry-report',{});state=await api('/api/state');render();}catch(e){error(e.message);b.disabled=false;}};$('reports').append(b);}}
 $('saved').textContent=ready?'Report ready.':state.error&&state.phase==='Report generation failed'?'PDF could not be generated. Saved results can be recovered without retesting.':(state.report_retrying||state.running&&state.phase==='Reporting')?'Generating PDF…':state.running?'Report will be available when testing finishes.':'PDF report will be available after testing.';
 $('document-drop').classList.toggle('drop-disabled',state.running||!!uploading);
}
async function poll(){try{const next=await api('/api/state');if(!authSending){state=next;render()}}catch(e){error('Could not reach the local server: '+e.message)}finally{setTimeout(poll,1000)}}
$('target').addEventListener('submit',async e=>{e.preventDefault();error('');try{await api('/api/start',{url:$('url').value.trim(),source:$('source').value.trim(),document_id:documentId,project_id:projectId,allow_active:$('allow-active').checked});state=await api('/api/state');render()}catch(e){error(e.message)}});
>>>>>>> origin/main
function renderAuth(){
 const d=state.auth_details||{},busy=authSending||!!state.auth_pending||!!d.busy;
 $('auth').hidden=!state.auth;$('auth-title').textContent=d.stage==='otp'?'Verify OTP':d.mode==='username_password'?'Username and password login':'Sign in';
 $('auth-message').textContent=d.error?'Sign-in is not complete. The message below shows the current reason.':d.message||state.auth_message||'Complete sign-in in the testing browser.';
 if(!state.auth)authLocalError='';$('auth-error').textContent=d.error||authLocalError;$('auth-error').hidden=!(d.error||authLocalError);
 if(d.stage==='otp'||!state.auth)$('identity').value='';
 $('identity-row').hidden=d.allow_identity===false||d.stage==='otp';$('code-row').hidden=!d.allow_code;
 $('identity-label').textContent=d.identity_caption||'Username / email / phone';$('identity').placeholder=d.identity_caption||'Username / email / phone';$('identity').inputMode=d.mode==='phone_otp'?'tel':'text';
 $('send-identity').textContent=d.identity_action||'Continue';$('send-identity').hidden=d.stage==='credentials';
 $('code-label').textContent=d.code_caption||'OTP / password';$('secret').placeholder=d.code_caption||'OTP / password';
 $('secret').type=d.stage==='otp'?'text':'password';$('secret').inputMode=d.stage==='otp'?'numeric':'text';$('send-secret').textContent=d.submit_caption||'Submit';
 for(const id of ['identity','secret','send-identity','send-secret','continue'])$(id).disabled=busy;
}
async function command(action,input){
 const isAuth=['identity','secret','credentials','continue'].includes(action);
 if(isAuth&&(authSending||state.auth_pending||state.auth_details?.busy))return;
 const payload={action,value:input?$(input).value:''};
 if(action==='continue'&&state.auth_details?.stage==='identity'){payload.action='identity';payload.value=$('identity').value;input='identity';}
 const clear=[];
 if(action==='secret'||action==='continue'&&$('secret').value){payload.value=$('secret').value;clear.push('secret');if(state.auth_details?.mode==='username_password'&&$('identity').value){payload.action='credentials';payload.identity=$('identity').value;clear.push('identity')}else payload.action='secret';}
 else if(input&&payload.action!=='identity')clear.push(input);
 if(payload.action==='identity'&&!payload.value.trim()){authLocalError='Enter the phone number or username first.';renderAuth();return;}
 if(isAuth){authSending=true;authLocalError='';renderAuth();}
 try{
  await api('/api/command',payload);
  for(const id of clear)$(id).value='';
  if(isAuth){const fresh=await api('/api/state');state=fresh;renderAuth();}
  error('');
 }catch(e){if(isAuth){authLocalError=e.message;state.auth_pending=false;}else error(e.message);}
 finally{if(isAuth){authSending=false;renderAuth();}}
}
for(const [id,action,input]of[['stop','cancel'],['show-browser-current','show_browser'],['send-identity','identity','identity'],['send-secret','secret','secret'],['continue','continue'],['skip-login','skip_login'],['show-browser','show_browser']])$(id).addEventListener('click',()=>command(action,input));
for(const id of ['identity','secret'])$(id).addEventListener('keydown',e=>{if(e.key==='Enter'&&!$(id).disabled){e.preventDefault();command(id==='secret'||state.auth_details?.stage==='credentials'?'secret':'identity',id==='secret'||state.auth_details?.stage==='credentials'?'secret':'identity')}});
for(const card of document.querySelectorAll('[data-status]'))card.addEventListener('click',()=>{$('filter').value=card.dataset.status;tab('checks');renderRows()});
for(const b of document.querySelectorAll('[data-tab]'))b.addEventListener('click',()=>tab(b.dataset.tab));
$('show-pages').addEventListener('click',()=>tab('pages'));
for(const id of ['search','filter','area'])$(id).addEventListener(id==='search'?'input':'change',()=>{renderRows();renderAreas()});
$('page-search').addEventListener('input',renderCoverage);
function toast(message){$('toast').textContent=message;$('toast').hidden=false;clearTimeout(toastTimer);toastTimer=setTimeout(()=>$('toast').hidden=true,4000)}
async function upload(input,kind,droppedFile){
 if(state.running||uploading)return;
 const file=droppedFile||input.files[0];if(!file)return;if(kind==='document')documentId='';else projectId='';
 const note=$(kind==='document'?'upload-note':'project-note');
 if(kind==='document')$('drop-subtitle').textContent='or browse files';
 if(file.size>16*1024*1024){note.textContent='File is larger than 16 MB. Split it and upload again.';input.value='';return;}
 uploading++;render();note.textContent='Reading '+file.name+'…';
 try{
  const response=await fetch('/api/upload',{method:'POST',credentials:'same-origin',headers:{'X-AuditPilot-Key':key,'X-AuditPilot-Filename':encodeURIComponent(file.name),'Content-Type':'application/octet-stream'},body:file});
  const data=await response.json();if(!response.ok)throw new Error(data.error||'Upload failed');
  if(kind==='source'&&data.kind!=='source')throw new Error('Upload a ZIP containing source code.');
  if(kind==='document'&&data.kind==='source'){projectId=data.id;note.textContent=file.name+' ready as source project. Built-in testing prompt will be used.';}
<<<<<<< HEAD
  else if(data.kind==='document'){documentId=data.id;note.textContent=file.name+' ready · '+data.sections.length+' sections identified. The 28 quality checks remain included. Copy prompt copies the workflow-document generation instructions.';}
=======
  else if(data.kind==='document'){documentId=data.id;note.textContent=file.name+' ready · '+data.sections.length+' sections identified. Fixed quality checks remain included; copy prompt copies document text.';}
>>>>>>> origin/main
  else{projectId=data.id;note.textContent=file.name+' ready for source inspection.';}
  if(kind==='document')$('drop-subtitle').textContent=file.name;
  toast('File analyzed and ready.');
 }catch(e){note.textContent=e.message+' File was not used. '+(kind==='document'?'Built-in testing prompt remains selected.':'Select a valid source ZIP or use a local folder.');input.value='';toast('Upload could not be analyzed.');}
 finally{uploading--;render();}
}
$('document').addEventListener('change',()=>upload($('document'),'document'));
const documentDrop=$('document-drop');
for(const event of ['dragenter','dragover'])documentDrop.addEventListener(event,e=>{e.preventDefault();e.stopPropagation();if(e.dataTransfer)e.dataTransfer.dropEffect=state.running||uploading?'none':'copy';if(!state.running&&!uploading)documentDrop.classList.add('drag-active');});
documentDrop.addEventListener('dragleave',e=>{if(!documentDrop.contains(e.relatedTarget))documentDrop.classList.remove('drag-active');});
documentDrop.addEventListener('drop',e=>{e.preventDefault();e.stopPropagation();documentDrop.classList.remove('drag-active');if(state.running||uploading)return;const files=e.dataTransfer?.files;if(!files?.length)return;if(files.length!==1){toast('Drop one testing document at a time.');return;}const input=$('document');input.value='';upload(input,'document',files[0]);});
// Prevent a file accidentally dropped outside the upload zone from navigating away.
for(const event of ['dragover','drop'])window.addEventListener(event,e=>{if(Array.from(e.dataTransfer?.types||[]).includes('Files'))e.preventDefault();});
$('project').addEventListener('change',()=>upload($('project'),'source'));
$('copy-prompt').addEventListener('click',async()=>{
 try{
<<<<<<< HEAD
  const data=await api('/api/prompt');
=======
  const data=await api('/api/prompt'+(documentId?'?document='+encodeURIComponent(documentId):''));
>>>>>>> origin/main
  try{await navigator.clipboard.writeText(data.text)}catch(e){
   const field=document.createElement('textarea');field.value=data.text;field.className='clipboard-fallback';document.body.append(field);field.focus();field.select();const copied=document.execCommand('copy');field.remove();if(!copied)throw new Error('Clipboard access was denied. Allow clipboard access in your browser.');
  }
  toast('Prompt copied to clipboard.');$('copy-prompt').textContent='Copied!';setTimeout(()=>$('copy-prompt').textContent='Copy prompt',2500);
 }catch(e){toast('Could not copy: '+e.message)}
});
<<<<<<< HEAD
let taskSignature='';
function renderDocumentTasks(){
 const signature=(state.run_id||'')+'|'+state.checks.length+'|'+(state.document_tasks||[]).length+'|'+JSON.stringify(state.document_execution||[]);if(signature===taskSignature)return;taskSignature=signature;
=======
function renderDocumentTasks(){
>>>>>>> origin/main
 const rows=state.document_tasks||[],sections=rows.filter(t=>t.kind==='document_section'||t.id.startsWith('DOC-')),body=$('tasks');body.replaceChildren();
 const actual=rows.filter(t=>t.kind==='execution'||!t.id.startsWith('DOC-'));
 // Raw checks are always available, even when document indexing/reporting was blocked.
 const executed=actual.length?actual:state.checks.map(c=>({id:c.id,title:c.title,checked:['Passed','Failed','Needs Review'].includes(c.status),status:['Passed','Failed','Needs Review'].includes(c.status)?'Completed':c.status,outcome:c.status,reason:c.actual}));
 for(const t of executed){const tr=document.createElement('tr'),done=['Passed','Failed','Needs Review'].includes(t.outcome);cell(tr,done?'☑ Completed':t.outcome==='Skipped'?'Skipped':'Blocked',done?'task-complete':'');cell(tr,labels[t.outcome]||t.outcome||'—');cell(tr,t.id+' · '+t.title);cell(tr,t.reason);body.append(tr);}
 if(!executed.length)empty(body,'No actual checks have run yet. See Testing Chrome status above for startup issues.',4);
 const documentBody=$('document-requirements');documentBody.replaceChildren();
<<<<<<< HEAD
 for(const t of state.document_execution||[]){const tr=document.createElement('tr');cell(tr,(t.status==='Passed'||t.status==='Failed'?'☑ ':'')+(t.name||t.path||t.id));cell(tr,t.status);cell(tr,t.reason+(t.cleanup?' Cleanup: '+t.cleanup:''));documentBody.append(tr);}
 for(const t of sections){const tr=document.createElement('tr'),titleCell=cell(tr,t.title);if(t.requirements?.length){const detail=document.createElement('details'),summary=document.createElement('summary'),list=document.createElement('ul');summary.textContent=t.requirements.length+' requested items';for(const item of t.requirements){const li=document.createElement('li');li.textContent=item;list.append(li)}detail.append(summary,list);titleCell.append(detail)}cell(tr,t.related_checks?.length?t.related_checks.length+' related observations; full coverage unverified':'No matching execution evidence');cell(tr,t.reason);documentBody.append(tr);}
 if(!sections.length&&!(state.document_execution||[]).length)empty(documentBody,'No document sections indexed yet.',3);
=======
 for(const t of sections){const tr=document.createElement('tr'),titleCell=cell(tr,t.title);if(t.requirements?.length){const detail=document.createElement('details'),summary=document.createElement('summary'),list=document.createElement('ul');summary.textContent=t.requirements.length+' requested items';for(const item of t.requirements){const li=document.createElement('li');li.textContent=item;list.append(li)}detail.append(summary,list);titleCell.append(detail)}cell(tr,t.related_checks?.length?t.related_checks.length+' related observations; full coverage unverified':'No matching execution evidence');cell(tr,t.reason);documentBody.append(tr);}
 if(!sections.length)empty(documentBody,'No document sections indexed yet.',3);
>>>>>>> origin/main
 const done=state.checks.filter(c=>['Passed','Failed','Needs Review'].includes(c.status)).length,blocked=state.checks.filter(c=>c.status==='Blocked').length,skipped=state.checks.filter(c=>c.status==='Skipped').length;
 counter('completed-checks',done);
 $('completion').textContent=done+' checks completed · '+blocked+' blocked · '+skipped+' skipped. Completion and pass/fail are separate.';
 $('task-summary').textContent=done+' actual checks completed. '+(state.summary?.Passed||0)+' passed; '+(state.summary?.Failed||0)+' failed; '+(state.summary?.['Needs Review']||0)+' need review.';
 $('document-coverage-summary').textContent=sections.length+' document sections — requested coverage and remaining work';
}
function renderBrowser(){
<<<<<<< HEAD
 const browser=state.browser_status||{};$('browser-state').textContent=browser.status||'Not started';$('browser-info').textContent=browser.message||'Testing Chrome is optional to view. Use View testing flow during a URL assessment.';
 $('browser-panel').classList.toggle('browser-failed',browser.status==='Failed');$('show-browser-current').disabled=!state.running||browser.status!=='Open';
}

let issueSignature='';
function renderIssues(){const signature=(state.run_id||'')+JSON.stringify(state.developer_issues||[]);if(signature===issueSignature)return;issueSignature=signature;const body=$('issues');body.replaceChildren();let n=0;for(const c of (state.developer_issues||[])){const row=document.createElement('tr');cell(row,c.sno+' · '+c.title);cell(row,c.layer+' · '+c.occurrences+' occurrence(s)');cell(row,c.severity);cell(row,c.module);cell(row,c.actual+' Expected: '+c.expected+' Steps: '+c.steps_to_reproduce);row.addEventListener('click',()=>{const original=state.checks.find(x=>x.id===c.id);if(original){tab('checks');details(original)}});body.append(row);n++;}$('issue-counts').textContent=n+' unique issues · '+(state.issue_summary?.occurrences||0)+' recorded occurrences';if(!n)empty(body,'No confirmed defects recorded. This does not prove full coverage.');}
=======
 const browser=state.browser_status||{};$('browser-state').textContent=browser.status||'Not started';$('browser-info').textContent=browser.message||'Provide a URL to open visible testing Chrome. Source-only analysis does not open a browser.';
 $('browser-panel').classList.toggle('browser-failed',browser.status==='Failed');$('show-browser-current').disabled=!state.running||browser.status!=='Open';
}

function renderIssues(){const body=$('issues');body.replaceChildren();let n=0;for(const c of (state.developer_issues||[])){const row=document.createElement('tr');cell(row,c.sno+' · '+c.title);cell(row,'Confirmed defect');cell(row,c.severity);cell(row,c.module);cell(row,c.actual+' Expected: '+c.expected+' Steps: '+c.steps_to_reproduce);row.addEventListener('click',()=>{const original=state.checks.find(x=>x.id===c.id);if(original){tab('checks');details(original)}});body.append(row);n++;}if(!n)empty(body,'No confirmed defects recorded. This does not prove full coverage.');}
>>>>>>> origin/main
function renderLiveOverview(){
 const pages=(state.coverage?.pages||[]).filter(p=>p.status!=='Duplicate'),apis=state.api_results||[];
 for(const [id,rows,kind]of[['module-preview',pages,'page'],['endpoint-preview',apis,'api']]){const box=$(id);box.replaceChildren();for(const r of rows.slice(-40)){const li=document.createElement('li'),name=document.createElement('span'),status=document.createElement('span');name.textContent=kind==='page'?r.name:(r.method+' '+r.url);status.textContent=kind==='page'?(r.status==='Queued'?'Waiting':r.status):('HTTP '+(r.status||'pending'));if(kind==='api'&&r.status>=400)status.className='failed';li.append(name,status);box.append(li);}if(!rows.length){const li=document.createElement('li');li.textContent=kind==='page'?'Waiting for application discovery.':'Waiting for API traffic.';box.append(li)}}
}
poll();

function renderTools(){const body=$('tool-runs');body.replaceChildren();const rows=Object.values(state.tool_runs||{});for(const tool of rows){const tr=document.createElement('tr');cell(tr,tool.tool);cell(tr,tool.status);cell(tr,tool.detail);body.append(tr)}if(!rows.length)empty(body,'No advanced tool execution recorded yet.',3);$('approve-baseline').disabled=!!state.running||!state.run_id;$('allow-active').disabled=!!state.running;}
$('approve-baseline').addEventListener('click',async()=>{if(!confirm('Have you reviewed the captured screenshots? Approve all captured page/state/viewport images as the reference for future comparisons?'))return;try{const result=await api('/api/baseline',{});toast(result.approved+' screenshots approved as visual baselines.')}catch(e){toast(e.message)}});

let qualitySignature='';
function renderQuality(){
 const rows=state.quality_checks||[],s=state.quality_summary||{},query=$('quality-search').value.toLowerCase(),filter=$('quality-filter').value;
 $('quality-summary').textContent=`${s.total||rows.length} fixed checks · ${s.completed||0} completed observations (${s.passed||0} passed, ${s.failed||0} failed, ${s.review||0} need review) · ${s.blocked||0} blocked · ${s.not_applicable||0} not applicable to observed scope · ${s.waiting||0} waiting`;
 const signature=JSON.stringify(rows)+query+filter;if(signature===qualitySignature)return;qualitySignature=signature;
 const body=$('quality-checks');body.replaceChildren();
 for(const item of rows){
  if(filter!=='All fixed checks'&&filter!==item.execution&&filter!==item.verdict)continue;
  if(![item.id,item.title,item.reason,item.scope].join(' ').toLowerCase().includes(query))continue;
  const tr=document.createElement('tr'),first=cell(tr,item.id+' · '+item.title),source=document.createElement('small');source.className='quality-source';source.textContent=item.source_sheet+'!'+item.source_cell;first.append(source);
  cell(tr,item.execution==='Completed'?'☑ Completed':item.execution,item.execution==='Completed'?'task-complete':'');cell(tr,item.verdict);
  cell(tr,item.reason+' Scope: '+item.scope);const evidence=cell(tr,item.observations+' observations. ');
<<<<<<< HEAD
  if(item.related_checks?.length){const b=document.createElement('button');b.type='button';b.textContent='View evidence ('+item.related_checks.length+')';b.addEventListener('click',()=>{const c=state.checks.find(c=>c.id===item.related_checks[0]);if(c){$('filter').value='Failed';$('area').value='All areas';tab('checks');details(c)}});evidence.append(b);const ids=document.createElement('small');ids.className='quality-source';ids.textContent=item.related_checks.join(', ');evidence.append(ids)}
=======
  if(item.related_checks?.length){const b=document.createElement('button');b.type='button';b.textContent='View evidence ('+item.related_checks.length+')';b.addEventListener('click',()=>{const c=state.checks.find(c=>c.id===item.related_checks[0]);if(c){$('filter').value='All outcomes';$('area').value='All areas';tab('checks');details(c)}});evidence.append(b);const ids=document.createElement('small');ids.className='quality-source';ids.textContent=item.related_checks.join(', ');evidence.append(ids)}
>>>>>>> origin/main
  body.append(tr);
 }
 if(!body.children.length)empty(body,rows.length?'No fixed checks match these filters.':'Loading the permanent quality checklist.',5);
}
for(const id of ['quality-search','quality-filter'])$(id).addEventListener(id==='quality-search'?'input':'change',renderQuality);
<<<<<<< HEAD

$('filter').value='Failed';tab('issues');

function renderCaseDetails(box,c,layer,regression){
 if(!c)return;
 const heading=document.createElement('h4');heading.textContent='Executed test case details';box.append(heading);
 for(const [label,value] of [['Page',c.page_url],['Module',c.module],['Scenario',c.scenario],['Area',layer],['Regression',regression],['Preconditions',c.preconditions],['Test inputs',c.inputs],['Role',c.role],['Screen size',c.viewport],['Started',c.started],['Finished',c.finished],['Record / d_in proof',c.record],['Verification scope',c.verification_scope]]){
  if(value===undefined)continue;const p=document.createElement('p'),b=document.createElement('strong');b.textContent=label+': ';p.append(b,document.createTextNode(typeof value==='object'?JSON.stringify(value):String(value)));box.append(p);
 }
 const list=document.createElement('ol');
 for(const step of c.steps||[]){const item=document.createElement('li');item.textContent=step.status+' — '+step.action+' — '+(step.target||'');const info=document.createElement('pre');info.className='case-evidence';info.textContent=JSON.stringify({input:step.input,expected:step.expected,actual:step.actual,api:step.api,evidence:step.evidence},null,2);item.append(info);list.append(item);}box.append(list);
}
let executionSignature='';
function renderExecution(){
 const records=state.executed_cases||[],signature=JSON.stringify([records,state.regression]);if(signature===executionSignature)return;executionSignature=signature;
 const box=$('workflow-execution'),opened=new Set([...box.querySelectorAll('details[open]')].map(x=>x.dataset.caseId));box.replaceChildren();
 for(const c of records){const item=document.createElement('details'),title=document.createElement('summary');title.textContent=c.status+' · '+c.scenario+(c.record?.id?' · record '+c.record.id:'');item.dataset.caseId=c.id;item.open=c.status==='Running'||opened.has(c.id);item.append(title);renderCaseDetails(item,c);box.append(item);}
 if(!records.length)box.textContent='Actual UI/API workflow steps and record IDs appear here while testing.';
 $('regression-info').textContent=state.regression?state.regression.status+(state.regression.baseline_run?' · baseline '+state.regression.baseline_run:''):'Regression comparison requires a prior comparable run and an established role.';
}
=======
>>>>>>> origin/main
