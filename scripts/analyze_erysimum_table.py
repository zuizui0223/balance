#!/usr/bin/env python3
"""Published Erysimum sequential remaining-opportunity index (not realized gene flow)."""
import argparse,itertools,json,pathlib,math
STAGES=('ecogeographical','phenology','pollinator_preference','hybrid_seed_formation')
RI={'incanum':(.398,.271,.986,.143),'wilczekianum':(.398,.075,.986,.926)}
def run():
    a=b=1.;out=[]
    for k,x,y in zip(STAGES,*RI.values()):
        a*=1-x;b*=1-y
        out.append({'stage':k,'incanum':a,'wilczekianum':b,'ratio_I_W':a/b,'absolute_gap':abs(a-b)})
    # Independent rounding +/- .0005 per reported RI; do not assert model precision.
    draws=[]
    for signs in itertools.product((-1,1),repeat=8):
        q=[[max(0.,min(1.,x+s*.0005)) for x,s in zip(RI[k],signs[4*i:4*i+4])] for i,k in enumerate(RI)]
        early=[math.prod(1-x for x in v[:3]) for v in q];late=[math.prod(1-x for x in v) for v in q]
        draws.append((early[0]/early[1],late[0]/late[1]))
    return {'doi':'10.1093/aobpla/plag052','source':'Table 1, reported RI=1-H/C for seed production (not RI4A); pre-pollination reported indices used as survival factors in authors sequential convention','reported_indices':RI,'cumulative':out,'rounding_reference':{'pre_ratio_range':[min(x[0] for x in draws),max(x[0] for x in draws)],'seed_ratio_range':[min(x[1] for x in draws),max(x[1] for x in draws)],'all_reverse':all(x[0]<1<x[1] for x in draws)},'scope':'Model-based multiplication of reported rounded indices, not measured gene flow; no sampling CI, independence or causal stage inference. Selfed versus outcrossed parental controls differ. F1 viability values share incanum-maternal hybrids against two parental references; do not append as reciprocal stages.'}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args();d=run();a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(d,indent=2,allow_nan=False)+'\n');print('ERYSIMUM_TABLE '+json.dumps(d,allow_nan=False))
