#!/usr/bin/env python3
"""Article-linked Zenodo original data recovery, checksum and schema audit."""
import argparse,hashlib,json,pathlib,urllib.parse
from scripts.recover_direction_sources import meta,get,inspect
REC=23020229
TITLE='reproductive isolation emerges from coordinated barriers during mating system divergence'
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=False)
    r={'record':REC,'expected_doi':'10.5281/zenodo.23020229','files':[],'downloads':[]}
    try:
        d=meta('https://zenodo.org/api/records/'+str(REC))
        m=d['metadata'];r['title']=m['title'];r['doi']=d.get('doi',m.get('doi'))
        r['creators']=[x.get('name') for x in m.get('creators',[])]; r['related_identifiers']=m.get('related_identifiers',[])
        if d['id']!=REC or r['doi']!='10.5281/zenodo.23020229' or m['title'].lower()!='reproductive isolation in erysimum':raise ValueError('record identity mismatch')
        # Exact DOI is declared in the published article; title confirmed by first API receipt.
        for f in d.get('files',[]):
            k=f['key'];n=int(f['size']);r['files'].append({'name':k,'size':n,'checksum':f['checksum']})
            if n>5000000 or pathlib.Path(k).name!=k:continue
            if not k.lower().endswith(('.csv','.xlsx','.txt','.md','.tsv','.r','.zip')):continue
            try:
                b=get(f['links']['self'],5000000);alg,h=f['checksum'].split(':',1)
                if len(b)!=n or hashlib.new(alg,b).hexdigest()!=h:raise ValueError('file identity mismatch')
                (a.out/k).write_bytes(b)
                schema=None
                if k.lower().endswith(('.csv','.xlsx','.txt','.md')):
                    try:schema=inspect(b,k)
                    except Exception as e:schema={'schema_error':str(e)}
                if k.lower().endswith('.zip'):
                    import io,zipfile
                    with zipfile.ZipFile(io.BytesIO(b)) as z:schema={'members':[{'name':x.filename,'size':x.file_size} for x in z.infolist()]}
                r['downloads'].append({'name':k,'sha256':hashlib.sha256(b).hexdigest(),'authenticated':True,'schema':schema})
            except Exception as e:r['downloads'].append({'name':k,'error':str(e)})
    except Exception as e:r['error']=str(e)
    (a.out/'RECEIPT.json').write_text(json.dumps(r,indent=2,ensure_ascii=False,allow_nan=False)+'\n');print('ERYSIMUM_SOURCE '+json.dumps(r,ensure_ascii=False,allow_nan=False))
if __name__=='__main__':main()
