#!/usr/bin/env python3
"""Observed Boechera reciprocal attempted crosses: fruit, viable-fruit and later cohort audits."""
import argparse,collections,json,math,pathlib,statistics
from scripts.ri_stage_common import get,group,num,sgn
REC=4086366
S='7048f5afde7d932c04525c0027972ceb94780386542a4e5c38b26ae2ca565324'
G='bf971aac12aadeca2c8ba75e5a04a710265e7af7522b4f0a8fc4215edc78a0ca'
def read():
    q=get(REC,'F1success_data.csv',S,17056);a=[];bad=[]
    for i,r in enumerate(q,2):
        try:
            n,f,v=[num(r[k]) for k in ('Flnum','Frnum','Frnum_viableseed')]
            seeds=num(r['Seednum'])
            if None in (n,f,v) or n<=0 or not 0<=v<=f<=n or r['Mat_Pat']!=r['Mcode']+'_'+r['Pcode']:raise ValueError('count or key')
            a.append({'row':i,'m':r['Mcode'],'p':r['Pcode'],'type':r['Crosstype'],'geo':r['Symallo'],'flowers':n,'fruit':f,'viablefruit':v,'seeds':seeds})
        except (ValueError,TypeError) as e:bad.append({'row':i,'error':str(e),'source':r})
    return a,{'source_rows':len(q),'holds':bad}
def totals(a):
    z={k:sum(r[k] for r in a if r[k] is not None) for k in ('flowers','fruit','viablefruit','seeds')}
    n,f,v=[z[k] for k in ('flowers','fruit','viablefruit')]
    return {**z,'n_rows':len(a),'n_mothers':len({r['m'] for r in a}),'n_fathers':len({r['p'] for r in a}),'missing_seed_rows':sum(r['seeds'] is None for r in a),
      'fruit_per_flower':f/n if n else None,'viablefruit_per_flower':v/n if n else None,'viablefruit_per_fruit':v/f if f else None}
def paired(a):
    t=group(a,lambda r:(r['m'],r['p']));z=[]
    for (m,p),q in sorted(t.items()):
        if q[0]['type']!='Bs_M' or (p,m) not in t:continue
        w=t[p,m]
        if any(r['type']!='Bs_P' for r in w) or any(r['type']!='Bs_M' for r in q):raise ValueError('direction label')
        x,y=totals(q),totals(w)
        u,v=x['fruit_per_flower'],y['fruit_per_flower'];U,V=x['viablefruit_per_flower'],y['viablefruit_per_flower']
        z.append({'stricta_mother':m,'retrofracta_mother':p,'A':x,'B':y,'fruit_sign':sgn(u,v),'viablefruit_sign':sgn(U,V),'reversal':sgn(u,v)*sgn(U,V)<0,
          'both_final_zero':U==V==0,'at_least_one_final_positive':max(U,V)>0})
    return {'n_exact_reciprocal_parent_pairs':len(z),'n_reversals':sum(r['reversal'] for r in z),'n_both_final_zero':sum(r['both_final_zero'] for r in z),
      'n_fruit_preference_stricta':sum(r['fruit_sign']>0 for r in z),'n_final_preference_stricta':sum(r['viablefruit_sign']>0 for r in z),
      'n_final_preference_retrofracta':sum(r['viablefruit_sign']<0 for r in z),'pairs':z}
def germination():
    q=get(REC,'F1germination_data.csv',G,50499);out={};bad=[];seen=set()
    fs=('Seednum','Germ_total','Didnotgerm','NumPlanted','NumGerms_died','NumPlants_left','NumReprod_lines','NumSterile')
    for t,rows in group(q,lambda r:r['Crosstype']).items():
        vals=[];missing=collections.Counter();nonclosure=collections.Counter();active=[]
        for r in rows:
            try:x={k:num(r[k]) for k in fs}
            except (ValueError,TypeError):bad.append({'type':t,'record':r});continue
            for k,v in x.items():missing[k]+=v is None
            for a,b,c in [('Germ_total','Didnotgerm','Seednum'),('NumGerms_died','NumPlants_left','NumPlanted'),('NumReprod_lines','NumSterile','NumPlants_left')]:
                if all(x[k] is not None for k in (a,b,c)) and x[a]+x[b]!=x[c]:nonclosure[c]+=1
            vals.append(x);active.append(r)
        # Endpoint-specific paired denominators, no cohort linkage assumed.
        rates={}
        for a,b in [('Germ_total','Seednum'),('NumPlants_left','NumPlanted'),('NumReprod_lines','NumPlants_left')]:
            z=[r for r in vals if r[a] is not None and r[b] is not None and 0<=r[a]<=r[b] and r[b]>0]
            rates[a+'_per_'+b]={'n_valid_rows':len(z),'numerator':sum(r[a] for r in z),'denominator':sum(r[b] for r in z),'rate':sum(r[a] for r in z)/sum(r[b] for r in z) if z else None}
        out[t]={'n_rows':len(rows),'missing':dict(missing),'nonclosure':dict(nonclosure),'rates':rates}
    return {'source_rows':len(q),'groups':out,'unparsed_rows':bad,'scope':'Different germination and planting cohorts; seed cap 15. Endpoint-specific count pairs and zero denominators handled, no multiplication with fruit output, no assumed missing fruit survival.'}
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args();rows,audit=read();hyb=[r for r in rows if r['type'] in ('Bs_M','Bs_P')]
    d={'source_sha256':S,'audit':audit,'groups':{k:totals(v) for k,v in group(rows,lambda r:r['type']).items()},'hybrid_total':totals(hyb),'paired':paired(hyb),'germination':germination(),
       'scope':'Rushworth and Mitchell-Olds 2020. Source records are parent-combination counts of attempted flowers, produced fruits and fruits with viable seed, not number of viable seeds. Observed zeros retained, missing source records held. Absolute reciprocal direction primary; species control treatments differ (stricta selfed, retrofracta outcrossed); no equal-mating-system H/C inference. Exact parent pairs, repeated parents not independent. Separate germination cohort rates and counts only, no lifetime product. Published study already reports directionality, reanalysis quantifies disappearance of directional opportunity across observed fruit outcomes.'}
    a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(d,indent=2,allow_nan=False)+'\n');print('BOECHERA_STAGE '+json.dumps(d,allow_nan=False))
if __name__=='__main__':main()
