#!/usr/bin/env python3
"""Separate shared and morph-specific reproductive responses using verified plant-bootstrap summaries."""
from __future__ import annotations
import argparse,json,math,pathlib,statistics
ROOT=pathlib.Path(__file__).resolve().parents[1]
IN=ROOT/'results/primula_route_population/VERIFIED_ORIGINAL_PLANT_BUDGET_20261201.json'
META=ROOT/'data/primula_route_population/PRIMULA_ROUTE_OBSERVATION_SCOPE_20261202.json'
SITES=('BGTC1','BGTC2','PNP1','PNP2')
ORDER=('display','fruit_per_flower','seeds_per_fruit_weighted','total_seed')
COEFS={'display':(1,0,0,0),'conversion':(0,1,0,0),'fill':(0,0,1,0),'per_flower':(0,1,1,0),'total':(0,0,0,1)}
Z=1.959963984540054
def within_cell(row,c):
    if tuple(row['covariance_order'])!=ORDER:raise ValueError('covariance order')
    y=[row['effects'][k]['lnRR'] for k in ORDER];v=row['covariance']
    var=sum(c[i]*c[j]*v[i][j] for i in range(4) for j in range(4))
    if var<-1e-12:raise ValueError('negative variance')
    return sum(a*b for a,b in zip(y,c)),max(0.,var)
def contrast(budget,terms,c):
    # Collapse any repeated cells before applying the Cauchy upper bound.
    ws={}
    for k,w in terms:ws[k]=ws.get(k,0.)+w
    vals=[(w,*within_cell(budget[k],c)) for k,w in sorted(ws.items()) if w]
    y=sum(w*q for w,q,v in vals)
    vi=sum(w*w*v for w,q,v in vals)
    vu=sum(abs(w)*math.sqrt(v) for w,q,v in vals)**2
    def ci(v):
        h=Z*math.sqrt(v);return [y-h,y+h]
    return {'estimate':y,'variance_independent_cells':vi,'variance_Cauchy_upper_cells':vu,
            'normal95_independent_cells':ci(vi),'normal95_Cauchy_upper_cells':ci(vu),'weights':ws}
def stages(budget):
    out={}
    for endpoint,c in COEFS.items():
        sites={s:{'shared':contrast(budget,[(s+'/L',.5),(s+'/S',.5)],c),
                  'L_minus_S':contrast(budget,[(s+'/L',1),(s+'/S',-1)],c)} for s in SITES}
        g={m:contrast(budget,[(s+'/'+m,.5 if s.startswith('PNP') else -.5) for s in SITES],c) for m in ('L','S')}
        shared=contrast(budget,[(s+'/'+m,.25 if s.startswith('PNP') else -.25) for s in SITES for m in ('L','S')],c)
        bias=contrast(budget,[(s+'/'+m,(.5 if s.startswith('BGTC') else -.5)*(1 if m=='L' else -1)) for s in SITES for m in ('L','S')],c)
        if abs(shared['estimate']-(g['L']['estimate']+g['S']['estimate'])/2)>1e-12 or abs(bias['estimate']-(g['S']['estimate']-g['L']['estimate']))>1e-12:raise ValueError('coordinate identity')
        cross={p+' minus '+b:{m:contrast(budget,[(p+'/'+m,1),(b+'/'+m,-1)],c) for m in ('L','S')} for p in SITES[2:] for b in SITES[:2]}
        out[endpoint]={'sites':sites,'PNP_minus_BGTC_by_morph':g,'PNP_minus_BGTC_shared':shared,'BGTC_minus_PNP_L_minus_S':bias,'cross_population_pairs':cross}
    return out
def natural(audit):
    by={(r['site'],r['morph'],r['treatment']):r for r in audit}
    ans={}
    for s in SITES:
        r={}
        for t in ('C','HP'):
            l,u=[by[s,m,t]['means'] for m in ('L','S')]
            f=lambda v:v['seeds']['raw']/v['flowers']['raw']
            r[t]={'total_seed_L_over_S':l['seeds']['raw']/u['seeds']['raw'],'seed_per_flower_L_over_S':f(l)/f(u)}
        ans[s]=r
    return ans
def run(d,meta):
    if d['n_rows']!=1485 or d['sha256']!='5381b8490dc38e9467be2cd5ce8590e9b541cbe7c9c2ab4b6c3ea829cd044988':raise ValueError('verified source receipt mismatch')
    if len(d['audit'])!=16 or any(r['n']!=r['published_n'] for r in d['audit']):raise ValueError('arm count mismatch')
    x=stages(d['plant_budget']);n=natural(d['audit'])
    for s in SITES:
        k=x['per_flower']['sites'][s]['L_minus_S']['estimate']
        check=math.log(n[s]['C']['seed_per_flower_L_over_S']/n[s]['HP']['seed_per_flower_L_over_S'])
        if abs(k-check)>1e-12:raise ValueError('per-flower source consistency')
        conv=x['conversion']['sites'][s]['L_minus_S']['estimate'];fill=x['fill']['sites'][s]['L_minus_S']['estimate']
        if abs(k-conv-fill)>1e-12:raise ValueError('stage bias closure')
    cross=x['per_flower']['cross_population_pairs']
    return {'provenance':{'verified_original_readout':str(IN.relative_to(ROOT)),'original_source_sha256':d['sha256'],'original_fit_run':d['provenance']['run']},
       'census_scope':meta,'stages':x,'natural_and_hand_pollination_morph_ratios':n,
       'summary':{'cross_population_morph_contrasts':sum(len(v) for v in cross.values()),
          'positive_cross_population_morph_contrasts_upper_working_interval':sum(q['normal95_Cauchy_upper_cells'][0]>0 for v in cross.values() for q in v.values()),
          'opposing_conversion_fill_point_bias_sites':[s for s in SITES if x['conversion']['sites'][s]['L_minus_S']['estimate']*x['fill']['sites'][s]['L_minus_S']['estimate']<0],
          'natural_seed_per_flower_L_gt_S_sites':sum(r['C']['seed_per_flower_L_over_S']>1 for r in n.values()),
          'natural_total_seed_L_gt_S_sites':sum(r['C']['total_seed_L_over_S']>1 for r in n.values())},
       'scope':'Derived from authenticated original 1485-plant fit and its archived joint within-cell bootstrap covariance. No new raw fit. Natural and HP morph ratios are point estimates only; conditional normal working intervals for contrasts of log response ratios use independent cell variance and Cauchy upper bound sensitivity for unknown across-cell covariance. These do not account for missing plants, geographic sampling, normal approximation errors or source dependence. Two locations confounded with dominant upper-contact visitor group; cannot estimate actual route mixture or causal visitor effect. All contrasts post-open, descriptive nominal intervals not simultaneous; no equivalence, male fitness, structural BALANCE or V4 claim.'}
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args()
    if a.out.exists():raise FileExistsError(a.out)
    r=run(json.loads(IN.read_text()),json.loads(META.read_text()));a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(r,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
    print('PRIMULA_MORPH_SHARED '+json.dumps(r,ensure_ascii=False,allow_nan=False))
if __name__=='__main__':main()
