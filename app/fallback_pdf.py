"""Streaming, dependency-free issues PDF. No subprocess, fonts download or layout engine.
Only one page's lines/content are held at a time. PDF objects and the cross-reference
index are written directly to an atomic temporary output. Original UTF-8 results
remain unchanged; unsupported standard-font characters are explicitly escaped.
"""
import os,re,tempfile,unicodedata,zlib
from pathlib import Path
from functional_report import functional_rows, HEADERS, plain

PDF_LAYOUT_MARKER = b"% AuditPilot functional table v4 coverage"

# Standard PDF Helvetica glyph widths, in thousandths of an em (ASCII 32-126).
_WIDTHS = (
    (278, 278, 355, 556, 556, 889, 667, 191, 333, 333, 389, 584, 278, 333, 278, 278,
     556, 556, 556, 556, 556, 556, 556, 556, 556, 556, 278, 278, 584, 584, 584, 556,
     1015, 667, 667, 722, 722, 667, 611, 778, 722, 278, 500, 667, 556, 833, 722, 778,
     667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 278, 278, 278, 469, 556,
     333, 556, 556, 500, 556, 556, 278, 556, 556, 222, 222, 500, 222, 833, 556, 556,
     556, 556, 333, 500, 278, 556, 500, 722, 500, 500, 500, 334, 260, 334, 584,),
    (278, 333, 474, 556, 556, 889, 722, 238, 333, 333, 389, 584, 278, 333, 278, 278,
     556, 556, 556, 556, 556, 556, 556, 556, 556, 556, 333, 333, 584, 584, 584, 611,
     975, 722, 722, 722, 722, 667, 611, 778, 722, 278, 556, 722, 611, 833, 722, 778,
     667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 333, 278, 333, 584, 556,
     333, 556, 611, 556, 611, 556, 333, 611, 611, 278, 278, 556, 278, 889, 611, 611,
     611, 611, 389, 556, 333, 611, 556, 778, 556, 556, 500, 389, 280, 389, 584,),
)

def _wrap(paragraph, max_width, bold):
    widths=_WIDTHS[bold]
    def measure(value):
        return sum(widths[ord(c)-32] if ' ' <= c <= '~' else 1000 for c in value)
    current=''
    used=0
    for word in re.findall(r'\S+',paragraph):
        width=measure(word)
        if current and used+width+widths[0]>max_width:
            yield current
            current=''
            used=0
        if width>max_width:
            for char in word:
                char_width=measure(char)
                if used+char_width>max_width:
                    yield current
                    current=''
                    used=0
                current+=char
                used+=char_width
            continue
        if current:
            current+=' '
            used+=widths[0]
        current+=word
        used+=width
    if current or not paragraph.strip():yield current

def _text(value):
    s=unicodedata.normalize('NFC',str(value)).replace('\t','    ')
    return ''.join(c if c=='\n' or (ord(c)>=32 and ord(c)!=127) else ' ' for c in s).encode('cp1252','backslashreplace').decode('cp1252')

def _literal(s):
    return b'('+s.encode('cp1252').replace(b'\\',b'\\\\').replace(b'(',b'\\(').replace(b')',b'\\)')+b')'

def generate(result,folder,*,filename="AuditPilot_Report.pdf",rows=None):
    """Four-column landscape table, repeat header, split tall rows safely, atomic publication."""
    from report_coverage import check_rows, gaps, counts
    rows=functional_rows(result.get('checks',[])) if rows is None else rows
    totals=counts(result)
    all_nonpass=[(r[0],r[4]+' | '+r[1]+' | '+r[3],r[2],'Expected: '+r[6]+'\nActual / reason: '+r[7]+'\nClassification: '+r[8]+'\nNext action: '+r[10]+'\nEvidence: '+r[11]) for r in check_rows(result) if r[4]!='Passed']
    missing=[(r[1],r[0]+' | '+r[4]+' | '+r[2],r[3],r[5]+'\nLinked IDs: '+r[6]) for r in gaps(result)]
    summary=' | '.join(f'{k}: {v}' for k,v in totals.items())
    sections=[('Software Functional Testing Report',HEADERS,rows,'Confirmed functional bug groups: '+str(len(rows))+' | All recorded failures: '+str(totals.get('Failed',0))+' | See subsequent sections for unresolved checks.'),('Failed and unresolved checks',('ID','Outcome / check','Route / scope','Expected / observed / next action'),all_nonpass,summary),('Coverage gaps and unverified requirements',('ID','Inventory / item','Route / scope','Reason / evidence'),missing,'Separate inventory; entries may overlap recorded checks. Not added to outcome totals.')]
    folder=Path(folder);target=folder/filename;fd,name=tempfile.mkstemp(prefix='.report-',suffix='.pdf',dir=folder)
    pages=[];offsets={};commands=[];page_number=0;y=0
    widths=(77,218,148,325);left=36;right=left+sum(widths);font_size=9;leading=12;bottom=48
    try:
        with os.fdopen(fd,'wb') as f:
            f.write(b'%PDF-1.4\n%\xe2\xe3\xcf\xd3\n'+PDF_LAYOUT_MARKER+b'\n')
            def obj(number,data):
                offsets[number]=f.tell();f.write(f'{number} 0 obj\n'.encode()+data+b'\nendobj\n')
            obj(3,b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>')
            obj(4,b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>')
            def draw(value,x,baseline,size=9,bold=False):
                commands.append(f'BT /{"F2" if bold else "F1"} {size} Tf 0.12 0.16 0.22 rg 1 0 0 1 {x} {baseline} Tm '.encode()+_literal(_text(value))+b' Tj ET')
            def cells(lines,height,header=False):
                nonlocal y
                if header:commands.append(f'0.92 0.94 0.97 rg {left} {y-height} {sum(widths)} {height} re f'.encode())
                x=left
                for w,ls in zip(widths,lines):
                    commands.append(f'0.71 0.75 0.80 RG 0.5 w {x} {y-height} {w} {height} re S'.encode())
                    for j,line in enumerate(ls):draw(line,x+6,y-13-j*leading,bold=header)
                    x+=w
                y-=height
            def start_page():
                nonlocal y,page_number
                page_number+=1
                draw(section_title,left,558,19,True)
                draw(section_note,left,539,10)
                draw('Run: '+plain(result.get('state','Unknown'))+' | '+plain(result.get('run_id','Unknown')),left,527,8)
                draw('Page '+str(page_number),right-45,26,9)
                draw(('Recovered - partial coverage. ' if str(result.get('state','')).startswith('Recovered') else '')+'Unresolved work is not a pass. See all recorded checks in Excel.',left,26,9)
                y=510;header_lines=[list(_wrap(h,(w-12)*1000/font_size,True)) for h,w in zip(section_headers,widths)];cells(header_lines,max(map(len,header_lines))*leading+10,True)
            def flush():
                if not commands:return
                pid=5+2*len(pages);cid=pid+1;pages.append(pid);stream=zlib.compress(b'\n'.join(commands)+b'\n',1)
                obj(pid,f'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 842 595] /Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents {cid} 0 R >>'.encode())
                obj(cid,f'<< /Length {len(stream)} /Filter /FlateDecode >>\nstream\n'.encode()+stream+b'\nendstream');commands.clear()
            for section_title,section_headers,section_rows,section_note in sections:
                start_page()
                if not section_rows:draw('No entries recorded in this section. This does not establish complete coverage.',left,y-26,11)
                for row in section_rows:
                    lines=[[line for paragraph in _text(v).split('\n') for line in _wrap(paragraph,(w-12)*1000/font_size,False)] for w,v in zip(widths,row)]
                    total=max(map(len,lines));capacity=int((y-bottom-10)//leading)
                    if total>capacity and total<=35:flush();start_page()
                    while any(lines):
                        cap=int((y-bottom-10)//leading)
                        if cap<1:flush();start_page();cap=int((y-bottom-10)//leading)
                        portion=[ls[:cap] for ls in lines];height=max(map(len,portion))*leading+10
                        cells(portion,height);lines=[ls[cap:] for ls in lines]
                        if any(lines):flush();start_page()
                flush()
            flush();obj(1,b'<< /Type /Catalog /Pages 2 0 R >>');obj(2,f"<< /Type /Pages /Count {len(pages)} /Kids [{' '.join(str(i)+' 0 R' for i in pages)}] >>".encode())
            xref=f.tell();count=max(offsets)+1;f.write(f'xref\n0 {count}\n0000000000 65535 f \n'.encode())
            for i in range(1,count):f.write(f'{offsets[i]:010d} 00000 n \n'.encode())
            f.write(f'trailer\n<< /Size {count} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n'.encode())
        os.replace(name,target)
    finally:
        try:Path(name).unlink(missing_ok=True)
        except OSError:pass
    return target
