#!/usr/bin/env python3
"""Population-summary reanalysis of Costa 2017 Appendix 2.1; not an inverse-variance meta-analysis."""
import argparse,collections,csv,json,math,pathlib,statistics
ROOT=pathlib.Path(__file__).resolve().parents[1]
SOURCE=ROOT/'data/pollen_quantity_allocation/COSTA_THESIS_2017_APPENDIX_2_1.psv'
FAMILY={'Amsinckia':'Boraginaceae','Lithospermum':'Boraginaceae','Pulmonaria':'Boraginaceae','Sebaea':'Gentianaceae','Hypericum':'Hypericaceae','Linum':'Linaceae','Lythrum':'Lythraceae','Menyanthes':'Menyanthaceae','Persicaria':'Polygonaceae','Primula':'Primulaceae','Hedyotis':'Rubiaceae','Palicourea':'Rubiaceae','Pentanisia':'Rubiaceae','Jepsonia':'Saxifragaceae','Limonium':'Plumbaginaceae'}
def group(rows,k):
    d=collections.defaultdict(list)
    for r in rows:d[r[k]].append(r)
    return dict(d)
def mean(x):return statistics.mean(x)
KEYS=('quantity','allocation','compatible','supply_null','allocation_minus_supply')
def aggregate(rows,k):
    return [{k:key,**{f:mean(r[f] for r in a) for f in KEYS},'n':len(a),'family':a[0]['family'],'genus':a[0]['genus']} for key,a in group(rows,k).items()]
def signs(t,c,e=0):
    def sign(a):return 1 if a>e else -1 if a< -e else 0
    a,b=sign(t),sign(c)
    if not a or not b:return 'within_deadband'
    if a!=b:return 'L_quantity_S_compatible' if a<0 else 'S_quantity_L_compatible'
    return 'same_S' if a>0 else 'same_L'
def describe(rows):
    return {'n':len(rows),'means':{k:mean(r[k] for r in rows) for k in KEYS},
      'allocation_positive':sum(r['allocation']>0 for r in rows),'supply_adjusted_positive':sum(r['allocation_minus_supply']>0 for r in rows),
      'ranking':{str(f):dict(collections.Counter(signs(r['quantity'],r['compatible'],math.log(f)) for r in rows)) for f in (1,1.10,1.25)}}
def classify(r):
    sp=r['species'];g=sp.split()[0];x={k:float(v) for k,v in r.items() if k not in ('species','source_ref_numbers')}
    tL,tS,cL,cS=(x[k] for k in ('total_L','total_S','compatible_L','compatible_S'))
    if min(tL,tS,cL,cS,x['morph_freq_L'],x['morph_freq_S'],x['pollen_production_L'],x['pollen_production_S'])<=0 or cL>tL or cS>tS:raise ValueError('invalid reported mean')
    q=math.log(tS/tL);c=math.log(cS/cL);a=c-q;null=math.log((x['morph_freq_L']*x['pollen_production_L'])/(x['morph_freq_S']*x['pollen_production_S']))
    err=max(abs(tL-cL-x['incompatible_L']),abs(tS-cS-x['incompatible_S']))
    # Printed one-decimal rounding only; original graph extraction uncertainty unknown.
    def robust_sign(v,w):return 1 if v-.05>w+.05+1e-10 else -1 if w-.05>v+.05+1e-10 else 0
    ra,rb=robust_sign(tS,tL),robust_sign(cS,cL)
    return {**r,**x,'genus':g,'family':FAMILY[g],'quantity':q,'allocation':a,'compatible':c,'supply_null':null,'allocation_minus_supply':a-null,
        'closure_error':err,'rounding_robust_reversal':ra*rb<0,'ranking':signs(q,c)}
def cv(sp):
    results=[]
    for fam,held in group(sp,'family').items():
        train=[r for r in sp if r['family']!=fam]
        a=mean(r['allocation'] for r in train);b=mean(r['allocation_minus_supply'] for r in train)
        for r in held:
            results.append({'species':r['species'],'family':fam,'observed':r['compatible'],
               'pred':{'quantity_only':r['quantity'],'quantity_plus_random_supply':r['quantity']+r['supply_null'],
                 'quantity_plus_training_mean_allocation':r['quantity']+a,'quantity_supply_plus_training_mean_residual':r['quantity']+r['supply_null']+b}})
    score={}
    for k in results[0]['pred']:
        err=[r['pred'][k]-r['observed'] for r in results]
        score[k]={'MAE_lnRR':mean(abs(e) for e in err),'RMSE_lnRR':math.sqrt(mean(e*e for e in err)),
          'correct_sign':sum(r['pred'][k]*r['observed']>0 for r in results),'n':len(results)}
    return {'scores':score,'held_out_species':results,'scope':'Leave-family-out prediction of published species-average compatible capture contrast; models are descriptive transfer checks, not external validation, no tuning or causal interpretation.'}
def run(rows):
    a=[classify(r) for r in rows]
    if len(a)!=55 or len(group(a,'species'))!=26 or len(group(a,'family'))!=11:raise ValueError('source denominators')
    sp=aggregate(a,'species');ge=aggregate(sp,'genus');fa=aggregate(sp,'family')
    strict=[r for r in a if r['closure_error']<=.150001];sstrict=aggregate(strict,'species')
    loo=[{'removed_family':f,**describe([r for r in sp if r['family']!=f])} for f in group(sp,'family')]
    return {'source':'Joana Filipa Martinho da Costa 2017, The Function and Adaptive Significance of the Floral Polymorphism Heterostyly, Appendix 2.1, printed pp.43–45 (PDF pp.73–75). https://www.uc.pt/site/assets/files/430583/j_costa_2017.pdf',
      'population':describe(a),'species_equal_population':describe(sp),'genus_equal_species':describe(ge),'family_equal_species':describe(fa),'strict_population':describe(strict),'strict_species':describe(sstrict),'rounding_robust_reversal':sum(r['rounding_robust_reversal'] for r in a),'closure_flagged':[r for r in a if r['closure_error']>.150001],'leave_family_out':loo,'cross_validation':cv(sp),'population_records':a,'species_records':sp,
      'scope':'Published rounded population means, not original raw study records. Prior thesis already documented morph asymmetry; this reanalysis quantifies rank discordance and log decomposition. No SD/SE for most studies; do not use population count as independent sampling n, compute inverse-variance meta-analysis or infer universal prevalence. Equal-population within species; equal species within genus/family; family weighting is not phylogenetic covariance. Source ref numbers mix pollen production and capture citations, no independently verified study IDs. Random mixing null uses morph frequency × pollen production per flower and assumes equal flower production per morph; subtracting it is a sensitivity, not measured effective pollen supply or causal filter. Intact flowers include self-pollen; "compatible" means complementary morph by pollen size, not proven fertilization. Rounding sensitivity does not account for digitization/sampling error. No V4 or structural promotion.'}
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',required=True,type=pathlib.Path);a=p.parse_args()
    with SOURCE.open() as f:rows=list(csv.DictReader(f,delimiter='|'))
    d=run(rows);a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(d,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
    print('COSTA_MACRO '+json.dumps({k:v for k,v in d.items() if k not in ('population_records','species_records','leave_family_out','cross_validation')}|{'cv_scores':d['cross_validation']['scores'],'leave_family_ranges':{k:[min(r['means'][k] for r in d['leave_family_out']),max(r['means'][k] for r in d['leave_family_out'])] for k in KEYS}},allow_nan=False))
if __name__=='__main__':main()
