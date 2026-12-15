"""Grounded source index, document traceability and issue/handbook exports."""
from __future__ import annotations
import csv,html,json,re
from pathlib import Path
from model import atomic_json,redact,VERSION
from briefs import outline

PATTERNS=[
 ('Route',r'''(?:\.(?:get|post|put|patch|delete|route)|\b(?:path|url|Route|Get|Post|RequestMapping|GetMapping|PostMapping))\s*\(\s*["']([^"'\n]{1,180})["']'''),
 ('Route',r'''\bpath\s*:\s*["']([^"'\n]{1,180})["']'''),
 ('Function',r'\b(?:async\s+)?(?:def|function)\s+([A-Za-z_]\w*)\s*\('),
 ('Component / model',r'\bclass\s+([A-Za-z_]\w*)'),
 ('Database model',r'''(?:CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?|mongoose\.model\(\s*["']|collection\(\s*["'])([A-Za-z_]\w*)'''),
 ('Validation',r'\b(required|minlength|maxlength|minLength|maxLength|Validators\.(?:required|min|max|pattern))\b'),
 ('UI action',r'''<(?:button|a)\b[^>]{0,250}>\s*([^<\n]{2,100})'''),
]

def index_file(run,rel,text):
    features=run.discovery.setdefault('features',[])
    for kind,pattern in PATTERNS:
        for m in re.finditer(pattern,text,re.I if kind=='Database model' else 0):
            if len(features)>=3000:
                run.discovery['feature_limit_reached']=True;return
            name=m.group(1).strip()
            if not name:continue
            features.append({'id':f'SRC-{len(features)+1:05d}','kind':kind,'name':redact(name),'file':rel,'line':text.count('\n',0,m.start())+1,'classification':'Source Code Confirmed','interpretation':'Lexical declaration only; call graph, roles, intended business behavior and runtime binding need verification.'})

def document_tasks(brief,checks,finished=False):
    """Matching identifies related evidence, never implies fulfillment of arbitrary prose."""
    rows=[]
    for s in brief.get('sections',[]):
        words={w for w in re.findall(r'[a-z]{3,}',s['title'].lower()) if w not in {'testing','software','documentation','complete','analysis','instructions','requirements'}}
        related=[c['id'] for c in checks if any(w in (c['category']+' '+c['title']).lower() for w in words)]
        rows.append({**s,'kind':'document_section','analysis_status':'Analyzed','status':'Partially checked' if related else 'Not tested' if finished else 'Waiting','checked':False,'related_checks':related,'reason':'Related checks ran; the entire section and its business requirements are not automatically proven.' if related else 'Requires source evidence, test data, access or a manual/specialized adapter. This document instruction has not been verified.'})
    # Performed checks get their own explicit completion record, separate from document fulfillment.
    for c in checks:
        done=c['status'] in ('Passed','Failed','Needs Review')
        rows.append({'id':c['id'],'kind':'execution','title':c['title'],'line':None,'requirements':[],'status':'Completed' if done else 'Skipped' if c['status']=='Skipped' else 'Blocked','checked':done,'outcome':c['status'],'module':c.get('module_name') or c['module'],'related_checks':[c['id']],'reason':c['actual']})
    return rows

def csv_value(value):
    value=str(value if value is not None else '')
    return "'"+value if value.lstrip().startswith(('=','+','-','@')) or value.startswith(('\t','\r')) else value

def write_csv(path,rows,columns):
    with Path(path).open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=columns,extrasaction='ignore');writer.writeheader()
        for r in rows:writer.writerow({k:csv_value(r.get(k,'')) for k in columns})

def scenarios(result):
    rows=[]
    for f in result.get('discovery',{}).get('features',[]):
        ref=f"{f['file']}:{f['line']}";name=f['name'];kind=f['kind']
        rows.append({'id':'PLAN-'+f['id'],'module':f['file'],'scenario':f'{kind}: {name}','preconditions':'Isolated test environment and approved fixtures; inspect the referenced implementation first.','steps':f'Locate {name} at {ref}; trace callers and dependencies; establish an approved expected result; exercise valid, invalid and boundary conditions where applicable.','test_data':'Not inferred: approved module-specific fixtures required.','expected':'Compare actual behavior with source-declared rules and approved business requirements. Business intent is not established by lexical detection.','actual':'','test_type':'API' if kind=='Route' else 'Validation' if kind=='Validation' else 'Functional','scenario_type':'Review / test design required','priority':'P1' if kind in ('Route','Validation') else 'P2','status':'Not Executed','source_reference':ref,'automation_candidate':'Partial','coverage':'Design candidate; runtime binding not established'})
    for p in result.get('coverage',{}).get('pages',[]):
        rows.append({'id':'PLAN-PAGE-'+str(len(rows)+1),'module':p.get('name','Page'),'scenario':'Navigate to '+p.get('url',''),'preconditions':'Authorized session and reachable target','steps':'Open the discovered navigation path; compare the page, data and allowed actions with approved requirements.','test_data':'Authorized account and fixture records','expected':'Correct authorized page and business data; requires an approved oracle.','actual':'','test_type':'Functional','scenario_type':'Positive','priority':'P1','status':'Not Executed','source_reference':p.get('url',''),'automation_candidate':'Partial','coverage':'Observed safe checks: '+str(p.get('checks',0))+'; business acceptance remains unexecuted'})
    for row in rows:
        row.setdefault('submodule','Not established')
        row.setdefault('description','Source/observed-page test design candidate; inspect evidence and establish the approved business expectation before execution.')
        row.setdefault('remarks','Not an automatically executed business acceptance test.')
        row.setdefault('api','Not established')
        row.setdefault('database','Not established')
    return rows

def export_bundle(result,folder,brief):
    folder=Path(folder);checks=result['checks'];tasks=document_tasks(brief,checks,True)
    from defects import confirmed_issues,COLUMNS
    issues=confirmed_issues(checks)
    gaps=[c for c in checks if c['status'] in ('Blocked','Skipped')]
    for name,data in [('issues.json',issues),('testing-gaps.json',gaps),('document-tasks.json',tasks),('source-inventory.json',result.get('discovery',{}).get('inventory',[]))]:atomic_json(folder/name,redact(data))
    issue_columns=COLUMNS
    write_csv(folder/'issues.csv',redact(issues),issue_columns)
    plans=scenarios(result)+[{**c,'actual':'','coverage':'Document test; exact assertion not executed','test_type':'Document','scenario_type':'Reference','automation_candidate':'Requires exact binding','remarks':c['reason'],'api':c.get('endpoint',''),'database':'Not established'} for c in result.get('discovery',{}).get('reference_cases',[])];atomic_json(folder/'test-cases.json',redact(plans))
    columns=['id','module','submodule','scenario','description','preconditions','steps','test_data','expected','actual','test_type','scenario_type','priority','status','source_reference','automation_candidate','remarks','coverage']
    write_csv(folder/'test-cases.csv',redact(plans),columns)
    write_csv(folder/'requirements-traceability.csv', [{'requirement_id':p['id'],'module':p['module'],'functionality':p['scenario'],'source_reference':p['source_reference'],'api':p['api'],'database':p['database'],'test_case_id':p['id'],'coverage_status':p['coverage']} for p in plans],['requirement_id','module','functionality','source_reference','api','database','test_case_id','coverage_status'])
    sections=handbook_sections(result,brief,tasks,plans,issues)
    handbook_files=write_handbook(folder,sections)
    return [str(folder/n) for n in ('issues.csv','issues.json','testing-gaps.json','document-tasks.json','source-inventory.json','test-cases.json','test-cases.csv','requirements-traceability.csv')]+handbook_files,tasks

def handbook_sections(result,brief,tasks,plans,issues):
    discovery=result.get('discovery',{});features=discovery.get('features',[])
    inventory=discovery.get('inventory',[]);reviewed=sum(x.get('status')=='Reviewed' for x in inventory)
    sections=[('Executive summary',[f"Application: {result['application']}",f"AuditPilot {VERSION}; run {result['run_id']}; started {result['started']}",f"Stack evidence: {', '.join(result['stack']) or 'Insufficient Information'}",f"Files recorded {len(inventory)}; reviewed {reviewed}; declaration candidates {len(features)}; planned cases {len(plans)}; issues to review {len(issues)}.",'Documentation coverage and executed checks are separate. This handbook is an evidence index and test-design draft. Full cross-file business workflow interpretation, conditional permissions and complete application coverage are not established.']),('Revision history & contents',['Revision 1: generated from this run. The numbered headings form the contents; no claimed previous revisions.'])]
    for task in tasks:
        if not task['id'].startswith('DOC-'):continue
        related=[c for c in result['checks'] if c['id'] in task['related_checks']]
        lines=[f"Document section status: {task['status']}. {task['reason']}"]
        lines.extend('Requested: '+x for x in task.get('requirements',[]))
        lines.extend(f"{c['id']} | {c['status']} | {c['module']} | {c['title']} | {c['actual']}" for c in related)
        if not related:lines.append('Insufficient Information / Runtime Verification Required. No supported execution evidence is linked to this section.')
        sections.append((task['title'],lines))
    sections.extend([
        ('Application architecture and modules',[*('Module candidate: '+x for x in result.get('modules',[])),'No universal call graph is claimed. Lexical declaration evidence is in the appendix. External integration names and dependency lockfiles alone do not establish real integrations.']),
        ('Observed navigation workflows',[f"{p.get('from','Start')} → {p.get('name','Page')} | {p.get('url','')} | {p.get('status','Unknown')} | {p.get('reason','')}" for p in result.get('coverage',{}).get('pages',[])] or ['Runtime Verification Required: no navigation was observed.']),
        ('Detailed test design candidates', [json.dumps(p,ensure_ascii=False) for p in plans] or ['No source declarations or runtime pages available; no fabricated cases generated.']),
        ('API observations',[f"{a.get('method')} {a.get('url')} | HTTP {a.get('status')} | {a.get('duration_ms')} ms" for a in result.get('api_results',[])] or ['Runtime Verification Required. Source route candidates do not prove an endpoint exists or was called.']),
        ('Database evidence',['Read-only SQLite tables: '+', '.join(discovery.get('database_tables',[]))]+[f"{f['name']} | {f['file']}:{f['line']} | declaration candidate" for f in features if f['kind']=='Database model']+['Relations, transaction behavior, remote database data and full schema binding require an adapter and approved access. No destructive queries executed.']),
        ('Defects and potential risks',[f"{c['id']} | Confirmed defect | {c['severity']} | {c['module']} | {c['title']} | {c['actual']} | Recommendation: {c['expected']}" for c in issues] or ['No Failed/Needs Review findings were recorded. This does not certify defect-free software.']),
        ('Execution strategy and automation recommendations',['Use an isolated environment with authorized accounts and deterministic fixtures. Run navigation and read-only smoke checks before API contracts, source review and passive security checks. Provision role pairs and business expectations before authorization, CRUD and acceptance tests.','Source-declared candidates are Not Executed. Configure dedicated adapters before transactional, multi-user, cross-browser, security exploitation or load tests. Release acceptance requires business owners to resolve critical failures and assess remaining gaps.']),
        ('Requirements traceability',[f"{p['id']} | {p['module']} | {p['source_reference']} | {p['coverage']}" for p in plans] or ['No mapped features; source or accessible runtime evidence required.']),
        ('Testing coverage summary',[json.dumps(result['summary']),f"Reviewed files: {reviewed}; excluded/blocked/pending: {len(inventory)-reviewed}; generated cases: {len(plans)}. Positive/negative/boundary counts are not invented; candidates need design review.",'User-role, submodule and business-workflow totals: Insufficient Information. Current lexical index does not establish these counts.']),
        ('Remaining gaps and final recommendations',([discovery['index_limit_reason']] if discovery.get('index_limit_reason') else [])+(['Source feature index reached its 3000-candidate limit; remaining declarations were not fully mapped.'] if discovery.get('feature_limit_reached') else [])+discovery.get('archive_gaps',[])+[f"{c['id']} | {c['title']} | {c['actual']}" for c in result['checks'] if c['status'] in ('Blocked','Skipped')]+['Prioritize confirmed high-severity issues. Review potential risks privately; obtain expected business behavior and safe test fixtures for remaining scenarios.']),
        ('Source reference appendix',[f"{f['id']} | {f['kind']} | {f['name']} | {f['file']}:{f['line']} | {f['interpretation']}" for f in features] or ['No source evidence.']),
        ('File analysis inventory',[f"{f['path']} | {f['status']} | {f.get('reason','')}" for f in inventory] or ['No source folder/archive supplied.'])])
    return sections

def write_handbook(folder,sections):
    from docx import Document
    from docx.shared import Pt
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,PageBreak
    from reportlab.lib.styles import getSampleStyleSheet
    title='Complete Application Workflow & Software Testing Documentation'
    doc=Document();doc.styles['Normal'].font.name='Calibri';doc.styles['Normal'].font.size=Pt(10)
    doc.add_heading(title,0);doc.add_paragraph('Evidence-based testing handbook • documentation draft with explicit coverage gaps');doc.add_page_break()
    styles=getSampleStyleSheet();story=[Paragraph(html.escape(title),styles['Title']),Spacer(1,20)]
    md=['# '+title,'','Evidence-based draft. Coverage gaps are listed; design candidates are not executed tests.','']
    for i,(heading,lines) in enumerate(sections,1):
        heading=f'{i}. {heading}';doc.add_heading(heading,1);story.append(Paragraph(html.escape(heading),styles['Heading1']));md.extend(['## '+heading,''])
        for line in lines:
            line=str(redact(line));line=re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]','',line)
            doc.add_paragraph(line);md.extend([line,''])
            story.append(Paragraph(html.escape(line).replace('\n','<br/>'),styles['BodyText']));story.append(Spacer(1,4))
    footer=doc.sections[0].footer.paragraphs[0];footer.add_run('AuditPilot • Page ')
    field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),'PAGE');footer._p.append(field)
    doc.save(folder/'Testing_Handbook.docx')
    def page_number(canvas,document):canvas.saveState();canvas.setFont('Helvetica',8);canvas.drawString(42,24,f'AuditPilot • Page {document.page}');canvas.restoreState()
    SimpleDocTemplate(str(folder/'Testing_Handbook.pdf'),leftMargin=42,rightMargin=42,topMargin=42,bottomMargin=40).build(story,onFirstPage=page_number,onLaterPages=page_number)
    (folder/'Testing_Handbook.md').write_text('\n'.join(md),encoding='utf-8')
    return [str(folder/n) for n in ('Testing_Handbook.docx','Testing_Handbook.pdf','Testing_Handbook.md')]
