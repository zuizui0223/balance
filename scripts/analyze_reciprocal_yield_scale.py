#!/usr/bin/env python3
"""Compare best and worst normalized reciprocal yields, not a ratio versus its denominator."""
import argparse,csv,itertools,json,math,pathlib,statistics
ROOT=pathlib.Path(__file__).resolve().parents[1]
PHLOX=ROOT/'data/reciprocal_ri/PHLOX_FELLER2024_TABLE2.csv'
ARABIS=ROOT/'results/reciprocal_ri/ARABIS_STAGE_VERIFIED_20261211.json'
def avg(x):return statistics.mean(x)
def h(r):
    if not -1<r<=1:raise ValueError('invalid RI4A')
    return (1-r)/(1+r)
def summary(rows):
    a=[r['a'] for r in rows];b=[r['b'] for r in rows]
    best=[max(x,y) for x,y in zip(a,b)];worst=[min(x,y) for x,y in zip(a,b)]
    rel=[abs(x-y)/(x+y) for x,y in zip(a,b) if x+y>0]
    return {'n':len(rows),'best':avg(best),'worst':avg(worst),'mean':avg([(x+y)/2 for x,y in zip(a,b)]),'absolute_gap':avg([x-y for x,y in zip(best,worst)]),'relative_asymmetry':avg(rel) if rel else None,'n_both_zero':len(rows)-len(rel)}
def compare(rows):
    g={k:summary([r for r in rows if r['group']==k]) for k in ('same','different')}
    s,d=g['same'],g['different']
    changes={k:d[k]-s[k] for k in ('best','worst','mean','absolute_gap')}
    if abs(changes['absolute_gap']-(changes['best']-changes['worst']))>1e-12:raise ValueError('accounting closure')
    loo=[]
    for p in sorted({r[k] for r in rows for k in ('A','B')}):
        z=[r for r in rows if p not in (r['A'],r['B'])]
        u,v=(summary([r for r in z if r['group']==k]) for k in ('same','different'))
        loo.append({'removed':p,'same':u,'different':v,'difference':{k:v[k]-u[k] for k in ('best','worst','mean','absolute_gap')}})
    return {'groups':g,'different_minus_same':changes,'leave_node_out':loo,'node_deletion_direction_counts':{k:sum(r['difference'][k]*changes[k]>0 for r in loo) for k in changes}}
def rounded_bounds(rows):
    # RI rounded to 3 decimals. Published exact RI=1 for zero-yield direction.
    # Primary sensitivity conservatively permits values [0.9995,1] for every printed 1.
    by={}
    for k in ('same','different'):
        q=[r for r in rows if r['group']==k];z=[]
        for r in q:
            u,v=[(h(min(1,x+.0005)),h(x-.0005)) for x in (r['RI_A'],r['RI_B'])]
            vals=[{'best':max(a,b),'worst':min(a,b),'mean':(a+b)/2,'absolute_gap':abs(a-b)} for a,b in itertools.product(u,v)]
            # abs gap can reach zero at overlapping intervals.
            z.append({f:[0 if f=='absolute_gap' and max(u[0],v[0])<=min(u[1],v[1]) else min(x[f] for x in vals),max(x[f] for x in vals)] for f in vals[0]})
        by[k]={f:[avg([r[f][i] for r in z]) for i in (0,1)] for f in z[0]}
    return {'groups':by,'different_minus_same':{f:[by['different'][f][0]-by['same'][f][1],by['different'][f][1]-by['same'][f][0]] for f in by['same']},'scope':'Deterministic printed-rounding sensitivity, not sampling CI.'}
def label_reference(rows,chosen):
    # Assign an arbitrary fixed-size category to nodes, preserving the graph.
    # Observational trait labels are not randomized: reference only, not causal inference.
    nodes=sorted({r[k] for r in rows for k in ('A','B')});n=len(chosen)
    stats=[]
    for lab in itertools.combinations(nodes,n):
        q=[{**r,'group':'different' if (r['A'] in lab)!=(r['B'] in lab) else 'same'} for r in rows]
        z=compare(q)['different_minus_same'];stats.append({'label_set':list(lab),**z})
    obs=compare(rows)['different_minus_same']
    return {'n_allocations':len(stats),'observed_lower_tail_fraction':{k:sum(r[k]<=obs[k]+1e-12 for r in stats)/len(stats) for k in obs},'allocations':stats,'scope':'All fixed-size node-label allocations, not independent pair permutations. Nonexchangeable biological groups; descriptive rank reference only.'}
def run():
    with PHLOX.open() as f:rows=[{**r,'group':r['style_group'],'RI_A':float(r['RI_A']),'RI_B':float(r['RI_B']),'a':h(float(r['RI_A'])),'b':h(float(r['RI_B']))} for r in csv.DictReader(f)]
    p={'source':'Feller et al. 2024, DOI 10.1093/evolut/qpae128, Table 2','records':rows,**compare(rows),'rounded_bounds':rounded_bounds(rows),'label_reference':label_reference(rows,{'DIV','PIL'}),'scope':'Published rounded RI4A summaries, not raw file fit. Exact inverse (1-R)/(1+R). Cross types share species. No confidence intervals or causal effect from these five taxa; original authors reported mechanical barrier.'}
    a={}
    for k,v in json.loads(ARABIS.read_text())['variants'].items():
        q=[{'A':r['A'],'B':r['B'],'group':'different' if r['mixed_system'] else 'same','a':r['relative_cumulative_A'],'b':r['relative_cumulative_B'],'u':r['relative_upstream_A'],'v':r['relative_upstream_B']} for r in v['population_pairs'] if 'hold' not in r]
        a[k]={'records':q,**compare(q),'upstream':compare([{**r,'a':r['u'],'b':r['v']} for r in q]),'both_directions_decline':{g:sum(r['a']<r['u'] and r['b']<r['v'] for r in q if r['group']==g) for g in ('same','different')},'label_reference':label_reference(q,{'S1','Fr2','E3'})}
    return {'phlox':p,'arabis':a,'scope':'Best and worst normalized reciprocal outcomes are separate empirical summaries; absolute gap=best−worst and 2*mean*relative asymmetry are algebra, no universal relationship claimed. Phlox seed production per pollination vs Arabis expected seed×germination index, never pool. Arabis 6 populations, previously verified four analysis specifications. Both groups compared; no new raw fit of Arabis. Node deletion and arbitrary label reference are sensitivity, not independent sampling, randomized traits, or proof of general mechanisms.'}
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',required=True,type=pathlib.Path);a=p.parse_args()
    d=run();a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(d,indent=2,allow_nan=False)+'\n')
    z={'phlox':{k:v for k,v in d['phlox'].items() if k not in ('records','label_reference')},'arabis':{k:{q:w for q,w in v.items() if q not in ('records','label_reference','leave_node_out','upstream')}|{'upstream_groups':v['upstream']['groups'],'label_reference_tail':v['label_reference']['observed_lower_tail_fraction']} for k,v in d['arabis'].items()},'phlox_label_reference_tail':d['phlox']['label_reference']['observed_lower_tail_fraction']}
    print('YIELD_SCALE '+json.dumps(z,allow_nan=False))
if __name__=='__main__':main()
