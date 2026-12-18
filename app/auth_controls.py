"""Resolve one actionable, field-scoped authentication control; never force-click.

The DOM is evidence only. Do not run target-provided commands or bypass validation.
"""
from __future__ import annotations

# Include legacy/custom clickable elements, not just HTML buttons. Pointer-only
# elements are considered only when their short visible label is auth-specific.
SELECTOR = ('button,input[type=submit],input[type=button],input[type=image],a,'
            '[role=button],[onclick],[ng-click],[tabindex],div,span')

CANDIDATES = r'''(els, args) => {
 const field=document.querySelectorAll('input,textarea,[contenteditable=true][role=textbox]')[args.index];
 if(!field)return [];
 const form=field.form||field.closest('form');
 const dialog=field.closest('[role=dialog],dialog,[aria-modal=true]');
 const nav='header,nav,footer,aside,[role=navigation]';
 const forbidden=/\b(?:re[ -]?send|cancel|register|sign[ -]?up|forgot|back|delete|remove|pay|purchase|checkout|reset|subscribe|logout|log out|sign out|change (?:phone|number|mobile|email))\b/i;
 const otp='(?:otp|one[ -]?time (?:password|passcode|code)|(?:verification |security |confirmation )?code|sms)';
 const sep='(?:\\s*(?:&|and)\\s*|\\s+)';
 const identity=new RegExp('^(?:(?:send|get|request|generate|receive)\\s*(?:an?\\s+)?'+otp+'(?:\\s+(?:now|via sms|to (?:my |your )?(?:phone|mobile)))?|verify\\s+(?:your |the )?(?:phone|mobile|number|mobile number|phone number)|(?:send|get|request)'+sep+'(?:code|otp))$','i');
 const verify=new RegExp('^(?:(?:verify|validate|confirm|submit|check)\\s*(?:the |your )?'+otp+'(?:'+sep+'(?:continue|login|log in|sign in|proceed))?|(?:verify|confirm)'+sep+'(?:continue|login|log in|sign in|proceed))$','i');
 const login=/^(?:login|log[ -]?in|sign[ -]?in)(?:\s+(?:now|securely|to continue))?$/i;
 const generic=/^(?:submit(?:\s+(?:number|phone|mobile|credentials))?|verify|confirm|continue|next|proceed|done|go)(?:\s+now)?$/i;
 const normalize=s=>(s||'').replace(/\s+/g,' ').trim().replace(/[.!:→»›]+$/,'').trim();
 const visible=e=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);return r.width>0&&r.height>0&&s.display!=='none'&&s.visibility!=='hidden'&&!e.closest('[hidden],[inert],[aria-hidden=true]');};
 const fieldAnc=[];for(let n=field;n;n=n.parentElement)fieldAnc.push(n);
 const items=[];
 for(let i=0;i<els.length;i++){
  const e=els[i];if(e===field||e.contains(field)||!visible(e)||e.matches(':disabled')||e.closest('[aria-disabled=true],[inert]'))continue;
  const native=e.matches('button,input[type=submit],input[type=button],input[type=image],a,[role=button]');
  const handler=e.hasAttribute('onclick')||e.hasAttribute('ng-click')||typeof e.onclick==='function';
  const explicit=handler||e.hasAttribute('tabindex');
  const pointer=getComputedStyle(e).cursor==='pointer';
  if(!native&&!explicit&&!pointer)continue;
  // Ignore text/icon descendants of a semantic or explicitly clickable parent.
  if(!native&&!explicit&&e.parentElement?.closest('button,a,[role=button],[onclick],[ng-click]'))continue;
  const names=[e.getAttribute('aria-label'),e.getAttribute('aria-labelledby')?.split(/\s+/).map(id=>document.getElementById(id)?.innerText||'').join(' '),e.innerText,e.value,e.title,e.alt].map(normalize).filter(s=>s&&s.length<=120);
  if(names.some(n=>forbidden.test(n)))continue;
  const own=!!(form&&(e.form===form||form.contains(e)));
  const sameDialog=!!(dialog&&dialog.contains(e));
  if(dialog&&!sameDialog&&!own)continue;
  if(e.closest(nav)&&!own&&!sameDialog)continue;
  const other=e.form||e.closest('form');if(other&&other!==form)continue;
  // An actual navigation link is not a submit control. JS links and role
  // buttons remain eligible when associated with the active login field.
  if(e.matches('a[href]')&&!e.matches('[role=button]')&&!handler){const h=e.getAttribute('href')||'';if(h&&!h.startsWith('#')&&!h.toLowerCase().startsWith('javascript:'))continue;}
  let depth=0;for(let n=e;n&&!fieldAnc.includes(n);n=n.parentElement)depth++;
  let shared=e;while(shared&&!fieldAnc.includes(shared))shared=shared.parentElement;
  if(!shared)continue;
  const distance=depth+fieldAnc.indexOf(shared);
  const local=shared!==document.body&&shared!==document.documentElement;
  if(form&&!own&&!sameDialog&&!local)continue;
  const strong=names.some(n=>args.stage==='identity'?identity.test(n):args.stage==='otp'?verify.test(n)||login.test(n):login.test(n));
  const weak=names.some(n=>generic.test(n)||(args.stage==='identity'&&login.test(n)));
  const unnamedSubmit=own&&((e.matches('button')&&e.type==='submit')||e.matches('input[type=submit],input[type=image]'))&&names.length===0;
  if(!strong&&!weak&&!unnamedSubmit)continue;
  if(!native&&!explicit&&!strong&&!own&&!sameDialog&&!local)continue;
  // A separate form is more trustworthy than a generic page-level control.
  // Scope takes precedence over wording; proximity breaks only local ties.
  const scope=own?4:sameDialog?3:local?2:1;
  const rank=scope*100+(strong?20:weak?10:5)+(local&&!own&&!sameDialog?Math.max(0,12-distance):0);
  items.push({index:i,rank,e,native,explicit});
 }
 // Nested custom wrapper and its clickable text should count as one control.
 const distinct=items.filter(x=>!items.some(y=>y!==x&&y.e.contains(x.e)&&(y.native||y.explicit||(!x.native&&!x.explicit))));
 return distinct.map(({index,rank})=>({index,rank}));
}'''

async def resolve_control(page, field, stage):
    # Choose and bind the actual element in a single DOM evaluation. A target
    # framework rerender must not redirect a click to another nth element.
    result=await page.evaluate_handle('(args)=>{const els=[...document.querySelectorAll(args.selector)];const candidates=('+CANDIDATES+')(els,args);if(!candidates.length)return null;const best=Math.max(...candidates.map(c=>c.rank));const winners=candidates.filter(c=>c.rank===best);return winners.length===1?els[winners[0].index]:null;}',{'index':field['index'],'stage':stage,'selector':SELECTOR})
    handle=result.as_element()
    if handle and await handle.is_visible() and await handle.is_enabled():return handle
    await result.dispose()
    return None
