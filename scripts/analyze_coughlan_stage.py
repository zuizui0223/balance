#!/usr/bin/env python3
"""Large reciprocal population-cross panel, zero-aware normalized seed budgets."""
import argparse,collections,io,json,math,pathlib,statistics
import numpy as np
from openpyxl import load_workbook
from scripts.analyze_keller_transfer import fetch
from scripts.ri_stage_common import group,contrast,sgn
URL='https://zenodo.org/api/records/5715252/files/Patterns_of_HSI_Mdecorus_guttatus.xlsx/content'
SHA='360459f316b4adda337272a85de5abf5b8c249af9585c53978123419b12a6a0f'
MD5='dc88cd8979bb843388d3d57a77d5ff8b'
def count(v):
    if v is None or isinstance(v,str) and v.strip().lower() in ('','na','nan','-'):return None
    try:x=float(v)
    except (ValueError,TypeError):return None
    return int(x) if math.isfinite(x) and x>=0 and x==int(x) else None
def norm(v):return str(v).strip() if v is not None else ''
def read():
    w=load_workbook(io.BytesIO(fetch(URL,SHA,MD5,197976)),read_only=True,data_only=True)
    rows=list(w['viability'].values);w.close()
    expect=['Mat','rep','species','Dec.Population','dec.category','Pat','rep','species','species.cross.type','seed count','inviable-looking seeds','viable-looking seeds','proportion viable']
    if list(rows[0][:13])!=expect:raise ValueError('header mismatch')
    a=[];hold=[];labels=collections.Counter();cats=collections.defaultdict(set);ids=collections.defaultdict(set);nraw=0;prop=[]
    for i,r in enumerate(rows[1:],2):
        if not any(v is not None for v in r):continue
        nraw+=1
        m,mr,s,dec,cat,p,pr,t,typ,n,iv,v,f=r[:13]
        m,mr,s,dec,cat,p,pr,t,typ=map(norm,(m,mr,s,dec,cat,p,pr,t,typ))
        labels[typ]+=1;n,iv,v=map(count,(n,iv,v))
        if s not in ('M.decorus','M.guttatus') or t not in ('M.decorus','M.guttatus') or not m or not p:
            hold.append({'row':i,'reason':'identity','values':list(map(norm,r[:13]))});continue
        if typ!=('D' if s=='M.decorus' else 'G')+'x'+('D' if t=='M.decorus' else 'G'):
            hold.append({'row':i,'reason':'cross_type','values':list(map(norm,r[:13]))});continue
        ids[m].add(s);ids[p].add(t)
        if dec and dec.upper()!='NA' and cat and cat.upper()!='NA':cats[dec].add(cat)
        if None in (n,iv,v) or n!=iv+v:
            hold.append({'row':i,'reason':'count_missing_or_nonclosure','values':list(map(norm,r[:13]))});continue
        if n>0:
            try:
                if abs(float(f)-v/n)>1e-5:prop.append({'row':i,'derived':v/n,'source':norm(f)})
            except (ValueError,TypeError):pass
        a.append({'row':i,'m':m,'p':p,'mr':mr,'pr':pr,'s':s,'t':t,'typ':typ,'n':n,'good':v,'dec':dec,'cat':cat})
    # The same population label may be attached to different source species. Do not guess corrections.
    ambiguous={k:sorted(v) for k,v in ids.items() if len(v)!=1}
    rejected=[r for r in a if r['m'] in ambiguous or r['p'] in ambiguous]
    for r in rejected:hold.append({'row':r['row'],'reason':'ambiguous_population_species','record':r})
    a=[r for r in a if r['m'] not in ambiguous and r['p'] not in ambiguous]
    ids={k:v for k,v in ids.items() if k not in ambiguous}
    return a,{'n_nonempty_source_rows':nraw,'n_admitted':len(a),'ambiguous_population_labels':ambiguous,'ambiguous_label_rows':len(rejected),'holds':hold,'hold_reasons':dict(collections.Counter(r['reason'] for r in hold)),'cross_type_labels':dict(labels),'categories':{k:sorted(v) for k,v in cats.items()},'populations_by_species':{s:sorted(k for k,v in ids.items() if s in v) for s in ('M.decorus','M.guttatus')},'proportion_discrepancies':prop}
def mv(q):return np.mean([[r['n'],r['good']] for r in q],axis=0)
def mothermeans(q):return {k:mv(v) for k,v in group(q,lambda r:r['mr']).items() if k and k.upper()!='NA'}
def prof(a,b,f):
    def sign(x,y):return int(x>f*y+1e-12)-int(y>f*x+1e-12)
    return sign(a['total'],b['total'])*sign(a['good'],b['good'])<0
def direction(q,c,mode):
    if not q or not c:return {'hold':'missing within-population baseline or direction'}
    if mode=='fruit':
        u,v=mv(q),mv(c);nm=None
    else:
        a,b=mothermeans(q),mothermeans(c)
        if mode=='paired_mother':
            keys=sorted(a.keys()&b.keys());nm=len(keys)
            if nm<2:return {'hold':'less than two exact mother-replicate matches','n_mother_matches':nm}
            u,v=np.mean([a[k] for k in keys],0),np.mean([b[k] for k in keys],0)
        else:
            if not a or not b:return {'hold':'missing maternal replicate'}
            u,v=np.mean(list(a.values()),0),np.mean(list(b.values()),0);nm=None
    if min(v)<=0:return {'hold':'nonpositive baseline'}
    return {'total':float(u[0]/v[0]),'good':float(u[1]/v[1]),'fraction':float((u[1]/u[0])/(v[1]/v[0])) if u[0]>0 else None,'hybrid_counts':u.tolist(),'control_counts':v.tolist(),'n_hybrid_rows':len(q),'n_control_rows':len(c),'n_mother_matches':nm}
def summarise(pairs):
    r=[r for r in pairs if 'hold' not in r];out={'n':len(r)}
    if not r:return out
    out.update({k:sum(x[k] for x in r) for k in ('reversal','reversal_10pct','reversal_25pct','reversal_10pct_yield_ge_05','reversal_10pct_yield_ge_10','both_good_below_10pct','both_good_zero','both_direction_yields_decline')})
    for k in ('best_good','worst_good','mean_good','absolute_gap','best_total','worst_total'):
        out[k]=statistics.mean(x[k] for x in r)
    return out
def fit(rows,audit,mode):
    g=group(rows,lambda r:(r['m'],r['p']));pops=audit['populations_by_species'];pairs=[]
    for D in pops['M.decorus']:
        for G in pops['M.guttatus']:
            if (D,G) not in g or (G,D) not in g:continue
            a=direction(g[D,G],g.get((D,D),[]),mode);b=direction(g[G,D],g.get((G,G),[]),mode)
            rec={'D':D,'G':G,'categories':audit['categories'].get(D,[]),'D_mother':a,'G_mother':b}
            if 'hold' in a or 'hold' in b:pairs.append({**rec,'hold':'direction or reference unavailable'});continue
            best=max(a['good'],b['good']);worst=min(a['good'],b['good']);r10=prof(a,b,1.1)
            z={'reversal':prof(a,b,1.),'reversal_10pct':r10,'reversal_25pct':prof(a,b,1.25),'reversal_10pct_yield_ge_05':r10 and best>=.05,'reversal_10pct_yield_ge_10':r10 and best>=.1,
               'both_good_below_10pct':best<.1,'both_good_zero':best==0,'both_direction_yields_decline':a['good']<a['total'] and b['good']<b['total'],
               'best_good':best,'worst_good':worst,'mean_good':(best+worst)/2,'absolute_gap':best-worst,'best_total':max(a['total'],b['total']),'worst_total':min(a['total'],b['total'])}
            if a['fraction'] is not None and b['fraction'] is not None:z['stage']=contrast((a['total'],a['fraction']),(b['total'],b['fraction']))
            pairs.append({**rec,**z})
    q=[r for r in pairs if 'hold' not in r]
    return {'n_reciprocal_pop_pairs_before_reference_gate':len(pairs),'summary':summarise(pairs),'by_category':{k:summarise(v) for k,v in group(q,lambda r:'|'.join(r['categories'])).items()},
        'leave_population_out':[{'removed':p,**summarise([r for r in q if p not in (r['D'],r['G'])])} for p in sorted({r[k] for r in q for k in ('D','G')})],
        'pairs':pairs}
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args();rows,audit=read()
    v={m:fit(rows,audit,m) for m in ('mother','fruit','paired_mother')}
    d={'source_sha256':SHA,'audit':audit,'variants':v,'scope':'Coughlan et al. 2020 original visual viability worksheet, closed count rows only, no inferred failed pollinations. Same-population seed output reference, equal observed maternal replicate mean primary, raw fruit weighting and exact same maternal replicate controls (at least two per direction) sensitivity. Exact reciprocal population pairs share populations and parents. Pair ranking deadbands and absolute residual yield floors descriptive, not sampling CIs. Visual good seed not observed germination, seed production not natural fitness. Separate germination and seed size sheets not multiplied. Original authors already document HSI and parental conflict patterns; this tests whether total-seed ordering transfers to viable-seed output, not new causal conflict evidence.'}
    a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(d,indent=2,allow_nan=False)+'\n');print('COUGHLAN_STAGE '+json.dumps({**d,'audit':{k:v for k,v in audit.items() if k!='holds'}|{'n_holds':len(audit['holds']),'hold_examples':audit['holds'][:8]},'variants':{k:{**r,'pairs':r['pairs']} for k,r in v.items()}},allow_nan=False))
if __name__=='__main__':main()
