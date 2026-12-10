#!/usr/bin/env python3
"""Clarkia: same mother-genotype ovule fertilization and maturation budgets."""
import argparse,collections,json,math,pathlib
import numpy as np
from scripts.ri_stage_common import get,group,num
REC=4995818
NAME='Single-donor%20crosses_Briscoe%20Runquist%20et%20al.csv'
SHA='c8215abe65ebb0d097e4090b1bd519ea870f465105d6d391b08f065a88c9e707'
SP=('P','X')
MAP={('X','X'):'1',('P','X'):'2',('X','P'):'3',('P','P'):'4'}
B=20000
def read():
    raw=get(REC,NAME,SHA,45677)
    if len(raw)!=1085:raise ValueError('source count changed')
    a=[];other=[];bad=[];keys=set();labels=collections.Counter();flag=collections.Counter()
    for i,r in enumerate(raw,2):
        s,p=r['Mat.ssp'],r['Pat.ssp'];t=r['Treatment'];region=r['Pop.type']
        labels[str((s,p,t,r['trt'],region))]+=1
        if s not in SP or p not in SP or MAP.get((s,p))!=t or r['trt']!=t:
            other.append({'row':i,'labels':[s,p,t,r['trt'],region],'source':r});continue
        if region not in ('S','A'):raise ValueError('region '+region)
        n,f,u,z=[num(r[k]) for k in ('seeds','aborted','unfert','tot.seed')]
        if None in (n,f,u,z) or z<=0 or n+f+u!=z:
            bad.append({'row':i,'record':r});continue
        if not r['Maternal.Genotype'] or not r['Maternal.Pop'] or not r['Paternal.Pop']:raise ValueError('identity')
        key=r['']
        if key in keys:raise ValueError('duplicate row identifier')
        keys.add(key)
        flag[str((r['Fruit.Aborted'],n==0))]+=1
        a.append({'row':i,'s':s,'p':p,'geo':region,'mp':r['Maternal.Pop'],'pp':r['Paternal.Pop'],'mat':r['Maternal.Genotype'],'seeds':n,'fert':n+f,'ovules':z})
    return a,{'source_rows':len(raw),'admitted_rows':len(a),'other_labels_or_self_rows':other,'missing_or_nonclosing_rows':bad,'raw_label_counts':dict(labels),'fruit_aborted_raw_label_by_zero_seeds':dict(flag),'published_attempts':1375}
def means(q,weight):
    x=np.asarray([[r['ovules'],r['fert'],r['seeds']] for r in q],float)
    if weight=='equal_fruit_fraction':x=x/x[:,0,None]
    return x.mean(0)
def values(x):
    x=np.asarray(x,float)
    with np.errstate(divide='ignore',invalid='ignore'):
        return np.stack([x[...,1]/x[...,0],x[...,2]/x[...,1],x[...,2]/x[...,0]],axis=-1)
def fit(rows,weight,rng):
    by=group(rows,lambda r:(r['mp'],r['mat'],r['s']==r['p']))
    keys=sorted({k[:2] for k in by if k[2]}&{k[:2] for k in by if not k[2]})
    if len(keys)<2:return {'n_paired_mothers':len(keys),'hold':'too few pairs'},None
    x=np.array([means(by[k+(False,)],weight) for k in keys]);y=np.array([means(by[k+(True,)],weight) for k in keys])
    u,v=x.mean(0),y.mean(0);q,w=values(u),values(v)
    with np.errstate(divide='ignore',invalid='ignore'):
        b=np.log(q/w);idx=rng.integers(len(keys),size=(B,len(keys)));z=np.log(values(x[idx].mean(1))/values(y[idx].mean(1)))
    def ci(z):
        zz=z[np.isfinite(z)];return {'valid_draws':len(zz),'percentile95':np.quantile(zz,[.025,.975]).tolist() if len(zz) else None}
    names=('fertilized_per_ovule','mature_per_fertilized','mature_per_ovule')
    effects={k:{'H':float(q[i]),'C':float(w[i]),'relative':float(q[i]/w[i]) if w[i]>0 else None,'lnRR':float(b[i]) if np.isfinite(b[i]) else None,**ci(z[:,i])} for i,k in enumerate(names)}
    return {'n_paired_mothers':len(keys),'n_observed_rows':sum(len(by[k+(t,)]) for k in keys for t in (False,True)),'n_all_rows':len(rows),'n_maternal_populations':len({k[0] for k in keys}),'maternal_populations':sorted({k[0] for k in keys}),'mean_counts_H':u.tolist(),'mean_counts_C':v.tolist(),'effects':effects,'closure_error':float(b[2]-b[0]-b[1]) if np.all(np.isfinite(b)) else None},z
def compare(rows,weight):
    rng=np.random.default_rng(20261211);out={}
    for region in ('all','S','A'):
        q=[r for r in rows if region=='all' or r['geo']==region]
        dirs={};dr={}
        for s in SP:dirs[s],dr[s]=fit([r for r in q if r['s']==s],weight,rng)
        diff={}
        if all(dr[s] is not None for s in SP):
            names=('fertilized_per_ovule','mature_per_fertilized','mature_per_ovule')
            for i,k in enumerate(names):
                a,b=[dirs[s]['effects'][k]['lnRR'] for s in SP];z=dr['P'][:,i]-dr['X'][:,i];z=z[np.isfinite(z)]
                diff[k]={'P_minus_X_lnRR':a-b if a is not None and b is not None else None,'valid_draws':len(z),'percentile95':np.quantile(z,[.025,.975]).tolist() if len(z) else None}
        out[region]={'directional':dirs,'P_minus_X':diff}
    # Local population maternal controls, no forced exact reciprocal individual pairing.
    pops={}
    for (region,pop,s),q in sorted(group(rows,lambda r:(r['geo'],r['mp'],r['s'])).items()):
        pops[region+'/'+pop],_=fit(q,weight,rng)
    return {'regions':out,'maternal_population_profiles':pops}
def f1():
    raw=get(REC,'F1%20seed%20viab_Briscoe%20Runquist%20et%20al.csv','7ed87b74e9dd772356a429f18632c84e9aeb154562cf9bf3d1f4af4c27585721',743)
    g=collections.defaultdict(list);keys=set();other=[]
    for r in raw:
        k=r['Family'];s,p=r['mat.ssp'],r['pat.ssp'];v,n,t=[num(r[j]) for j in ('viable','nonviable','total')]
        if k in keys or s not in SP or p not in SP or None in (v,n,t) or v+n!=t or t<=0:
            other.append(r);continue
        keys.add(k);g[s+p].append(v/t)
    return {'groups':{k:{'n_families':len(v),'mean_viable_fraction':float(np.mean(v))} for k,v in g.items()},'held_rows':other,'scope':'Separate sample of collected seed families, germination plus TZ. Not linked by fruit ID, no multiplication with ovule budget.'}
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args()
    rows,audit=read()
    print('CLARKIA_COUNT_AUDIT '+json.dumps({k:v for k,v in audit.items() if k not in ('other_labels_or_self_rows','missing_or_nonclosing_rows')}|{'n_other':len(audit['other_labels_or_self_rows']),'n_invalid':len(audit['missing_or_nonclosing_rows'])},allow_nan=False))
    d={'source_sha256':SHA,'audit':audit,'variants':{w:compare(rows,w) for w in ('equal_fruit_fraction','ratio_of_counts')},'f1':f1(),
      'scope':'Briscoe Runquist et al. 2014, DOI 10.1111/evo.12488. P=selfing parviflora; X=outcrossing xantiana. Documented count identity ovules=mature seeds+fertilized aborted+unfertilized. Primary equal fruit fractions within matched maternal genotype/pop, equal mothers; sensitivity counts per fruit weighted by ovule number. Fertilization and subsequent maturation ratios telescope on the same observed rows. 1375 total attempts in paper vs archived row count, do not infer unrecorded fruits or code Fruit.Aborted without documentation. Exclude non-outcross treatment labels and report count closure; paired mother bootstrap conditional on observed mothers, paternal identity absent and shared populations; no independent region test, no actual gene flow, causal parental conflict, or new discovery of prior seed development barrier. Separate F1 viability not linked.'}
    a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(d,indent=2,allow_nan=False)+'\n')
    print('CLARKIA_BUDGET '+json.dumps({**d,'audit':{k:v for k,v in audit.items() if k not in ('other_labels_or_self_rows','missing_or_nonclosing_rows')}|{'n_other':len(audit['other_labels_or_self_rows']),'n_invalid':len(audit['missing_or_nonclosing_rows'])}},allow_nan=False))
if __name__=='__main__':main()
