#!/usr/bin/env python3
"""Within-maternal-line baseline normalization, preserving the exact reciprocal line pairs."""
from __future__ import annotations
import argparse,collections,json,math,pathlib
import numpy as np
from scripts.analyze_mimulus_reciprocal_budgets import load,fetch,URL,SHA,MD5,SP,group,budget,finite_summary
B=20000
def means(a):
    return np.asarray([[r['total'],r['viable']] for r in a],float).mean(0)
def build(rows,include_self):
    pure=[r for r in rows if r['s']==r['t'] and (include_self or r['mat']!=r['pat'])]
    # Equal paternal-line weighting within maternal line; no assumed common parental fecundity.
    by=group(pure,lambda r:r['mat']);bas={}
    for l,q in by.items():
        v=group(q,lambda r:r['pat']);m=np.mean([means(a) for a in v.values()],axis=0)
        if min(m)>0:bas[l]={'mean':m.tolist(),'n_fruits':len(q),'n_paternal_lines':len(v),'paternal_lines':sorted(v)}
    return bas
def reciprocal(rows,bas,a,b):
    g=group([r for r in rows if (r['s'],r['t']) in ((a,b),(b,a))],lambda r:(r['mat'],r['pat']))
    pairs=[];holds=[]
    for (l,r),x in sorted(g.items()):
        if x[0]['s']!=a or (r,l) not in g:continue
        y=g[r,l]
        if l not in bas or r not in bas:
            holds.append({'A':l,'B':r,'reason':'no positive within-line baseline'});continue
        u,v=means(x),means(y);cu,cv=np.array(bas[l]['mean']),np.array(bas[r]['mean'])
        X,Y=u/cu,v/cv
        pairs.append({'A':l,'B':r,'A_hybrid':u.tolist(),'B_hybrid':v.tolist(),'A_baseline':cu.tolist(),'B_baseline':cv.tolist(),'A_relative':X.tolist(),'B_relative':Y.tolist(),'absolute':budget(u,v),'standardized':budget(X,Y)})
    if not pairs:return {'n':0,'holds':holds}
    X=np.asarray([p['A_relative'] for p in pairs]);Y=np.asarray([p['B_relative'] for p in pairs])
    agg=budget(X.mean(0),Y.mean(0))
    rng=np.random.default_rng(20261211)
    # Crossed parent resampling reference, with fixed line baselines. Not independent species pairs.
    al=sorted({p['A'] for p in pairs});bl=sorted({p['B'] for p in pairs})
    ai=np.array([al.index(p['A']) for p in pairs]);bi=np.array([bl.index(p['B']) for p in pairs])
    aw=rng.multinomial(len(al),np.ones(len(al))/len(al),size=B)
    bw=rng.multinomial(len(bl),np.ones(len(bl))/len(bl),size=B)
    w=aw[:,ai]*bw[:,bi];ok=w.sum(1)>0;w=w[ok]
    u=(w@X)/w.sum(1)[:,None];v=(w@Y)/w.sum(1)[:,None]
    z=[budget(x,y) for x,y in zip(u,v)]
    loo=[]
    for line in sorted(set(al+bl)):
        q=np.array([line not in (p['A'],p['B']) for p in pairs])
        if q.any():loo.append({'removed':line,'n':int(q.sum()),**budget(X[q].mean(0),Y[q].mean(0))})
    def profile(p,key):
        q=p[key];return q['total_sign']*q['viable_sign']<0
    return {'n':len(pairs),'holds':holds,'n_A_lines':len(al),'n_B_lines':len(bl),'aggregate_relative_A':X.mean(0).tolist(),'aggregate_relative_B':Y.mean(0).tolist(),'aggregate':agg,
       'profiles':{'absolute_reversals_same_pairs':sum(profile(p,'absolute') for p in pairs),'standardized_reversals':sum(profile(p,'standardized') for p in pairs),'standardized_opposing':sum(p['standardized']['fraction_sign'] is not None and p['standardized']['total_sign']*p['standardized']['fraction_sign']<0 for p in pairs),'reversal_in_both':sum(profile(p,'absolute') and profile(p,'standardized') for p in pairs),'total_order_changed_by_normalization':sum(p['absolute']['total_sign']!=p['standardized']['total_sign'] for p in pairs),'viable_order_changed_by_normalization':sum(p['absolute']['viable_sign']!=p['standardized']['viable_sign'] for p in pairs)},
       'crossed_parent_reference':{'nonempty_draws':int(ok.sum()),'intervals_fixed_baseline':{k:finite_summary([r[k] for r in z]) for k in ('log_total','log_fraction','log_viable')},'reversal_fraction':sum(r['total_sign']*r['viable_sign']<0 for r in z)/len(z)},
       'leave_parent_out_fixed_baseline':loo,'pairs':pairs}
def run(rows,audit):
    rows=[r for r in rows if all(r[k] is not None for k in ('total','viable','inviable')) and r['total']==r['viable']+r['inviable']]
    if len(rows)!=369:raise ValueError('source count drift')
    variants={}
    for self in (False,True):
        bas=build(rows,self);variants['include_self' if self else 'exclude_self']={'baseline':bas,'species_pairs':{a+'x'+b:reciprocal(rows,bas,a,b) for i,a in enumerate(SP) for b in SP[i+1:]}}
    return {'source_sha256':SHA,'n_closed_visual_rows':len(rows),'source_audit':audit,'variants':variants,
      'scope':'Observed fruit seed counts only; maternal-line standardization H/C with equal paternal-line mean of observed conspecific crosses, primary excludes same line (not necessarily different individual genotype). Separate total and visually developed seed counts. Aggregate standardized yield ratio decomposes via ratio-of-means relative yield fraction; that component is not a literal individual viability probability. Exact reciprocal line pairs, shared lines. Crossed parent bootstrap with fixed observed baselines and leave-parent deletion are conditional descriptive sensitivity, not sampling intervals for entire populations or estimates of true isolation. No correction for missing pollination attempts, no lifetime gene flow, no pseudocount. Not an independent replicate of #300.'}
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args()
    d=run(*load(fetch(URL,SHA,MD5,99483)));a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(d,indent=2,allow_nan=False)+'\n')
    print('NORMALIZED_MIMULUS '+json.dumps(d,allow_nan=False))
if __name__=='__main__':main()
