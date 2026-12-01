#!/usr/bin/env python3
"""Original Primula plant-level seed budget and joint trait response, verified source."""
import argparse,collections,hashlib,io,json,math,pathlib,statistics,urllib.request,zipfile
import numpy as np
from openpyxl import load_workbook
from scipy.stats import norm
import statsmodels.api as sm

SHA='5381b8490dc38e9467be2cd5ce8590e9b541cbe7c9c2ab4b6c3ea829cd044988'
NAME='ply059_suppl_supplementary_data.xlsx'
URL='https://www.ebi.ac.uk/europepmc/webservices/rest/PMC6205359/supplementaryFiles'
ROOT=pathlib.Path(__file__).resolve().parents[1]
HEAD=['morph','treatment','flowering onset','plant height','number of flowers','corolla tube length','corolla tube widh','fruit production','seeds per fruit','female fitness']
SITES=('BGTC1','BGTC2','PNP1','PNP2')
FIELDS=('onset','height','flowers','length','width','fruits','seeds_per_fruit','seeds')
TRAITS=('onset','height','length','width')
def acquire(out):
    with urllib.request.urlopen(urllib.request.Request(URL,headers={'User-Agent':'BALANCE-source-audit/1.0'}),timeout=60) as r:b=r.read(30_000_001)
    if len(b)>30_000_000:raise ValueError('size cap')
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        found=[n for n in z.namelist() if pathlib.PurePosixPath(n).name==NAME]
        if len(found)!=1:raise ValueError('source workbook not unique')
        raw=z.read(found[0])
    if len(raw)!=116722 or hashlib.sha256(raw).hexdigest()!=SHA:raise ValueError('original source hash mismatch')
    p=out/NAME;p.write_bytes(raw);return p
def load(path):
    b=path.read_bytes()
    if len(b)!=116722 or hashlib.sha256(b).hexdigest()!=SHA:raise ValueError('source mismatch')
    w=load_workbook(io.BytesIO(b),read_only=True,data_only=True);groups=collections.defaultdict(list);issues=[]
    for s in w:
        rows=list(s.values);site=rows[0][0]
        if site not in SITES or list(rows[1][:10])!=HEAD:raise ValueError('source header mismatch')
        for i,r in enumerate(rows[2:],3):
            if not any(v is not None for v in r):continue
            m,t=r[:2]
            if m not in ('L','S') or t not in ('C','HP'):raise ValueError('source group mismatch '+str((site,i,r[:2])))
            x=[]
            for v in r[2:10]:
                if v is None or isinstance(v,str) and v.strip().lower() in ('','na','nan'):x.append(None)
                elif isinstance(v,(int,float)) and math.isfinite(v) and v>=0:x.append(float(v))
                else:raise ValueError('unexpected value '+str((site,i,v)))
            groups[site,m,t].append(dict(zip(FIELDS,x))|{'sheet_row':i})
    w.close()
    return groups
def nummean(x):return float(np.mean(x)) if len(x) else None
def budget(v):
    # means across observed plants. Conditional on the recovered sample.
    f,r,s=np.asarray(v,float).mean(0)
    if min(f,r,s)<=0:raise ValueError('nonpositive aggregate')
    return np.array([math.log(f),math.log(r/f),math.log(s/r),math.log(s)])
def contrast(g1,g0,B=20000,seed=20261201):
    rng=np.random.default_rng(seed)
    a,b=(np.asarray([[r[k] for k in ('flowers','fruits','seeds')] for r in g],float) for g in (g1,g0))
    obs=budget(a)-budget(b);draws=[]
    for x in (a,b):
        z=x[rng.integers(0,len(x),(B,len(x)))].mean(1)
        if np.any(z<=0):raise ValueError('zero bootstrap aggregate')
        draws.append(np.column_stack([np.log(z[:,0]),np.log(z[:,1]/z[:,0]),np.log(z[:,2]/z[:,1]),np.log(z[:,2])]))
    y=draws[0]-draws[1]
    if abs(sum(obs[:3])-obs[3])>1e-12:raise ValueError('budget identity failed')
    names=('display','fruit_per_flower','seeds_per_fruit_weighted','total_seed')
    return {'n':[len(a),len(b)],'effects':{k:{'lnRR':float(obs[i]),'percentile95':np.quantile(y[:,i],[.025,.975]).tolist()} for i,k in enumerate(names)},
            'conversion_minus_fill':{'estimate':float(obs[1]-obs[2]),'percentile95':np.quantile(y[:,1]-y[:,2],[.025,.975]).tolist()},
            'covariance_order':names,'covariance':np.cov(y,rowvar=False).tolist()},y
def joint_ppml(records,scale):
    # Same plants and four traits for all three count models. Robust stacked-score covariance.
    records=[r for r in records if all(r[k] is not None for k in TRAITS+('flowers','fruits','seeds'))]
    X=np.column_stack([np.ones(len(records)),(np.array([[r[k] for k in TRAITS] for r in records])-scale[0])/scale[1]])
    Y=np.array([[r[k] for k in ('flowers','fruits','seeds')] for r in records])
    n,p=X.shape
    if n<=p or np.linalg.matrix_rank(X)<p:raise ValueError('design rank')
    bs=[]; influence=[]
    for j in range(3):
        fit=sm.GLM(Y[:,j],X,family=sm.families.Poisson()).fit(maxiter=200)
        if not fit.converged:raise ValueError('GLM convergence')
        mu=np.asarray(fit.fittedvalues)
        bread=np.linalg.inv(X.T@(mu[:,None]*X))
        score=X*(Y[:,j]-mu)[:,None]
        bs.append(np.asarray(fit.params))
        influence.append(score@bread)
    inf=np.concatenate(influence,axis=1)
    cov=inf.T@inf*n/(n-p)
    return np.concatenate(bs),cov,n
def trait_response(a,b):
    # Common trait scale across arms for a population/morph; no flower count covariate because display is an outcome.
    allr=[r for r in a+b if all(r[k] is not None for k in TRAITS)]
    X=np.array([[r[k] for k in TRAITS] for r in allr]);scale=(X.mean(0),X.std(0,ddof=1))
    if np.any(scale[1]<=0):raise ValueError('constant trait')
    u,uc,nu=joint_ppml(a,scale);v,vc,nv=joint_ppml(b,scale)
    # C-HP slope differences. Arm covariance zero is a working independent-plant assumption.
    beta=u-v;cov=uc+vc;res={}
    for i,k in enumerate(TRAITS,1):
        def calc(c):
            est=float(c@beta);se=math.sqrt(max(0,float(c@cov@c)))
            return {'estimate':est,'se_HC1':se,'normal95':[est-1.95996398454*se,est+1.95996398454*se],'p_nominal':float(2*norm.sf(abs(est/se))) if se else None}
        e=np.eye(15);d=e[i];fruit=e[5+i]-e[i];fill=e[10+i]-e[5+i];total=e[10+i]
        res[k]={name:calc(c) for name,c in [('display',d),('fruit_per_flower',fruit),('seeds_per_fruit_weighted',fill),('total_seed',total),('conversion_minus_fill',fruit-fill)]}
    return {'n':[nu,nv],'trait_scale':{k:float(scale[1][i]) for i,k in enumerate(TRAITS)},'responses':res}
def holm(p):
    o={};v=0.
    for i,k in enumerate(sorted(p,key=p.get)):
        v=max(v,(len(p)-i)*p[k]);o[k]=min(1.,v)
    return o
def run(groups):
    published=json.loads((ROOT/'data/primula_route_population/WU_2018_TABLE3_4.json').read_text())
    audit=[];details={};draws={};trait={};bad=[]
    for r in published['rows']:
        s,m=r['site'],r['morph']
        for t,tag in [('C','C'),('HP','HP')]:
            z=groups[s,m,t]
            rec={'site':s,'morph':m,'treatment':t,'n':len(z),'published_n':r['n'+tag],
                'missing':{k:sum(v[k] is None for v in z) for k in FIELDS},'means':{}}
            for field,field2 in [('flowers','flower'),('fruits','fruit'),('seeds_per_fruit','seed'),('seeds','total')]:
                vals=[v[field] for v in z if v[field] is not None];mu=nummean(vals)
                rec['means'][field]={'raw':mu,'reported':r[field2+tag],'difference':mu-r[field2+tag] if mu is not None else None}
            rec['fruit_gt_flower']=sum(v['fruits']>v['flowers'] for v in z if v['fruits'] is not None and v['flowers'] is not None)
            rec['zero_fruits']=sum(v['fruits']==0 for v in z)
            rec['zero_seeds']=sum(v['seeds']==0 for v in z)
            rec['product_mismatch']=sum(abs(v['fruits']*v['seeds_per_fruit']-v['seeds'])>1e-6 for v in z if all(v[k] is not None for k in ('fruits','seeds_per_fruit','seeds')))
            audit.append(rec)
        a,b=[[v for v in groups[s,m,t] if all(v[k] is not None for k in ('flowers','fruits','seeds'))] for t in ('C','HP')]
        k=s+'/'+m
        details[k],draws[k]=contrast(a,b,seed=20261201+len(details))
        try:trait[k]=trait_response(a,b)
        except Exception as e:trait[k]={'hold':str(e)}
    # no location-level uncertainty: condition on these observed sites and independently resampled plant groups.
    obs={}
    for stage in ('display','fruit_per_flower','seeds_per_fruit_weighted','total_seed'):
        obs[stage]=float(np.mean([v['effects'][stage]['lnRR'] for k,v in details.items() if k.startswith('PNP')])-np.mean([v['effects'][stage]['lnRR'] for k,v in details.items() if k.startswith('BGTC')]))
    z=np.mean([v for k,v in draws.items() if k.startswith('PNP')],axis=0)-np.mean([v for k,v in draws.items() if k.startswith('BGTC')],axis=0)
    conditional={k:{'estimate':v,'plant_resampling_percentile95':np.quantile(z[:,i],[.025,.975]).tolist()} for i,(k,v) in enumerate(obs.items())}
    tests={(k,t):v['responses'][t]['conversion_minus_fill']['p_nominal'] for k,v in trait.items() if 'responses' in v for t in TRAITS}
    valid={k:v for k,v in tests.items() if v is not None}
    for (k,t),p in holm(valid).items():trait[k]['responses'][t]['conversion_minus_fill']['holm_across_32_planned_comparisons']=p
    return {'sha256':SHA,'n_rows':sum(len(v) for v in groups.values()),'audit':audit,'plant_budget':details,
        'conditional_location_gap':conditional,'exact_log_budget_closure':float(sum(obs[k] for k in ('display','fruit_per_flower','seeds_per_fruit_weighted'))-obs['total_seed']),
        'n_cells_conversion_more_negative_than_fill':sum(v['conversion_minus_fill']['estimate']<0 for v in details.values()),
        'trait_stage_response':trait,'scope':'All endpoints from same recovered plant records. Sum ratios: mean flowers/plant × total fruits/total flowers × total seeds/total fruits = mean seeds/plant exactly; seeds per fruit is fruit-weighted, not equal-plant mean. 20k within-population/morph/arm vector bootstrap conditional on retained plants, not geographic replication or allocation missingness. PPML working log-mean regressions for flower/fruit/seed counts with same 4 traits (pooled per-cell SD) and stacked HC1 sandwich across outcomes; C minus HP slope differences. Ratio-of-fitted-mean slopes are not causal paths or conditional individual success; traits not randomized; flower count excluded as covariate because it is an outcome. No causal guild estimate. 32 post-open trait-stage comparisons; Holm on conversion-minus-fill only. No male fitness, structural BALANCE or V4 claims.'}
def main():
    p=argparse.ArgumentParser();p.add_argument('--source',type=pathlib.Path);p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=False)
    r=run(load(a.source or acquire(a.out)));(a.out/'RESULT.json').write_text(json.dumps(r,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
    print('PRIMULA_RAW_RESULT '+json.dumps(r,ensure_ascii=False,allow_nan=False))
if __name__=='__main__':main()
