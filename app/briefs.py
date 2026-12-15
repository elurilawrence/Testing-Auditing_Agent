"""Bounded local document decoding. Uploaded material is data, never executable instructions."""
from __future__ import annotations
import io,json,re,stat,sys,zipfile
from pathlib import Path,PurePosixPath
from html.parser import HTMLParser

MAX_UPLOAD=16*1024*1024
MAX_TEXT=1_000_000
TEXT={'.txt','.md','.markdown','.csv','.json','.yaml','.yml','.xml','.html','.htm','.log','.rst','.ini','.toml'}
OFFICE={'.docx','.xlsx','.pptx','.odt','.ods','.odp'}
SUPPORTED='TXT, Markdown, CSV, JSON, YAML, XML, HTML, RTF, text PDF, DOCX, XLSX, PPTX, ODT/ODS/ODP; ZIP for source projects'

class TextHTML(HTMLParser):
    def __init__(self):super().__init__();self.parts=[];self.ignore=0
    def handle_starttag(self,tag,attrs):
        if tag in ('script','style'):self.ignore+=1
        if tag in ('p','div','li','h1','h2','h3','tr','br'):self.parts.append('\n')
    def handle_endtag(self,tag):
        if tag in ('script','style'):self.ignore=max(0,self.ignore-1)
    def handle_data(self,data):
        if not self.ignore:self.parts.append(data)

def checked_members(z,max_entries=5000,max_bytes=100*1024*1024):
    infos=z.infolist()
    if len(infos)>max_entries:raise ValueError('Archive contains too many entries (maximum 5000).')
    total=0;seen=set()
    for i in infos:
        name=i.filename.replace('\\','/');p=PurePosixPath(name)
        if p.is_absolute() or '..' in p.parts or ':' in name or '\x00' in name or any(part.endswith(('.', ' ')) or re.fullmatch(r'(?i)(?:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?',part) for part in p.parts):raise ValueError('Archive contains an unsafe path.')
        if stat.S_ISLNK(i.external_attr>>16):raise ValueError('Archive links are not supported.')
        if i.flag_bits&1:raise ValueError('Encrypted archives are not supported.')
        key=name.casefold()
        if key in seen:raise ValueError('Archive contains duplicate or case-colliding paths.')
        seen.add(key);total+=i.file_size
        if total>max_bytes or i.file_size>16*1024*1024 or (i.file_size>1024*1024 and i.file_size/max(1,i.compress_size)>150):raise ValueError('Archive exceeds safe expansion limits.')
    return infos

def decode_document(path):
    path=Path(path);ext=path.suffix.lower()
    if path.stat().st_size>MAX_UPLOAD:raise ValueError('Document is larger than 16 MB.')
    raw=path.read_bytes();text=''
    if ext in TEXT:
        try:text=raw.decode('utf-16' if raw.startswith((b'\xff\xfe',b'\xfe\xff')) else 'utf-8-sig')
        except UnicodeDecodeError:raise ValueError('Text encoding is not UTF-8 or UTF-16. Save as UTF-8 and upload again.')
        if '\x00' in text:raise ValueError('Binary file cannot be read as a text document.')
        if ext in {'.html','.htm'}:
            h=TextHTML();h.feed(text);text=''.join(h.parts)
        elif ext=='.xml':
            from lxml import etree
            root=etree.fromstring(raw,etree.XMLParser(resolve_entities=False,no_network=True,load_dtd=False));text='\n'.join(root.itertext())
    elif ext in OFFICE:
        from lxml import etree
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            members=checked_members(z,max_bytes=40*1024*1024)
            if ext=='.docx':names=[i.filename for i in members if re.fullmatch(r'word/(document|header\d+|footer\d+|footnotes|endnotes)\.xml',i.filename)]
            elif ext=='.xlsx':names=[i.filename for i in members if i.filename=='xl/sharedStrings.xml' or re.fullmatch(r'xl/worksheets/sheet\d+\.xml',i.filename)]
            elif ext=='.pptx':names=[i.filename for i in members if re.fullmatch(r'ppt/slides/slide\d+\.xml',i.filename)]
            else:names=['content.xml'] if 'content.xml' in z.namelist() else []
            parts=[]
            if ext=='.xlsx':
                parser=etree.XMLParser(resolve_entities=False,no_network=True,load_dtd=False)
                strings=[]
                if 'xl/sharedStrings.xml' in z.namelist():
                    sr=etree.fromstring(z.read('xl/sharedStrings.xml'),parser)
                    strings=[''.join(si.itertext()) for si in sr]
                for name in sorted(n for n in names if '/worksheets/' in n):
                    root=etree.fromstring(z.read(name),parser)
                    for row in root.xpath('//*[local-name()="row"]'):
                        values=[]
                        for cell in row:
                            raw_value=''.join(cell.xpath('./*[local-name()="v"]/text()'))
                            if cell.get('t')=='s':
                                try:raw_value=strings[int(raw_value)]
                                except (ValueError,IndexError):raise ValueError('Invalid spreadsheet shared string index.')
                            elif cell.get('t')=='inlineStr':raw_value=''.join(cell.itertext())
                            values.append(raw_value)
                        parts.append(' | '.join(values))
                names=[]
            for name in sorted(names,key=lambda n:[int(t) if t.isdigit() else t for t in re.split(r'(\d+)',n)]):
                root=etree.fromstring(z.read(name),etree.XMLParser(resolve_entities=False,no_network=True,load_dtd=False))
                # Preserve paragraph boundaries for heading/checklist detection; never follow external relationships.
                lines=root.xpath('//*[local-name()="p" or local-name()="row" or local-name()="table-row"]')
                parts.extend(''.join(n.itertext()) for n in lines) if lines else parts.extend(root.itertext())
            text='\n'.join(parts)
    elif ext=='.pdf':
        from pypdf import PdfReader
        reader=PdfReader(io.BytesIO(raw),strict=False)
        if reader.is_encrypted:raise ValueError('Password-protected PDF: upload an unlocked copy.')
        if len(reader.pages)>300:raise ValueError('PDF exceeds 300 pages. Split it into smaller documents.')
        parts=[];total=0
        for page in reader.pages:
            content=page.get_contents()
            if content and len(content.get_data())>8*1024*1024:raise ValueError('PDF page is too complex for bounded parsing.')
            part=page.extract_text() or '';total+=len(part)
            if total>MAX_TEXT:raise ValueError('Extracted text exceeds 1 million characters. Split the document.')
            parts.append(part)
        text='\n'.join(parts)
    elif ext=='.rtf':
        from striprtf.striprtf import rtf_to_text
        text=rtf_to_text(raw.decode('latin-1'))
    else:raise ValueError('Unsupported format. '+SUPPORTED+'. Images/scans need OCR; legacy DOC needs conversion to DOCX.')
    text=text.replace('\r\n','\n').strip()
    if len(text)>MAX_TEXT:raise ValueError('Extracted text exceeds 1 million characters. Split the document.')
    if not text:raise ValueError('No readable text found. Image-only/scanned documents need OCR before upload.')
    return text

def outline(text):
    rows=[];current=None
    markdown=bool(re.search(r'^#{1,6}\s+\d+[.)]\s+',text,re.M))
    for line_no,line in enumerate(text.splitlines(),1):
        match=re.match(r'^\s*(?:#{1,6}\s*)?(\d{1,3})[.)]\s+(.{3,180})$',line)
        heading=re.match(r'^\s*#{1,6}\s+(.{3,180})$',line)
        if (match or heading) and (not markdown or (match and line.lstrip().startswith('#'))):
            title=match.group(2) if match else heading.group(1)
            if not match and rows: # Markdown headings without numbers are also valid tasks.
                pass
            current={'id':f'DOC-{len(rows)+1:03d}','title':title,'line':line_no,'requirements':[]}
            rows.append(current)
        elif current and re.match(r'^\s*[-*•]\s+',line):
            if len(current['requirements'])>=500:raise ValueError('A section exceeds 500 requested items. Split the document.')
            item=re.sub(r'^\s*[-*•]\s+','',line).strip()
            if len(item)>2000:raise ValueError('A requested item exceeds 2000 characters. Split it into smaller requirements.')
            current['requirements'].append(item)
        if len(rows)>=500:raise ValueError('More than 500 document sections. Split the document.')
    if not rows:
        for n,line in enumerate(text.splitlines(),1):
            if line.strip():rows.append({'id':f'DOC-{len(rows)+1:03d}','title':line.strip()[:180],'line':n,'requirements':[]})
            if len(rows)>=200 and any(x.strip() for x in text.splitlines()[n:]):raise ValueError('Document has more than 200 unstructured lines. Add numbered headings or split it; remaining text was not silently omitted.')
    return rows

def extract_project(archive,destination):
    """No code execution; shared recursive budgets, zip-slip/link/bomb protection."""
    dest=Path(destination);dest.mkdir(parents=True,exist_ok=True);budget={'files':0,'bytes':0};gaps=[]
    def unpack(path,folder,depth):
        with zipfile.ZipFile(path) as z:
            infos=checked_members(z)
            for i in infos:
                budget['files']+=1;budget['bytes']+=i.file_size
                if budget['files']>5000 or budget['bytes']>100*1024*1024:raise ValueError('Nested archive exceeds 5000 files / 100 MB total.')
                out=folder.joinpath(*PurePosixPath(i.filename.replace('\\','/')).parts)
                if i.is_dir():out.mkdir(parents=True,exist_ok=True);continue
                out.parent.mkdir(parents=True,exist_ok=True)
                with out.open('xb') as target:target.write(z.read(i))
                if out.suffix.lower()=='.zip':
                    if depth<2:unpack(out,out.with_name(out.name+'.contents'),depth+1)
                    else:gaps.append(str(out.relative_to(dest))+': nested depth limit reached')
    unpack(archive,dest,0)
    return gaps

if __name__=='__main__':
    try:
        if sys.argv[1]=='extract':result={'gaps':extract_project(sys.argv[2],sys.argv[3])}
        else:
            text=decode_document(sys.argv[2]);result={'text':text,'sections':outline(text)}
        print(json.dumps(result,ensure_ascii=True))
    except Exception as e:print(json.dumps({'error':str(e)[:350]}));sys.exit(1)
