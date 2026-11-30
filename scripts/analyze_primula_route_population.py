#!/usr/bin/env python3
"""Published-mean reproductive decomposition, plus explicitly illustrative route mixture."""
from __future__ import annotations
import argparse,itertools,json,math,pathlib,statistics
ROOT=pathlib.Path(__file__).resolve().parents[1]
IN=ROOT/'data/primula_route_population/WU_2018_TABLE3_4.json'
ROUTE=ROOT/'data/primula_route_population/ZHU_2015_FIG3_APPROXIMATE.json'
def decompose(r):
    x=math.log(r['flowerC']/r['flowerHP'])
    y=math.log((r['fruitC']/r['flowerC'])/(r['fruitHP']/r['flowerHP']))
    z=math.log(r['seedC']/r['seedHP'])
    total=math.log(r['totalC']/r['totalHP'])
    return {**r,'flower_display_lnRR':x,'fruit_per_flower_ratio_of_means_lnRR':y,
       'seed_per_fruit_lnRR':z,'total_seed_lnRR':total,'remainder':total-x-y-z,
       'total_seed_ratio':math.exp(total),'per_flower_total_seed_lnRR':total-x,
       'conversion_minus_fill':y-z}
def population(d):
    rows=[decompose(r) for r in d['rows']]
    keys=('flower_display_lnRR','fruit_per_flower_ratio_of_means_lnRR','seed_per_fruit_lnRR','total_seed_lnRR','remainder','per_flower_total_seed_lnRR')
    site=[]
    for s in sorted({r['site'] for r in rows}):
        rr=[r for r in rows if r['site']==s]
        assert len(rr)==2 and {r['morph'] for r in rr}=={'L','S'}
        l=next(r for r in rr if r['morph']=='L');u=next(r for r in rr if r['morph']=='S')
        site.append({'site':s,'guild':l['guild'],**{k:statistics.mean(r[k] for r in rr) for k in keys},
            'L_minus_S_total_seed_lnRR':l['total_seed_lnRR']-u['total_seed_lnRR'],
            'L_minus_S_per_flower_total_lnRR':l['per_flower_total_seed_lnRR']-u['per_flower_total_seed_lnRR']})
    ks=keys+('L_minus_S_total_seed_lnRR','L_minus_S_per_flower_total_lnRR')
    groups={g:{k:statistics.mean(s[k] for s in site if s['guild']==g) for k in ks} for g in ('bee','fly')}
    diff={k:groups['bee'][k]-groups['fly'][k] for k in ks}
    # All four between-location population comparisons, no pseudo-replication or p-value.
    cross=[{'bee':b['site'],'fly':f['site'],**{k:b[k]-f[k] for k in ks}} for b in site for f in site if b['guild']=='bee' and f['guild']=='fly']
    return {'source':d['doi'],'rows':rows,'site_means_equal_morph':site,'guild_means_equal_site':groups,
       'bee_minus_fly':diff,'cross_population_pairs':cross,
       'n_conversion_more_negative_than_fill':sum(r['conversion_minus_fill']<0 for r in rows),
       'n_populations':len(site),'n_locations':2,
       'conversion_share_of_descriptive_total_gap':diff['fruit_per_flower_ratio_of_means_lnRR']/diff['total_seed_lnRR'],
       'fill_share_of_descriptive_total_gap':diff['seed_per_fruit_lnRR']/diff['total_seed_lnRR'],
       'scope':'Exact arithmetic decomposition of published rounded group means: log(total seeds C/HP) = display + ratio-of-means fruit conversion + conditional seed fill + remainder. Product of marginal means need not equal mean of individual products, so remainder retained; not individual probability/covariance or causal mediation. Open/hand treatments distinct plants. Guild and location completely confounded; two populations per location, no p-value, no causal guild contrast. Observations exclude some robbing routes; not a direct estimate of robbery-specific visitation.'}
def mixture(d):
    rows=[]
    for r in d['rows']:
        a=r['fruit_L']*r['seed_L'];b=r['fruit_S']*r['seed_S']
        rows.append({**r,'seed_per_visit_L':a,'seed_per_visit_S':b,'L_minus_S':a-b})
    fly=next(r for r in rows if r['route']=='syrphid')
    rob=next(r for r in rows if r['route']=='robber_B_richardsi')
    # Reading-sensitivity: vary each nonzero graphical reading independently.
    # Zero robber-L yield is directly reported; leave zero fixed.
    scenarios=[]
    for pL,pS,sL,sS,pR,sR in itertools.product((-1,1),repeat=6):
        a=max(0,min(1,fly['fruit_L']+.05*pL))*max(0,fly['seed_L']+5*sL)
        b=max(0,min(1,fly['fruit_S']+.05*pS))*max(0,fly['seed_S']+5*sS)
        c=max(0,min(1,rob['fruit_S']+.05*pR))*max(0,rob['seed_S']+5*sR)
        if a>b and c>0:scenarios.append((a-b)/c)
    return {'source':d['doi'],'rows':rows,'equal_L_S_robber_to_syrphid_visit_ratio':fly['L_minus_S']/(-rob['L_minus_S']),
       'coarse_reading_sensitivity_range':[min(scenarios),max(scenarios)],'scenarios':len(scenarios),
       'scope':'Illustrative low-density additive expected seeds per visit from approximate published Figure 3 readings, not exact digitization. Equal visit frequencies by morph, linear additive contributions, no saturation, no other routes or pollen/resource limitation. Ratio threshold is a scenario, not a field estimate; +/-5 percentage points and +/-5 seeds are assumed graphical-reading perturbations, NOT statistical uncertainty. Legitimate routes are not exactly neutral; adding them shifts the threshold. No evolutionary stability, male fitness or causal trait effect inferred.'}
def run():
    return {'population':population(json.loads(IN.read_text())),'route_scenario':mixture(json.loads(ROUTE.read_text()))}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',required=True,type=pathlib.Path);a=p.parse_args()
    r=run();a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(r,indent=2,allow_nan=False)+'\n')
    print('PRIMULA_POPULATION_RESULT '+json.dumps(r,allow_nan=False))
