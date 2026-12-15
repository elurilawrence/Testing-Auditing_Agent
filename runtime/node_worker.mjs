// Managed tool code only. No uploaded JavaScript, macros, project hooks or generated code are executed.
import fs from 'node:fs';
const config=JSON.parse(fs.readFileSync(0,'utf8'));
console.log=()=>{};console.warn=()=>{};
async function main(){
 if(config.action==='compare'){
  const {PNG}=await import('pngjs');const {default:pixelmatch}=await import('pixelmatch');
  const first=PNG.sync.read(fs.readFileSync(config.baseline)),second=PNG.sync.read(fs.readFileSync(config.current));
  if(first.width!==second.width||first.height!==second.height)return {dimensions_changed:true,baseline:[first.width,first.height],current:[second.width,second.height]};
  const diff=new PNG({width:first.width,height:first.height});
  const pixels=pixelmatch(first.data,second.data,diff.data,first.width,first.height,{threshold:0.15,includeAA:false});
  fs.writeFileSync(config.diff,PNG.sync.write(diff));return {pixels,total:first.width*first.height,ratio:pixels/(first.width*first.height)};
 }
 if(config.action==='lighthouse'){
  const {default:puppeteer}=await import('puppeteer-core');const lighthouse=await import('lighthouse');const {default:desktop}=await import('lighthouse/core/config/desktop-config.js');
  const browser=await puppeteer.connect({browserURL:config.browser_url});
  try{
   const pages=await browser.pages();const page=pages.find(p=>p.url()===config.page_url);if(!page)return {blocked:'Current managed browser page was not found.'};
   const flow=await lighthouse.startFlow(page,{name:'AuditPilot authenticated snapshot',config:desktop});
   await flow.snapshot({name:'Current page; no navigation or refresh'});
   const result=await flow.createFlowResult(),lhr=result.steps[0].lhr;
   return {mode:'snapshot',scores:Object.fromEntries(Object.entries(lhr.categories||{}).map(([k,v])=>[k,v.score])),audits:Object.entries(lhr.audits||{}).filter(([id,a])=>typeof a.score==='number').map(([id,a])=>({id,title:a.title,score:a.score})),limitation:'Snapshot audits of the current page only. No navigation performance score or full business/UI acceptance is claimed.'};
  }finally{browser.disconnect()}
 }
 return {blocked:'Unsupported managed Node task.'};
}
try{process.stdout.write(JSON.stringify(await main()))}catch(e){process.stdout.write(JSON.stringify({blocked:e.name+': managed Node task could not complete.'}))}
