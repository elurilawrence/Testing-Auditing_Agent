<<<<<<< HEAD
"""Streaming, dependency-free issues PDF. No subprocess, fonts download or layout engine.
Only one page's lines/content are held at a time. PDF objects and the cross-reference
index are written directly to an atomic temporary output. Original UTF-8 results
remain unchanged; unsupported standard-font characters are explicitly escaped.
"""
import os,re,tempfile,unicodedata,zlib
from pathlib import Path
from defects import confirmed_issues
from casebook import case_lines

PDF_LAYOUT_MARKER = b"% AuditPilot failures layout v2"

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
=======
"""Minimal dependency-free, paginated PDF for recovery when ReportLab fails.
Uses standard PDF fonts. Unsupported characters are explicitly escaped rather
than silently lost; the original UTF-8 journal remains untouched.
"""
import os,tempfile,textwrap,unicodedata
from pathlib import Path
from defects import confirmed_issues
>>>>>>> origin/main

def _text(value):
    s=unicodedata.normalize('NFC',str(value)).replace('\t','    ')
    return ''.join(c if c=='\n' or (ord(c)>=32 and ord(c)!=127) else ' ' for c in s).encode('cp1252','backslashreplace').decode('cp1252')

def _literal(s):
    return b'('+s.encode('cp1252').replace(b'\\',b'\\\\').replace(b'(',b'\\(').replace(b')',b'\\)')+b')'

<<<<<<< HEAD
def generate(result,folder,*,filename="AuditPilot_Report.pdf",rows=None):
    """Publish a complete A4 PDF; preserve existing output if writing fails."""
    if rows is None:rows=confirmed_issues(result['checks'])
    folder=Path(folder)
    target=folder/filename;fd,name=tempfile.mkstemp(prefix='.report-',suffix='.pdf',dir=folder)
    pages=[];offsets={};commands=[];page_number=0; y=0
    try:
        with os.fdopen(fd,'wb') as f:
            f.write(b'%PDF-1.4\n%\xe2\xe3\xcf\xd3\n'+PDF_LAYOUT_MARKER+b'\n')
            def obj(number,data):
                offsets[number]=f.tell();f.write(f'{number} 0 obj\n'.encode()+data+b'\nendobj\n')
            obj(3,b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>')
            obj(4,b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>')
            def draw(value,x,baseline,size,color,bold=False):
                font='F2' if bold else 'F1'
                commands.append(f'BT /{font} {size} Tf {color} rg 1 0 0 1 {x} {baseline} Tm '.encode()+_literal(value)+b' Tj ET')
            def start_page():
                nonlocal y,page_number
                page_number+=1
                commands.append(b'0.06 0.14 0.25 rg 0 764 595 78 re f')
                draw('AUDITPILOT   /   QUALITY ASSURANCE',42,813,9,'0.64 0.80 0.98',True)
                draw('Failed Test Report',42,780,24,'1 1 1',True)
                commands.append(b'0.82 0.87 0.93 RG 42 42 m 553 42 l S')
                draw('AuditPilot  /  Failed test cases',42,26,9,'0.32 0.39 0.49')
                draw(f'Page {page_number}',492,26,9,'0.32 0.39 0.49')
                y=736
            def flush():
                if not commands:return
                page_id=5+2*len(pages);content_id=page_id+1;pages.append(page_id)
                stream=zlib.compress(b'\n'.join(commands)+b'\n',1)
                obj(page_id,f'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents {content_id} 0 R >>'.encode())
                obj(content_id,f'<< /Length {len(stream)} /Filter /FlateDecode >>\nstream\n'.encode()+stream+b'endstream')
                commands.clear()
            def ensure(height):
                if y-height<55:
                    flush()
                    start_page()
            def add(value,size=10,bold=False,color='0.12 0.19 0.29',indent=0):
                nonlocal y
                width=(511-indent)*1000/size
                for paragraph in _text(value).split('\n'):
                    for line in _wrap(paragraph,width,bold):
                        ensure(size+4)
                        draw(line,42+indent,y,size,color,bold)
                        y-=size+4
            def field(label,value):
                if value:
                    ensure(28)
                    add(label,9,True,'0.26 0.35 0.48')
                    add(value)
            start_page()
            add(result.get('application') or 'Saved assessment',11,True)
            add(f"{len(rows)} unique issues   /   {sum(r['occurrences'] for r in rows)} recorded occurrences",11)
            if str(result.get('state','')).startswith('Recovered'):
                add('Recovered results - partial coverage.')
            if not rows:add('No confirmed defects recorded.')
            y-=12
            for row in rows:
                if row.get("failed_cases") and y<450:
                    flush()
                    start_page()
                ensure(125)
                commands.append(f'0.91 0.95 0.99 rg 42 {y-10} 511 24 re f'.encode())
                add(f"ISSUE {row['sno']:02d}   /   {row['severity'].upper()}   /   {row['layer']}",10,True,'0.12 0.30 0.53',8)
                y-=5
                add(row['title'],16,True)
                add(f"{row['occurrences']} occurrence(s)  |  {row['regression_status']}",9,color='0.32 0.39 0.49')
                y-=5
                for label,key in [('Module / page','module'),('Expected result','expected'),('Actual result','actual'),('Steps to reproduce','steps_to_reproduce')]:
                    field(label,row[key])
                field('Evidence',' | '.join(row['evidence']))
                for case in row.get('failed_cases',[]):
                    ensure(45)
                    y-=8
                    add('Executed test case details',11,True,'0.12 0.30 0.53')
                    for line in case_lines(case):
                        if line.startswith('Step '):
                            ensure(38)
                            y-=3
                            failed=line.rsplit(' | Result: ',1)[-1]=='Failed'
                            add(line,10,True,'0.65 0.12 0.17' if failed else '0.12 0.30 0.53')
                        else:
                            add(line,9,indent=10 if line.startswith('  ') else 0)
                y-=21
            flush()
            obj(1,b'<< /Type /Catalog /Pages 2 0 R >>')
            obj(2,f"<< /Type /Pages /Count {len(pages)} /Kids [{' '.join(str(i)+' 0 R' for i in pages)}] >>".encode())
            xref=f.tell();count=max(offsets)+1
            f.write(f'xref\n0 {count}\n0000000000 65535 f \n'.encode())
            for i in range(1,count):f.write(f'{offsets[i]:010d} 00000 n \n'.encode())
            f.write(f'trailer\n<< /Size {count} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n'.encode())
        os.replace(name,target)
    finally:
        try:Path(name).unlink(missing_ok=True)
        except OSError:pass
=======
def generate(result,folder):
    rows=confirmed_issues(result['checks']);pages=[];lines=[]
    def add(value,bold=False,space=0):
        for part in _text(value).split('\n'):
            for line in textwrap.wrap(part,width=88,break_long_words=True,break_on_hyphens=False,replace_whitespace=False) or ['']:
                if len(lines)>=49:pages.append(lines[:]);lines.clear()
                lines.append((line,bold))
        for _ in range(space):
            if len(lines)<49:lines.append(('',False))
    add('Application defects',True);add(result.get('application',''),space=1)
    if str(result.get('state','')).startswith('Recovered'):add('Recovered results - partial coverage.',space=1)
    if not rows:add('No confirmed defects recorded. This does not establish complete testing.')
    for r in rows:
        if len(lines)>44:pages.append(lines[:]);lines.clear()
        add(f"{r['sno']}. {r['title']} | {r['severity']}",True)
        for label,key in [('Module / page','module'),('Steps to reproduce','steps_to_reproduce'),('Actual result','actual'),('Expected result','expected')]:add(label+': '+r[key])
        add('Evidence: '+'; '.join(r['evidence']),space=1)
    if lines:pages.append(lines[:])
    objects=[b'<< /Type /Catalog /Pages 2 0 R >>',b'',b'<< /Type /Font /Subtype /Type1 /BaseFont /Courier /Encoding /WinAnsiEncoding >>',b'<< /Type /Font /Subtype /Type1 /BaseFont /Courier-Bold /Encoding /WinAnsiEncoding >>'];ids=[]
    for i,page in enumerate(pages,1):
        pageid=len(objects)+1;ids.append(pageid);contentid=pageid+1
        commands=[b'BT',b'0.12 0.19 0.28 rg',b'1 0 0 1 36 804 Tm']
        for line,bold in page:
            commands.extend([b'/F2 9.5 Tf' if bold else b'/F1 9.5 Tf',_literal(line)+b' Tj',b'0 -15 Td'])
        commands.extend([b'ET',b'BT /F1 8 Tf 1 0 0 1 36 22 Tm '+_literal(f'Page {i} of {len(pages)}')+b' Tj ET'])
        stream=b'\n'.join(commands)+b'\n'
        objects.append(f'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents {contentid} 0 R >>'.encode('ascii'))
        objects.append(f'<< /Length {len(stream)} >>\nstream\n'.encode('ascii')+stream+b'endstream')
    objects[1]=f"<< /Type /Pages /Count {len(ids)} /Kids [{' '.join(str(i)+' 0 R' for i in ids)}] >>".encode('ascii')
    folder=Path(folder);target=folder/'AuditPilot_Report.pdf';fd,name=tempfile.mkstemp(prefix='.report-',suffix='.pdf',dir=folder)
    try:
        with os.fdopen(fd,'wb') as f:
            f.write(b'%PDF-1.4\n%\xe2\xe3\xcf\xd3\n');offsets=[0]
            for i,obj in enumerate(objects,1):
                offsets.append(f.tell());f.write(f'{i} 0 obj\n'.encode()+obj+b'\nendobj\n')
            xref=f.tell();f.write(f'xref\n0 {len(offsets)}\n0000000000 65535 f \n'.encode())
            for o in offsets[1:]:f.write(f'{o:010d} 00000 n \n'.encode())
            f.write(f'trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n'.encode())
        os.replace(name,target)
    finally:Path(name).unlink(missing_ok=True)
>>>>>>> origin/main
    return target
