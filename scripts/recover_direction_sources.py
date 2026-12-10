#!/usr/bin/env python3
"""Recover precisely identified public reciprocal-isolation datasets, pin bytes and inspect schema."""
import argparse,csv,hashlib,io,json,pathlib,urllib.parse as u,urllib.request as req
from openpyxl import load_workbook
SPECS={
 'coughlan':('10.5061/dryad.cz8w9ghzr','patterns of hybrid seed inviability in perennials',{'Patterns_of_HSI_Mdecorus_guttatus.xlsx','Patterns_of_HSI_WithinMdecorus.xlsx','Coughlan_et_al._2019._README.txt'},None),
 'boechera':('10.5061/dryad.73n5tb2vq','the evolution of sex is tempered by costly hybridization',{'F1success_data.csv','F1germination_data.csv','README.txt'},None),
 'clarkia':('10.5061/dryad.n4mm0','rapid evolution of reproductive isolation between incipient outcrossing and selfing',{'Single-donor crosses_Briscoe Runquist et al.csv','F1 seed viab_Briscoe Runquist et al.csv','Pollen tube growth_Briscoe Runquist et al.csv'},None),
 'frayer':('10.5061/dryad.xsj3tx9tr','introgression and parental conflict',{'heat_map_data.csv','README.md','corallinusXdecorus_crosses.xlsx'},None),
 'phlox':('10.5061/dryad.fttdz091s','mismatch between pollen and pistil size',None,None),
 'arabis':('10.5061/dryad.7d7wm3808','differences in mating system and predicted parental conflict',{'SeedsPetrenEtal.csv','F1PlantsPetrenEtal.csv','README.md'},None),
 'eunanus':('10.5061/dryad.7wm37pvzc','strong postmating reproductive isolation',{'Crosses_seed_counts.csv','README.md','Pollen_counts.csv'},None),
 'christie':('10.25338/B8GS8S','the strength of reproductive isolating barriers in seed plants',{'RI_data_FINAL.csv','README.txt'},6784799),
 'mimulus':('10.5061/dryad.8kprr4xm2','evolution of multiple postzygotic barriers',{'tilingiiCH1_rawdata.xlsx'},None),
 'jewelflower':('10.5061/dryad.72sn74q','reproductive isolation and the maintenance of species boundaries',{'data7_Crossing_data.csv','data8_F1_Viability_data.csv','data10_F1_Sterility_backcross_data.csv'},None)
}
def get(url,cap=6_000_000):
    with req.urlopen(req.Request(url,headers={'User-Agent':'BALANCE-source-audit/1.0','Accept':'*/*'}),timeout=35) as r:
        b=r.read(cap+1)
        if len(b)>cap:raise ValueError('size cap')
        return b
def meta(url):return json.loads(get(url))
def norm(v):return v if v is None or isinstance(v,(str,int,float,bool)) else str(v)
def inspect(b,name):
    if name.endswith('.xlsx'):
        w=load_workbook(io.BytesIO(b),data_only=True,read_only=True)
        z={s.title:{'rows':s.max_row,'cols':s.max_column,'first_rows':[[norm(v) for v in r] for r in s.iter_rows(max_row=min(8,s.max_row or 8),values_only=True)]} for s in w};w.close();return z
    s=b.decode('utf-8-sig',errors='strict')
    if name.endswith('.csv'):
        rows=list(csv.reader(io.StringIO(s,newline='')));return {'rows':len(rows),'first_rows':rows[:8]}
    return {'text':s[:20000]}
def run(key,out):
    doi,title,names,pinned=SPECS[key];r={'doi':doi,'official_files':{},'attempts':[],'mirrors':[],'downloads':[]}
    try:
        d=meta('https://datadryad.org/api/v2/datasets/'+u.quote('doi:'+doi,safe=''))
        if doi.lower() not in str(d.get('identifier','')).lower() or title not in str(d.get('title','')).lower():raise ValueError('Dryad identity')
        link=u.urljoin('https://datadryad.org',d['_links']['stash:version']['href'])+'/files'
        for f in meta(link)['_embedded']['stash:files']:
            if (names is not None and f['path'] in names) or (names is None and int(f['size'])<=500000 and (f['path'].lower().endswith(('.csv','.xlsx','.md','.txt')))):
                r['official_files'][f['path']]={'size':int(f['size']),'algorithm':f['digestType'].lower().replace('-',''),'digest':f['digest'],'id':f['_links']['self']['href'].split('/')[-1]}
    except Exception as e:r['attempts'].append({'dryad_error':str(e)})
    if names is None:names=set(r['official_files'])
    opts=[]
    for n,f in r['official_files'].items():opts.append((n,f,'https://datadryad.org/downloads/file_stream/'+f['id'],None))
    try:
        if pinned:z=[meta('https://zenodo.org/api/records/'+str(pinned))]
        else:z=meta('https://zenodo.org/api/records?'+u.urlencode({'q':'doi:"'+doi+'"','size':10})).get('hits',{}).get('hits',[])
        for a in z:
            m=a.get('metadata',{});ids=[str(a.get('doi','')),str(m.get('doi',''))]+[str(v.get('identifier','')) for v in m.get('related_identifiers',[]) or []]
            if title not in str(m.get('title','')).lower() or not (any(doi.lower() in v.lower() for v in ids) or pinned==a.get('id')):continue
            r['mirrors'].append({'id':a['id'],'title':m.get('title'),'identifiers':ids,'files':[{'key':f['key'],'size':f['size'],'checksum':f['checksum']} for f in a.get('files',[])]})
            for f in a.get('files',[]):
                n=f['key'];q=r['official_files'].get(n)
                if q and q['size']==int(f['size']):opts.append((n,q,f['links']['self'],f['checksum']))
    except Exception as e:r['attempts'].append({'zenodo_error':str(e)})
    for n,f,url,checksum in opts:
        if any(x['name']==n and x.get('authenticated') for x in r['downloads']):continue
        try:
            b=get(url)
            if len(b)!=f['size'] or hashlib.new(f['algorithm'],b).hexdigest()!=f['digest']:raise ValueError('official digest mismatch')
            if checksum:
                alg,h=checksum.split(':',1)
                if hashlib.new(alg,b).hexdigest()!=h:raise ValueError('mirror digest mismatch')
            schema=inspect(b,n);(out/n).write_bytes(b)
            r['downloads'].append({'name':n,'url':url,'authenticated':True,'sha256':hashlib.sha256(b).hexdigest(),'schema':schema})
        except Exception as e:r['downloads'].append({'name':n,'url':url,'authenticated':False,'error':str(e)})
    r['all_expected_authenticated']=names<={x['name'] for x in r['downloads'] if x.get('authenticated')}
    return r
def main():
    p=argparse.ArgumentParser();p.add_argument('--source',choices=SPECS,required=True);p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=False);r=run(a.source,a.out);(a.out/'RECEIPT.json').write_text(json.dumps(r,indent=2,ensure_ascii=False,allow_nan=False)+'\n');print('RI_SOURCE '+json.dumps(r,ensure_ascii=False,allow_nan=False))
if __name__=='__main__':main()
