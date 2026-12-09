#!/usr/bin/env python3
"""Observed developing seeds under six treatments, paired by original plant identity."""
from __future__ import annotations
import argparse,collections,io,itertools,json,math,pathlib,statistics
import numpy as np
from openpyxl import load_workbook
from scripts.analyze_keller_transfer import fetch,SRC,SHA,MD5

def load(b):
    w=load_workbook(io.BytesIO(b),data_only=True,read_only=True)
    s=w['Raw Data Experiment E'];rows=list(s.values);w.close()
    if list(rows[0][:4])!=['Pollination Treatment','Morph Type','Plant Identity','Number of Developing Seeds']:raise ValueError('header mismatch')
    g=collections.defaultdict(list);source=[];holds=[]
    for i,r in enumerate(rows[1:],2):
        if not any(x is not None for x in r):continue
        a,m,p,y=r[:4]
        if not all(isinstance(x,str) and x.strip() for x in (a,m,p)) or m not in ('L-morph','S-morph') or not isinstance(y,(int,float)) or isinstance(y,bool) or not math.isfinite(y) or y<0 or int(y)!=y:
            holds.append({'row':i,'cells':list(r[:4])});continue
        a,m,p=a.strip(),m.strip(),p.strip()
        g[m,p,a].append(int(y));source.append({'row':i,'morph':m,'plant':p,'treatment':a,'developing_seeds':int(y)})
    if len({(m,p) for m,p,a in g})>10 or len({a for m,p,a in g})!=6:raise ValueError('unexpected design labels '+str(list(g)[:20]))
    for p in {p for m,p,a in g}:
        if len({m for m,pp,a in g if p==pp})!=1:raise ValueError('ambiguous plant identity')
    return g,source,holds
def avg(a):return statistics.mean(a)
def paired(a,b,rng,B=20000):
    x=np.array(a,float);y=np.array(b,float);n=len(x)
    if n<2:return {'status':'insufficient_pairs','n':n}
    obs=x.mean()-y.mean();idx=rng.integers(n,size=(B,n))
    u=x[idx].mean(1);v=y[idx].mean(1);d=u-v
    good=(u>0)&(v>0)
    p={'n':n,'mean_treated':float(x.mean()),'mean_comparator':float(y.mean()),'mean_difference':float(obs),'bootstrap95_difference':np.quantile(d,[.025,.975]).tolist(),'positive_plant_differences':int((x>y).sum()),'negative_plant_differences':int((x<y).sum()),'ties':int((x==y).sum()),'ratio_of_means':float(x.mean()/y.mean()) if y.mean()>0 else None,'valid_log_draws':int(good.sum()),'bootstrap95_lnRR_conditional_finite':np.quantile(np.log(u[good]/v[good]),[.025,.975]).tolist() if good.any() else None}
    # A paired sign-flip reference diagnostic under symmetry, not an exact randomization test.
    ds=x-y;per=[abs(np.dot(ds,s)/n) for s in itertools.product((-1,1),repeat=n)]
    p['sign_flip_reference_p']=sum(v>=abs(obs)-1e-12 for v in per)/len(per)
    loo=[float(np.delete(ds,i).mean()) for i in range(n)];p['leave_one_plant_difference_range']=[min(loo),max(loo)]
    return p
def run(g,source,holds):
    rng=np.random.default_rng(20261209)
    labels=sorted({a for m,p,a in g});plants={m:sorted({p for mm,p,a in g if mm==m}) for m in ('L-morph','S-morph')}
    groups={}
    for m,ps in plants.items():
        groups[m]={}
        for t in labels:
            r=[{'plant':p,'n_observed_flowers':len(g[m,p,t]),'counts':g[m,p,t],'mean':avg(g[m,p,t])} for p in ps if (m,p,t) in g]
            groups[m][t]={'n_plants':len(r),'n_flower_rows':sum(x['n_observed_flowers'] for x in r),'n_zero_rows':sum(y==0 for x in r for y in x['counts']),'plant_weighted_mean':avg([x['mean'] for x in r]) if r else None,'flower_weighted_mean':avg([y for x in r for y in x['counts']]) if r else None,'records':r}
    # Retain all pairwise treatment contrasts instead of silently guessing labels.
    pair={}
    for m,ps in plants.items():
        for i,t in enumerate(labels):
            for c in labels[:i]:
                eligible=[p for p in ps if (m,p,t) in g and (m,p,c) in g]
                v=paired([avg(g[m,p,t]) for p in eligible],[avg(g[m,p,c]) for p in eligible],rng)
                pair[m+'|'+t+' minus '+c]={'treated':t,'comparator':c,'morph':m,'plant_ids':eligible,**v}
    # Explicit hypothetical 3-per-treatment balanced allocation, only if no observed cell exceeds three.
    bounds=None
    if all(len(v)<=3 for v in g.values()) and all(len(p)==5 for p in plants.values()):
        bounds={}
        maxobs=max(r['developing_seeds'] for r in source)
        for m,ps in plants.items():
            bounds[m]={}
            for t in labels:
                sums=sum(sum(g.get((m,p,t),[])) for p in ps)
                n=sum(len(g.get((m,p,t),[])) for p in ps)
                bounds[m][t]={'n_observed':n,'hypothetical_n_allocated':15,'observed_sum':sums,'missing_zero_mean':sums/15,'missing_0_to_observed_max_mean_bounds':[sums/15,(sums+(15-n)*maxobs)/15],'observed_global_max':maxobs}
    return {'source_sha256':SHA,'n_observed_rows':len(source),'n_plants':sum(len(v) for v in plants.values()),'nominal_manually_pollinated_flowers':180,'treatment_labels':labels,'plant_ids':plants,'unparsed_rows':holds,'group_summaries':groups,'all_pairwise_observed_plant_contrasts':pair,'hypothetical_balanced_allocation_bounds':bounds,'source_records':source,'scope':'Experiment E P. vulgaris. Observed developing seed counts, source plant identity and treatment; repeated flower rows averaged per plant, complete pair only for each comparison. Original Methods 180 hand pollinations/10 plants and one to three flowers per treatment, raw sheet may represent a subset (no observed missing-flower fates). Do not equate absent records with zero seeds. Hypothetical balanced 3-per-arm sensitivity is not actual flower allocation reconstruction. Bootstraps descriptive n<=5 per morph, paired sign-flip reference assumes symmetric paired differences and is not exact randomized inference. No paternity, pollen dose or same-flower transfer linkage to Exp A; separate experiment, same plant system. No newly discovered sexual interference mechanism.'}
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args();a.out.parent.mkdir(parents=True,exist_ok=True)
    d=run(*load(fetch(SRC,SHA,MD5,25620)))
    a.out.write_text(json.dumps(d,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
    print('KELLER_SEED_RESULT '+json.dumps({k:v for k,v in d.items() if k!='source_records'},ensure_ascii=False,allow_nan=False))
if __name__=='__main__':main()
