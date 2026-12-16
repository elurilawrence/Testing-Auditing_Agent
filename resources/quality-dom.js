() => {
 const visible=e=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);return r.width>0&&r.height>0&&s.display!=='none'&&s.visibility!=='hidden'&&Number(s.opacity)!==0};
 const els=[...document.querySelectorAll('body *')].slice(0,5000).filter(visible),leaves=els.filter(e=>!e.children.length&&!e.matches('script,style,textarea,input'));
 const path=e=>{const parts=[];for(let p=e;p&&p!==document.documentElement;p=p.parentElement){let n=1;for(let s=p.previousElementSibling;s;s=s.previousElementSibling)if(s.tagName===p.tagName)n++;parts.unshift(p.tagName.toLowerCase()+':nth-of-type('+n+')')}return 'html > '+parts.join(' > ')};
<<<<<<< HEAD
 const masks=new Set();let unmasked=0,emails=0;
=======
 const body=(document.body?.innerText||'').slice(0,500000),masks=new Set();let unmasked=0,emails=0;
>>>>>>> origin/main
 for(const e of leaves){const text=(e.innerText||'').slice(0,3000),near=(e.parentElement?.innerText||'').slice(0,350);
  if(/aadha+a?r|aadhar/i.test(text+' '+near)&&/\b\d{4}[ -]?\d{4}[ -]?\d{4}\b/.test(text)){unmasked++;if(masks.size<60)masks.add(path(e))}
  if(/[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}/i.test(text)){emails++;if(masks.size<60)masks.add(path(e))}
 }
 const fields=els.filter(e=>e.matches('input:not([type=hidden]),textarea,select')).slice(0,150),files=fields.filter(e=>e.type==='file');
 const purpose=e=>[e.name,e.id,e.getAttribute('aria-label'),...(e.labels?[...e.labels].map(l=>l.textContent):[])].join(' ');
 const descriptions=fields.filter(e=>/description|remarks|comments/i.test(purpose(e)));
 const images=[...document.images].filter(visible).slice(0,100);
 const sizeMap=new Map(performance.getEntriesByType('resource').map(r=>[r.name,r.encodedBodySize||0]));
<<<<<<< HEAD
=======
 const exports=els.filter(e=>e.matches('a,button,[role=button]')&&(/export|download|print|excel|pdf/i.test((e.textContent||'').slice(0,120)+' '+(e.getAttribute('aria-label')||''))||e.hasAttribute('download')));
 const menu=els.filter(e=>e.matches('nav a,aside a,[role=menuitem]')).slice(0,150);
 const alerts=els.filter(e=>e.matches('[role=alert],[aria-live=assertive]'));
 const grid=els.filter(e=>e.matches('[aria-sort],[role=search],input[type=search],button,a,[role=button]')&&(/search|sort|next page|previous page|pagination|refresh/i.test((e.textContent||'').slice(0,100)+' '+(e.getAttribute('aria-label')||''))||e.matches('[aria-sort],input[type=search]')));
 const textCells=els.filter(e=>e.matches('td,th,label')).slice(0,150),numeric=textCells.filter(e=>/^\s*[\d,.%₹$+-]+\s*$/.test(e.textContent||'')),words=textCells.filter(e=>/[a-z]/i.test(e.textContent||''));
>>>>>>> origin/main
 const external=[...document.querySelectorAll('script[src],link[rel=stylesheet][href]')].filter(e=>{try{return new URL(e.src||e.href,location.href).origin!==location.origin}catch{return false}}).slice(0,200);
 let storageCount=0;for(const store of ['localStorage','sessionStorage']){try{for(let i=0;i<Math.min(window[store].length,500);i++){const key=window[store].key(i);if(/otp|password|secret|token|credential/i.test(key||''))storageCount++}}catch{}}
 return {privacy_selectors:[...masks],unmasked_ids:unmasked,email_candidates:emails,
  directory_index:/^(?:Index of|Directory listing for)\b/i.test((document.querySelector('h1')?.textContent||'').trim()),
<<<<<<< HEAD
  alerts:els.filter(e=>e.matches('[role=alert],[aria-live=assertive]')).length,
  fields:fields.length,required:fields.filter(e=>e.required).length,dropdowns:fields.filter(e=>e.tagName==='SELECT').length,readonly:fields.filter(e=>e.readOnly||e.disabled).length,
  descriptions:descriptions.length,description_without_limit:descriptions.filter(e=>!e.hasAttribute('maxlength')&&!e.getAttribute('aria-describedby')).length,
  file_fields:files.length,file_without_accept:files.filter(e=>!e.accept).length,
  image_count:images.length,images:images.map(e=>({url:e.currentSrc||e.src,bytes:sizeMap.get(e.currentSrc||e.src)||0})),
  image_without_dimensions:images.filter(e=>!(e.hasAttribute('width')&&e.hasAttribute('height'))&&getComputedStyle(e).aspectRatio==='auto').length,
=======
  context_block:!!document.querySelector('[oncontextmenu]'),zone:Intl.DateTimeFormat().resolvedOptions().timeZone||'Unknown',
  busy:els.filter(e=>e.matches('[aria-busy=true],[role=progressbar],.spinner,.loading')).length,
  attribution:/designed[\s\S]{0,40}developed[\s\S]{0,40}amaravathi/i.test(body),favicon:!!document.querySelector('link[rel~=icon][href]'),
  menu_items:menu.length,menu_without_icon:menu.filter(e=>!e.querySelector('svg,img,i,[class*=icon]')).length,alerts:alerts.length,
  grid_controls:grid.length,fields:fields.length,required:fields.filter(e=>e.required).length,dropdowns:fields.filter(e=>e.tagName==='SELECT').length,readonly:fields.filter(e=>e.readOnly||e.disabled).length,
  descriptions:descriptions.length,description_without_limit:descriptions.filter(e=>!e.hasAttribute('maxlength')&&!e.getAttribute('aria-describedby')).length,
  autocomplete_missing:fields.filter(e=>e.matches('input:not([type=button]):not([type=submit]):not([type=file])')&&!e.getAttribute('autocomplete')).length,
  file_fields:files.length,file_without_accept:files.filter(e=>!e.accept).length,downloads:exports.length,explicit_download_names:exports.filter(e=>!!e.getAttribute('download')).length,
  cart:/\bcart\b/i.test(body),image_count:images.length,images:images.map(e=>({url:e.currentSrc||e.src,bytes:sizeMap.get(e.currentSrc||e.src)||0})),
  image_without_dimensions:images.filter(e=>!(e.hasAttribute('width')&&e.hasAttribute('height'))&&getComputedStyle(e).aspectRatio==='auto').length,
  text_cells:words.length,text_not_left:words.filter(e=>!['left','start'].includes(getComputedStyle(e).textAlign)).length,number_cells:numeric.length,number_not_center:numeric.filter(e=>getComputedStyle(e).textAlign!=='center').length,
>>>>>>> origin/main
  external_resources:external.length,external_without_integrity:external.filter(e=>!e.integrity).length,
  auth_fields:fields.some(e=>e.type==='password'||/otp|phone|mobile|username|login|one.time/i.test(purpose(e))),captcha:!!document.querySelector('[class*=captcha],[id*=captcha],iframe[src*=captcha]'),sensitive_storage_keys:storageCount,
  scope_limited:document.querySelectorAll('body *').length>5000||document.images.length>100
 };
}
