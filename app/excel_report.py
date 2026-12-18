"""Functional bug tracker: native Excel checkboxes, dark open rows, green resolved rows."""
from pathlib import Path
import os,tempfile,textwrap,zipfile,hashlib,json,xml.etree.ElementTree as ET
from functional_report import functional_rows,HEADERS

FILENAME='AuditPilot_Report.xlsx'
LAYOUT='AuditPilot tracker v4 coverage'
NS={'s':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}

def existing_rows(path):
    """Read this application's five-column exports without altering the original file."""
    with zipfile.ZipFile(path) as z:
        strings=[]
        if 'xl/sharedStrings.xml' in z.namelist():
            strings=[''.join(t.text or '' for t in si.findall('.//s:t',NS)) for si in ET.fromstring(z.read('xl/sharedStrings.xml')).findall('s:si',NS)]
        rows=[];header=False
        for r in ET.fromstring(z.read('xl/worksheets/sheet1.xml')).findall('.//s:sheetData/s:row',NS):
            vals={}
            for c in r.findall('s:c',NS):
                address=c.get('r','');col=''.join(x for x in address if x.isalpha());v=c.find('s:v',NS);value=v.text if v is not None else ''
                if c.get('t')=='s':value=strings[int(value)]
                elif c.get('t')=='inlineStr':value=''.join(t.text or '' for t in c.findall('.//s:t',NS))
                elif c.get('t')=='b':value=value=='1'
                vals[col]=value
            if [vals.get(k) for k in 'ABCDE']==list(HEADERS)+['Status']:header=True;continue
            if header and str(vals.get('A','')).isdigit() and all(vals.get(k) for k in 'BCD'):
                rows.append([vals['A'],vals['B'],vals['C'],vals['D'],vals.get('E') in (True,'TRUE','1')])
        if not header:raise ValueError('Not a recognized AuditPilot functional report.')
        return rows

def write_tracker(rows,path,partial=False,result=None):
    import xlsxwriter
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix='.auditpilot-',suffix='.xlsx',dir=path.parent);os.close(fd)
    try:
        with xlsxwriter.Workbook(tmp,{'strings_to_formulas':False,'strings_to_urls':False}) as w:
            w.set_properties({'title':'AuditPilot Functional Bug Report','comments':LAYOUT+(' '+fingerprint(result) if result is not None else '')})
            s=w.add_worksheet('Functional Bugs');s.hide_gridlines(2);s.set_zoom(85)
            def fmt(**kw):return w.add_format({'font_name':'Calibri','font_size':11,'font_color':'#F3F5F4','bg_color':'#202322','valign':'vcenter',**kw})
            title=fmt(bold=True,font_size=21);label=fmt(font_size=11,font_color='#C2CCC7');metric=fmt(font_size=20,bold=True,align='left');fixed=fmt(font_size=20,bold=True,font_color='#43D18B',align='left')
            note=fmt(font_size=10,font_color='#D0D9D4',text_wrap=True)
            progress=fmt(num_format='"Resolved: "0%" of reported bugs"',align='center',bold=True,font_color='#FFFFFF',bg_color='#34413A')
            head=fmt(bold=True,bg_color='#195C3B',font_color='#FFFFFF',text_wrap=True,bottom=1,bottom_color='#427C5C')
            body=fmt(bg_color='#303432',font_color='#F4F6F5',text_wrap=True,bottom=1,bottom_color='#444B47')
            number=fmt(bg_color='#303432',align='center',bottom=1,bottom_color='#444B47')
            status=fmt(bg_color='#303432',font_color='#F4F6F5',align='center',bottom=1,bottom_color='#444B47')
            widths=[9,39,31,73,14]
            for col,width in enumerate(widths):s.set_column(col,col,width)
            s.merge_range('A1:E1','AuditPilot  |  Functional Bug Report',title);s.set_row(0,35)
            s.merge_range('A2:E2','Check Status after fixing an issue. Green rows indicate developer-marked completion, not an automated retest.',note);s.set_row(1,24)
            s.merge_range('A3:B3','Total bugs',label);s.write('C3','Resolved',label);s.merge_range('D3:E3','Open',label);s.set_row(2,20)
            first=7;last=first+len(rows)-1;start=first+1;end=max(start,last+1)
            n=len(rows);done=sum(bool(r[4]) if len(r)>4 else False for r in rows)
            s.merge_range('A4:B4','',metric);s.write_formula('A4',f'=COUNT(A{start}:A{end})',metric,n)
            s.write_formula('C4',f'=COUNTIF(E{start}:E{end},TRUE)',fixed,done)
            s.merge_range('D4:E4','',metric);s.write_formula('D4','=A4-C4',metric,n-done);s.set_row(3,32)
            s.merge_range('A5:E5','',progress);s.write_formula('A5','=IFERROR(C4/A4,0)',progress,done/n if n else 0);s.set_row(4,24)
            s.conditional_format('A5',{'type':'data_bar','bar_color':'#238B61','min_type':'num','min_value':0,'max_type':'num','max_value':1,'bar_solid':True})
            s.merge_range('A6:E6','Partial run — see other sheets for all checks and coverage gaps.' if partial else 'Functional bug groups only. See All checks, Failed checks and Coverage inventory for the complete recorded scope.',note);s.set_row(5,22)
            for col,h in enumerate((*HEADERS,'Status')):s.write(6,col,h,head)
            s.set_row(6,30);s.freeze_panes(first,0);s.autofilter(6,0,max(first,last),4)
            for index,record in enumerate(rows,first):
                s.write_number(index,0,int(record[0]),number);lines=1
                for c,value in enumerate(record[1:4],1):
                    value=str(value)[:32767];s.write_string(index,c,value,body)
                    lines=max(lines,sum(max(1,len(textwrap.wrap(line,width=max(8,widths[c]-7)))) for line in value.split('\n')))
                s.insert_checkbox(index,4,bool(record[4]) if len(record)>4 else False,status);s.set_row(index,min(409,max(52,lines*16+12)))
            if rows:
                for c,color in enumerate(('#E5F5EA','#DDF3E5','#D5EFDF','#CDEAD8','#9ED8B2')):
                    shade=w.add_format({'bg_color':color,'font_color':'#153A27'})
                    s.conditional_format(first,c,last,c,{'type':'formula','criteria':f'=$E{start}=TRUE','format':shade})
            else:s.merge_range('A8:E8','No functional errors identified in the executed test cases. This does not establish complete application coverage.',note);s.set_row(7,34)
            s.set_landscape();s.fit_to_pages(1,0);s.repeat_rows(6);s.set_paper(9)
            if result is not None:add_coverage_sheets(w,result,rows)
        os.replace(tmp,path);return path
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def fingerprint(result):
    from report_coverage import check_rows,coverage_rows
    return hashlib.sha256(json.dumps([list(check_rows(result)),coverage_rows(result),result.get('state'),result.get('run_id')],ensure_ascii=False,sort_keys=True).encode()).hexdigest()

def workbook_current(path,result=None):
    try:
        with zipfile.ZipFile(path) as z:
            core=z.read('docProps/core.xml');return LAYOUT.encode() in core and b'Coverage inventory' in z.read('xl/workbook.xml') and (result is None or fingerprint(result).encode() in core)
    except (OSError,KeyError,zipfile.BadZipFile):return False

def add_coverage_sheets(w,result,bugs):
    from report_coverage import CHECK_HEADERS,GAP_HEADERS,check_rows,coverage_rows,counts
    head=w.add_format({'bold':True,'bg_color':'#195C3B','font_color':'#FFFFFF','text_wrap':True,'valign':'vcenter'})
    body=w.add_format({'text_wrap':True,'valign':'top','font_color':'#20352B','bg_color':'#F3F7F5'})
    title=w.add_format({'bold':True,'font_size':16,'font_color':'#195C3B'})
    styles={k:w.add_format({'text_wrap':True,'valign':'top','bold':True,'font_color':fg,'bg_color':bg}) for k,fg,bg in [('Passed','#135A36','#E5F5EA'),('Failed','#9C2529','#FCE9E8'),('Needs Review','#795500','#FFF1CC'),('Blocked','#795500','#FFF1CC'),('Skipped','#455361','#E5E9ED')]}
    def sheet(name,headers,rows,widths,status_col=None):
        s=w.add_worksheet(name);s.hide_gridlines(2);s.freeze_panes(1,0);s.set_row(0,30)
        for i,width in enumerate(widths):s.set_column(i,i,width)
        s.write_row(0,0,headers,head)
        n=0
        for n,row in enumerate(rows,1):
            height=1
            for i,v in enumerate(row):
                v=str(v or '')[:32767];s.write_string(n,i,v,styles.get(v,body) if i==status_col else body)
                height=max(height,sum(max(1,len(textwrap.wrap(line,max(8,widths[i]-5)))) for line in v.split('\n')))
            s.set_row(n,min(409,max(30,height*15+6)))
        s.autofilter(0,0,max(1,n),len(headers)-1)
        return s
    all_rows=list(check_rows(result));inventory=coverage_rows(result)
    widths=[18,25,38,44,17,15,53,62,28,30,50,33,30,36,55,50]
    sheet('All checks',CHECK_HEADERS,all_rows,widths,4)
    sheet('Failed checks',CHECK_HEADERS,[r for r in all_rows if r[4]=='Failed'],widths,4)
    sheet('Unchecked and review',CHECK_HEADERS,[r for r in all_rows if r[4] not in ('Passed','Failed')],widths,4)
    sheet('Coverage inventory',GAP_HEADERS,inventory,[26,23,55,40,24,75,40],4)
    summary=w.add_worksheet('Run summary');summary.hide_gridlines(2);summary.set_column('A:A',36);summary.set_column('B:B',22);summary.set_column('C:C',85)
    summary.write('A1','AuditPilot | Run summary',title);summary.write_row('A3',['Metric','Count / value','Meaning'],head)
    c=counts(result);items=[('Recorded checks',len(all_rows),'Includes all five outcomes; not a count of all possible test cases.')]+[(status,count,'Recorded check outcome; not additional coverage inventory.') for status,count in c.items()]+[('Confirmed functional bug groups',len(bugs),'Original bug tracker only; developer checkboxes do not indicate automated retest.'),('Inventory entries',len(inventory),'Separate from recorded checks; overlapping scopes must not be added to test totals.'),('Run status',result.get('state','Unknown'),'No complete application coverage is claimed.'),('Run ID',result.get('run_id','Unknown'),'Evidence references are relative to the saved run.')]
    for i,row in enumerate(items,3):
        summary.write_row(i,0,row,body);summary.set_row(i,32)


def generate(result,folder):
    rows=functional_rows(result.get('checks',[]));path=Path(folder)/FILENAME
    # Preserve developer selections for unchanged defects when regenerating the same run.
    if path.is_file():
        old={tuple(r[1:4]):r[4] for r in existing_rows(path)}
        rows=[r+[old.get(tuple(r[1:4]),False)] for r in rows]
    partial=any(x in str(result.get('state','')).lower() for x in ('partial','cancel','interrupt'))
    return write_tracker(rows,path,partial=partial,result=result)

def recover(folder):
    from report_task import read_results
    from execution_diagnostics import save
    result=read_results(folder);save(result,folder)
    existing=Path(folder)/FILENAME
    return existing if workbook_current(existing,result) else generate(result,folder)

def reformat(source,destination):
    if Path(source).resolve()==Path(destination).resolve():raise ValueError('Choose a new output path to preserve the original workbook.')
    return write_tracker(existing_rows(source),destination)

if __name__=='__main__':
    import sys
    from report_task import latest_run
    args=sys.argv[1:]
    if len(args)==3 and args[0]=='--reformat':print(reformat(args[1],args[2]));raise SystemExit(0)
    if args==['--recover-latest']:folder=latest_run()
    elif len(args)==2 and args[0]=='--recover':folder=Path(args[1])
    elif args==['--refresh-latest']:
        from report_task import read_results
        folder=latest_run();print(generate(read_results(folder),folder));raise SystemExit(0)
    else:raise SystemExit('Usage: python app/excel_report.py --recover-latest | --refresh-latest | --recover RUN_FOLDER | --reformat INPUT.xlsx OUTPUT.xlsx')
    print(recover(folder))
