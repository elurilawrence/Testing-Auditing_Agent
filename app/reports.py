"""Both reports use exactly the same normalized result data. No Office installation."""
from __future__ import annotations
import collections, copy, datetime as dt, json, re
from pathlib import Path
from model import STATUSES, file_digest, atomic_json
from wording import STATUS,present

DISCLAIMER='Coverage is limited to discovered, accessible and safely exercised behavior. Blocked/unsupported checks are not passes. Source patterns and AI suggestions do not prove exploitability or correct business intent.'

def clean(s):return re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]','',str(s))

def chart_image(result,path):
    from PIL import Image, ImageDraw, ImageFont
    im=Image.new('RGB',(1300,420),'#f5f7fc');d=ImageDraw.Draw(im)
    try:
        fonts=list((Path(__file__).parent.parent/'fonts').glob('*.ttf'))
        font=ImageFont.truetype(str(fonts[0]),24) if fonts else ImageFont.load_default(size=24)
    except Exception:font=ImageFont.load_default()
    colors=['#0e9f6e','#e34850','#d68a16','#8896aa','#6d5ce8']
    counts=[result['summary'].get(s,0) for s in STATUSES];maximum=max(counts+[1])
    d.text((35,22),'Test outcomes - blocked checks remain visible',font=font,fill='#162742')
    for i,(status,count,color) in enumerate(zip(STATUSES,counts,colors)):
        x=45+i*250;h=int(count/maximum*225)
        d.rounded_rectangle((x,320-h,x+170,320),radius=8,fill=color)
        d.text((x,330),STATUS[status],font=font,fill='#26374f');d.text((x+55,285-h),str(count),font=font,fill='#26374f')
    im.save(path)

def overview(result):
    s=result['summary']
    if s.get('Failed',0):quality='Observed failures require attention; testing coverage is incomplete.'
    elif s.get('Needs Review',0):quality='No confirmed test failures recorded; observations need review and coverage is incomplete.'
    else:quality='No confirmed failures in exercised checks; remaining coverage must be assessed.'
    duration='Partial / unavailable'
    try:duration=f"{(dt.datetime.fromisoformat(result['finished'])-dt.datetime.fromisoformat(result['started'])).total_seconds():.1f} seconds"
    except (TypeError,KeyError,ValueError):pass
    return [
        ('Application',result['application']),('Run ID',result['run_id']),('Run status',result['state']),
        ('Detected stack',', '.join(result['stack']) or 'Unknown / generic runtime analysis'),
        ('Started (UTC)',result['started']),('Finished (UTC)',result.get('finished') or 'Partial run'),('Duration',duration),
        ('Executed checks',str(sum(s.get(k,0) for k in ('Passed','Failed','Needs Review')))),
        ('Assessment',quality),('Coverage statement',DISCLAIMER)]

def generate_reports(result,folder):
    result=copy.deepcopy(result)
    folder=Path(folder);chart=folder/'outcomes.png';chart_image(result,chart)
    from defects import confirmed_issues
    rows=confirmed_issues(result['checks'])
    developer_pdf(folder/'AuditPilot_Report.pdf',rows,result)
    developer_word(folder/'AuditPilot_Report.docx',rows,result)
    manifest=[]
    for p in sorted((folder/'evidence').glob('*.png')):
        manifest.append({'file':'evidence/'+p.name,'sha256':file_digest(p),'bytes':p.stat().st_size})
    atomic_json(folder/'evidence-manifest.json',manifest)
    return [str(folder/'AuditPilot_Report.pdf'),str(folder/'AuditPilot_Report.docx')]

def generate_pdf(result,folder):
    """Publish only a complete PDF, with no chart, Word or handbook dependency."""
    from fallback_pdf import generate
    return str(generate(result,folder))

def coverage_rows(result):
    c=result.get('coverage',{})
    return [('Pages/modules found',c.get('pages_found',0)),('Pages/modules checked',c.get('pages_checked',0)),('Still waiting or not reached',c.get('pages_pending',0)),('Could not open',c.get('pages_blocked',0)),('Pages with confirmed navigation failures',c.get('pages_failed',0)),('Pages refreshed automatically',c.get('pages_refreshed',0)),('Pages opened after refresh',c.get('pages_recovered_after_refresh',0)),('Pages with screen-size sweep completed',c.get('layout_pages_checked',0)),('Screen-size sweeps still incomplete',c.get('layout_pages_pending',0)+c.get('layout_pages_blocked',0)),('Backend API responses',c.get('api_calls',0)),('Distinct API endpoints',c.get('api_endpoints',0)),('Requests not sent for safety',c.get('requests_blocked',0))]

def pdf(path,result,chart=None):
    from defects import confirmed_issues
    return developer_pdf(path,confirmed_issues(result['checks']),result)

def word(path,result,chart=None):
    from defects import confirmed_issues
    return developer_word(path,confirmed_issues(result['checks']),result)

def developer_pdf(path,rows,result):
    from fallback_pdf import generate
    path=Path(path)
    generate(result,path.parent,filename=path.name,rows=rows)

def developer_word(path,rows,result):
    from defects import HEADERS,values
    from docx import Document
    from docx.shared import Inches,Pt
    from docx.enum.section import WD_ORIENT
    from docx.oxml import OxmlElement
    d=Document();sec=d.sections[0];sec.orientation=WD_ORIENT.LANDSCAPE;sec.page_width=Inches(11.7);sec.page_height=Inches(8.3)
    sec.left_margin=sec.right_margin=Inches(.35);sec.top_margin=sec.bottom_margin=Inches(.4)
    d.styles['Normal'].font.size=Pt(9);d.add_heading('Application defects',0);d.add_paragraph(result.get('application',''))
    if rows:
        t=d.add_table(rows=1,cols=8);t.style='Table Grid';t.autofit=False
        widths=[.48,1.42,1.4,1.66,2.02,1.6,.66,1.6]
        for col,w in zip(t.columns,widths):col.width=Inches(w)
        for cell,h,w in zip(t.rows[0].cells,HEADERS,widths):cell.width=Inches(w);cell.text=h;cell.paragraphs[0].runs[0].bold=True
        t.rows[0]._tr.get_or_add_trPr().append(OxmlElement('w:tblHeader'))
        for row in rows:
            for cell,v,w in zip(t.add_row().cells,values(row),widths):cell.width=Inches(w);cell.text=clean(v)
    else:d.add_paragraph('No confirmed defects recorded. This does not establish complete testing.')
    from casebook import case_lines
    for row in rows:
        d.add_heading(str(row['sno'])+'. '+row['title']+' — '+row.get('layer','Unclassified'),1)
        for case in row.get('failed_cases',[]):
            for line in case_lines(case):d.add_paragraph(line)
    d.save(path)
