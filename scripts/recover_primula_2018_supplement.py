#!/usr/bin/env python3
"""Acquire article-declared public supplement of Wu et al. 2018; source and schema only."""
import argparse,hashlib,io,json,pathlib,re,urllib.request,xml.etree.ElementTree as ET,zipfile
from openpyxl import load_workbook
import xlrd
PMC='PMC6205359'; DOI='10.1093/aobpla/ply059'
def get(url,cap,timeout=40):
    req=urllib.request.Request(url,headers={'User-Agent':'BALANCE-research-source-audit/1.0','Accept':'*/*'})
    with urllib.request.urlopen(req,timeout=timeout) as r:
        b=r.read(cap+1)
        if len(b)>cap:raise ValueError('size cap')
        return b,r.url
def sha(b):return hashlib.sha256(b).hexdigest()
def schema(b,name):
    if name.lower().endswith('.xlsx'):
        w=load_workbook(io.BytesIO(b),read_only=True,data_only=True)
        out={s.title:{'rows':s.max_row,'cols':s.max_column,'first_rows':[[v if v is None or isinstance(v,(int,float,bool,str)) else str(v) for v in r] for r in s.iter_rows(max_row=min(s.max_row or 8,8),values_only=True)]} for s in w};w.close();return out
    w=xlrd.open_workbook(file_contents=b)
    return {s.name:{'rows':s.nrows,'cols':s.ncols,'first_rows':[s.row_values(i) for i in range(min(s.nrows,8))]} for s in w.sheets()}
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=False)
    res={'doi':DOI,'pmcid':PMC,'article_authenticated':False,'workbooks':[],'attempts':[]}
    declared=[]
    url='https://www.ebi.ac.uk/europepmc/webservices/rest/'+PMC+'/fullTextXML'
    try:
        b,final=get(url,4_000_000);xml=ET.fromstring(b)
        ids=[e.text for e in xml.iter('article-id') if e.attrib.get('pub-id-type')=='doi']
        if DOI not in ids:raise ValueError('article DOI mismatch')
        res.update(article_authenticated=True,article_sha256=sha(b));(a.out/'ARTICLE.xml').write_bytes(b)
        for e in xml.iter():
            h=e.get('{http://www.w3.org/1999/xlink}href','')
            if h.lower().split('?')[0].endswith(('.xls','.xlsx')):declared.append(h)
        res['declared_workbooks']=sorted(set(declared))
        # Preserve table text and check all transcription values at source.
        for e in xml.iter('table-wrap'):
            lab=' '.join(''.join(e.find('label').itertext()).split()) if e.find('label') is not None else ''
            if re.search(r'Table\s*[34]\b',lab,re.I):
                text=' '.join(''.join(e.itertext()).split())
                (a.out/(lab.replace(' ','_').replace('.','')+'.txt')).write_text(text)
                res.setdefault('table_text',{})[lab]=text
        res['attempts'].append({'url':url,'success':True})
    except Exception as e:res['attempts'].append({'url':url,'error':str(e)[:300]})
    url='https://www.ebi.ac.uk/europepmc/webservices/rest/'+PMC+'/supplementaryFiles'
    if res['article_authenticated']:
        try:
            b,final=get(url,25_000_000);res['supplement_zip_sha256']=sha(b)
            with zipfile.ZipFile(io.BytesIO(b)) as z:
                res['zip_members']=z.namelist()
                for n in z.namelist():
                    base=pathlib.PurePosixPath(n).name
                    if not base.lower().endswith(('.xls','.xlsx')):continue
                    if base not in {pathlib.PurePosixPath(s).name for s in declared}:continue
                    if z.getinfo(n).file_size>10_000_000:continue
                    x=z.read(n);s=schema(x,base)
                    (a.out/base).write_bytes(x)
                    r={'filename':base,'size':len(x),'sha256':sha(x),'schema':s,'identity':'DOI-matched public article XML explicitly declares this attachment; downloaded via article-specific Europe PMC supplementary archive; no official expected per-file checksum available.'}
                    res['workbooks'].append(r)
                    print('PRIMULA_WORKBOOK_SCHEMA '+json.dumps(r,ensure_ascii=False,default=str))
            res['attempts'].append({'url':url,'success':True})
        except Exception as e:res['attempts'].append({'url':url,'error':str(e)[:300]})
    res['workbook_recovered']=bool(res['workbooks']);(a.out/'RECEIPT.json').write_text(json.dumps(res,ensure_ascii=False,indent=2,default=str)+'\n')
    print('PRIMULA_SOURCE_RECEIPT '+json.dumps(res,ensure_ascii=False,default=str))
if __name__=='__main__':main()
