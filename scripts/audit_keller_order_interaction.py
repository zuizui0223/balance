#!/usr/bin/env python3
"""Direct morph by arrival-order contrast using the verified Keller receipt."""
import argparse,itertools,json,pathlib,numpy as np
ROOT=pathlib.Path(__file__).resolve().parents[1]
SOURCE=ROOT/'results/pollen_seed_consequence/KELLER_SEED_VERIFIED_20261209.json'
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',required=True,type=pathlib.Path);a=p.parse_args()
    d=json.loads(SOURCE.read_text());x=d['group_summaries'];ds={}
    for m in ('L-morph','S-morph'):
        p={r['plant']:r['mean'] for r in x[m]['Intra-Inter[2hrs]']['records']}
        q={r['plant']:r['mean'] for r in x[m]['Inter-Intra[2hrs]']['records']}
        if set(p)!=set(q) or len(p)!=5:raise ValueError('pairing')
        ds[m]=np.array([p[k]-q[k] for k in sorted(p)])
    l=ds['L-morph'];s=ds['S-morph'];rng=np.random.default_rng(20261209)
    obs=s.mean()-l.mean();draw=s[rng.integers(5,size=(20000,5))].mean(1)-l[rng.integers(5,size=(20000,5))].mean(1)
    z=np.r_[l,s];perm=[]
    for i in itertools.combinations(range(10),5):
        j=np.array(i);other=np.array([k for k in range(10) if k not in i]);perm.append(z[j].mean()-z[other].mean())
    loo=[np.delete(s,i).mean()-np.delete(l,j).mean() for i in range(5) for j in range(5)]
    out={'n_plants_per_morph':5,'plant_differences':{k:v.tolist() for k,v in ds.items()},'S_minus_L_order_effect_difference':float(obs),'conditional_plant_bootstrap95':np.quantile(draw,[.025,.975]).tolist(),'exchangeability_reference_p':sum(abs(v)>=abs(obs)-1e-12 for v in perm)/len(perm),'n_label_splits':len(perm),'one_per_morph_deletion_range':[float(min(loo)),float(max(loo))],
    'scope':'Observed flowers only. Morph labels not randomized; label permutation is exchangeability diagnostic not causal test. Paired arm means then S-L interaction on absolute developing seed count, not difference between significance labels. n=5 per morph. 107/180 records; full nominal allocation bounds can reverse effects. No new seed or paternity data.'}
    a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(out,indent=2,allow_nan=False)+'\n');print('KELLER_ORDER_INTERACTION '+json.dumps(out,allow_nan=False))
if __name__=='__main__':main()
