#!/usr/bin/env python3
"""Published group-mean attrition bounds; no imputation, causal guild inference or CI."""
import argparse,json,math,pathlib,statistics
ROOT=pathlib.Path(__file__).resolve().parents[1]
SOURCE=ROOT/'data/primula_route_population/WU_2018_TABLE3_4.json'
def mean(xs):return statistics.mean(xs)
def bounds(r,M,field='total'):
    # 100 originally assigned in each morph x population x arm.
    c,h=r[field+'C'],r[field+'HP'];nc,nh=r['nC'],r['nHP']
    if not (0<nc<=100 and 0<nh<=100 and min(c,h)>0 and M>=0):raise ValueError('invalid input')
    return [math.log(nc*c/((nh+M*(100-nh))*h)),
            math.log((nc+M*(100-nc))*c/(nh*h))]
def gap(rows,M,field='total'):
    bee=[bounds(r,M,field) for r in rows if r['guild']=='bee']
    fly=[bounds(r,M,field) for r in rows if r['guild']=='fly']
    return [mean(x[0] for x in bee)-mean(x[1] for x in fly),
            mean(x[1] for x in bee)-mean(x[0] for x in fly)]
def tip(rows):
    lo,hi=0.,100.
    if gap(rows,lo)[0]<=0 or gap(rows,hi)[0]>0:raise ValueError('no crossing on specified interval')
    for _ in range(80):
        mid=(lo+hi)/2
        if gap(rows,mid)[0]>0:lo=mid
        else:hi=mid
    return (lo+hi)/2
def run(d):
    rows=d['rows'];out=[]
    if len(rows)!=8 or len({(r['site'],r['morph']) for r in rows})!=8:raise ValueError('unexpected cells')
    for M in (0,1,2,3,5,10):
        cells=[{'site':r['site'],'morph':r['morph'],'guild':r['guild'],'bounds':bounds(r,M)} for r in rows]
        bysite={}
        for s in sorted({r['site'] for r in cells}):
            v=[r['bounds'] for r in cells if r['site']==s]
            bysite[s]=[mean(x[i] for x in v) for i in (0,1)]
        pair={b+' minus '+f:[bysite[b][0]-bysite[f][1],bysite[b][1]-bysite[f][0]] for b in ('PNP1','PNP2') for f in ('BGTC1','BGTC2')}
        out.append({'M':M,'group_mean_gap_bounds':gap(rows,M),'all_cells_negative':all(r['bounds'][1]<0 for r in cells),
                    'all_between_site_pairs_positive':all(v[0]>0 for v in pair.values()),'site_pair_bounds':pair,'cells':cells})
    return {'source_doi':d['doi'],'allocated':1600,'retained':sum(r['nC']+r['nHP'] for r in rows),
       'retained_by_arm':{'open':sum(r['nC'] for r in rows),'supplemented':sum(r['nHP'] for r in rows)},
       'group_mean_tipping_M':tip(rows),'scenarios':out,
       'scope':'Source Tables 3 and 4, 100 assigned per arm per morph per population in Methods. Assume Table 3 sample counts apply to Table 4 means; source individual data still needed. Missing-group mean total seeds hypothetically in [0,M*observed same-cell mean], independent across cells and arms. Deterministic bounds conditional on observed means, not confidence intervals or plausible distribution of missingness. Two locations confounded with guild. No individual-level refit or causal guild claim.'}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args()
    r=run(json.loads(SOURCE.read_text()));a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(r,indent=2,allow_nan=False)+'\n')
    print('PRIMULA_ATTRITION '+json.dumps(r,allow_nan=False))
