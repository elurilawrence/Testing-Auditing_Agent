"""Both reports use exactly the same normalized result data. No Office installation."""
from __future__ import annotations
<<<<<<< HEAD
import collections, copy, datetime as dt, json, re
=======
import collections, copy, datetime as dt, html, json, re
>>>>>>> origin/main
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
<<<<<<< HEAD
    from fallback_pdf import generate
    return str(generate(result,folder))
=======
    from defects import confirmed_issues
    import os, tempfile
    folder=Path(folder);target=folder/'AuditPilot_Report.pdf'
    fd,temp=tempfile.mkstemp(prefix='.report-',suffix='.pdf',dir=folder);os.close(fd)
    try:
        developer_pdf(Path(temp),confirmed_issues(result['checks']),result)
        with open(temp,'rb') as f:
            if f.read(5)!=b'%PDF-':raise ValueError('PDF output is invalid')
            f.seek(max(0,os.path.getsize(temp)-1024));
            if b'%%EOF' not in f.read():raise ValueError('PDF output is incomplete')
        os.replace(temp,target)
    finally:
        Path(temp).unlink(missing_ok=True)
    return str(target)
>>>>>>> origin/main

def coverage_rows(result):
    c=result.get('coverage',{})
    return [('Pages/modules found',c.get('pages_found',0)),('Pages/modules checked',c.get('pages_checked',0)),('Still waiting or not reached',c.get('pages_pending',0)),('Could not open',c.get('pages_blocked',0)),('Pages with confirmed navigation failures',c.get('pages_failed',0)),('Pages refreshed automatically',c.get('pages_refreshed',0)),('Pages opened after refresh',c.get('pages_recovered_after_refresh',0)),('Pages with screen-size sweep completed',c.get('layout_pages_checked',0)),('Screen-size sweeps still incomplete',c.get('layout_pages_pending',0)+c.get('layout_pages_blocked',0)),('Backend API responses',c.get('api_calls',0)),('Distinct API endpoints',c.get('api_endpoints',0)),('Requests not sent for safety',c.get('requests_blocked',0))]

<<<<<<< HEAD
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
=======
def pdf(path,result,chart):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet,ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle,Image,PageBreak,KeepTogether
    from reportlab.lib.enums import TA_LEFT
    styles=getSampleStyleSheet()
    styles['Normal'].fontSize=9;styles['Normal'].leading=13
    styles.add(ParagraphStyle(name='TinyAudit',fontSize=8,leading=11,textColor=colors.HexColor('#31415b')))
    def p(s,style='Normal'):return Paragraph(html.escape(clean(s)).replace('\n','<br/>'),styles[style])
    def table(rows,widths=None):
        t=Table([[p(c,'TinyAudit') for c in row] for row in rows],colWidths=widths,repeatRows=1,hAlign='LEFT')
        t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e8edf8')),('VALIGN',(0,0),(-1,-1),'TOP'),('GRID',(0,0),(-1,-1),.4,colors.HexColor('#d9e1ee')),('LEFTPADDING',(0,0),(-1,-1),7),('RIGHTPADDING',(0,0),(-1,-1),7),('TOPPADDING',(0,0),(-1,-1),6),('BOTTOMPADDING',(0,0),(-1,-1),6)]));return t
    story=[p('AUDITPILOT','Title'),p('Automated QA & Basic Security Assessment','Heading2'),Spacer(1,12)]
    story.append(table([('Executive summary','Details')]+overview(result),[125,390]))
    story.extend([Spacer(1,15),Image(str(chart),width=515,height=167),Spacer(1,10)])
    s=result['summary'];story.append(table([('Outcome','Checks')]+[(STATUS[k],str(s.get(k,0))) for k in STATUSES],[350,165]))
    security=[c for c in result['checks'] if c['category'].startswith('Security') and c['status'] in ('Failed','Needs Review')]
    severity=collections.Counter(c['severity'] for c in security)
    story.extend([p('Security findings summary','Heading2'),table([('Severity','Findings')]+[(k,str(severity[k])) for k in ('Critical','High','Medium','Low','Informational')],[350,165])])
    story.extend([p('Pages, modules and API coverage','Heading2'),table([('Coverage','Count')]+[(k,str(v)) for k,v in coverage_rows(result)],[350,165])])
    pages=result.get('coverage',{}).get('pages',[])
    if pages:
        story.extend([p('Discovered pages and modules','Heading2'),table([('Page / module','State','Reason if not checked')]+[(r['name'],r['status'],r.get('reason','') or r.get('url','')) for r in pages if r['status']!='Duplicate'],[160,75,280])])
    story.extend([p('Source checks','Heading2'),p(f"Source folder supplied: {result['discovery'].get('source_available',False)}. Files inspected: {result['discovery'].get('files',0)}. Source-only checks need project access."),p('Tools and versions','Heading2'),p(json.dumps(result['tool_versions'],indent=2))])
    fixed=result.get('quality_checks',[])
    if fixed:
        story.extend([PageBreak(),p('Permanent Excel quality checklist','Heading1'),p('Every original numbered checkpoint is retained. Completed means an observation ran within its stated scope; Needs Review can still require further tests. Blocked and Not applicable are not passes.'),p('Fixed checklist summary: '+json.dumps(result.get('quality_summary',{})))])
        for row in fixed:
            story.extend([p(row['id']+' - '+row['title'],'Heading3'),p('Execution: '+row['execution']+' | Result: '+row['verdict']),p('Observation / remaining work: '+row['reason']),p('Scope: '+row['scope']),p('Source: '+row['source_sheet']+'!'+row['source_cell']+' | Evidence: '+(', '.join(row['related_checks']) or 'Unavailable'))])
    groups=collections.defaultdict(list)
    for c in result['checks']:groups[c['category']].append(c)
    for category,checks in groups.items():
        story.extend([PageBreak(),p(category,'Heading1')])
        for c in checks:
            story.extend([p(f"{c['id']} · {STATUS[c['status']]} · {c['title']}",'Heading3'),
                p('Page / module: '+c['module']),p('What should happen: '+c['expected']),p('What happened: '+c['actual']),
                p(f"Severity: {c['severity']} | Confidence: {c['confidence']} | Classification: {c['classification']}"),
                p('Expected-result source: '+c['expectation_source'])])
            if c['remediation']:story.append(p('Recommended action: '+c['remediation']))
            if c['evidence']:story.append(p('Evidence: '+'; '.join(c['evidence'])))
            story.append(Spacer(1,9))
    story.extend([PageBreak(),p('API and performance observations','Heading1')])
    requests=result.get('api_results',[]) or [r for r in result.get('requests',[]) if r.get('is_api')]
    if requests:
        rows=[('Method / Status','Endpoint','Observed ms')]+[(r['method']+' / '+str(r['status']),r['url'][:210],str(r.get('duration_ms',0))) for r in requests[:300]]
        story.append(table(rows,[90,355,70]))
    blocks=result.get('network_blocks',[])
    if blocks:
        story.extend([p('Requests AuditPilot did not send','Heading2'),table([('Method','Endpoint','Reason')]+[(b['method'],b['url'],b['reason']) for b in blocks[:300]],[55,250,210])])
    story.extend([p('Tool execution and advanced coverage','Heading2'),table([('Tool','State','Scope / limitations')]+[(name,item['status'],item['detail']) for name,item in result.get('tool_runs',{}).items()],[80,65,370])]) if result.get('tool_runs') else None
    story.append(p('Bounded load observations: '+json.dumps(result.get('load_probe',{}))))
    story.append(p('Lighthouse snapshot: '+json.dumps({k:v for k,v in result.get('lighthouse',{}).items() if k!='audits'})))
    story.append(p('Consolidated issue groups: '+str(len(result.get('consolidated_findings',[])))+'; raw checks remain individually traceable.'))
    story.append(p('Local client resource samples: '+json.dumps(result.get('resources',[])[-8:])))
    story.extend([PageBreak(),p('Prioritized recommendations','Heading1')])
    ranked=sorted([c for c in result['checks'] if c['status'] in ('Failed','Needs Review')],key=lambda c:('Critical','High','Medium','Low','Informational').index(c['severity']))
    for c in ranked[:40]:story.append(p(f"{c['severity']} — {c['id']}: {c['remediation'] or 'Review evidence and reproduce the observation before changing behavior.'}"))
    candidates=[]
    for c in result['checks']:
        if c['status'] in ('Failed','Needs Review'):
            for e in c['evidence']:
                if e.startswith('evidence/') and e not in candidates:candidates.append(e)
    for e in candidates[:6]:
        shot=path.parent/e
        if shot.exists():
            try:
                from PIL import Image as PI
                with PI.open(shot) as im:w,h=im.size
                scale=min(515/w,570/h)
                story.extend([PageBreak(),p('Evidence: '+e,'Heading2'),Image(str(shot),width=w*scale,height=h*scale)])
            except Exception:pass
    def footer(canvas,doc):
        canvas.saveState();canvas.setFont('Helvetica',8);canvas.setFillColor(colors.HexColor('#74829a'));canvas.drawString(40,24,'AuditPilot · Evidence-based assessment · '+result['run_id']);canvas.drawRightString(555,24,str(doc.page));canvas.restoreState()
    SimpleDocTemplate(str(path),pagesize=A4,rightMargin=40,leftMargin=40,topMargin=38,bottomMargin=42,title='AuditPilot Assessment').build(story,onFirstPage=footer,onLaterPages=footer)

def word(path,result,chart):
    from docx import Document
    from docx.shared import Inches,Pt,RGBColor
    d=Document();section=d.sections[0]
    section.top_margin=Inches(.65);section.bottom_margin=Inches(.65)
    normal=d.styles['Normal'];normal.font.name='Calibri';normal.font.size=Pt(10)
    d.add_heading('AUDITPILOT',0);d.add_paragraph('Automated QA & Basic Security Assessment','Subtitle')
    d.add_heading('Executive summary',1)
    t=d.add_table(rows=0,cols=2);t.style='Light Shading Accent 1'
    for key,val in overview(result):
        cells=t.add_row().cells;cells[0].text=key;cells[1].text=clean(val)
    d.add_picture(str(chart),width=Inches(6.3))
    d.add_heading('Outcomes and security',1)
    d.add_paragraph('; '.join(f'{STATUS[s]}: {result["summary"].get(s,0)}' for s in STATUSES))
    counts=collections.Counter(c['severity'] for c in result['checks'] if c['category'].startswith('Security') and c['status'] in ('Failed','Needs Review'))
    d.add_paragraph('; '.join(f'{k}: {counts[k]}' for k in ('Critical','High','Medium','Low','Informational')))
    d.add_heading('Pages, modules and API coverage',1)
    t=d.add_table(rows=0,cols=2);t.style='Light Shading Accent 1'
    for key,value in coverage_rows(result):
        cells=t.add_row().cells;cells[0].text=key;cells[1].text=str(value)
    pages=result.get('coverage',{}).get('pages',[])
    if pages:
        d.add_heading('Discovered pages and modules',2)
        t=d.add_table(rows=1,cols=3);t.style='Light Shading Accent 1'
        for cell,value in zip(t.rows[0].cells,['Page / module','State','Reason / URL']):cell.text=value
        for row in pages:
            if row['status']=='Duplicate':continue
            for cell,value in zip(t.add_row().cells,[row['name'],row['status'],row.get('reason') or row.get('url','')]):cell.text=clean(value)
    d.add_heading('Tool execution and advanced coverage',2)
    for name,item in result.get('tool_runs',{}).items():d.add_paragraph(clean(name+' | '+item['status']+' | '+item['detail']))
    d.add_paragraph(clean('Bounded load observations: '+json.dumps(result.get('load_probe',{}))))
    d.add_paragraph(clean('Lighthouse snapshot: '+json.dumps({k:v for k,v in result.get('lighthouse',{}).items() if k!='audits'})))
    d.add_paragraph('Consolidated issue groups: '+str(len(result.get('consolidated_findings',[])))+'; raw checks remain individually traceable.')
    d.add_heading('Tools',2);d.add_paragraph(clean(json.dumps(result['tool_versions'],indent=2)))
    fixed=result.get('quality_checks',[])
    if fixed:
        d.add_heading('Permanent Excel quality checklist',1)
        d.add_paragraph('All original checkpoints are retained. Completed describes an observation within its stated scope, not full requirement coverage. Blocked and Not applicable are not passes.')
        d.add_paragraph('Fixed checklist summary: '+json.dumps(result.get('quality_summary',{})))
        for row in fixed:
            d.add_heading(clean(row['id']+' - '+row['title']),2)
            d.add_paragraph(clean('Execution: '+row['execution']+' | Result: '+row['verdict']))
            d.add_paragraph(clean('Observation / remaining work: '+row['reason']))
            d.add_paragraph(clean('Scope: '+row['scope']))
            d.add_paragraph(clean('Source: '+row['source_sheet']+'!'+row['source_cell']+' | Evidence: '+(', '.join(row['related_checks']) or 'Unavailable')))
    category=None
    for c in result['checks']:
        if category!=c['category']:
            category=c['category'];d.add_heading(category,1)
        d.add_heading(clean(f"{c['id']} - {STATUS[c['status']]} - {c['title']}"),2)
        for label,key in [('Module','module'),('Expected','expected'),('Actual','actual'),('Expected-result source','expectation_source'),('Severity','severity'),('Confidence','confidence'),('Classification','classification'),('Recommended remediation','remediation')]:
            if c[key]:d.add_paragraph(clean(label+': '+str(c[key])))
        if c['evidence']:d.add_paragraph(clean('Evidence: '+'; '.join(c['evidence'])))
    d.add_heading('API and performance observations',1)
    t=d.add_table(rows=1,cols=4);t.style='Light Shading Accent 1'
    for cell,text in zip(t.rows[0].cells,['Method','Status','Endpoint','Observed ms']):cell.text=text
    for req in (result.get('api_results',[]) or [r for r in result.get('requests',[]) if r.get('is_api')])[:300]:
        for cell,text in zip(t.add_row().cells,[req['method'],str(req['status']),req['url'],str(req['duration_ms'])]):cell.text=clean(text)
    if result.get('network_blocks'):
        d.add_heading('Requests AuditPilot did not send',1)
        t=d.add_table(rows=1,cols=3);t.style='Light Shading Accent 1'
        for cell,text in zip(t.rows[0].cells,['Method','Endpoint','Reason']):cell.text=text
        for block in result['network_blocks'][:300]:
            for cell,text in zip(t.add_row().cells,[block['method'],block['url'],block['reason']]):cell.text=clean(text)
    d.add_heading('Final recommendations',1)
    ranked=sorted([c for c in result['checks'] if c['status'] in ('Failed','Needs Review')],key=lambda c:('Critical','High','Medium','Low','Informational').index(c['severity']))
    for c in ranked[:40]:d.add_paragraph(clean(f"{c['severity']} — {c['id']}: {c['remediation'] or 'Review and reproduce this observation.'}"))
    screenshots=[]
    for c in ranked:
        for e in c['evidence']:
            if e.startswith('evidence/') and e not in screenshots:screenshots.append(e)
    if screenshots:d.add_heading('Evidence screenshots',1)
    for e in screenshots[:6]:
        try:
            d.add_paragraph(e)
            from PIL import Image as PI
            with PI.open(path.parent/e) as im:w,h=im.size
            width=min(6.2,7*w/h)
            d.add_picture(str(path.parent/e),width=Inches(width))
        except Exception:pass
    d.core_properties.title='AuditPilot Assessment';d.core_properties.subject=DISCLAIMER
    section.footer.paragraphs[0].text='AuditPilot · '+result['run_id']+' · UTC timestamps'
    d.save(path)


def developer_pdf(path,rows,result):
    # Independent paragraphs can split naturally across pages. Avoid LongTable
    # repeatedly measuring every remaining row or struggling with oversized cells.
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer
    st=ParagraphStyle('cell',fontName='Helvetica',fontSize=9,leading=13,splitLongWords=True,spaceAfter=4)
    hd=ParagraphStyle('issue',parent=st,fontName='Helvetica-Bold',fontSize=11,leading=15,textColor=colors.HexColor('#243c58'),spaceBefore=12,keepWithNext=True)
    title=ParagraphStyle('title',parent=st,fontName='Helvetica-Bold',fontSize=19,leading=24,textColor=colors.HexColor('#172b46'))
    def para(t,style=st):return Paragraph(html.escape(clean(t)).replace('\n','<br/>'),style)
    def field(label,value):
        # Bound each flowable; do not discard long evidence or long actual results.
        value=clean(value)
        chunks=[value[i:i+1600] for i in range(0,len(value),1600)] or ['']
        return [Paragraph(('<b>'+html.escape(label)+':</b> ' if i==0 else '')+html.escape(v).replace('\n','<br/>'),st) for i,v in enumerate(chunks)]
    story=[para('Application defects',title),para(result.get('application','')),Spacer(1,8)]
    if str(result.get('state','')).startswith('Recovered'):story.append(para('Recovered results - partial coverage.'))
    if not rows:story.append(para('No confirmed defects recorded. This does not establish complete testing.'))
    for r in rows:
        story.append(para(f"{r['sno']}. {r['title']}  |  {r['severity']}",hd))
        for label,key in [('Module / page','module'),('Steps to reproduce','steps_to_reproduce'),('Actual result','actual'),('Expected result','expected')]:story.extend(field(label,r[key]))
        story.extend(field('Evidence','\n'.join(r['evidence'])))
    def page_number(canvas,doc):
        canvas.setFont('Helvetica',8);canvas.setFillColor(colors.HexColor('#64748b'));canvas.drawRightString(A4[0]-36,20,f'Page {doc.page}')
    SimpleDocTemplate(str(path),pagesize=A4,leftMargin=36,rightMargin=36,topMargin=32,bottomMargin=36).build(story,onFirstPage=page_number,onLaterPages=page_number)
>>>>>>> origin/main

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
<<<<<<< HEAD
    from casebook import case_lines
    for row in rows:
        d.add_heading(str(row['sno'])+'. '+row['title']+' — '+row.get('layer','Unclassified'),1)
        for case in row.get('failed_cases',[]):
            for line in case_lines(case):d.add_paragraph(line)
=======
>>>>>>> origin/main
    d.save(path)
