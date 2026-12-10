#!/usr/bin/env python3
"""Recover article-declared RI tables; Dryad source held separately."""
import argparse,hashlib,io,json,pathlib,urllib.request,xml.etree.ElementTree as ET,zipfile
from openpyxl import load_workbook
PMC='PMC9796645';DOI='10.1111/evo.14565'
BASE='https://www.ebi.ac.uk/europepmc/webservices/rest/'+PMC
def get(u,cap=20_000_000):
    with urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'BALANCE-source-audit/1.0'}),timeout=45) as r:b=r.read(cap+1)
    if len(b)>cap:raise ValueError('size cap')
    return b
def sha(b):return hashlib.sha256(b).hexdigest()
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=False)
    res={'doi':DOI,'pmcid':PMC,'files':[]}
    try:
        b=get(BASE+'/fullTextXML',5000000);x=ET.fromstring(b)
        if DOI not in [n.text for n in x.iter('article-id') if n.attrib.get('pub-id-type')=='doi']:raise ValueError('article DOI mismatch')
        declared={pathlib.PurePosixPath(n.get('{http://www.w3.org/1999/xlink}href','')).name for n in x.iter() if n.get('{http://www.w3.org/1999/xlink}href','').lower().endswith('.xlsx')}
        res.update(article_sha256=sha(b),declared=sorted(declared))
        z=get(BASE+'/supplementaryFiles');res['zip_sha256']=sha(z)
        with zipfile.ZipFile(io.BytesIO(z)) as q:
            res['members']=q.namelist()
            for n in q.namelist():
                name=pathlib.PurePosixPath(n).name
                if name not in declared or q.getinfo(n).file_size>2_000_000:continue
                raw=q.read(n);w=load_workbook(io.BytesIO(raw),read_only=True,data_only=True)
                schema={s.title:{'rows':s.max_row,'cols':s.max_column,'first_rows':[[v if v is None or isinstance(v,(str,int,float,bool)) else str(v) for v in row] for row in s.iter_rows(max_row=min(s.max_row or 8,8),values_only=True)]} for s in w};w.close()
                (a.out/name).write_bytes(raw);res['files'].append({'name':name,'bytes':len(raw),'sha256':sha(raw),'schema':schema})
    except Exception as e:res['error']=str(e)
    (a.out/'RECEIPT.json').write_text(json.dumps(res,ensure_ascii=False,indent=2,allow_nan=False)+'\n');print('RI_SUPPLEMENT '+json.dumps(res,ensure_ascii=False,allow_nan=False))
if __name__=='__main__':main()
