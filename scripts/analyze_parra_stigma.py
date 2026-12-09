#!/usr/bin/env python3
"""Separate community-level conspecific share from total pollen using original aggregated records."""
import argparse,collections,io,json,math,pathlib
import numpy as np
from scipy.stats import spearmanr
from openpyxl import load_workbook
from scripts.analyze_keller_transfer import fetch
NAME='Parra-Tabla_et_al._DataHpTransfer.xls.xlsx'
SHA='3d4849e82c8da1c2ae58263b5e2e052498fa162348e64a08354fda370df94d29'
def run(b):
    w=load_workbook(io.BytesIO(b),read_only=True,data_only=True);rows=list(w['Pollen data'].values);w.close()
    H=['Community','Species','Origin','Conspecific_pollen','heterospecific_pollen_proportion','Heterospecific_pollen_richness','Pollen_tubes','Alien_heterospecific_pollen_proportion','Prop_pollen_tubes']
    if list(rows[0][:9])!=H:raise ValueError('source header')
    a=[];hold=[];keys=collections.Counter();raw_keys=collections.defaultdict(list)
    for i,r in enumerate(rows[1:],2):
        if all(v is None for v in r):continue
        site,s,o,cp,h,rich,tubes,alien,pr=r[:9]
        def num(x):return isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x)
        if not isinstance(site,str) or not isinstance(s,str) or not all(num(v) for v in (cp,h,tubes,pr)) or cp<0 or not 0<=h<1 or tubes<0:
            hold.append({'row':i,'values':list(r[:9]),'reason':'unreconstructible total from CP and proportion'});continue
        keys[site,s]+=1;raw_keys[site,s].append({'row':i,'values':list(r[:9])});total=cp/(1-h)
        if total<=0:hold.append({'row':i,'values':list(r[:9]),'reason':'zero reconstructed total'});continue
        a.append({'site':site,'species':s,'origin':o,'CP':float(cp),'HP_fraction':float(h),'total':float(total),'tubes':float(tubes),'reported_tube_fraction':float(pr),'tube_fraction_error':float(tubes/total-pr)})
    duplicates=[{'site':k[0],'species':k[1],'records':raw_keys[k]} for k,n in keys.items() if n>1]
    # Ambiguous aggregate grain: no summing or choosing an arbitrary duplicate.
    a=[r for r in a if keys[r['site'],r['species']]==1]
    sites=collections.defaultdict(list)
    for r in a:sites[r['site']].append(r)
    res={}
    for s,g in sites.items():
        # Ranking over aggregated species counts reflects sampling effort as well as per-stigma load.
        pairs=[(x,y) for i,x in enumerate(g) for y in g[i+1:]]
        def cmp(k,j):
            ties=neg=pos=0
            for x,y in pairs:
                t=(x[k]-y[k])*(x[j]-y[j])
                if abs(t)<1e-9:ties+=1
                elif t<0:neg+=1
                else:pos+=1
            return {'n_pairs':len(pairs),'opposite_order':neg,'same_order':pos,'ties':ties}
        res[s]={'n_species':len(g),'total_vs_CP':cmp('total','CP'),'total_vs_tubes':cmp('total','tubes'),'CP_vs_tubes':cmp('CP','tubes')}
    return {'n_rows':len(rows)-1,'n_admitted':len(a),'n_species':len({r['species'] for r in a}),'n_communities':len(res),'hold':hold,'quarantined_duplicate_keys':duplicates,'site_rank_diagnostics':res,
        'max_abs_reported_tube_fraction_discrepancy':max(abs(r['tube_fraction_error']) for r in a),'records':a,
        'scope':'Community×species aggregate sums, ambiguous repeated keys excluded in their entirety, not individual plants or rates per stigma; total reconstructed from conspecific count/(1-heterospecific proportion), approximate because published proportions rounded. Species pairs share observations; no binomial independence, no meta-pool with heterostylous compatibility. Rankings may reflect sampling effort; no causal fitness or compatibility inference. Tube counts not seeds. Total-versus-CP rank diagnostic is descriptive and separate.'}
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',required=True,type=pathlib.Path);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=False)
    d=run(fetch('https://zenodo.org/api/records/4070265/files/'+NAME+'/content',SHA,'f1b344223ab7cd5393dc8579a23b8a32',66672));(a.out/'RESULT.json').write_text(json.dumps(d,indent=2,ensure_ascii=False,allow_nan=False)+'\n');print('PARRA_STIGMA '+json.dumps({k:v for k,v in d.items() if k!='records'},allow_nan=False))
if __name__=='__main__':main()
