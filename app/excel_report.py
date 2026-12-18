"""Functional bug tracker: native Excel checkboxes, dark open rows, green resolved rows."""
from pathlib import Path
import os,tempfile,textwrap,zipfile,xml.etree.ElementTree as ET
from functional_report import functional_rows,HEADERS

FILENAME='AuditPilot_Report.xlsx'
LAYOUT='AuditPilot tracker v3'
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

def write_tracker(rows,path,partial=False):
    import xlsxwriter
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix='.auditpilot-',suffix='.xlsx',dir=path.parent);os.close(fd)
    try:
        with xlsxwriter.Workbook(tmp,{'strings_to_formulas':False,'strings_to_urls':False}) as w:
            w.set_properties({'title':'AuditPilot Functional Bug Report','comments':LAYOUT})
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
            s.merge_range('A6:E6','Partial run — only recorded defects are included.' if partial else 'Recorded functional defects only  •  Native Excel checkboxes (older versions may show TRUE/FALSE)',note);s.set_row(5,22)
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
        os.replace(tmp,path);return path
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def generate(result,folder):
    rows=functional_rows(result.get('checks',[]));path=Path(folder)/FILENAME
    # Preserve developer selections for unchanged defects when regenerating the same run.
    if path.is_file():
        old={tuple(r[1:4]):r[4] for r in existing_rows(path)}
        rows=[r+[old.get(tuple(r[1:4]),False)] for r in rows]
    partial=any(x in str(result.get('state','')).lower() for x in ('partial','cancel','interrupt'))
    return write_tracker(rows,path,partial=partial)

def recover(folder):
    from report_task import read_results
    from execution_diagnostics import save
    result=read_results(folder);save(result,folder)
    existing=Path(folder)/FILENAME
    return existing if existing.is_file() else generate(result,folder)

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
