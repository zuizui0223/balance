#!/usr/bin/env python3
"""Reciprocal population-pair seed/germination budgets; distinguish two-sided failure from asymmetry."""
import argparse,collections,itertools,json,math,pathlib,statistics
import numpy as np
from scripts.ri_stage_common import get,group,num,contrast
RANK={'S1':.0619,'Fr2':.139,'E3':.231,'It6':.75,'It9':.90,'G2':.95}
SYS={k:('SC' if k in ('S1','Fr2','E3') else 'SI') for k in RANK}
SHA='33e8b7c2603550ec73601b6fb03f72022d3d059eca8fffed7176c5c9697c9af2'
def avg(x):return statistics.mean(x)
def read():
    rows=get(7587678,'SeedsPetrenEtal.csv',SHA,74681)
    a=[];ids=set();checks=[];missing=collections.Counter();excluded_self=[];other=[]
    for i,r in enumerate(rows,2):
        m,p=r['MatPop'],r['PatPop'];t=r['PollType']
        if t=='s':
            excluded_self.append({'row':i,'mat':m,'pat':p,'maternal_sys':r['MaternalSys'],'paternal_sys':r['PaternalSys']});continue
        if t!='cr' or m not in RANK or p not in RANK or r['MaternalSys']!=SYS[m] or r['PaternalSys']!=SYS[p]:
            other.append({'row':i,'record':r});continue
        k=(r['MaternalPlantID'],r['PaternalPlantID'],r['FruitID'],t)
        if k in ids:raise ValueError('duplicate fruit key')
        ids.add(k);n,pl,g=(num(r[j]) for j in ('Seeds','SeedsPlanted','SeedsGerm'))
        pr=num(r['PropGerm'],False)
        if pl is not None and g is not None:
            if not 0<=g<=pl:raise ValueError('bad germination counts')
            if pl>0 and pr is not None and abs(g/pl-pr)>1e-6:checks.append({'row':i,'reported':pr,'derived':g/pl})
        for j,v in [('seed',n),('planted',pl),('germinated',g)]:
            if v is None:missing[j]+=1
        a.append({'row':i,'pair':r['Pair'],'mat':r['MaternalPlantID'],'pat':r['PaternalPlantID'],'m':m,'p':p,'type':t,'n':n,'planted':pl,'germ':g,'seedmass':num(r['SeedMass'],False)})
    if len(rows)!=824 or len(a)+len(excluded_self)+len(other)!=824:raise ValueError('source row count')
    if other:raise ValueError('unexpected cross identity '+str(other[:3]))
    return a,{'n_rows':len(rows),'n_cross_rows':len(a),'n_excluded_self_rows':len(excluded_self),'self_labels':dict(collections.Counter(str((r['mat'],r['pat'],r['maternal_sys'],r['paternal_sys'])) for r in excluded_self)),'missing':dict(missing),'prop_germ_discrepancies':checks}
def maternal(rows):
    out=[]
    for (m,p,mat,pat),q in group(rows,lambda r:(r['m'],r['p'],r['mat'],r['pat'])).items():
        ns=[r['n'] for r in q if r['n'] is not None]
        # Original planting is a pot for each mother, occasionally from several fruits.
        # If multiple nonmissing pot records appear, hold that mother rather than double-count.
        g=[r for r in q if r['planted'] is not None and r['germ'] is not None and r['planted']>0]
        pl=g[0]['planted'] if len(g)==1 else None
        gm=g[0]['germ'] if len(g)==1 else None
        out.append({'m':m,'p':p,'mat':mat,'pat':pat,'pair_ids':sorted({r['pair'] for r in q}),'n_fruits':len(ns),
          'seed':avg(ns) if ns else None,'planted':pl,'germ':gm,'germ_fraction':gm/pl if pl else None,'n_germ_rows':len(g),
          'seedmass':avg([r['seedmass'] for r in q if r['seedmass'] is not None]) if any(r['seedmass'] is not None for r in q) else None})
    return out
def mean_field(q,k):
    z=[r[k] for r in q if r[k] is not None]
    return avg(z) if z else None
def analyse(mothers,subset,baseline_mode):
    g=group(mothers,lambda r:(r['m'],r['p']))
    refs={}
    for p in RANK:
        q=g[p,p]
        refs[p]={'seed':mean_field(q,'seed'),'germ':mean_field(q,'germ_fraction'),'n_seed':sum(r['seed'] is not None for r in q),'n_germ':sum(r['germ_fraction'] is not None for r in q)}
        if min(refs[p]['seed'],refs[p]['germ'])<=0:raise ValueError('zero baseline')
    out=[]
    for a,b in itertools.combinations(sorted(RANK,key=RANK.get),2):
        # A = stronger predicted maternal conflict; B = weaker.
        A,B=b,a
        q,w=g[A,B],g[B,A]
        if subset=='matched_complete':
            ids={(r['mat'],r['pat']) for r in q if r['seed'] is not None and r['germ_fraction'] is not None}
            reverse={(r['pat'],r['mat']) for r in w if r['seed'] is not None and r['germ_fraction'] is not None}
            keep=ids&reverse;q=[r for r in q if (r['mat'],r['pat']) in keep];w=[r for r in w if (r['pat'],r['mat']) in keep]
        x,y=mean_field(q,'seed'),mean_field(w,'seed');u,v=mean_field(q,'germ_fraction'),mean_field(w,'germ_fraction')
        if None in (x,y,u,v):
            out.append({'A':A,'B':B,'hold':'missing outcome group','n_A':len(q),'n_B':len(w)});continue
        if baseline_mode=='shared_parental_mean':gu=gv=(refs[A]['germ']+refs[B]['germ'])/2
        else:gu,gv=refs[A]['germ'],refs[B]['germ']
        z=contrast((x/refs[A]['seed'],u/gu),(y/refs[B]['seed'],v/gv))
        z['absolute_seed_sign']=int(x>y)-int(x<y)
        out.append({'A':A,'B':B,'mating_pair':SYS[A]+'x'+SYS[B],'mixed_system':SYS[A]!=SYS[B],'predicted_conflict_gap':RANK[A]-RANK[B],
          'n_A':len(q),'n_B':len(w),'n_seed_A':sum(r['seed'] is not None for r in q),'n_seed_B':sum(r['seed'] is not None for r in w),
          'n_germ_A':sum(r['germ_fraction'] is not None for r in q),'n_germ_B':sum(r['germ_fraction'] is not None for r in w),
          'seed_mean_A':x,'seed_mean_B':y,'germ_mean_A':u,'germ_mean_B':v,'A_seedmass':mean_field(q,'seedmass'),'B_seedmass':mean_field(w,'seedmass'),**z})
    if len(out)!=15:raise ValueError('pair count')
    def summary(q):
        return {'n':len(q),'opposition':sum(r['opposing_components'] for r in q),'reversal':sum(r['cumulative_reversal'] for r in q),
          'conditional_zero':sum(r['conditional_zero_either'] for r in q),'mean_relative_cumulative':avg([r['mean_relative_cumulative'] for r in q]),
          'mean_absolute_cumulative_difference':avg([r['absolute_cumulative_difference'] for r in q]),
          'mean_relative_asymmetry_nonzero':avg([r['relative_cumulative_asymmetry'] for r in q if r['relative_cumulative_asymmetry'] is not None]),
          'both_directions_under_10pct':sum(max(r['relative_cumulative_A'],r['relative_cumulative_B'])<.1 for r in q)}
    valid=[r for r in out if 'hold' not in r]
    groups={k:summary(v) for k,v in group(valid,lambda r:'mixed' if r['mixed_system'] else 'same').items()}
    loo=[]
    for p in RANK:
        a=[r for r in valid if p not in (r['A'],r['B'])]
        loo.append({'removed':p,'groups':{k:summary(v) for k,v in group(a,lambda r:'mixed' if r['mixed_system'] else 'same').items()}})
    return {'reference':refs,'population_pairs':out,'group_summary':groups,'leave_population_out':loo}
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args()
    rows,audit=read();m=maternal([r for r in rows if r['type']=='cr'])
    audit.update(cross_rows=sum(r['type']=='cr' for r in rows),self_rows=audit['n_excluded_self_rows'],
       maternal_cross_keys=len(m),unique_mothers=len({r['mat'] for r in m}),observed_germination_mothers=sum(r['germ_fraction'] is not None for r in m),
       multiple_germination_row_mothers=[r for r in m if r['n_germ_rows']>1],
       seeds_planted_raw_sum=sum(r['planted'] or 0 for r in rows if r['type']=='cr'),
       seeds_planted_admitted=sum(r['planted'] or 0 for r in m))
    variants={s+'_'+b:analyse(m,s,b) for s in ('all_available','matched_complete') for b in ('shared_parental_mean','own_maternal')}
    d={'source_sha256':SHA,'audit':audit,'variants':variants,'scope':'Petrén et al. 2023 Arabis alpina. Six populations, 15 non-independent population pairs. Primary all-available means within maternal cross, same-pop seed reference and mean parental germ reference (published strategy); sensitivity same exact reciprocal plant pairs complete for both endpoints and maternal-specific germ reference. Seed count times conditional germ fraction is an expected relative yield index, not measured all-seed offspring output. Separate fruit and pot cohorts; mother with >1 germ record held rather than assumed independent pot. Zero germination retained, no pseudocount. SC/SI groups share ancestry and geography; no causal mating-system or parental-conflict inference, no independent 15-pair test. Published paper already compared RI and directional seed mass; new signed stage compensation/reversal and absolute vs relative asymmetry diagnostics.'}
    a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(d,indent=2,allow_nan=False)+'\n');print('ARABIS_STAGE '+json.dumps(d,allow_nan=False))
if __name__=='__main__':main()
