#!/usr/bin/env python3
"""Same-line-pair reciprocal comparison of seed-number and visual seed-viability budgets."""
from __future__ import annotations
import argparse,collections,io,json,math,pathlib
import numpy as np
from openpyxl import load_workbook
from scripts.analyze_keller_transfer import fetch
SHA='a3a3a8e545f16739f65aa9f26dcc76c9263312f385010201c4605edce96a3de8'
MD5='6f3818cd8cf5f0697927470d63bc469b'
URL='https://zenodo.org/api/records/4086560/files/tilingiiCH1_rawdata.xlsx/content'
SP=('C','M','T')
B=20000
def num(v):
    if v is None or isinstance(v,str) and v.strip().lower() in ('','na','n/a','nan','-'):return None
    if isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v) and v>=0 and int(v)==v:return int(v)
    raise ValueError('unrecognized count '+str(v))
def group(a,k):
    d=collections.defaultdict(list)
    for r in a:d[k(r)].append(r)
    return dict(d)
def load(b):
    w=load_workbook(io.BytesIO(b),read_only=True,data_only=True)
    rows=list(w['F0_postzygotic_barriers'].values);w.close()
    H=['mat_line','pat_line','species_cross','mat_species','pat_species','date_collected','Notes','morphological_viable_seed','morphological_inviable_seed','total_seed','total_planted','total_germinated']
    if list(rows[0][:12])!=H:raise ValueError('source header mismatch')
    out=[];other=[];closure=[];planting=[];spmap=collections.defaultdict(set)
    for i,r in enumerate(rows[1:],2):
        if all(v is None for v in r):continue
        a,b,c,s,t,date,note,v,iv,n,p,g=r[:12]
        if not isinstance(a,str) or not isinstance(b,str) or s not in SP or t not in SP or c!=s+'x'+t:
            other.append({'row':i,'cells':[str(v) for v in r]});continue
        a,b=a.strip(),b.strip();spmap[a].add(s);spmap[b].add(t)
        v,iv,n,p,g=map(num,(v,iv,n,p,g))
        if None not in (v,iv,n) and v+iv!=n:closure.append({'row':i,'viable':v,'inviable':iv,'total':n})
        if p is not None and n is not None and p>n:planting.append({'row':i,'planted':p,'total':n})
        if g is not None and (p is None or g>p):raise ValueError('invalid germination denominator '+str(i))
        out.append({'row':i,'mat':a,'pat':b,'s':s,'t':t,'cross':c,'total':n,'viable':v,'inviable':iv,'planted':p,'germinated':g,'note':str(note) if note is not None else None})
    if any(len(v)!=1 for v in spmap.values()):raise ValueError('line assigned to multiple species')
    return out,{'nonstandard_rows':other,'count_nonclosure':closure,'planted_exceeds_count':planting,'source_rows':len(rows)-1,'line_species':{k:next(iter(v)) for k,v in spmap.items()}}
def log_ratio(a,b):
    if a<=0 or b<=0:return None
    return math.log(a/b)
def sign(a,b):
    return int(a>b)-int(a<b)
def budget(x,y):
    # x/y = mean total, mean viable. Ratio of mean yields, not mean individual fraction.
    n,v=x;N,V=y
    t=log_ratio(n,N);z=log_ratio(v,V)
    c=log_ratio(v/n,V/N) if min(n,N)>0 else None
    return {'total_seed_ratio':n/N if N>0 else None,'viable_seed_ratio':v/V if V>0 else None,'viable_fraction_ratio':(v/n)/(V/N) if min(n,N,V)>0 else None,
      'log_total':t,'log_fraction':c,'log_viable':z,'total_sign':sign(n,N),'viable_sign':sign(v,V),'fraction_sign':sign(v*N,V*n) if min(n,N)>0 else None}
def finite_summary(vals):
    x=np.asarray([v for v in vals if v is not None and np.isfinite(v)],float)
    return {'valid':len(x),'percentile95':np.quantile(x,[.025,.975]).tolist() if len(x) else None}
def reciprocal(rows,a,b):
    g=group([r for r in rows if (r['s'],r['t']) in ((a,b),(b,a))],lambda r:(r['mat'],r['pat']))
    pairs=[];unmatched=[]
    for (l,r),x in sorted(g.items()):
        if x[0]['s']!=a:continue
        y=g.get((r,l))
        if not y:unmatched.append([l,r]);continue
        u=np.array([[v['total'],v['viable']] for v in x],float).mean(0)
        v=np.array([[v['total'],v['viable']] for v in y],float).mean(0)
        pairs.append({'A_line':l,'B_line':r,'n_A':len(x),'n_B':len(y),'A_mean':u.tolist(),'B_mean':v.tolist(),**budget(u,v)})
    for (l,r),x in sorted(g.items()):
        if x[0]['s']==b and (r,l) not in g:unmatched.append([l,r])
    if not pairs:return {'status':'NO_RECIPROCAL_LINE_KEYS','unmatched':unmatched}
    x=np.asarray([r['A_mean'] for r in pairs]);y=np.asarray([r['B_mean'] for r in pairs])
    primary=budget(x.mean(0),y.mean(0))
    rng=np.random.default_rng(20261211)
    idx=rng.integers(len(x),size=(B,len(x)))
    draws=[budget(u,v) for u,v in zip(x[idx].mean(1),y[idx].mean(1))]
    # Shared parental lines make these conditional pair-bootstrap intervals non-independent.
    loo=[]
    for line in sorted({r[k] for r in pairs for k in ('A_line','B_line')}):
        z=np.array([line not in (r['A_line'],r['B_line']) for r in pairs])
        if z.any():loo.append({'removed':line,'n_pairs':int(z.sum()),**budget(x[z].mean(0),y[z].mean(0))})
    return {'n_matched_line_pairs':len(pairs),'n_unmatched_ordered_keys':len(unmatched),'unmatched':unmatched,'A_equal_line_pair_mean':x.mean(0).tolist(),'B_equal_line_pair_mean':y.mean(0).tolist(),'aggregate':primary,
       'pair_profiles':{'reversal':sum(r['total_sign']*r['viable_sign']<0 for r in pairs),'opposing_stage_components':sum(r['fraction_sign'] is not None and r['total_sign']*r['fraction_sign']<0 for r in pairs),'tied_total_or_viable':sum(r['total_sign']==0 or r['viable_sign']==0 for r in pairs),'zero_mean_viable_either_direction':sum(min(r['A_mean'][1],r['B_mean'][1])==0 for r in pairs)},
       'conditional_pair_bootstrap':{k:finite_summary([r[k] for r in draws]) for k in ('log_total','log_fraction','log_viable')},'bootstrap_reversal_fraction':sum(r['total_sign']*r['viable_sign']<0 for r in draws)/B,
       'leave_one_parent_line':loo,'pairs':pairs}
def germination_subset(rows,a,b):
    # Same fruit with measured planted and germinated counts. No multiplication across cohorts.
    z=[r for r in rows if r['planted'] is not None and r['planted']>0 and r['germinated'] is not None and (r['s'],r['t']) in ((a,b),(b,a))]
    g=group(z,lambda r:(r['mat'],r['pat']));res=[]
    for (l,r),v in sorted(g.items()):
        if v[0]['s']!=a or (r,l) not in g:continue
        w=g[r,l]
        means=lambda q:[float(np.mean([t['total'] for t in q])),float(sum(t['germinated'] for t in q)/sum(t['planted'] for t in q))]
        x,y=means(v),means(w)
        res.append({'A_line':l,'B_line':r,'n_A':len(v),'n_B':len(w),'A_total_and_sample_germination':x,'B_total_and_sample_germination':y,'total_sign':sign(x[0],y[0]),'germination_sign':sign(x[1],y[1]),'expected_yield_sign_under_representative_sowing':sign(x[0]*x[1],y[0]*y[1])})
    return {'n_matched_line_pairs':len(res),'n_opposing_total_germination':sum(r['total_sign']*r['germination_sign']<0 for r in res),'n_expected_yield_reversals':sum(r['total_sign']*r['expected_yield_sign_under_representative_sowing']<0 for r in res),'pairs':res,'scope':'Germination conditional on planted seeds, separate observed fruit subset. Product with total seed mean is hypothetical representative-sowing index, not observed seedling output or confirmed sample representativeness.'}
def run(rows,audit):
    clean=[r for r in rows if all(r[k] is not None for k in ('total','viable','inviable')) and r['total']==r['viable']+r['inviable']]
    if not clean:raise ValueError('no closed visual records')
    pairs={a+'x'+b:{'visual':reciprocal(clean,a,b),'germination':germination_subset([r for r in rows if r['total'] is not None],a,b)} for i,a in enumerate(SP) for b in SP[i+1:]}
    by={k:{'n_rows':len(v),'n_total_observed':sum(r['total'] is not None for r in v),'n_visual_closed':sum(all(r[f] is not None for f in ('total','viable','inviable')) and r['total']==r['viable']+r['inviable'] for r in v),'n_germination':sum(r['planted'] is not None and r['germinated'] is not None for r in v),'n_line_pairs':len({(r['mat'],r['pat']) for r in v})} for k,v in sorted(group(rows,lambda r:r['cross']).items())}
    return {'source_sha256':SHA,'n_cross_rows':len(rows),'n_visual_closed':len(clean),'audit':audit,'by_cross':by,'reciprocal_species_pairs':pairs,
     'scope':'Sandstedt et al. original F0 workbook fruit rows, not all attempted pollinations. Exact matched parental line pairs; visual total/viable/inviable count closure required. Equal fruit within directional line pair, equal line pair within species pair. Repeated parents mean line pairs are dependent; pair bootstrap is conditional descriptive not independent inference, leave-parent-out retained. Zero viable means retained for sign profiles, no pseudocounts, finite log intervals only. Visual seed appearance not germination; germination subset distinct. Absolute reciprocal contrasts not standardized RI, do not pool as independent taxa pairs. Previously published barriers not new discovery; stage profile and reversal diagnostic are the new reanalysis.'}
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args()
    d=run(*load(fetch(URL,SHA,MD5,99483)));a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(d,ensure_ascii=False,indent=2,allow_nan=False)+'\n');print('MIMULUS_RECIPROCAL '+json.dumps(d,ensure_ascii=False,allow_nan=False))
if __name__=='__main__':main()
