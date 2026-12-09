#!/usr/bin/env python3
"""Official Dryad files and matching Zenodo records; source recovery only."""
import argparse,concurrent.futures as cf,hashlib,io,json,pathlib,urllib.parse as u,urllib.request as req
from openpyxl import load_workbook
SPECS={'oenothera':('10.5061/dryad.hqbzkh1g9','pollinator visitation, pollen deposition, and seed set for o. fruticosa',{'FIGO_2019_Data_20210523.xlsx'}),'keller2016':('10.5061/dryad.c715s','both morph- and species-dependent asymmetries',{'ECE-2016-04-00333.xlsx'}),'costa':('10.5061/dryad.r48vj','experimental insights on the function of ancillary',{'Pollen loads.xlsx','Hand pollination experiments.xlsx','Flower and pollen production.xlsx'}),'parra':('10.5061/dryad.qv9s4mwcs','pollen transfer networks reveal alien species',{'Parra-Tabla_et_al._DataHpTransfer.xls.xlsx'}),'keller':('10.5061/dryad.mn6np','heterostyly promotes disassortative pollination',{'FE-2013-00720.xlsx'}),'brys':('10.5061/dryad.b9m3402','impact of individual inaccuracy',{'Brys_Jacquemyn_JEcol_2019_1.xlsx','Brys_Jacquemyn_JEcol_2019_2.xlsx'})}
def get(url,cap=8000000):
    with req.urlopen(req.Request(url,headers={'User-Agent':'BALANCE-source-audit/1.0','Accept':'*/*'}),timeout=30) as r:b=r.read(cap+1)
    if len(b)>cap:raise ValueError('size cap')
    return b
def meta(url):return json.loads(get(url))
def norm(v):return v if v is None or isinstance(v,(str,int,float,bool)) else str(v)
def run(name,out):
    doi,title,expected=SPECS[name];r={'doi':doi,'attempts':[],'official_files':{},'mirrors':[],'downloads':[]}
    try:
        d=meta('https://datadryad.org/api/v2/datasets/'+u.quote('doi:'+doi,safe=''))
        if doi not in str(d.get('identifier','')).lower() or title not in str(d.get('title','')).lower():raise ValueError('Dryad identity mismatch')
        url=u.urljoin('https://datadryad.org',d['_links']['stash:version']['href'])+'/files'
        for f in meta(url)['_embedded']['stash:files']:
            k=f['path']
            if k not in expected:continue
            alg=f['digestType'].replace('-','').lower()
            if alg not in ('md5','sha256'):raise ValueError('unexpected hash')
            r['official_files'][k]={'size':int(f['size']),'algorithm':alg,'digest':f['digest'],'id':f['_links']['self']['href'].split('/')[-1]}
    except Exception as e:r['attempts'].append({'dryad_error':str(e)})
    opts=[]
    for k,f in r['official_files'].items():opts.append((k,f,'https://datadryad.org/downloads/file_stream/'+f['id'],None))
    try:
        z=meta('https://zenodo.org/api/records?'+u.urlencode({'q':'doi:"'+doi+'"','size':10}))
        for a in z.get('hits',{}).get('hits',[]):
            m=a.get('metadata',{})
            ids=[str(a.get('doi','')),str(m.get('doi',''))]+[str(v.get('identifier','')) for v in m.get('related_identifiers',[]) or []]
            if title not in str(m.get('title','')).lower() or not any(doi in i.lower() for i in ids):continue
            r['mirrors'].append({'id':a['id'],'files':[{'key':f['key'],'size':f['size'],'checksum':f['checksum']} for f in a.get('files',[])]})
            for f in a.get('files',[]):
                k=f['key'];q=r['official_files'].get(k)
                if q and int(f['size'])==q['size']:
                    opts.append((k,q,f['links']['self'],f['checksum']))
    except Exception as e:r['attempts'].append({'zenodo_error':str(e)})
    def fetch(v):
        k,f,url,checksum=v
        try:
            b=get(url)
            if len(b)!=f['size'] or hashlib.new(f['algorithm'],b).hexdigest()!=f['digest']:raise ValueError('Dryad byte digest mismatch')
            if checksum:
                alg,d=checksum.split(':',1)
                if hashlib.new(alg,b).hexdigest()!=d:raise ValueError('mirror digest mismatch')
            w=load_workbook(io.BytesIO(b),read_only=True,data_only=True);schema={s.title:{'rows':s.max_row,'cols':s.max_column,'first_rows':[[norm(x) for x in row] for row in s.iter_rows(max_row=min(s.max_row or 16,16),values_only=True)]} for s in w};w.close()
            return {'name':k,'url':url,'sha256':hashlib.sha256(b).hexdigest(),'authenticated':True,'schema':schema},b
        except Exception as e:return {'name':k,'url':url,'authenticated':False,'error':str(e)},None
    with cf.ThreadPoolExecutor(max_workers=4) as ex:
        for q,b in ex.map(fetch,opts):
            r['downloads'].append(q)
            if b is not None:(out/q['name']).write_bytes(b)
    r['all_expected_authenticated']=expected<={q['name'] for q in r['downloads'] if q['authenticated']}
    return r
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--source',choices=SPECS,required=True);p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=False);r=run(a.source,a.out);(a.out/'RECEIPT.json').write_text(json.dumps(r,ensure_ascii=False,indent=2));print('DISTYLY_SOURCE '+json.dumps(r,ensure_ascii=False))
