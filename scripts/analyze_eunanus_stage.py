#!/usr/bin/env python3
"""Zero-inclusive seed production budgets for Eunanus parental crosses."""
import argparse,itertools,json,math,pathlib,statistics
import numpy as np
from scripts.ri_stage_common import get,group,num,contrast,sgn,lnratio
SHA='be8634851cbb029a77b807113fc83591c326fcfa01537b71751563d8279814fd'
SP=('B','F','J','S')
def read():
    rows=get(12608905,'Crosses_seed_counts.csv',SHA,32068)
    a=[];hold=[];bad=[];labels={}
    for i,r in enumerate(rows,2):
        t=r['Cross_type'];z=t.split('x')
        if len(z)!=2:raise ValueError('unknown cross type '+t)
        s,p=z
        for x,j in [(s,'Mat_Species'),(p,'Pat_Species')]:
            labels.setdefault(x,set()).add(r[j])
        n,v,u=(num(r[j]) for j in ('Total_seeds','Good_seeds','Shriveled_seeds'))
        if None in (n,v,u) or n!=v+u:bad.append({'row':i,'record':r});continue
        if s not in SP or p not in SP:hold.append({'row':i,'cross':t});continue
        a.append({'row':i,'s':s,'p':p,'mat':r['Maternal'],'pat':r['Paternal'],'batch':r['Batch'],'n':n,'good':v})
    if len(rows)!=477:raise ValueError('source row count')
    return a,{'n_source_rows':len(rows),'nonclosing_or_missing':bad,'non_parental_rows':hold,'source_species_labels':{k:sorted(v) for k,v in labels.items()}}
def meanvec(q):
    return np.mean([[r['n']>0,r['n'],r['good']] for r in q],axis=0)
def direction(u,v):
    # nested ratio-of-means outcomes, all attempted pollinations including zero seeds.
    n,N=u[1],v[1];g,G=u[2],v[2]
    if min(v)<=0:raise ValueError('zero within baseline')
    # no conditional viability estimand if no seeds at all; do not equate undefined to zero.
    return {'mean_inter':u.tolist(),'mean_intra':v.tolist(),'crossing_success_HC':float(u[0]/v[0]),
      'total_seeds_HC':float(n/N),'good_seeds_HC':float(g/G),
      'conditional_good_fraction_HC':float((g/n)/(G/N)) if n>0 else None,
      'seed_count_per_success_HC':float((n/u[0])/(N/v[0])) if u[0]>0 else None}
def profiles(rows,matched):
    g=group(rows,lambda r:(r['s'],r['p']))
    out={};rec=[]
    for (s,t),q in sorted(g.items()):
        if s==t:continue
        ref=g[s,s]
        # Same batch, same maternal plant primary. Equal mother-batch unit weights.
        if matched:
            p=group(q,lambda r:(r['batch'],r['mat']));b=group(ref,lambda r:(r['batch'],r['mat']));ids=sorted(p.keys()&b.keys())
            if not ids:
                out[s+'x'+t]={'hold':'no same mother-batch controls','n_paired_mother_batches':0};continue
            u=np.mean([meanvec(p[k]) for k in ids],axis=0);v=np.mean([meanvec(b[k]) for k in ids],axis=0)
            n=len(ids)
        else:u,v=meanvec(q),meanvec(ref);n=None
        if min(v)<=0:out[s+'x'+t]={'hold':'zero observed baseline','n_paired_mother_batches':n};continue
        out[s+'x'+t]={**direction(u,v),'n_paired_mother_batches':n,'n_source_hybrid_rows':len(q),'n_source_control_rows':len(ref)}
    for A,B in itertools.combinations(SP,2):
        a,b=out.get(A+'x'+B,{}),out.get(B+'x'+A,{})
        if 'good_seeds_HC' not in a or 'good_seeds_HC' not in b:
            rec.append({'A':A,'B':B,'hold':'missing matched directional arm'});continue
        z={'A':A,'B':B,'total_seed_sign':sgn(a['total_seeds_HC'],b['total_seeds_HC']),'good_seed_sign':sgn(a['good_seeds_HC'],b['good_seeds_HC']),
          'crossing_success_sign':sgn(a['crossing_success_HC'],b['crossing_success_HC']),
          'log_total_contrast':lnratio(a['total_seeds_HC'],b['total_seeds_HC']),'log_good_contrast':lnratio(a['good_seeds_HC'],b['good_seeds_HC']),
          'both_cumulative_zero':a['good_seeds_HC']==b['good_seeds_HC']==0}
        z['total_to_good_reversal']=z['total_seed_sign']*z['good_seed_sign']<0
        if a['conditional_good_fraction_HC'] is None or b['conditional_good_fraction_HC'] is None:z['conditional_profile_hold']='zero seed production direction'
        else:z.update(contrast((a['total_seeds_HC'],a['conditional_good_fraction_HC']),(b['total_seeds_HC'],b['conditional_good_fraction_HC'])))
        rec.append(z)
    return {'directional':out,'reciprocal_pairs':rec,'n_profiles':sum('hold' not in x for x in rec),
      'n_strict_reversal':sum(x.get('total_to_good_reversal',False) for x in rec),'n_opposing_components':sum(x.get('opposing_components',False) for x in rec),
      'n_both_cumulative_zero':sum(x.get('both_cumulative_zero',False) for x in rec)}
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args();rows,audit=read()
    d={'source_sha256':SHA,'audit':audit,'n_parental_rows':len(rows),
      'raw_counts':{s+'x'+p:{'n':len(q),'n_mothers':len({r['mat'] for r in q}),'n_fathers':len({r['pat'] for r in q}),'seed_success':sum(r['n']>0 for r in q),'total_seeds':sum(r['n'] for r in q),'good_seeds':sum(r['good'] for r in q)} for (s,p),q in sorted(group(rows,lambda r:(r['s'],r['p'])).items())},
      'all_attempted_crosses':profiles(rows,False),'same_mother_batch':profiles(rows,True),
      'scope':'Farnitano & Sweigart 2023 Eunanus, original crossing data. All observed zero-seed pollinations included, visual good seeds not proven germination. Exclude F1 hybrid-parent rows from parental cross comparison. Aggregate all attempts and same mother+batch within-species reference sensitivity, equal maternal-batch means. If no seeds produced conditional viable fraction undefined, do not set to zero. No pseudocount, no sampling significance, shared taxa and parental plants. Distinguish absolute yield asymmetry from relative H/C; cumulative relative yield exact for same cohort, not population gene flow. Previously established inviability/asymmetry not new discovery.'}
    a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(d,indent=2,allow_nan=False)+'\n');print('EUNANUS_STAGE '+json.dumps(d,allow_nan=False))
if __name__=='__main__':main()
