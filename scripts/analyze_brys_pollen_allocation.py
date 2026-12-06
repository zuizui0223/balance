#!/usr/bin/env python3
"""Brys 2019 original field plant-cluster decomposition of legitimate pollen deposition."""
import argparse,collections,json,math,pathlib,io
import numpy as np
from scipy.optimize import minimize
from scipy.stats import t
from openpyxl import load_workbook
from scripts.analyze_keller_transfer import fetch
NAME='Brys_Jacquemyn_JEcol_2019_2.xlsx'
SHA='524cf8e92950d3fb753dabe8d5cee7bf0baef6b2b198eef35395a877d7bbd490'
MD5='f976aab1a636df715ff7fe382732adc0'
HEAD=['Habitat','Individual','Morph','Male inaccuracy','Female inaccuracy','Legitimate pollen deposition','Illegitimate pollen deposition','Total pollen deposition']
def num(x):return isinstance(x,(float,int)) and not isinstance(x,bool) and math.isfinite(x)
def load(b):
    w=load_workbook(io.BytesIO(b),read_only=True,data_only=True);rows=list(w.active.values);w.close()
    if list(rows[5][:8])!=HEAD:raise ValueError('source header mismatch')
    g=collections.defaultdict(list);other=[];invalid=[];mismatch=[];habitat_labels=collections.Counter()
    for i,r in enumerate(rows[6:],7):
        if not any(x is not None for x in r):continue
        h,k,m,ma,fe,leg,ill,tot=r[:8]
        habitat_labels[str(h)]+=1
        # Original table spells the grassland site Grasland; first workbook and article use Grassland.
        if h=='Grasland':h='Grassland'
        if h not in ('Forest','Grassland') or not num(k) or int(k)!=k or m not in ('L','S'):
            other.append({'row':i,'values':list(r[:8])});continue
        if not all(num(x) and x>=0 for x in (ma,fe,leg,ill,tot)):
            invalid.append({'row':i,'values':list(r[:8])});continue
        if abs(leg+ill-tot)>1e-6*max(1.,tot):mismatch.append({'row':i,'values':list(r[:8])})
        g[h,m,int(k)].append({'male':ma,'female':fe,'legit':leg,'illegit':ill,'total':tot,'row':i})
    if mismatch:raise ValueError('source pollen count nonclosure '+str(mismatch[:10]))
    plants=[];ambiguous=[]
    for (h,m,k),a in sorted(g.items()):
        if max(x['female'] for x in a)-min(x['female'] for x in a)>1e-7 or max(x['male'] for x in a)-min(x['male'] for x in a)>1e-7:
            ambiguous.append({'habitat':h,'morph':m,'id':k,'rows':a});continue
        plants.append({'habitat':h,'morph':m,'id':k,'n_stigma_rows':len(a),'female':float(a[0]['female']),'male':float(a[0]['male']),**{f:float(np.mean([r[f] for r in a])) for f in ('legit','illegit','total')}})
    print('BRYS_PARSE '+json.dumps({'n_plants':len(plants),'n_invalid':len(invalid),'n_other':len(other),'n_ambiguous':len(ambiguous),'n_source_groups':len(g),'other':other[:20],'invalid':invalid[:20]},ensure_ascii=False,default=str))
    return plants,{'nonstandard_rows':other,'invalid_numeric_rows':invalid,'ambiguous_plants':ambiguous,'source_habitat_labels':dict(habitat_labels),'n_parsed_stigma_rows':sum(len(a) for a in g.values()),'n_plant_records':len(plants),'n_retained_stigma_rows':sum(r['n_stigma_rows'] for r in plants)}
def fit(a,transform,adjust_male):
    # PPML count mean even when original microscopy estimates or plant means are fractional.
    # The same retained plant outcome vector supplies both models. No pollen-grain independent trials.
    if len(a)<4:raise ValueError('insufficient source plants')
    z=np.asarray([[r['female'],r['male']] for r in a],float);z=np.log1p(z) if transform=='log1p' else z
    z=(z-z.mean(0))/z.std(0,ddof=1)
    X=np.column_stack([np.ones(len(z)),z[:,:2 if adjust_male else 1]])
    N,p=X.shape;Y=np.asarray([[r['total'],r['legit']] for r in a],float)
    if N<=p or np.linalg.matrix_rank(X)<p or np.any(Y.mean(0)<=0):raise ValueError('rank/mean gate')
    params=[];infl=[]
    for j in (0,1):
        y=Y[:,j]
        def fg(b):
            v=X@b
            if np.any(v>700):return float('inf'),np.full(p,float('inf'))
            mu=np.exp(v);return float(np.sum(mu-y*v)),X.T@(mu-y)
        b0=np.r_[math.log(y.mean()),np.zeros(p-1)]
        b=minimize(lambda b:fg(b),b0,jac=True,method='BFGS',options={'gtol':1e-7})
        beta=b.x;mu=np.exp(X@beta)
        if np.max(np.abs(X.T@(mu-y)))>1e-4*max(1.,y.sum()):raise ValueError('PPML optimization score too large')
        bread=np.linalg.inv(X.T@(mu[:,None]*X));infl.append((X*(y-mu)[:,None])@bread);params.append(beta)
    I=np.concatenate(infl,axis=1);cov=I.T@I*N/(N-p);bet=np.concatenate(params);E=np.eye(2*p)
    q=t.ppf(.975,N-p)
    def contrast(v):
        est=float(v@bet);se=math.sqrt(max(0.,float(v@cov@v)))
        return {'estimate':est,'se_HC1':se,'working_t95':[est-q*se,est+q*se],'p_nominal':float(2*t.sf(abs(est/se),N-p)) if se else None}
    out={k:contrast(v) for k,v in [('total',E[1]),('legitimate_count',E[p+1]),('legitimate_fraction',E[p+1]-E[1])]}
    out['allocation_minus_total']=contrast(E[p+1]-2*E[1])
    return {'n_plants':N,'transform':transform,'adjust_male':adjust_male,'female_inaccuracy_effect_per_SD':out,'legitimate_zero_plants':int(np.sum(Y[:,1]==0)),'total_zero_plants':int(np.sum(Y[:,0]==0)),'observed_mean_total':float(Y[:,0].mean()),'observed_legitimate_fraction':float(Y[:,1].sum()/Y[:,0].sum())}
def holm(vals):
    out={};v=0.
    for i,k in enumerate(sorted(vals,key=vals.get)):
        v=max(v,(len(vals)-i)*vals[k]);out[k]=min(1.,v)
    return out
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=False)
    raw=fetch('https://zenodo.org/api/records/4966540/files/'+NAME+'/content',SHA,MD5,30332)
    plants,audit=load(raw);fits={}
    for h in ('Forest','Grassland'):
        for m in ('L','S'):
            aa=[r for r in plants if (r['habitat'],r['morph'])==(h,m)]
            k=h+'/'+m
            fits[k]={name:fit(aa,tr,adj) for name,tr,adj in [('primary','log1p',False),('adjust_male','log1p',True),('raw_scale','raw',False)]}
    # 4 strata x 3 prelisted primary log-mean contrasts. Other scales descriptive.
    ps={(k,q):v['primary']['female_inaccuracy_effect_per_SD'][q]['p_nominal'] for k,v in fits.items() for q in ('total','legitimate_count','legitimate_fraction')}
    for (k,q),p in holm(ps).items():fits[k]['primary']['female_inaccuracy_effect_per_SD'][q]['p_Holm_12']=p
    d={'doi':'10.1111/1365-2745.13258','source_sha256':SHA,'audit':audit,'fits':fits,'scope':'Original P. veris pollen sheet, no cross-workbook merge (reported inaccuracy values differ for overlapping IDs). Equal plant means within habitat/morph, repeated stigma rows averaged within source plant. Source pollen counts estimated by microscopy; no grain-level binomial independence. Same two working PPML log-mean fits with stacked plant sandwich; log legitimate fraction = log(mean legit)-log(mean total) of fitted means, not average plant probability or causal mediation. Primary female inaccuracy log1p scaled within habitat/morph, two sensitivity specifications. Traits observational, two habitats are two populations, not independent habitat replicates. No seed data in this sheet; no fit of seed outcome. Post-open exploratory nominal and Holm results; no V4/structural promotion.'}
    (a.out/'RESULT.json').write_text(json.dumps(d,indent=2,ensure_ascii=False,allow_nan=False)+'\n');print('BRYS_ALLOCATION '+json.dumps(d,ensure_ascii=False,allow_nan=False))
if __name__=='__main__':main()
