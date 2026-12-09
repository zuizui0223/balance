#!/usr/bin/env python3
"""Does pollen identity improve held-date prediction of observed seed fraction?"""
from __future__ import annotations
import argparse,collections,io,json,math,pathlib
import numpy as np
from scipy.optimize import minimize
from scipy.special import expit,xlogy
from openpyxl import load_workbook
from scripts.analyze_keller_transfer import fetch
SHA='83790bb7d63222e3e21c0ceed5d729cacf63a2df843e5807836d8e5c853447aa'
MD5='8227194e7cb349de6bd3a01a11ef5a83'
SRC='https://zenodo.org/api/records/4915289/files/FIGO_2019_Data_20210523.xlsx/content'
MODELS=('date_only','total','conspecific','total_plus_fraction','separate','separate_interaction')
def num(v):
    if isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v):return float(v)
    if v is None or isinstance(v,str) and v.strip().lower() in ('','na','nan','n/a'):return None
    raise ValueError('invalid numeric value '+str(v))
def read(b):
    w=load_workbook(io.BytesIO(b),read_only=True,data_only=True)
    meta=[[x if x is None or isinstance(x,(str,int,float,bool)) else str(x) for x in r] for r in w['Metadata'].values]
    rows=list(w['Data'].values);w.close();h=list(rows[0])
    req=('Sample.number','Julian.day','CP.Count','HP.Count','Pollen.weight','Seed.count','Small.seed','Ovule','Seed.set','Seed.weights','Comments')
    if not set(req)<=set(h):raise ValueError('header mismatch')
    result=[];ids=set();audit={'pollen_total_discrepancies':[],'seed_fraction_discrepancies':[],'seed_weight_denominator_discrepancies':[],'missing_outcome_rows':[]}
    for i,row in enumerate(rows[1:],2):
        if not any(x is not None for x in row):continue
        r=dict(zip(h,row));id=num(r['Sample.number']);day=num(r['Julian.day']);c=num(r['CP.Count']);hp=num(r['HP.Count']);pt=num(r['Pollen.weight'])
        if id is None or int(id)!=id or id in ids or day is None or int(day)!=day or c is None or hp is None or c<0 or hp<0 or c+hp<=0:raise ValueError('bad sample or pollen counts')
        ids.add(id)
        if pt is None or abs(c+hp-pt)>1e-6:audit['pollen_total_discrepancies'].append({'id':int(id),'CP_plus_HP':c+hp,'recorded_pollen_weight':pt})
        y=num(r['Seed.set']);seed=num(r['Seed.count']);small=num(r['Small.seed']);ovule=num(r['Ovule']);weight=num(r['Seed.weights'])
        n=None
        if y is None:
            audit['missing_outcome_rows'].append({'id':int(id),'seed':seed,'small_seed':small,'ovule':ovule,'weight':weight,'comment':r['Comments']})
        else:
            if not 0<=y<=1 or any(x is None or x<0 for x in (seed,small,ovule)):raise ValueError('invalid observed seed set')
            n=seed+small+ovule
            if n<=0:raise ValueError('zero ovule denominator')
            if abs(y-seed/n)>1e-7:audit['seed_fraction_discrepancies'].append({'id':int(id),'recorded':y,'computed':seed/n})
            if weight is None or abs(weight-n)>1e-7:audit['seed_weight_denominator_discrepancies'].append({'id':int(id),'weight':weight,'computed':n})
        result.append({'id':int(id),'day':int(day),'CP':c,'HP':hp,'total':c+hp,'CP_fraction':c/(c+hp),'y':y,'seed':seed,'small_seed':small,'ovule':ovule,'n':n})
    if len(result)!=122:raise ValueError('source flower count mismatch')
    if audit['seed_fraction_discrepancies']:raise ValueError('seed outcome denominator mismatch '+str(audit['seed_fraction_discrepancies'][:5]))
    return result,audit,meta
def features(rows,scale):
    x=np.array([[r['day'],r['CP'],r['HP'],r['total'],r['CP_fraction']] for r in rows],float)
    if scale=='log1p':x[:,1:4]=np.log1p(x[:,1:4])
    return x
def design(x,model):
    d,c,h,t,f=x.T
    cols={'date_only':[d],'total':[d,t],'conspecific':[d,c],'total_plus_fraction':[d,t,f],'separate':[d,c,h],'separate_interaction':[d,c,h,c*h]}[model]
    return np.column_stack([np.ones(len(x)),*cols])
def fit(X,y):
    # Equal flower weights, fractional-logistic mean model. Tiny fixed ridge for numerical conditioning.
    lam=1e-6
    def fn(b):
        z=X@b
        return float(np.mean(np.logaddexp(0,z)-y*z)+lam*np.dot(b[1:],b[1:])), X.T@(expit(z)-y)/len(y)+2*lam*np.r_[0,b[1:]]
    b=minimize(fn,np.zeros(X.shape[1]),jac=True,method='BFGS',options={'gtol':1e-9,'maxiter':1000})
    if np.max(np.abs(fn(b.x)[1]))>1e-6 or not np.all(np.isfinite(b.x)):raise ValueError('fit failed '+str(b.message))
    return b.x
def losses(y,p):
    return {'MSE':(y-p)**2,'MAE':np.abs(y-p),'fractional_logloss':-xlogy(y,p)-xlogy(1-y,1-p)}
def cv(rows,scale,scheme):
    # Whole dates or contiguous sets of dates held out. Every transform uses training observations only.
    days=sorted({r['day'] for r in rows});x=features(rows,scale)
    y=np.array([r['y'] if r['y'] is not None else np.nan for r in rows])
    dd=np.array([r['day'] for r in rows]);obs=np.isfinite(y);pred=np.full((len(rows),len(MODELS)),np.nan);folds=[]
    blocks=[[d] for d in days] if scheme=='date' else [list(q) for q in np.array_split(days,5)]
    for ds in blocks:
        te=np.isin(dd,ds);tr=~te&obs
        if tr.sum()<12:raise ValueError('small training fold')
        mu=x[tr].mean(0);sd=x[tr].std(0);sd[sd==0]=1
        a=(x-mu)/sd
        for j,m in enumerate(MODELS):
            X=design(a,m)
            pred[te,j]=np.clip(expit(X[te]@fit(X[tr],y[tr])),1e-9,1-1e-9)
        folds.append({'days':[int(v) for v in ds],'n_train':int(tr.sum()),'n_test_observed':int((te&obs).sum()),'n_test_missing':int((te&~obs).sum())})
    if np.isnan(pred).any():raise ValueError('missing predictions')
    scores={};date_scores={}
    for j,m in enumerate(MODELS):
        ll=losses(y[obs],pred[obs,j]);scores[m]={k:float(v.mean()) for k,v in ll.items()};scores[m]['RMSE']=math.sqrt(scores[m]['MSE'])
        date_scores[m]={str(d):{k:float(v.mean()) for k,v in losses(y[obs&(dd==d)],pred[obs&(dd==d),j]).items()} for d in days if (obs&(dd==d)).any()}
        scores[m]['equal_date_MSE']=float(np.mean([v['MSE'] for v in date_scores[m].values()]))
    # Fixed held-out predictions for 122 flowers; unknown outcomes only constrained to [0,1].
    # MSE difference between baseline and candidate is affine in outcome, so extrema at 0 or 1.
    diffs={}
    base=pred[:,MODELS.index('total')]
    for j,m in enumerate(MODELS):
        p=pred[:,j];known=(y[obs]-base[obs])**2-(y[obs]-p[obs])**2
        d0=base[~obs]**2-p[~obs]**2;d1=(1-base[~obs])**2-(1-p[~obs])**2
        by={str(d):float(date_scores['total'][str(d)]['MSE']-date_scores[m][str(d)]['MSE']) for d in days if str(d) in date_scores[m]}
        diffs[m]={'observed_MSE_gain_vs_total':float(known.mean()),'observed_relative_MSE_gain':float(known.mean()/scores['total']['MSE']),
            'fixed_prediction_all_122_gain_bounds':[(known.sum()+np.minimum(d0,d1).sum())/len(y),(known.sum()+np.maximum(d0,d1).sum())/len(y)],
            'n_dates_better':sum(v>0 for v in by.values()),'n_dates_worse':sum(v<0 for v in by.values()),'date_gains':by}
    return {'scale':scale,'scheme':scheme,'folds':folds,'scores':scores,'gain_vs_total':diffs,'predictions':[{'id':r['id'],'day':r['day'],'observed_seed_fraction':r['y'],'predictions':{m:float(pred[i,j]) for j,m in enumerate(MODELS)}} for i,r in enumerate(rows)]}
def run(rows,audit,metadata):
    a=[r for r in rows if r['y'] is not None];b=[r for r in rows if r['y'] is None]
    groups={k:{'n':len(q),'means':{j:float(np.mean([r[j] for r in q])) for j in ('day','CP','HP','total','CP_fraction')}} for k,q in [('observed_fruit',a),('missing_fruit',b)]}
    variants={s+'_'+q:cv(rows,s,q) for s in ('log1p','raw') for q in ('date','contiguous5')}
    return {'source_sha256':SHA,'n_flowers':len(rows),'n_observed_seed_fraction':len(a),'n_missing_seed_fraction':len(b),'n_dates':len({r['day'] for r in rows}),'n_observed_dates':len({r['day'] for r in a}),
        'seed_fraction_observed_mean':float(np.mean([r['y'] for r in a])),'seed_fraction_observed_sd':float(np.std([r['y'] for r in a],ddof=1)),
        'source_audit':audit,'metadata':metadata,'missingness_groups':groups,'variants':variants,
        'scope':'Smith et al. 2021 O. fruticosa, one filmed flower per focal plant, same flower pollen and recovered fruit. CP/HP are conspecific/heterospecific identity, not measured compatible fertilization. Primary prelisted post-open prediction test uses log1p counts, leave-date-out, equal flower MSE; other scales and contiguous 5-fold dates sensitivity. All models include phenology and train-fold standardization, fixed small ridge, equal flower weights. Seed fraction is recorded mature seed/(mature+small+unfertilized ovules), not independent ovule trials. Use sum CP+HP rather than discrepant archived total. Missing fruit fates unknown: do not impute as zero. Bounds on fixed held-out prediction error difference across all 122 hypothetical fractions in [0,1], not retrained full cohort or biologically defined fractions for destroyed fruits. Date folds share training data and one site/year; no inference of geographic transportability, causal pollen competition, or external prospective validation. Original authors already tested CP×HP association; novel target is comparative held-out prediction, not re-discovery.'}
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',required=True,type=pathlib.Path);a=p.parse_args()
    d=run(*read(fetch(SRC,SHA,MD5,27351)));a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(d,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
    z={**d,'variants':{k:{q:v for q,v in s.items() if q!='predictions'} for k,s in d['variants'].items()}}
    print('OENOTHERA_PREDICTION '+json.dumps(z,ensure_ascii=False,allow_nan=False))
if __name__=='__main__':main()
