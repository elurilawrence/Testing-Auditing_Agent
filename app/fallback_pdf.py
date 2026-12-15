"""Minimal dependency-free, paginated PDF for recovery when ReportLab fails.
Uses standard PDF fonts. Unsupported characters are explicitly escaped rather
than silently lost; the original UTF-8 journal remains untouched.
"""
import os,tempfile,textwrap,unicodedata
from pathlib import Path
from defects import confirmed_issues

def _text(value):
    s=unicodedata.normalize('NFC',str(value)).replace('\t','    ')
    return ''.join(c if c=='\n' or (ord(c)>=32 and ord(c)!=127) else ' ' for c in s).encode('cp1252','backslashreplace').decode('cp1252')

def _literal(s):
    return b'('+s.encode('cp1252').replace(b'\\',b'\\\\').replace(b'(',b'\\(').replace(b')',b'\\)')+b')'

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
    return target
