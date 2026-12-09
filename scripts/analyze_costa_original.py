#!/usr/bin/env python3
"""Field stigma loads and equal-input hand pollination; authenticated source files."""
import argparse,collections,io,json,math,pathlib,urllib.parse
import numpy as np
from openpyxl import load_workbook
from scripts.analyze_keller_transfer import fetch
from scripts.analyze_costa_macro import describe
FILES={'Pollen loads.xlsx':(38355,'e379188bb2e8c76db8c07ca061f2a54c','06fd5023b4615a126720c3c2cf2347901dab2d832a282f63866ac15b107db4dc'),
 'Hand pollination experiments.xlsx':(24328,'ad8576decce981bd6899190fd01e67bd','23a259f73e1e5c64c483b6deeceab7a80891f7e11127c07ed0b9bf7a7eee8354')}
MORPHS=('A/cob','B/papillate')
def numeric(x):return isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x)
def load(name):
    n,md5,sha=FILES[name];b=fetch('https://zenodo.org/api/records/5026749/files/'+urllib.parse.quote(name)+'/content',sha,md5,n)
    w=load_workbook(io.BytesIO(b),read_only=True,data_only=True);return w
def field(w):
    g=collections.defaultdict(list);other=[];invalid=[]
    for s in w:
        rows=list(s.values)
        if list(rows[4][:5])!=['Population','Plant ID','Floral morph','Compatible pollen','Incompatible pollen']:raise ValueError('header')
        for i,r in enumerate(rows[5:],6):
            p,k,m,c,v=r[:5]
            if all(x is None for x in r[:5]):continue
            if not isinstance(p,str) or not numeric(k) or m not in MORPHS:
                other.append({'sheet':s.title,'row':i,'first5':list(r[:5])});continue
            if not all(numeric(x) and x>=0 and int(x)==x for x in (c,v)):
                invalid.append({'sheet':s.title,'row':i,'first5':list(r[:5])});continue
            g[s.title,p,m,int(k)].append([c,v])
    if invalid:raise ValueError('invalid field numeric data '+str(invalid[:10]))
    ps=collections.defaultdict(set)
    for s,p,m,k in g:ps[s,p,k].add(m)
    if any(len(v)>1 for v in ps.values()):raise ValueError('morph-inconsistent plant ID')
    rng=np.random.default_rng(20261209);scopes={}
    def one(a):
        # Equal plants, per-plant means over retained stigma records, not grain independence.
        x=np.asarray(a,float);m=x.mean(0);z=x[rng.integers(0,len(x),(20000,len(x)))].mean(1)
        good=(z.sum(1)>0)&(z[:,0]>0)
        logs=np.full((len(z),3),np.nan);logs[good]=np.column_stack([np.log(z[good].sum(1)),np.log(z[good,0]/z[good].sum(1)),np.log(z[good,0])])
        if m[0]<=0 or m.sum()<=0:raise ValueError('zero group mean')
        return {'n_plants':len(x),'mean_total':float(m.sum()),'mean_compatible':float(m[0]),'compatible_fraction':float(m[0]/m.sum()),'zero_total_plants':int((x.sum(1)==0).sum()),'zero_compatible_plants':int((x[:,0]==0).sum())},logs
    for scope in ('all_stigmas','positive_stigmas_only'):
        a=collections.defaultdict(list)
        for (s,p,m,k),v in g.items():
            q=np.asarray(v,float)
            if scope=='positive_stigmas_only':q=q[q.sum(1)>0]
            if len(q):a[s,p,m].append(q.mean(0))
        out={};groups=sorted({(s,p) for s,p,m in a})
        for s,p in groups:
            A,ab=one(a[s,p,MORPHS[0]]);B,bb=one(a[s,p,MORPHS[1]])
            q=math.log(B['mean_total']/A['mean_total']);c=math.log(B['mean_compatible']/A['mean_compatible']);b=bb-ab;good=np.all(np.isfinite(b),axis=1);b=b[good]
            x={'quantity':q,'allocation':c-q,'compatible':c}
            out[s+'/'+p]={'species':s,'population':p,'A':A,'B':B,**x,'intervals':{k:np.quantile(b[:,j],[.025,.975]).tolist() for j,k in enumerate(x)},'valid_draws':int(good.sum()),'reversal':q*c<0,
                'interval_certified_reversal':bool((np.quantile(b[:,0],.975)<0 and np.quantile(b[:,2],.025)>0) or (np.quantile(b[:,0],.025)>0 and np.quantile(b[:,2],.975)<0))}
        scopes[scope]={'n_populations':len(out),'n_reversal':sum(x['reversal'] for x in out.values()),'n_nominal_marginal_interval_reversal':sum(x['interval_certified_reversal'] for x in out.values()),'n_allocation_positive':sum(x['allocation']>0 for x in out.values()),'populations':out}
    return {'n_rows':sum(len(v) for v in g.values()),'n_plants':len(g),'n_repeat_plant_keys':sum(len(v)>1 for v in g.values()),'nonstandard_rows':other,'scopes':scopes,
       'scope':'B/papillate vs A/cob in each species/population. Armeria morphs are not L/S; Limonium appears in Costa thesis macro panel, not independent replication. All stigma records including zero primary; positive-only sensitivity reflects source published analyses. Nominal paired-endpoint plant bootstrap conditional on sampled populations; marginal intervals not simultaneous, no biological equivalence or causal morph effect.'}
def hand(w):
    s=w['Hand-pollinations'];rows=list(s.values)
    h=['Plant ID','Floral morph','Block','Time of stigma collection','Pollination treatment','Pollen type','Grains on the stigma','Grains germinated on the stigma','Tubes in the upper part of the style']
    if list(rows[4][:9])!=h:raise ValueError('hand header')
    g=collections.defaultdict(dict);other=[];invalid=[];labels=collections.Counter()
    for i,r in enumerate(rows[5:],6):
        k,m,b,t,a,p,x,y,z=r[:9]
        if all(v is None for v in r[:9]):continue
        if not numeric(k) or m not in MORPHS or b not in ('A','B') or t not in ('1h','3h') or not isinstance(a,str) or not isinstance(p,str):
            other.append({'row':i,'values':list(r[:9])});continue
        labels[a+'|'+p]+=1
        if not all(numeric(v) and v>=0 for v in (x,y,z)) or y>x or z>y:
            invalid.append({'row':i,'values':list(r[:9])});continue
        if p in g[int(k),m,b,t,a]:raise ValueError('duplicate treatment type')
        g[int(k),m,b,t,a][p]=[x,y,z]
    # Keep exact raw labels; mixed rows paired only when both compatible and incompatible recorded.
    mixed=[];unpaired=[];input_count_exceedances=[]
    for (k,m,b,t,a),v in sorted(g.items()):
        if a.lower().strip()!='mixed':continue
        if set(v)!={'Compatible','Incompatible'}:
            unpaired.append({'plant':k,'morph':m,'block':b,'time':t,'labels':list(v)});continue
        if any(x[0]>5 for x in v.values()):input_count_exceedances.append({'plant':k,'morph':m,'block':b,'time':t,'counts':v})
        mixed.append({'plant':k,'morph':m,'block':b,'time':t,'compatible':v['Compatible'],'incompatible':v['Incompatible']})
    if not mixed:return {'status':'HOLD_MIXED_KEYS','labels':dict(labels),'other':other,'invalid':invalid,'unpaired':unpaired}
    def summ(q):
        z=np.asarray([[*r['compatible'],*r['incompatible']] for r in q],float)
        # Average each plant's paired observations first; equal plant weighting.
        by=collections.defaultdict(list)
        for r,v in zip(q,z):by[r['plant'],r['morph']].append(v)
        x=np.array([np.mean(v,axis=0) for v in by.values()]);mu=x.mean(0);rng=np.random.default_rng(20261209);boot=x[rng.integers(0,len(x),(20000,len(x)))].mean(1)
        diff=mu[:3]-mu[3:];bd=boot[:,:3]-boot[:,3:]
        return {'n_pairs':len(q),'n_plants':len(x),'mean_compatible_counts':mu[:3].tolist(),'mean_incompatible_counts':mu[3:].tolist(),
          'compatible_minus_self_observed_counts':diff.tolist(),'bootstrap95':np.quantile(bd,[.025,.975],axis=0).T.tolist()}
    return {'status':'PAIRED_MIXED','labels':dict(labels),'n_parsed_groups':len(g),'other':other,'invalid':invalid,'unpaired':unpaired,'n_mixed':len(mixed),'mixed':summ(mixed),'input_count_exceedances':input_count_exceedances,'within_nominal_count_sensitivity':summ([r for r in mixed if max(r['compatible'][0],r['incompatible'][0])<=5]) if any(max(r['compatible'][0],r['incompatible'][0])<=5 for r in mixed) else None,'by_morph_time':{m+'/'+t:summ([r for r in mixed if r['morph']==m and r['time']==t]) for m in MORPHS for t in ('1h','3h') if any(r['morph']==m and r['time']==t for r in mixed)},'scope':'Original experiment applied five compatible and five self grains to each mixed-treatment stigma. Some source retained counts exceed the nominal five applied per type. Preserve all paired observed counts, report count differences without dividing by five, and separately show the subset meeting nominal count cap (potential selection, not primary). No per-applied-grain probabilities; plant vector resampling with repeated block/time observations averaged, conditional on greenhouse experiment. Compatible vs self (not nonself intramorph), post-open; previously established selective adhesion, new absolute budget. No assignment of effect to pollinator transport or seed success.'}
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',required=True,type=pathlib.Path);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=False)
    w=load('Pollen loads.xlsx');f=field(w);w.close();print('COSTA_FIELD '+json.dumps(f,ensure_ascii=False,allow_nan=False));w=load('Hand pollination experiments.xlsx');h=hand(w);w.close();d={'source':'10.5061/dryad.r48vj','field':f,'hand':h};(a.out/'RESULT.json').write_text(json.dumps(d,indent=2,ensure_ascii=False,allow_nan=False)+'\n');print('COSTA_ORIGINAL '+json.dumps(d,ensure_ascii=False,allow_nan=False))
if __name__=='__main__':main()
