#!/usr/bin/env python3
"""Exploratory source-disjoint broad-stage evidence extension. No pooling across archives."""
from __future__ import annotations
import argparse, collections, hashlib, json, math, pathlib, re, sys, urllib.request
from statistics import mean
from scipy.stats import binomtest
ROOT=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from scripts.audit_two_larceny_meta_sources import load_leal, sciname, paperkey, LZIP
from scripts.audit_richman_2017_archive_mapping import acquire
from scripts.audit_larceny_meta_stage_pairability import source_rows, SOURCE_SHA256
from scripts.fit_larceny_study_stage_meta import pool, RHO
from scripts.audit_larceny_stage_direction_robustness import holm

# Previously source-audited anomalies. No silent recoding, no alteration of archive.
HOLD={'56','79','81','83','84','87','88','178'}
# Corrections only for primary-study identities previously adjudicated, not taxonomic synonyms.
CORRECTIONS={('Gelvez-Zuningaetal2016','collaeaspeciosa'):'collaeacipoensis',
             ('Fumero-Caban&Melendez-Ackerman_2013','pitcairniaaugustifolia'):'pitcairniaangustifolia',
             ('Souzaetal_2019','jacarandarugosa'):'jacarandacaroba',
             ('Cuevas&Guerrero_2016','salviagesnerifolia'):'salviagesneriflora'}
def primary_taxon(study,species):return CORRECTIONS.get((study,taxon(species)),taxon(species))
KNOWN_OVERLAP={'Gelvez-Zuningaetal2016','Fumero-Caban&Melendez-Ackerman_2013','Cuevas&Guerrero_2016'}
PAIRS=(('nectar','visitation'),('visitation','female'),('nectar','female'))
def acquire_leal(out):
    def get(url,limit):
        req=urllib.request.Request(url,headers={'User-Agent':'BALANCE-source-audit/1.0'})
        with urllib.request.urlopen(req,timeout=45) as r:b=r.read(limit+1)
        if len(b)>limit:raise ValueError('size cap')
        return b
    meta=json.loads(get('https://zenodo.org/api/records/14773082',2000000))
    if meta['id']!=14773082:raise ValueError('record mismatch')
    files=[f for f in meta['files'] if f['key'].endswith('Meta-analysis_larcenists-v1.0.zip')]
    if len(files)!=1:raise ValueError('unique source missing')
    f=files[0];b=get(f['links']['self'],1500000)
    if hashlib.sha256(b).hexdigest()!=LZIP or f['checksum']!='md5:'+hashlib.md5(b).hexdigest():raise ValueError('source digest mismatch')
    p=out/'leal.zip';p.write_bytes(b);return p
def taxon(s):return sciname(s)
def author(s):
    p='temeles2002' if s=='Tameles&Pan_2022' else paperkey(s)
    return p[:-4] if p else None
def year(s):
    p='temeles2002' if s=='Tameles&Pan_2022' else paperkey(s)
    return int(p[-4:]) if p else None
def screen(Z,L):
    # Study-level conservative exclusion if ANY row gives an overlap signal.
    ztax={taxon(r['species']) for r in Z}; za=collections.defaultdict(set)
    for r in Z:
        a=author(r['reference']);y=year(r['reference'])
        if a and y:za[a].add(y)
    groups=collections.defaultdict(list)
    for r in L:groups[r['study']].append(r)
    result={}
    for p,rows in groups.items():
        taxa=sorted({taxon(r['sp_plant']) for r in rows}); reasons=[]
        a,y=author(p),year(p)
        if not a or not y:reasons.append('unresolved_author_year')
        if a in za and any(abs(y-k)<=1 for k in za[a]):reasons.append('author_year_within_one_year')
        if p in KNOWN_OVERLAP:reasons.append('previous_primary_source_link')
        if any(x in ztax or CORRECTIONS.get((p,x),x) in ztax for x in taxa):reasons.append('shared_or_candidate_alias_taxon')
        # Avoid declaring unknown studies independent even after screening.
        result[p]={'species':sorted({r['sp_plant'] for r in rows}),'screen_reasons':reasons,'eligible_author_year_disjoint':not any(x!='shared_or_candidate_alias_taxon' for x in reasons),'eligible_taxon_and_author_year_disjoint':not reasons,'n_rows':len(rows)}
    return result
def stage_items(rows,a,b):
    by=collections.defaultdict(lambda:collections.defaultdict(list))
    for r in rows:
        if r['Type_of_metric'] not in (a,b):continue
        by[r['study'],r['sp_plant']][r['Type_of_metric']].append(r)
    pg=collections.defaultdict(list)
    for (p,s),g in by.items():
        if not {a,b}<=g.keys():continue
        arms=[]
        for sign,label in [(-1,a),(1,b)]:
            arms.extend((sign/len(g[label]),r) for r in g[label])
        pg[p].append((s,arms))
    result={}
    for p,blocks in pg.items():
        coef=[(c/len(blocks),r) for s,arm in blocks for c,r in arm]
        y=sum(c*float(r['yi']) for c,r in coef)
        vi=sum(c*c*float(r['vi']) for c,r in coef)
        vu=sum(abs(c)*math.sqrt(float(r['vi'])) for c,r in coef)**2
        result[p]={'y':y,'v_ind':vi,'v_upper':vu,'species':sorted(s for s,_ in blocks),
                   'rows':[{'id':r['sample'],'metric':r['Type_of_metric'],'yi':float(r['yi']),'vi':float(r['vi'])} for _,r in coef]}
    return result
def components(items):
    # Conservatively collapse studies sharing the same archived taxon, after known alias normalization.
    pa={k:k for k in items}
    def root(x):
        while pa[x]!=x:x=pa[x]
        return x
    by=collections.defaultdict(set)
    for p,x in items.items():
        for s in x['species']:
            by[primary_taxon(p,s)].add(p)
    for ps in by.values():
        ps=sorted(ps)
        for p in ps[1:]:pa[root(p)]=root(ps[0])
    c=collections.defaultdict(list)
    for p in items:c[root(p)].append(p)
    return {p:{'y':mean(items[k]['y'] for k in ks),'v_ind':sum(items[k]['v_ind'] for k in ks)/len(ks)**2,'v_upper':(sum(math.sqrt(items[k]['v_upper']) for k in ks)/len(ks))**2,'studies':sorted(ks)} for p,ks in c.items()}
def stats(items):
    vals=list(items.values());neg=sum(v['y']<0 for v in vals);pos=sum(v['y']>0 for v in vals)
    return {'n':len(vals),'negative':neg,'positive':pos,'ties':len(vals)-neg-pos,'mean_equal_unit':mean(x['y'] for x in vals) if vals else None,
            'nominal_sign_p':float(binomtest(pos,neg+pos,.5).pvalue) if pos+neg else None,
            'working_meta':{str(r):pool(vals,r) for r in RHO}}
def run(Z,L):
    s=screen(Z,L)
    allrob=[r for r in L if r['Larcenist_type']=='Robbers']
    strict=[r for r in allrob if r['sample'] not in HOLD]
    scopes={'full_as_archived':allrob,'source_anomaly_excluded':strict,
      'author_year_screened':[r for r in strict if s[r['study']]['eligible_author_year_disjoint']],
      'taxon_and_author_year_screened':[r for r in strict if s[r['study']]['eligible_taxon_and_author_year_disjoint']]}
    results={}
    for scope,rr in scopes.items():
        z={'n_rows':len(rr),'n_study_labels':len({r['study'] for r in rr}),'n_taxon_labels':len({r['sp_plant'] for r in rr}),'pairs':{}}
        for a,b in PAIRS:
            items=stage_items(rr,a,b); comp=components(items)
            z['pairs'][b+' minus '+a]={'study':stats(items),'species_components':stats(comp),'study_effects':items}
        for grain in ('study','species_components'):
            p={k:v[grain]['nominal_sign_p'] if v[grain]['nominal_sign_p'] is not None else 1. for k,v in z['pairs'].items()}
            for k,v in holm(p).items():z['pairs'][k][grain]['holm_sign_p_three']=v
        results[scope]=z
    targeted={'temeles_2002_candidate':{'doi':'10.1086/342033','zhong_rows':[r for r in Z if 'temeles' in str(r['reference']).lower() or 'phase duration' in str(r['title']).lower()],'leal_rows':[r for r in L if r['study']=='Tameles&Pan_2022'],'ceiling':'Publisher article authors Temeles/Pan, year 2002; compare titles and endpoint values before identity promotion.'},'primula_secundiflora':{'zhong_rows':[r for r in Z if taxon(r['species'])=='primulasecundiflora'],'leal_rows':[r for r in L if taxon(r['sp_plant'])=='primulasecundiflora'],'ceiling':'Original morphology study DOI 10.1098/rsbl.2010.0345; archived species rows are not automatically same publication or experiment.'}}
    return {'targeted_identity_audit':targeted,'source_sha256':{'Zhong':SOURCE_SHA256,'Leal':LZIP},'source_counts':{'Zhong':len(Z),'Leal':len(L)},'leal_columns':list(L[0]),'leal_metric_counts':dict(collections.Counter(r['Type_of_metric'] for r in L)),
        'hold_sample_ids':sorted(HOLD),'screen':s,'results':results,
        'scope':'All original Leal robber effects, broad female outcomes (not synonymous with fruit set or seed set), same paper/taxon only, no matched intervention or visitor guild certification. Known source-anomaly samples excluded only in named sensitivities. Candidate independence screen excludes shared author within ±1 year and additionally shared taxa/known aliases; false nonmatches remain possible. Do not add these candidates to Zhong or claim independent confirmation until primary article identities and measures verified. Paper and shared-species component summaries, no phylogeny; exploratory sign and working random effects, no causal mediation.'}
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',required=True,type=pathlib.Path);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=False)
    r=run(source_rows(acquire(a.out)),load_leal(acquire_leal(a.out)))
    (a.out/'RESULT.json').write_text(json.dumps(r,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
    compact={**r,'screen':{k:v for k,v in r['screen'].items() if v['eligible_author_year_disjoint']}}
    print('BALANCE_INDEPENDENT_EXTENSION '+json.dumps(compact,ensure_ascii=False,allow_nan=False))
if __name__=='__main__':main()
