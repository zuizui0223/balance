#!/usr/bin/env python3
"""Keller original flight-cage transfer: quantity and compatible destination allocation."""
import argparse,collections,hashlib,io,json,math,pathlib,urllib.request
from openpyxl import load_workbook
import numpy as np
SRC='https://zenodo.org/api/records/5003457/files/FE-2013-00720.xlsx/content'
SHA='265d8d5a28cbe819fa2e4401a814d5085d222ac56d836150f8a09941b53b325b'
MD5='50d0fc5474a47fc3f135cfcac936302c'
def fetch(url,sha,md5,size):
    with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'BALANCE-original-source/1.0'}),timeout=40) as r:b=r.read(size+1)
    if len(b)!=size or hashlib.sha256(b).hexdigest()!=sha or hashlib.md5(b).hexdigest()!=md5:raise ValueError('pinned bytes mismatch')
    return b
def isnum(x):return isinstance(x,(float,int)) and not isinstance(x,bool) and math.isfinite(x)
def norm(x):return x if x is None or isinstance(x,(str,int,float,bool)) else str(x)
def analyze_A(rows):
    expect=['Species Membership','Donor-Morph Type','Organ Type','Run Number','Recipient Position','Number of  Pollen Grains','Anther-Stigma Distance Between Flowers']
    if list(rows[0][:7])!=expect:raise ValueError('header mismatch')
    g=collections.defaultdict(dict);excluded=[]
    for i,r in enumerate(rows[1:],2):
        if all(x is None for x in r):continue
        s,m,o,k,p,y,dist=r[:7]
        if s not in ('P. elatior','P. vulgaris') or m not in ('L-Morph','S-Morph') or o not in ('Reciprocal (compatible)','Non-reciprocal (incompatible)') or p not in ('First recipient flower','Second recipient flower') or not isnum(k):
            excluded.append({'row':i,'values':[norm(v) for v in r]});continue
        if (o,p) in g[s,m,int(k)]:raise ValueError('duplicate recipient cell')
        g[s,m,int(k)][o,p]=(y,dist)
    expected={(o,p) for o in ('Reciprocal (compatible)','Non-reciprocal (incompatible)') for p in ('First recipient flower','Second recipient flower')}
    kept=[];incomplete=[]
    for (s,m,k),v in sorted(g.items()):
        if set(v)!=expected or any(not isnum(y) or y<0 for y,d in v.values()):
            incomplete.append({'species':s,'morph':m,'run':k,'present':[[o,p,norm(y)] for (o,p),(y,d) in v.items()]});continue
        rec=[v['Reciprocal (compatible)',p][0] for p in ('First recipient flower','Second recipient flower')]
        non=[v['Non-reciprocal (incompatible)',p][0] for p in ('First recipient flower','Second recipient flower')]
        kept.append({'species':s,'morph':m,'run':k,'reciprocal':rec,'nonreciprocal':non})
    def summarize(a):
        x=np.asarray([[sum(r['reciprocal']),sum(r['nonreciprocal'])] for r in a],float);tot=x.sum(1);q=tot>0
        return {'n_runs':len(a),'n_positive_total':int(q.sum()),'mean_total':float(tot.mean()),'mean_reciprocal':float(x[:,0].mean()),'grain_weighted_reciprocal_fraction':float(x[:,0].sum()/tot.sum()) if tot.sum()>0 else None,'equal_run_reciprocal_fraction':float(np.mean(x[q,0]/tot[q])) if q.any() else None}
    groups={};fits={};rng=np.random.default_rng(20261206)
    for s in ('P. elatior','P. vulgaris'):
        arms={m:[r for r in kept if r['species']==s and r['morph']==m] for m in ('L-Morph','S-Morph')}
        groups[s]={m:summarize(a) for m,a in arms.items() if a}
        if not all(len(a)>=2 for a in arms.values()):continue
        # Each donor-run vector is the unit. Separate morph arms; unknown reuse of bees.
        def vals(a):
            x=np.asarray([[sum(r['reciprocal']),sum(r['nonreciprocal'])] for r in a],float)
            m=x.mean(0);z=x[rng.integers(0,len(x),(20000,len(x)))].mean(1)
            if min(m[0],m.sum())<=0 or np.any(z[:,0]<=0) or np.any(z.sum(1)<=0):raise ValueError('zero arm mean')
            return np.array([np.log(m.sum()),np.log(m[0]/m.sum()),np.log(m[0])]),np.column_stack([np.log(z.sum(1)),np.log(z[:,0]/z.sum(1)),np.log(z[:,0])])
        u,ub=vals(arms['S-Morph']);v,vb=vals(arms['L-Morph']);d=u-v;b=ub-vb
        fits[s]={k:{'lnRR':float(d[i]),'run_bootstrap_percentile95':np.quantile(b[:,i],[.025,.975]).tolist()} for i,k in enumerate(('total_transferred','reciprocal_fraction','reciprocal_count'))}
    return {'n_source_nonempty_rows':sum(any(x is not None for x in r) for r in rows[1:]),'n_complete_runs':len(kept),'incomplete_runs':incomplete,'excluded_nonstandard_rows':excluded,'run_records':kept,'groups':groups,'S_vs_L_contrasts':fits}
def audit_B(rows):
    # No cross-morph pairing assumed before reading the source keys.
    g=collections.defaultdict(dict);other=[]
    for i,r in enumerate(rows[1:],2):
        a=r[:4]
        if all(x is None for x in a):continue
        m,b,p,y=a
        if m not in ('Pollen of L-flowers','Pollen of S-flowers') or not isinstance(b,str) or not isinstance(p,str) or not isnum(y):other.append({'row':i,'values':[norm(x) for x in a]});continue
        if p in g[m,b]:raise ValueError('duplicate body part')
        g[m,b][p]=float(y)
    return {'groups':[{'pollen_type':m,'bee':b,'counts':v} for (m,b),v in sorted(g.items())],'unparsed':other,'source_part_labels':sorted({p for v in g.values() for p in v}),'shared_bee_labels':sorted({b for m,b in g if m=='Pollen of L-flowers'}&{b for m,b in g if m=='Pollen of S-flowers'}),'scope':'Body-part raw schema/bee label audit; no cross-morph pairing or correspondence to Experiment A inferred.'}
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=False)
    b=fetch(SRC,SHA,MD5,25620);w=load_workbook(io.BytesIO(b),read_only=True,data_only=True)
    result={'sha256':SHA,'A':analyze_A(list(w['Raw Data  Experiment A'].values)),'B':audit_B(list(w['Raw Data Experiment B'].values)),
      'scope':'Source donor-run groups with four recipient cells; no missing counts filled. Total measured grains reaching two reciprocal and two nonreciprocal recipient positions, not total grains removed from donor. Compatible fraction of measured transfer; same counts form exact log(total)+log(fraction)=log(compatible count). Separate donor morph arms; resample complete runs, conditional on experiment and unknown bee reuse. Not mating success, seed set, independent replicate plant systems, or novel proof of previously published disassortative transfer.'}
    w.close()
    for spec in [('Brys_Jacquemyn_JEcol_2019_1.xlsx',43395,'30d2fe23ad393a6a29112827034a17c7','71151c2637ea35265d35efb6852da758adeea47bb54f1e0d91965f6c3f13952e'),('Brys_Jacquemyn_JEcol_2019_2.xlsx',30332,'f976aab1a636df715ff7fe382732adc0','524cf8e92950d3fb753dabe8d5cee7bf0baef6b2b198eef35395a877d7bbd490')]:
        name,size,md5,sha=spec
        try:
            b=fetch('https://zenodo.org/api/records/4966540/files/'+name+'/content',sha,md5,size);w=load_workbook(io.BytesIO(b),read_only=True,data_only=True)
            result.setdefault('Brys_schema',{})[name]={s.title:{'n_rows':s.max_row,'first_rows':[[norm(x) for x in row] for row in s.iter_rows(max_row=20,values_only=True)]} for s in w};w.close()
        except Exception as e:result.setdefault('Brys_schema',{})[name]={'hold':str(e)}
    (a.out/'RESULT.json').write_text(json.dumps(result,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
    print('KELLER_TRANSFER '+json.dumps(result,ensure_ascii=False,allow_nan=False))
if __name__=='__main__':main()
