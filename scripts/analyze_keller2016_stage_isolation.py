#!/usr/bin/env python3
"""Keller 2016 stage-resolved reproductive barriers, original workbook and explicit sample grain."""
from __future__ import annotations
import argparse,collections,io,json,math,pathlib
import numpy as np
from openpyxl import load_workbook
from scripts.analyze_keller_transfer import fetch
SRC='https://zenodo.org/api/records/4957869/files/ECE-2016-04-00333.xlsx/content'
SHA='bb738aaed1e2ce2c1b24615894c040349e6693673e2b77d896be171caab81906'
MD5='ae44701070020fd81a4c37714fe628fb'
B=20000
SP=('EL','VU')
M=('L-morph','S-morph')
TR=('inter-morph-intraspecific','inter-morph-interspecific','intra-morph-intraspecific','intra-morph-interspecific')
def number(x):
    if isinstance(x,(float,int)) and not isinstance(x,bool) and math.isfinite(x):return float(x)
    if x is None or isinstance(x,str) and x.strip().lower() in ('','na','n/a','nan','-','no data'):return None
    raise ValueError('unexpected numeric '+str(x))
def group(rows,key):
    d=collections.defaultdict(list)
    for r in rows:d[key(r)].append(r)
    return dict(d)
def strings(r):return [v if v is None or isinstance(v,(str,int,float,bool)) else str(v) for v in r]
def read_transfer(w):
    s=w['Pollen-transfer exp.'];a=[];hold=[]
    for n,r in enumerate(s.iter_rows(min_row=3,max_col=6,values_only=True),3):
        if all(v is None for v in r):continue
        t,o,y,dist,tri,d=r
        if not isinstance(t,str) or t.strip() not in ('EL-EL','EL-VU','VU-EL','VU-VU') or o not in ('Low','High') or not isinstance(d,str):
            hold.append({'row':n,'cells':strings(r)});continue
        ds,rs=t.strip().split('-');y=number(y);dist=number(dist)
        if y is None or y<0 or dist is None or dist<0:raise ValueError('bad pollen record '+str(n))
        # Table 2: donor first in label; high organs S donor / L recipient.
        a.append({'row':n,'donor_species':ds,'recipient_species':rs,'organ':o,'recipient_morph':'L-morph' if o=='High' else 'S-morph','pollen':y,'distance':dist,'triad':str(tri),'donor':d})
    if not a or hold:raise ValueError('unexpected transfer rows '+str(hold[:10]))
    return a
def read_hand(w):
    s=w['Hand-pollination exp.'];a=[];hold=[]
    for n,r in enumerate(s.iter_rows(min_row=3,max_col=8,values_only=True),3):
        if all(v is None for v in r):continue
        t,sp,m,f,seed,filled,seedling,p=r
        if t not in TR or sp not in SP or m not in M or not isinstance(p,str):
            hold.append({'row':n,'cells':strings(r)});continue
        if f not in ('yes','no'):raise ValueError('unknown fruit label '+str(r))
        z=[number(x) for x in (seed,filled,seedling)]
        if any(v is not None and (v<0 or v!=int(v)) for v in z):raise ValueError('bad counts '+str(r))
        a.append({'row':n,'treatment':t,'species':sp,'morph':m,'plant':p,'fruit':float(f=='yes'),'seed':z[0],'filled':z[1],'seedling':z[2]})
    if not a or hold:raise ValueError('unexpected hand rows '+str(hold[:10]))
    return a
def ratios(num,den):
    ok=(num>0)&(den>0)
    out=np.full(np.broadcast_shapes(np.shape(num),np.shape(den)),np.nan)
    np.divide(num,den,out=out,where=ok);return out
def ci(v):
    v=np.asarray(v);v=v[np.isfinite(v)]
    return {'valid_draws':len(v),'percentile95':np.quantile(v,[.025,.975]).tolist() if len(v) else None}
def stat(est,draw):
    return {'lnRR':float(est) if np.isfinite(est) else None,**ci(draw)}
def tr_result(rows):
    rng=np.random.default_rng(20261210)
    # Equal donor-plant means within each recipient species and organ; match complete donor keys.
    grouped=group(rows,lambda r:(r['donor_species'],r['organ'],r['donor'],r['recipient_species']))
    by={k:np.mean([[r['pollen'],r['distance']] for r in v],axis=0) for k,v in grouped.items()}
    fits={};margins={};draws={};audit={}
    for ds in SP:
        for o in ('High','Low'):
            other=next(s for s in SP if s!=ds)
            allids={k[2] for k in by if k[:2]==(ds,o)}
            ids=sorted(i for i in allids if (ds,o,i,ds) in by and (ds,o,i,other) in by)
            if len(ids)<2:raise ValueError('donor match')
            x=np.array([[by[ds,o,i,ds][0],by[ds,o,i,other][0],by[ds,o,i,ds][1],by[ds,o,i,other][1]] for i in ids])
            mu=x.mean(0);z=x[rng.integers(len(x),size=(B,len(x)))].mean(1)
            key=ds+'/'+o;draws[ds,o]=z;margins[ds,o]=mu
            q=np.log(ratios(mu[1],mu[0]));v=np.log(ratios(z[:,1],z[:,0]))
            fits[key]={'n_donors':len(ids),'ids':ids,'unmatched_donors':sorted(allids-set(ids)),'mean_within_pollen':float(mu[0]),'mean_between_pollen':float(mu[1]),'mean_within_distance_mm':float(mu[2]),'mean_between_distance_mm':float(mu[3]),'inter_vs_intra':stat(q,v)}
    # Receiving species: numerator from other donor group, denominator from own donor group.
    # Donor resamples reused across both receiving directions. No same recipient ID.
    recipient={}
    for s in SP:
        other=next(q for q in SP if q!=s)
        for o in ('High','Low'):
            a,b=margins[other,o][1],margins[s,o][0]
            z=np.log(ratios(draws[other,o][:,1],draws[s,o][:,0]))
            recipient[s+'/'+('L-morph' if o=='High' else 'S-morph')]={'mean_cross_species_pollen':float(a),'mean_same_species_pollen':float(b),'inter_vs_intra':stat(np.log(ratios(a,b)),z)}
    return {'n_source_rows':len(rows),'triad_labels':sorted({r['triad'] for r in rows}),'n_donor_keys':len({(r['donor_species'],r['organ'],r['donor']) for r in rows}),'donor_paired':fits,'recipient_standardized':recipient,'scope':'Donor plant mean over observed reciprocal recipients, within donor species/organ comparison paired by donor ID; receiving-species ratios compare different donor groups, equal donor weight; donor resampling conditional on observed trials, bee identity absent and 35 bees reused. Table 2 confirms high organs are L recipients. Not matched to hand pollination, no causal mediation.'}
def plant_means(rows,fields):
    return {k:np.mean([[r[j] for j in fields] for r in v],axis=0) for k,v in group(rows,lambda r:(r['plant'],r['treatment'])).items()}
def decomp(z,fields):
    # Ratios of plant-weighted cumulative means; not mean individual conditional rates.
    out=[np.log(np.where(z[...,0]>0,z[...,0],np.nan))]
    for i in range(1,len(fields)):out.append(np.log(ratios(z[...,i],z[...,i-1])))
    out.append(np.log(np.where(z[...,-1]>0,z[...,-1],np.nan)))
    return np.stack(out,axis=-1)
def fit_hand(rows,fields,between,within,rng):
    a=[r for r in rows if all(r[j] is not None for j in fields) and r['treatment'] in (between,within)]
    p=plant_means(a,fields);ids=sorted({k[0] for k in p if k[1]==between}&{k[0] for k in p if k[1]==within})
    if len(ids)<2:return {'status':'HOLD_TOO_FEW_PAIRED_PLANTS','n_pairs':len(ids)}
    x=np.array([p[i,between] for i in ids]);y=np.array([p[i,within] for i in ids]);u=x.mean(0);v=y.mean(0)
    idx=rng.integers(len(ids),size=(B,len(ids)));xb=x[idx].mean(1);yb=y[idx].mean(1)
    names=['fruit_per_flower']+['seed_per_fruit','filled_per_seed','recorded_seedlings_per_filled'][:len(fields)-1]+[fields[-1]+'_per_flower']
    point=decomp(u,fields)-decomp(v,fields);z=decomp(xb,fields)-decomp(yb,fields)
    def sm(a,b):return {'inter':float(a),'intra':float(b),'inter_over_intra':float(a/b) if b>0 else None}
    result={'n_pairs':len(ids),'n_rows_inter':sum(r['treatment']==between and r['plant'] in ids for r in a),'n_rows_intra':sum(r['treatment']==within and r['plant'] in ids for r in a),'paired_ids':ids,'cumulative_means':{f:sm(u[i],v[i]) for i,f in enumerate(fields)},'components':{n:stat(point[i],z[:,i]) for i,n in enumerate(names)},'finite_joint_draws':int(np.all(np.isfinite(z),axis=1).sum())}
    if np.all(np.isfinite(point)):
        result['log_closure_error']=float(point[-1]-sum(point[:-1]))
    return result
def sowing_audit(rows):
    published={'EL':{'seeds':1177,'L-morph':15,'S-morph':24},'VU':{'seeds':1143,'L-morph':16,'S-morph':18}}
    out={}
    for sp in SP:
        a=[r for r in rows if r['species']==sp]
        observed=[r for r in a if r['seedling'] is not None]
        z={'recorded_rows':len(observed),'missing_seedling_rows':len(a)-len(observed),
           'recorded_total_seeds':sum(r['seed'] for r in observed),'recorded_filled_seeds':sum(r['filled'] for r in observed),
           'recorded_seedlings':sum(r['seedling'] for r in observed),
           'observed_morph_plants':{m:len({r['plant'] for r in observed if r['morph']==m}) for m in M},
           'missing_rows_within_partly_observed_plant':sum(r['seedling'] is None and r['plant'] in {q['plant'] for q in observed} for r in a),
           'published_sown_seeds':published[sp]['seeds'],'published_germination_plant_counts':{m:published[sp][m] for m in M}}
        z['sown_seed_count_matches_total_seed_sum']=z['recorded_total_seeds']==z['published_sown_seeds']
        z['sown_seed_count_matches_filled_seed_sum']=z['recorded_filled_seeds']==z['published_sown_seeds']
        z['all_plant_counts_match_published']=z['observed_morph_plants']==z['published_germination_plant_counts']
        out[sp]=z
    return {'by_species':out,'scope':'Aggregate consistency only. No separately recorded seed-sowing denominator per flower. Matching totals would support, but not prove, per-flower sowing completeness. No germination-probability claim.'}
def interaction_audit(rows,fields,between,within,seed):
    # Direct differences of log response ratios across disjoint mother-plant strata.
    rng=np.random.default_rng(seed);samples={};obs={}
    names=['fruit_per_flower']+['seed_per_fruit','filled_per_seed','recorded_seedlings_per_filled'][:len(fields)-1]+[fields[-1]+'_per_flower']
    for (sp,m),a in sorted(group(rows,lambda r:(r['species'],r['morph'])).items()):
        a=[r for r in a if r['treatment'] in (between,within) and all(r[f] is not None for f in fields)]
        p=plant_means(a,fields);ids=sorted({i for i,t in p if t==between}&{i for i,t in p if t==within})
        x=np.array([p[i,between] for i in ids]);y=np.array([p[i,within] for i in ids])
        idx=rng.integers(len(ids),size=(B,len(ids)))
        obs[sp,m]=decomp(x.mean(0),fields)-decomp(y.mean(0),fields)
        samples[sp,m]=decomp(x[idx].mean(1),fields)-decomp(y[idx].mean(1),fields)
    contrasts={}
    terms={'S_minus_L_EL':[(('EL','S-morph'),1),(('EL','L-morph'),-1)],
           'S_minus_L_VU':[(('VU','S-morph'),1),(('VU','L-morph'),-1)],
           'VU_minus_EL_L':[(('VU','L-morph'),1),(('EL','L-morph'),-1)],
           'VU_minus_EL_S':[(('VU','S-morph'),1),(('EL','S-morph'),-1)],
           'species_by_morph':[(('VU','S-morph'),1),(('VU','L-morph'),-1),(('EL','S-morph'),-1),(('EL','L-morph'),1)]}
    for name,t in terms.items():
        u=sum(w*obs[k] for k,w in t);z=sum(w*samples[k] for k,w in t)
        contrasts[name]={n:stat(u[i],z[:,i]) for i,n in enumerate(names)}
    return {'contrasts':contrasts,'scope':'Nominal percentile intervals for direct contrasts, independent resampling of mother plants within each species×morph stratum. Exploratory, no adjustment across stages or contrasts, no replicate species pairs.'}
def hand_result(rows):
    if len(rows)!=369:raise ValueError('pinned workbook has 369 observed hand pollinations, got '+str(len(rows)))
    groups=group(rows,lambda r:(r['species'],r['morph']))
    audit={'n_rows':len(rows),'n_plants':len({(r['species'],r['morph'],r['plant']) for r in rows}),'published_n_rows':389,'published_n_plants':91,'missing_from_published_flower_count':389-len(rows),'counts':{},'count_inconsistencies':[]}
    for r in rows:
        f,s,b,g=(r[k] for k in ('fruit','seed','filled','seedling'))
        bad=(s is not None and f==0 and s>0) or (s is not None and b is not None and b>s) or (b is not None and g is not None and g>b)
        if bad:audit['count_inconsistencies'].append(r)
    if audit['count_inconsistencies']:raise ValueError('non-nested counts '+str(audit['count_inconsistencies'][:10]))
    rng=np.random.default_rng(20261210);fits={};marg={}
    for (s,m),a in sorted(groups.items()):
        key=s+'/'+m;audit['counts'][key]={}
        for t,v in group(a,lambda r:r['treatment']).items():
            audit['counts'][key][t]={'n_flowers':len(v),'n_plants':len({r['plant'] for r in v}),'missing':{f:sum(r[f] is None for r in v) for f in ('seed','filled','seedling')},'sums':{f:sum(r[f] for r in v if r[f] is not None) for f in ('fruit','seed','filled','seedling')},'zero_seedlings_with_positive_filled':sum(r['seedling']==0 and r['filled'] is not None and r['filled']>0 for r in v)}
        fits[key]={'through_filled':fit_hand(a,['fruit','seed','filled'],TR[1],TR[0],rng),'through_recorded_seedlings':fit_hand(a,['fruit','seed','filled','seedling'],TR[1],TR[0],rng),'intramorph_inter_vs_intra':fit_hand(a,['fruit','seed','filled'],TR[3],TR[2],rng)}
    return {'audit':audit,'sowing_audit':sowing_audit(rows),'stage_budgets':fits,'direct_interactions':{'through_filled':interaction_audit(rows,['fruit','seed','filled'],TR[1],TR[0],20261211),'through_recorded_seedlings':interaction_audit(rows,['fruit','seed','filled','seedling'],TR[1],TR[0],20261212)},'scope':'Published allocation 389 flowers/91 plants versus pinned workbook 369 flowers/86 plants; 20 flower records absent and 56 seedling records explicitly missing. Paired maternal plant means, separate complete rows for fruit/seed/filled and recorded seedling analyses. No missing entries replaced by zeros. Ratios of means telescope exactly; cumulative seedling counts only reflect recorded germination experiment. Original study germinated a subset of seeds and plants; no number sown per fruit in this table, recorded seedlings/filled cannot be interpreted as germination probability. No direct link to transport experiment. Intermorph vs intramorph identities and species kept distinct. Conditional bootstrap, no new independent species or causal partition of physiological barriers.'}
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args()
    w=load_workbook(io.BytesIO(fetch(SRC,SHA,MD5,1204586)),read_only=True,data_only=True)
    t=read_transfer(w);h=read_hand(w);w.close()
    # Print audit before fitting so any failed validation preserves denominator clues.
    print('KELLER2016_SCHEMA '+json.dumps({'transfer_n':len(t),'hand_n':len(h),'transfer_labels':dict(collections.Counter(r['triad'] for r in t)),'hand_labels':dict(collections.Counter(r['treatment'] for r in h)),'plant_counts':{str(k):len({r['plant'] for r in v}) for k,v in group(h,lambda r:(r['species'],r['morph'])).items()},'missing':{f:sum(r[f] is None for r in h) for f in ('seed','filled','seedling')}},allow_nan=False))
    d={'source_sha256':SHA,'transfer':tr_result(t),'hand':hand_result(h)}
    a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(d,indent=2,allow_nan=False)+'\n');print('KELLER2016_RESULT '+json.dumps(d,allow_nan=False))
if __name__=='__main__':main()
