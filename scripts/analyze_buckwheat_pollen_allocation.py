#!/usr/bin/env python3
"""Original Liu 2024 buckwheat pollen allocation: paired body-region, not stigma deposition."""
import argparse,collections,csv,hashlib,io,json,math,pathlib,urllib.request
import numpy as np
from scipy.stats import t,spearmanr

SOURCE='https://raw.githubusercontent.com/YiZou01/Liu_data/c0a9794eb00eed69760b5f780c8d503e871da22b/'
BLOBS={'Pollen_load.csv':'e5feb0d85fa755f78832df2d8e56daa98ec92772','Body_length.csv':'4ef9b5a11d661d446f5c8bcf85be5801068622c5','Species_name.csv':'0adf539f4f6ca3c818406e88f1d87e786388e580','README.md':'da7fe0ba501fb83f2459d7ab79941be316b4bb6a'}
PARTS=('head','proboscis','thorax','abdomen','leg')
def get(name):
    with urllib.request.urlopen(urllib.request.Request(SOURCE+name,headers={'User-Agent':'BALANCE-source-audit/1.0'}),timeout=30) as r:b=r.read(200001)
    h=hashlib.sha1(('blob '+str(len(b))+'\0').encode()+b).hexdigest()
    if len(b)>200000 or h!=BLOBS[name]:raise ValueError('source git-blob mismatch '+name)
    return b
def csvrows(b):return list(csv.DictReader(io.StringIO(b.decode('utf-8-sig'))))
def group(a,k):
    r=collections.defaultdict(list)
    for x in a:r[x[k]].append(x)
    return dict(r)
def mean(x):return float(np.mean(x))
def build(p,b,n):
    names={r['Sp.Code']:r['Species'].split()[0] for r in n}
    def unique(rows,k):
        z={(r[k],r['Sp.Code']):r for r in rows}
        if len(z)!=len(rows):raise ValueError('duplicate specimen key')
        return z
    pollen=unique(p,'Specimen.code');body=unique(b,'Specimen')
    rows=[]
    for (i,s),r in pollen.items():
        T=np.asarray([float(r['T.'+k]) for k in PARTS]);P=np.asarray([float(r['P.'+k]) for k in PARTS])
        if np.any(~np.isfinite(T)) or np.any(~np.isfinite(P)) or np.any(T<0) or np.any(P<0) or np.any(T!=np.floor(T)) or np.any(P!=np.floor(P)):raise ValueError('invalid counts')
        if min(T[:2].sum(),P[:2].sum(),T.sum(),P.sum())<=0:raise ValueError('unexpected zero denominator')
        d=T[0]/T[:2].sum()-P[0]/P[:2].sum()
        item={'id':i,'species':s,'genus':names[s],'date':r['Date'],'d':float(d),'log_or_half':float(np.log((T[0]+.5)*(P[1]+.5)/((P[0]+.5)*(T[1]+.5)))),'total':float(T.sum()+P.sum()),'head_prob_total':float(T[:2].sum()+P[:2].sum()),'tv':float(.5*np.abs(T/T.sum()-P/P.sum()).sum()),'T':T.tolist(),'P':P.tolist()}
        if (i,s) in body:
            q=body[i,s];item.update(proboscis=float(q['proboscis']),body=float(q['body']))
        rows.append(item)
    if (len(rows),len(names),len(body),sum('body'in x for x in rows))!=(156,16,82,68):raise ValueError('source denominator changed')
    return rows,[{'id':i,'species':s,'same_id_other_species':sorted(t for j,t in pollen if j==i)} for i,s in body if (i,s) not in pollen]
def summ(a):
    T=np.asarray([x['T'] for x in a]).sum(0);P=np.asarray([x['P'] for x in a]).sum(0)
    return {'n':len(a),'mean_d':mean([x['d'] for x in a]),'positive':sum(x['d']>0 for x in a),'negative':sum(x['d']<0 for x in a),'ties':sum(x['d']==0 for x in a),'mean_log_or_half':mean([x['log_or_half'] for x in a]),'mean_total':mean([x['total'] for x in a]),'mean_head_prob_total':mean([x['head_prob_total'] for x in a]),'mean_tv':mean([x['tv'] for x in a]),'pooled_grain_d':float(T[0]/T[:2].sum()-P[0]/P[:2].sum())}
def species_summary(a):
    return {s:{**summ(v),'genus':v[0]['genus'],'date_equal_d':mean([summ(g)['mean_d'] for g in group(v,'date').values()])} for s,v in group(a,'species').items()}
def centered_fit(rows):
    # Frisch-Waugh-Lovell within-species slopes, cluster sandwich by genus.
    # d in fraction units; mouthpart and body lengths in mm.
    z=[];genus=[]
    for s,a in group(rows,'species').items():
        X=np.asarray([[r['proboscis'],r['body'],math.log(r['total']),r['d']] for r in a])
        z.extend(X-X.mean(0));genus.extend([r['genus'] for r in a])
    z=np.asarray(z);X=z[:,:3];y=z[:,3];N=len(y);G=len(set(genus));S=len(group(rows,'species'))
    if np.linalg.matrix_rank(X)!=3 or N<=S+3 or G<2:raise ValueError('insufficient rank')
    bread=np.linalg.inv(X.T@X);beta=bread@X.T@y;e=y-X@beta
    meat=np.zeros((3,3))
    for g in sorted(set(genus)):
        idx=np.asarray([k==g for k in genus]);u=X[idx].T@e[idx];meat+=np.outer(u,u)
    V=bread@meat@bread*(G/(G-1))*((N-1)/(N-S-3))
    se=np.sqrt(np.maximum(0,np.diag(V)));q=t.ppf(.975,G-1)
    return {'n':N,'n_species':S,'n_genus':G,'df_working':G-1,'slopes':{k:{'estimate':float(beta[i]),'se_CR1':float(se[i]),'working_t95':[float(beta[i]-q*se[i]),float(beta[i]+q*se[i])],'p_nominal':float(2*t.sf(abs(beta[i]/se[i]),G-1)) if se[i]>0 else None} for i,k in enumerate(('proboscis_mm','body_mm','ln_total'))}}
def run(rows,unmatched):
    s=species_summary(rows);gs=group(list(s.values()),'genus')
    genera={g:{'n_species':len(v),'mean_d':mean([x['mean_d'] for x in v])} for g,v in gs.items()}
    dates={d:{'n':len(v),'n_species':len(group(v,'species')),'species_equal_d':mean([x['mean_d'] for x in species_summary(v).values()])} for d,v in group(rows,'date').items()}
    lodo={}
    for d in dates:
        ss=species_summary([x for x in rows if x['date']!=d])
        lodo[d]={'n_species':len(ss),'positive_species':sum(x['mean_d']>0 for x in ss.values()),'species_equal_d':mean([x['mean_d'] for x in ss.values()])}
    rng=np.random.default_rng(20261206)
    # Conditional on these observed species: resample individual specimens within species.
    draws=[]
    for a in group(rows,'species').values():
        v=np.asarray([x['d'] for x in a]);draws.append(v[rng.integers(0,len(v),(20000,len(v)))].mean(1))
    joint=np.mean(draws,axis=0)
    matched=[r for r in rows if 'body'in r]
    fit=centered_fit(matched);logo={g:centered_fit([r for r in matched if r['genus']!=g]) for g in sorted({r['genus'] for r in matched})}
    return {'scope':'Single buckwheat field, donor morph pollen on captured insects, not destination stigma or fecundity. d=P(head | short-style donor,head+proboscis)-P(head | long-style donor,head+proboscis) within insect. Equal species weighting, no grain-level independence. Within-species resampling conditional on observed species and sampled insects; common dates and related taxa not independent geographic studies. Pooled grain sensitivity can reverse individual-weighted direction. Morphology association observational post-open, genus-cluster sandwich small G, leave-genus-out descriptive. No SVD rows in author repository; body load not pollination success. No causal geometry effect or structural BALANCE/V4 promotion.',
        'counts':{'specimens':len(rows),'species':len(s),'genera':len(genera),'dates':len(dates),'matched_body':len(matched),'unmatched_body':unmatched},
        'individual':summ(rows),'species':s,'genera':genera,'dates':dates,'leave_date_out':lodo,
        'species_equal_d':mean([v['mean_d'] for v in s.values()]),'species_equal_d_conditional_percentile95':np.quantile(joint,[.025,.975]).tolist(),
        'species_positive':sum(v['mean_d']>0 for v in s.values()),'species_pooled_grain_positive':sum(v['pooled_grain_d']>0 for v in s.values()),
        'genus_positive':sum(v['mean_d']>0 for v in genera.values()),'date_positive':sum(v['species_equal_d']>0 for v in dates.values()),
        'total_range_species_mean':[min(v['mean_total'] for v in s.values()),max(v['mean_total'] for v in s.values())],
        'spearman_species_total_vs_d':float(spearmanr([v['mean_total'] for v in s.values()],[v['mean_d'] for v in s.values()]).statistic),
        'morphology_within_species':fit,'leave_genus_out':logo}
def main():
    a=argparse.ArgumentParser();a.add_argument('--out',required=True,type=pathlib.Path);p=a.parse_args();p.out.mkdir(parents=True,exist_ok=False)
    raw={n:get(n) for n in BLOBS}
    if '10.1093/botlinnean/boae030' not in raw['README.md'].decode():raise ValueError('source DOI not present')
    rows,unmatched=build(*(csvrows(raw[n]) for n in ('Pollen_load.csv','Body_length.csv','Species_name.csv')))
    d=run(rows,unmatched);d['source']={'doi':'10.1093/botlinnean/boae030','url':SOURCE,'git_blobs':BLOBS,'sha256':{k:hashlib.sha256(v).hexdigest() for k,v in raw.items()}}
    (p.out/'RESULT.json').write_text(json.dumps(d,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
    print('BUCKWHEAT_ALLOCATION '+json.dumps(d,allow_nan=False))
if __name__=='__main__':main()
