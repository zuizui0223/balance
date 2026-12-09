#!/usr/bin/env python3
"""Separate donor-recipient association from morph bias; audit observed postcapture stages."""
from __future__ import annotations
import argparse,collections,csv,json,math,pathlib,statistics
import numpy as np
from scripts.analyze_costa_macro import SOURCE,FAMILY
from scripts.analyze_costa_original import load as costa_load,MORPHS,numeric
from scripts.analyze_brys_pollen_allocation import load as brys_load,NAME,SHA,MD5
from scripts.analyze_keller_transfer import fetch

ROOT=pathlib.Path(__file__).resolve().parents[1]
KELLER=ROOT/'results/buckwheat_allocation/KELLER_TRANSFER_VERIFIED_20261206.json'
B=20000
def mean(x):return statistics.mean(x)
def group(rows,key):
    out=collections.defaultdict(list)
    for r in rows:out[r[key]].append(r)
    return dict(out)
def coords(ca,ia,cb,ib):
    if min(ca,ia,cb,ib)<=0:raise ValueError('zero cell; no continuity correction')
    a=math.log(ca/ia);b=math.log(cb/ib)
    return {'D':a+b,'asymmetry_B_minus_A':b-a,'A_log_odds':a,'B_log_odds':b}
def threshold(d):return max(0.,1-math.exp(d/2)) if d<0 else 0.
def classify(rows):
    return {'n':len(rows),'D_positive':sum(r['D']>0 for r in rows),'D_negative':sum(r['D']<0 for r in rows),
      'asymmetry_positive':sum(r['asymmetry_B_minus_A']>0 for r in rows),
      'asymmetry_positive_D_negative':sum(r['D']<0 and r['asymmetry_B_minus_A']>0 for r in rows),
      'mean_D':mean(r['D'] for r in rows),'mean_asymmetry':mean(r['asymmetry_B_minus_A'] for r in rows)}
def macro():
    with SOURCE.open() as f:raw=list(csv.DictReader(f,delimiter='|'))
    rows=[]
    for r in raw:
        ca,ia,cb,ib=(float(r[k]) for k in ('compatible_L','incompatible_L','compatible_S','incompatible_S'))
        ta,tb=float(r['total_L']),float(r['total_S'])
        q=coords(ca,ia,cb,ib);s=math.log(float(r['morph_freq_L'])*float(r['pollen_production_L'])/(float(r['morph_freq_S'])*float(r['pollen_production_S'])))
        gen=r['species'].split()[0]
        rows.append({'species':r['species'],'genus':gen,'family':FAMILY[gen],'population':r['population'],**q,
           'D_derived_incompatible':coords(ca,ta-ca,cb,tb-cb)['D'],'supply_null_logratio_A_over_B':s,
           'supply_adjusted_asymmetry':q['asymmetry_B_minus_A']-2*s,'equal_incompatible_removal_to_D_zero':threshold(q['D']),
           'printed_rounding_positive_D':bool(min(ca,cb)>.05 and (ca-.05)*(cb-.05)>(ia+.05)*(ib+.05)),
           'printed_rounding_negative_D':bool(min(ia,ib)>.05 and (ca+.05)*(cb+.05)<(ia-.05)*(ib-.05))})
    assert len(rows)==55 and len(group(rows,'species'))==26
    def collapse(rows,key):
        return [{key:k,**{x:mean(r[x] for r in v) for x in ('D','asymmetry_B_minus_A','supply_adjusted_asymmetry')},'genus':v[0]['genus'],'family':v[0]['family']} for k,v in group(rows,key).items()]
    sp=collapse(rows,'species');gen=collapse(sp,'genus');fam=collapse(sp,'family')
    loo=[{'family_removed':f,**classify([r for r in sp if r['family']!=f])} for f in sorted({r['family'] for r in sp})]
    return {'population':classify(rows),'species':classify(sp),'genus':classify(gen),'family':classify(fam),'leave_family_out':loo,
      'supply_adjusted_asymmetry_positive_population':sum(r['supply_adjusted_asymmetry']>0 for r in rows),
      'supply_adjusted_asymmetry_positive_species':sum(r['supply_adjusted_asymmetry']>0 for r in sp),
      'negative_D_equal_self_removal_median':statistics.median(r['equal_incompatible_removal_to_D_zero'] for r in rows if r['D']<0),
      'removal_scenarios':{str(s):sum(r['D']-2*math.log1p(-s)>0 for r in rows) for s in (0,.25,.5,.75,.9)},
      'rounding_robust_D_positive':sum(r['printed_rounding_positive_D'] for r in rows),'rounding_robust_D_negative':sum(r['printed_rounding_negative_D'] for r in rows),
      'derived_incompatible_sign_disagreement':sum(r['D']*r['D_derived_incompatible']<0 for r in rows),
      'records':rows,'species_records':sp,
      'scope':'Transcribed published rounded means; prior thesis established asymmetric pollen capture. D is log cross-product of complementary vs same-morph captures, not measured cross-paternity. Under multiplicative common donor availability and recipient exposure, both margins cancel; additional local self-pollen, unequal donor routes, pollen retention, timing and measurement can violate that model. Equal removal of the same fraction of incompatible grains from each morph is a hypothetical contamination sensitivity, not a self-pollen estimate. Family averaging and leave-out are descriptive, not independent study or phylogenetic inference. No sampling variances for most entries.'}
def fit_two(a,b,rng):
    x,y=np.asarray(a,float),np.asarray(b,float)
    if min(len(x),len(y))<2:raise ValueError('too few units')
    if x.shape[1]!=2 or y.shape[1]!=2 or min(x.min(),y.min())<0:raise ValueError('invalid counts')
    u,v=x.mean(0),y.mean(0);q=coords(*u,*v)
    z=x[rng.integers(len(x),size=(B,len(x)))].mean(1);w=y[rng.integers(len(y),size=(B,len(y)))].mean(1)
    ok=np.all(z>0,axis=1)&np.all(w>0,axis=1)
    l=np.log(z[ok,0]/z[ok,1]);r=np.log(w[ok,0]/w[ok,1]);d=l+r;k=r-l
    if not len(d):raise ValueError('no finite draws')
    return {**q,'n_A':len(x),'n_B':len(y),'mean_A':u.tolist(),'mean_B':v.tolist(),
      'valid_bootstrap_draws':int(ok.sum()),'bootstrap95_D':np.quantile(d,[.025,.975]).tolist(),
      'bootstrap95_asymmetry':np.quantile(k,[.025,.975]).tolist(),
      'equal_incompatible_removal_to_D_zero':threshold(q['D'])}
def fit_groups(groups):
    rng=np.random.default_rng(20261209);return {key:fit_two(*v,rng) for key,v in sorted(groups.items())}
def keller():
    d=json.loads(KELLER.read_text());g=collections.defaultdict(lambda:[[],[]])
    for r in d['A']['run_records']:
        g[r['species']][('L-Morph','S-Morph').index(r['morph'])].append([sum(r['reciprocal']),sum(r['nonreciprocal'])])
    if sum(len(v[0])+len(v[1]) for v in g.values())!=41:raise ValueError('run count')
    return fit_groups(g)
def costa_field():
    w=costa_load('Pollen loads.xlsx');g=collections.defaultdict(lambda:[[],[]]);ids=set()
    for s in w:
        rows=list(s.values)
        if list(rows[4][:5])!=['Population','Plant ID','Floral morph','Compatible pollen','Incompatible pollen']:raise ValueError('header')
        for row in rows[5:]:
            p,k,m,c,i=row[:5]
            if all(v is None for v in row[:5]):continue
            if not isinstance(p,str) or not numeric(k) or m not in MORPHS or not all(numeric(v) and v>=0 and int(v)==v for v in (c,i)):raise ValueError('source row')
            key=(s.title,p,k)
            if key in ids:raise ValueError('duplicate plant')
            ids.add(key);g[s.title+'/'+p][MORPHS.index(m)].append([c,i])
    w.close()
    if len(ids)!=732 or len(g)!=11:raise ValueError('count mismatch')
    return fit_groups(g)
def brys_field():
    url='https://zenodo.org/api/records/4966540/files/'+NAME+'/content'
    plants,audit=brys_load(fetch(url,SHA,MD5,30332))
    if len(plants)!=318 or audit['n_retained_stigma_rows']!=356:raise ValueError('source plant count')
    g=collections.defaultdict(lambda:[[],[]])
    for r in plants:g[r['habitat']][('L','S').index(r['morph'])].append([r['legit'],r['illegit']])
    return fit_groups(g)
# Published rounded cell means from Costa thesis Appendix 4.7 (PDF p.145 / printed p.115).
# A=block1, B=block2 mapping audited against retention means; tubes not assumed reconciled.
TABLE={
('A','A/cob','1h','Legitimate'):[9.88,9.13,2.13],
('A','A/cob','3h','Legitimate'):[11.75,11.5,3.38],
('A','B/papillate','1h','Legitimate'):[8.38,8.25,2.50],
('A','B/papillate','3h','Legitimate'):[10.00,9.50,3.63],
('A','A/cob','1h','Mixed'):[5.88,5.86,2.75],
('A','A/cob','3h','Mixed'):[7.38,7.25,3.25],
('A','B/papillate','1h','Mixed'):[8.25,8.13,3.88],
('A','B/papillate','3h','Mixed'):[6.13,5.88,3.00],
('B','A/cob','1h','Legitimate'):[9.25,9.13,3.38],
('B','A/cob','3h','Legitimate'):[9.88,9.50,3.75],
('B','B/papillate','1h','Legitimate'):[10.00,10.00,4.13],
('B','B/papillate','3h','Legitimate'):[8.88,8.63,4.25],
('B','A/cob','1h','Mixed'):[8.88,7.88,2.88],
('B','A/cob','3h','Mixed'):[7.13,6.88,2.50],
('B','B/papillate','1h','Mixed'):[5.25,5.25,3.63],
('B','B/papillate','3h','Mixed'):[4.88,4.88,2.50]}
END=('adherent','germinated','upper_style_tubes')
def hand():
    w=costa_load('Hand pollination experiments.xlsx');s=w['Hand-pollinations'];rows=list(s.values);w.close()
    g={};extra=[]
    expected={('Legitimate','Compatible'),('Self','Incompatible'),('Mixed','Compatible'),('Mixed','Incompatible')}
    for i,r in enumerate(rows[5:],6):
        if all(v is None for v in r[:9]):continue
        k,m,b,t,a,p,*v=r[:9]
        if not numeric(k) or m not in MORPHS or b not in ('A','B') or t not in ('1h','3h') or (a,p) not in expected or not all(numeric(x) and x>=0 for x in v):raise ValueError('invalid row '+str(i))
        key=(int(k),m,b,t,a,p)
        if key in g:raise ValueError('duplicate')
        g[key]=np.array(v,float)
        if any(x is not None for x in r[9:]):extra.append({'row':i,'nonempty_columns':[j+10 for j,x in enumerate(r[9:]) if x is not None]})
    if len(g)!=256:raise ValueError('unexpected number of source rows')
    matches=[]
    for (b,m,t,a),published in TABLE.items():
        v=np.array([v for (k,mm,bb,tt,aa,p),v in g.items() if (bb,mm,tt,aa,p)==(b,m,t,a,'Compatible')])
        if len(v)!=8:raise ValueError('group n')
        raw=v.mean(0);matches.append({'block':b,'morph':m,'time':t,'treatment':a,'raw_means':raw.tolist(),'published_means':published,'differences':(raw-published).tolist()})
    recon={name:{'matches_within_point_01':sum(abs(r['differences'][j])<=.010000001 for r in matches),'max_abs_difference':max(abs(r['differences'][j]) for r in matches)} for j,name in enumerate(END)}
    by=collections.defaultdict(list);exceeds={'Legitimate':0,'Mixed':0,'Self':0}
    for (k,m,b,t,a,p),v in g.items():
        if v[0]>(5 if a=='Mixed' else 10):exceeds[a]+=1
        if a=='Mixed' and p=='Compatible':
            l=g[k,m,b,t,'Legitimate','Compatible']
            by[k,m].append(np.r_[v,l])
    if len(by)!=16 or any(len(v)!=4 for v in by.values()):raise ValueError('paired plant keys')
    x=np.array([np.mean(v,axis=0) for v in by.values()]);u=x.mean(0)
    rng=np.random.default_rng(20261209);z=x[rng.integers(len(x),size=(B,len(x)))].mean(1)
    # Measured counts only: no normalization by nominal dose.
    def co(v):
        return np.stack([np.log(v[...,0]/v[...,3]),np.log(v[...,1]/v[...,4]),np.log((v[...,1]/v[...,0])/(v[...,4]/v[...,3]))],axis=-1)
    q=co(u);r=co(z)
    results={k:{'lnRR':float(q[j]),'plant_paired_bootstrap95':np.quantile(r[:,j],[.025,.975]).tolist()} for j,k in enumerate(('adherent','germinated','germinated_per_adherent'))}
    means={t:[mean(v[j] for k,v in TABLE.items() if k[3]==t) for j in range(3)] for t in ('Mixed','Legitimate')}
    pub={k:math.log(means['Mixed'][j]/means['Legitimate'][j]) for j,k in enumerate(END)}
    return {'n_source_rows':len(g),'n_plants':len(by),'n_paired_block_time_cells':sum(len(v) for v in by.values()),
      'nominal_dose_exceeding_rows_by_treatment':exceeds,'rows_with_extra_columns':extra,
      'reconciliation':recon,'source_vs_printed_cell_means':matches,'raw_means_mixed':u[:3].tolist(),'raw_means_legitimate':u[3:].tolist(),
      'paired_observed_count_contrasts':results,'published_equal_cell_means':means,'published_point_lnRR':pub,
      'scope':'Mixed nominal 5 compatible+5 self per stigma versus legitimate nominal 10 compatible per stigma; destructive observations at 1h and 3h from different stigmas, repeated blocks within 16 plants. Same plant/block/time matching, paired vector bootstrap across plants. Count contrasts not per-input survival or isolated self interference (compatible dose changes). Appendix 4.7 source reconciliation at group means only, not individual replay. Upper-style tube raw vs printed discrepancies explicitly retained; no raw tube-stage inference. No direct seed or paternity measure.'}
def main():
    p=argparse.ArgumentParser();p.add_argument('--kind',choices=['macro','field','hand'],required=True);p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args()
    if a.kind=='macro':d=macro()
    elif a.kind=='field':d={'controlled_Keller':keller(),'natural_Costa':costa_field(),'natural_Brys':brys_field(),'scope':'Same count cross-product applied to controlled donor transfer vs natural recipient captures, not identical observation processes. Bootstrap within morph and site/study uses original plant or donor-run vectors, conditional on samples; unknown across-run bee reuse, no geographical sampling. No pseudoreplication across species/sites or claim of field-control causal contrast.'}
    else:d=hand()
    a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(d,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
    if a.kind=='macro':d={k:v for k,v in d.items() if k not in ('records','species_records','leave_family_out')}|{'leave_family_D_range':[min(r['mean_D'] for r in d['leave_family_out']),max(r['mean_D'] for r in d['leave_family_out'])]}
    print('POSTCAPTURE_'+a.kind.upper()+' '+json.dumps(d,ensure_ascii=False,allow_nan=False))
if __name__=='__main__':main()
