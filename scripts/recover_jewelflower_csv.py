#!/usr/bin/env python3
"""Recover verified original Jewelflower CSV bytes, preserve newline encoding and schemas."""
import argparse,csv,collections,hashlib,io,json,pathlib,urllib.request
BASE='https://zenodo.org/api/records/5010026/files/'
SPECS={'data7_Crossing_data.csv':(28658,'4313a5f85297366fafd327f12f98c66e'),'data8_F1_Viability_data.csv':(114546,'8786a7609ac765ba67ab1062bc6223f1'),'data10_F1_Sterility_backcross_data.csv':(14352,'e478ea6cc673fcba46dacecdbb2b7c35')}
def load(name):
    n,md5=SPECS[name]
    with urllib.request.urlopen(urllib.request.Request(BASE+name+'/content',headers={'User-Agent':'BALANCE-source-audit/1.0'}),timeout=40) as r:b=r.read(n+1)
    if len(b)!=n or hashlib.md5(b).hexdigest()!=md5:raise ValueError('digest mismatch')
    rows=list(csv.reader(io.StringIO(b.decode('utf-8-sig'),newline='')))
    if not rows or len(set(rows[0]))!=len(rows[0]) or any(len(r)!=len(rows[0]) for r in rows[1:] if any(r)):raise ValueError('ragged or duplicate header')
    return b,rows[0],[dict(zip(rows[0],r)) for r in rows[1:] if any(r)]
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=False);d={}
    for name in SPECS:
        b,h,r=load(name);(a.out/name).write_bytes(b)
        d[name]={'sha256':hashlib.sha256(b).hexdigest(),'n':len(r),'header':h,'sample_rows':r[:8],
         'label_fields':{k:dict(collections.Counter(q[k] for q in r)) for k in h if len({q[k] for q in r})<=25}}
    (a.out/'RECEIPT.json').write_text(json.dumps(d,indent=2,allow_nan=False)+'\n');print('JEWEL_SCHEMA '+json.dumps(d,allow_nan=False))
if __name__=='__main__':main()
