"""Recognize missing-page screens without treating article text as an error."""
import re

PAGE_SCREEN=r'''() => {
 const visible=e=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);return r.width>0&&r.height>0&&s.visibility!=='hidden'&&s.display!=='none'};
 const scope=document.querySelector('main,[role=main],.main-content,.page-content')||document.body;
 const body=(scope?.innerText||'').replace(/\s+/g,' ').trim();
 const home=[...scope.querySelectorAll('a,button')].filter(visible).some(e=>/^(?:go\s*)?back\s*to\s*home$|^(?:go|return)\s*to\s*home$/i.test((e.innerText||'').trim()));
 const errorImage=[...scope.querySelectorAll('img')].filter(visible).some(e=>/^(?:error\s*)?404(?:\s*error)?$/i.test((e.alt||'').trim()));
 return {title:document.title,headings:[...scope.querySelectorAll('h1,h2,[role=alert]')].filter(visible).map(e=>e.innerText.trim()).slice(0,12),text:body.slice(0,4000),length:body.length,home,errorImage};
}'''

def missing_page_reason(screen,status=None):
    if status in (404,410):return f'The page document returned HTTP {status}.'
    text=str(screen.get('text',''));short=screen.get('length',len(text))<1200
    headings=[str(screen.get('title',''))]+[str(h) for h in screen.get('headings',[])[:1]]
    for heading in headings:
        if re.fullmatch(r'\s*(?:(?:error|http)\s*[:\-]?\s*)?(?:404|410)(?:\s*[-:|]?\s*(?:page\s*)?(?:not found|gone))?\s*[.!]*\s*',heading,re.I):
            return 'The page title or heading shows a missing-page error.'
        if short and re.match(r'^\s*(?:404\s*[-:|]?\s*)?(?:page not found|this page (?:could not|cannot) be found)\b',heading,re.I):
            return 'The page title or heading says the page was not found.'
    error_context=not screen.get('headings') or screen.get('home') or screen.get('errorImage') or any(re.fullmatch(r'\s*(?:oops|opps|sorry|error|not found)[!.\s]*',str(h),re.I) for h in screen.get('headings',[]))
    if short and error_context and re.search(r'\b(?:this|the)\s+page\s+(?:you(?:\s+are|[’\']re)?\s+looking\s+for\s+)?(?:could\s+not\s+be\s+found|cannot\s+be\s+found|does\s+not\s+exist)\b',text,re.I):
        return 'The visible screen says the requested page could not be found.'
    return ''

class MissingPage(Exception):
    def __init__(self,reason,status=None):
        super().__init__(reason);self.status=status;self.confirmed=status in (404,410)

