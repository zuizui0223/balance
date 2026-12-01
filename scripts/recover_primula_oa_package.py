#!/usr/bin/env python3
"""Recover public PMC OA package and article-declared workbook without guessed paths."""
from __future__ import annotations
import argparse, concurrent.futures as cf,hashlib,io,json,pathlib,tarfile,urllib.request,urllib.parse,xml.etree.ElementTree as ET,zipfile
from scripts.recover_primula_2018_supplement import schema
DOI='10.1093/aobpla/ply059';PMC='PMC6205359'
OA='https://www.ncbi.nlm.nih.gov/pmc/utils/oa/oa.fcgi?id='+PMC
EU='https://www.ebi.ac.uk/europepmc/webservices/rest/'+PMC
XL='{http://www.w3.org/1999/xlink}href'
def get(url,cap=30_000_000):
    with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'BALANCE-research-source-audit/1.0','Accept':'*/*'}),timeout=35) as r:
        b=r.read(cap+1)
        if len(b)>cap:raise ValueError('size cap')
        return b,r.url
def sha(b):return hashlib.sha256(b).hexdigest()
def article(b):
    x=ET.fromstring(b)
    ids={n.text for n in x.iter('article-id') if n.attrib.get('pub-id-type')=='doi'}
    if DOI not in ids:raise ValueError('article DOI mismatch')
    return x,{pathlib.PurePosixPath(n.get(XL,'')).name for n in x.iter() if n.get(XL,'').lower().endswith(('.xls','.xlsx'))}
def tar_members(raw):
    with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz') as f:
        return [(m.name,f.extractfile(m).read()) for m in f.getmembers() if m.isfile() and m.size<12_000_000 and m.name.lower().endswith(('.nxml','.xml','.xls','.xlsx'))]
def zip_members(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        return [(n,z.read(n)) for n in z.namelist() if z.getinfo(n).file_size<12_000_000 and n.lower().endswith(('.nxml','.xml','.xls','.xlsx'))]
def save(out,raw,entries,xml,source):
    x,declared=article(xml);r={'source':source,'archive_sha256':sha(raw),'article_sha256':sha(xml),'declared':sorted(declared),'files':[],'candidate_members':[n for n,_ in entries]}
    for n,b in entries:
        name=pathlib.PurePosixPath(n).name
        if name not in declared:continue
        s=schema(b,name);(out/name).write_bytes(b)
        item={'filename':name,'size':len(b),'sha256':sha(b),'schema':s}
        r['files'].append(item);print('PRIMULA_OA_SCHEMA '+json.dumps(item,ensure_ascii=False,default=str))
    (out/'ARTICLE.xml').write_bytes(xml)
    return r
def oa(out):
    try:
        raw,_=get(OA,500_000);x=ET.fromstring(raw)
        links=[n.get('href') for n in x.iter('link') if n.get('format')=='tgz']
        if len(links)!=1:raise ValueError('OA tgz link not uniquely available')
        u=urllib.parse.urlsplit(links[0])
        if u.hostname!='ftp.ncbi.nlm.nih.gov' or not u.path.startswith('/pub/pmc/'):raise ValueError('unexpected OA link host/path')
        url='https://'+u.netloc+u.path
        b,_=get(url);entries=tar_members(b)
        valid=[]
        for name,v in entries:
            if name.lower().endswith(('.nxml','.xml')):
                try:article(v);valid.append(v)
                except Exception:pass
        if len(valid)!=1:raise ValueError('unique DOI-verified article missing')
        return save(out,b,entries,valid[0],url)
    except Exception as e:return {'source':OA,'error':str(e)[:400],'files':[]}
def europe(out):
    try:
        with cf.ThreadPoolExecutor(max_workers=2) as ex:
            a=ex.submit(get,EU+'/fullTextXML',5_000_000);b=ex.submit(get,EU+'/supplementaryFiles')
            xml,_=a.result();raw,_=b.result()
        return save(out,raw,zip_members(raw),xml,EU)
    except Exception as e:return {'source':EU,'error':str(e)[:400],'files':[]}
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=False)
    for n in ('pmc','europe'): (a.out/n).mkdir()
    with cf.ThreadPoolExecutor(max_workers=2) as ex:
        fut=[ex.submit(oa,a.out/'pmc'),ex.submit(europe,a.out/'europe')]
        r=[x.result() for x in fut]
    res={'doi':DOI,'pmcid':PMC,'attempts':r,'recovered':any(q['files'] for q in r)}
    (a.out/'RECEIPT.json').write_text(json.dumps(res,ensure_ascii=False,indent=2,default=str)+'\n')
    print('PRIMULA_OA_RECEIPT '+json.dumps(res,ensure_ascii=False,default=str))
if __name__=='__main__':main()
