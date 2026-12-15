"""Preserve structured requirements, not fabricated execution. DOCX tables only."""
from pathlib import Path
from briefs import checked_members
from model import redact
import zipfile,re

def extract_cases(path):
    path=Path(path)
    if path.suffix.lower()!='.docx':return []
    from docx import Document
    with zipfile.ZipFile(path) as z:checked_members(z,max_bytes=40*1024*1024)
    cases=[];seen=set()
    for ti,table in enumerate(Document(path).tables,1):
        if not table.rows:continue
        headers=[re.sub(r'\s+',' ',c.text.strip().lower()) for c in table.rows[0].cells]
        def idx(*names):return next((i for i,v in enumerate(headers) if v in names),None)
        idcol=idx('id','test id','test case id');step=idx('steps','test steps','steps to reproduce');expected=idx('expected','expected result','expected outcome')
        if None in (idcol,step,expected):continue
        for ri,row in enumerate(table.rows[1:],2):
            cells=[c.text.strip() for c in row.cells]
            def get(i):return cells[i] if i is not None and i<len(cells) else ''
            ident=get(idcol)
            if not ident or not get(step) or not get(expected):continue
            key=(ident,get(step),get(expected))
            if key in seen:continue
            seen.add(key)
            cases.append({'id':ident,'module':get(idx('module','module/api group')),'scenario':get(idx('scenario','workflow')) or get(idx('endpoint')) or ident,'steps':get(step),'expected':get(expected),'test_data':get(idx('test data','preconditions','roles')),'method':get(idx('verb','method')),'endpoint':get(idx('endpoint')),'priority':get(idx('priority')),'source_reference':f'{path.name}: table {ti}, row {ri}','status':'Not Executed','reason':'No exact executed test linked to this documented expected result.'})
    return redact(cases)
