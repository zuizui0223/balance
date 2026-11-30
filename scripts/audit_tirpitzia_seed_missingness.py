#!/usr/bin/env python3
"""Full-allocation hypothetical seed percentage bounds from authenticated original summaries."""
import json,math,pathlib,argparse
SOURCE='results/stage_dependence_small_n/TIRPITZIA_RAW_POINTS_VERIFIED_20261126.json'
def run(d):
    g=d['tables']['seed']['groups_by_original_code'];out={}
    for m,code in [('L',1),('S',2)]:
        c=g[f'{code}/3'];n=c['n_rows'];s=n*c['mean']
        if n>=50:raise ValueError('unexpected control count')
        lo=s/50;hi=(s+100*(50-n))/50
        row={'n_control':n,'allocated_per_arm_from_methods':50,'control_seed_mean_bounds':[lo,hi],'arms':{}}
        for a,i in [('H',4),('N',5)]:
            t=g[f'{code}/{i}'];u=d['morph_stage_contrasts'][m][a]['germination_lnRR']
            if t['n_rows']!=50:raise ValueError('treated arm not complete by row count')
            row['arms'][a]={'observed_stage_delta':d['morph_stage_contrasts'][m][a]['delta'],'treatment_seed_mean':t['mean'],'germination_lnRR':u,
                'stage_delta_bounds':[math.log(t['mean']/hi)-u,math.log(t['mean']/lo)-u],
                'missing_control_mean_at_zero':(t['mean']/math.exp(u)*50-s)/(50-n)}
        out[m]=row
    for a in ('H','N'):
        x=out['L']['arms'][a]['stage_delta_bounds'];y=out['S']['arms'][a]['stage_delta_bounds']
        out['L_minus_S_'+a]={'independent_missing_control_means_bounds':[x[0]-y[1],x[1]-y[0]],
          'common_missing_control_mean_bounds':sorted([x[0]-y[0],x[1]-y[1]])}
    return {'scope':'Hypothetical 50 assigned flowers/arm per original Methods, one observed percentage per recovered flower, all missing control percentages in [0,100]. No actual missing values imputed. Seed set fraction is conditional on observed material; hypothetical percentages for destroyed flowers need not be biologically defined. No plant IDs or paired covariance; fixed observed germination effects, not sampling confidence intervals. Common missing mean is an additional assumption.','results':out}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--source',type=pathlib.Path,default=pathlib.Path(SOURCE));p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args();d=run(json.loads(a.source.read_text()));a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(d,indent=2,allow_nan=False)+'\n');print('TIRPITZIA_MISSINGNESS '+json.dumps(d,allow_nan=False))
