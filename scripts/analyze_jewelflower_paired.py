#!/usr/bin/env python3
"""Jewelflower observed hand-cross yields, paired maternal baselines, separate F1 cohort audit."""
import argparse,collections,json,math,pathlib,statistics
import numpy as np
from scripts.recover_jewelflower_csv import load
SP=('Sbre','Shes')
B=20000
def group(rows,key):
    d=collections.defaultdict(list)
    for r in rows:d[key(r)].append(r)
    return dict(d)
def number(s):
    if s.strip().lower() in ('','na','nan','n/a'):return None
    x=float(s)
    if x<0 or int(x)!=x or not math.isfinite(x):raise ValueError('invalid count '+s)
    return int(x)
def cross_rows(raw):
    out=[];excluded=[];bad=[]
    for i,r in enumerate(raw,2):
        a,b=r['maternal_species'],r['paternal_species'];f,s,v=[number(r[k]) for k in ('fruitset','seedset','n_viable_seeds')]
        if a not in SP or b not in SP:
            excluded.append({'row':i,'mother':a,'father':b,'fruitset':f,'seedset':s,'viable':v});continue
        if r['geography'] not in ('allopatric','sympatric') or not r['maternal_code'] or not r['paternal_code']:raise ValueError('unknown cross key')
        if f not in (0,1) or s not in (0,1) or v is None or (f==0 and (s!=0 or v!=0)) or s!=int(v>0):
            bad.append({'row':i,'record':r});continue
        out.append({'row':i,'s':a,'t':b,'mat':r['maternal_code'],'pat':r['paternal_code'],'mat_site':r['maternal_site'],'pat_site':r['paternal_site'],'geo':r['geography'],'fruit':f,'viable':v})
    if len(out)+len(bad)!=396:raise ValueError('expected 396 observed pollinations')
    return out,excluded,bad
def budget(a,b):
    # Means per attempted cross, including observed no-fruit zeros.
    n,v=a;N,V=b
    def lr(x,y):return math.log(x/y) if min(x,y)>0 else None
    f=lr(n,N);z=lr(v,V)
    return {'fruit':f,'viable_per_fruit':lr(v/n,V/N) if min(n,N)>0 else None,'viable_per_pollination':z,
            'fruit_ratio':n/N if N>0 else None,'viable_ratio':v/V if V>0 else None}
def summ(z):
    x=np.asarray([a for a in z if a is not None and np.isfinite(a)])
    return {'valid':len(x),'percentile95':np.quantile(x,[.025,.975]).tolist() if len(x) else None}
def getmat(q):
    return {k:np.mean([[r['fruit'],r['viable']] for r in v],axis=0) for k,v in group(q,lambda r:(r['mat'],r['s']==r['t'])).items()}
def fit(q,rng):
    p=getmat(q);ids=sorted({i for i,t in p if t}&{i for i,t in p if not t})
    if len(ids)<2:return {'n_paired_mothers':len(ids),'hold':'insufficient paired mothers'},None
    x=np.array([p[i,False] for i in ids]);y=np.array([p[i,True] for i in ids])
    u,v=x.mean(0),y.mean(0);point=budget(u,v)
    idx=rng.integers(len(x),size=(B,len(x)));draw=[budget(a,b) for a,b in zip(x[idx].mean(1),y[idx].mean(1))]
    loo=[budget(np.delete(x,i,0).mean(0),np.delete(y,i,0).mean(0)) for i in range(len(ids))]
    return {'n_paired_mothers':len(ids),'all_mothers':len({r['mat'] for r in q}),'n_rows_in_pairs':sum(r['mat'] in ids for r in q),'within_mean':v.tolist(),'between_mean':u.tolist(),'budget':point,'conditional_intervals':{k:summ([a[k] for a in draw]) for k in ('fruit','viable_per_fruit','viable_per_pollination')},'leave_one_mother':loo,'paired_mother_ids':ids},draw
def crossing(rows,ex,bad):
    rng=np.random.default_rng(20261211);out={};allg={}
    for k,v in sorted(group(rows,lambda r:r['s']+'x'+r['t']).items()):
        allg[k]={'n':len(v),'n_mothers':len({r['mat'] for r in v}),'n_fathers':len({r['pat'] for r in v}),'fruit_count':sum(r['fruit'] for r in v),'viable_seed_count':sum(r['viable'] for r in v),'seeded_crosses':sum(r['viable']>0 for r in v)}
    for geo in ('all','sympatric','allopatric'):
        out[geo]={'mothers':{},'direction_difference':{}}
        dd={}
        for s in SP:
            q=[r for r in rows if r['s']==s and (geo=='all' or r['geo']==geo)]
            out[geo]['mothers'][s],dd[s]=fit(q,rng)
        if all(dd[s] is not None for s in SP):
            a,b=[out[geo]['mothers'][s]['budget'] for s in SP]
            for k in ('fruit','viable_per_fruit','viable_per_pollination'):
                z=[None if x[k] is None or y[k] is None else x[k]-y[k] for x,y in zip(dd[SP[0]],dd[SP[1]])]
                out[geo]['direction_difference'][k]={'Sbre_minus_Shes':None if a[k] is None or b[k] is None else a[k]-b[k],**summ(z)}
    return {'n_rows':len(rows),'excluded_no_valid_paternal_species':ex,'nonclosing_or_missing_cross_rows':bad,'raw_groups':allg,'paired_profiles':out}
def f1(raw,cross):
    keys={(r['mat'],r['pat'],r['s'],r['t']) for r in cross};a=[];excluded=[];seen=set();bad=[]
    for i,r in enumerate(raw,2):
        s,t=r['maternal_sp'],r['paternal_sp']
        if s not in SP or t not in SP:continue
        k=r['cell_code']
        if k in seen:raise ValueError('duplicate cell key '+k)
        seen.add(k);x=[number(r[k]) for k in ('survival_2_3_15','survival_2_20_15','survival_4_9_15')]
        if any(v not in (0,1) for v in x):raise ValueError('bad survival')
        q={'row':i,'s':s,'t':t,'mat':r['maternal_code'],'pat':r['paternal_code'],'sample':r['Control_SUBSAMPLE'],'survival':x,'matched_cross_key':(r['maternal_code'],r['paternal_code'],s,t) in keys}
        if not x[0]>=x[1]>=x[2]:bad.append(q)
        a.append(q)
    def desc(q):
        return {k:{'n_seeds':len(v),'n_parent_cross_keys':len({(r['mat'],r['pat']) for r in v}),'n_matched_cross_rows':sum(r['matched_cross_key'] for r in v),'sample_labels':dict(collections.Counter(r['sample'] for r in v)),'alive_counts':[sum(r['survival'][i] for r in v) for i in range(3)]} for k,v in sorted(group(q,lambda r:r['s']+'x'+r['t']).items())}
    return {'n_target_rows':len(a),'nonmonotone_rows':bad,'all_target':desc(a),'matched_cross_keys_only':desc([r for r in a if r['matched_cross_key']]),'control_yes_for_conspecific_only_sensitivity':desc([r for r in a if r['s']!=r['t'] or r['sample']=='YES']),'scope':'Seed cohort includes visually viable and inviable seeds, some conspecific seeds subsampled; different denominator from viable seed count. No cross-stage product. Exact parent key match is not fruit identity. No final flowering inference until census and subsampling reconcile paper.'}
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args()
    _,_,raw=load('data7_Crossing_data.csv');rows,ex,bad=cross_rows(raw);_,_,v=load('data8_F1_Viability_data.csv')
    d={'crossing':crossing(rows,ex,bad),'f1_audit':f1(v,rows),'scope':'Christie & Strauss 2019, DOI 10.1111/evo.13767. Equal maternal genotype weights and within-genotype heterospecific/conspecific contrast in observed paired mothers. Fruit and visually viable seeds per pollination; ratio-of-means viable per fruit. Observed fruitset 0 and viable 0 are true source zeros, not imputed. Conditional maternal bootstrap ignores shared pollen donors and geography; study not independent across strata. Inter-specific directional difference of H/C is not actual gene flow or a mechanistic postzygotic decomposition. No pooled macro RI claim.'}
    a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(d,indent=2,allow_nan=False)+'\n');print('JEWEL_PAIRED '+json.dumps(d,allow_nan=False))
if __name__=='__main__':main()
