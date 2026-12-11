import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {basename,join} from 'node:path';
function analyze(data){
 const {Boechera:b,Coughlan:c,Arabis:a,Eunanus:e,Mimulus:m}=data;
 const thresholds=[1,1.1,1.25],floors=[.05,.1];
 function assert(x,msg){if(!x)throw Error(msg);}
 function pair(id,u,v,support=null,raw=null){return {id,u,v,support,raw};}
 function valid(p){return [...p.u,...p.v].every(x=>typeof x==="number"&&Number.isFinite(x)&&x>=0);}
 function sign(v,t){const tol=1e-12*Math.max(1,...v);return v[0]>t*v[1]+tol?1:v[1]>t*v[0]+tol?-1:0;}
 function state(p,t){if(!valid(p))return"hold";if(p.v.every(x=>x===0))return"both_final_zero";const s=sign(p.u,t),q=sign(p.v,t);return !s?(!q?"tie_to_tie":"emergent"):!q?"direction_to_tie":s===q?"retained":"reversed";}
 assert(state(pair("x",[2,1],[0,0]),1)==="both_final_zero","zero");
 assert(state(pair("x",[2,1],[1,2]),1.25)==="reversed","reversal");
 assert(state(pair("x",[2,1],[1,.99]),1.1)==="direction_to_tie","deadband");
 assert(state(pair("x",[null,1],[0,1]),1)==="hold","missing");
 assert(state(pair("x",[2,1],[0,2]),1.25)==="reversed","one-sided");
 const basic=p=>pair(p.A+"|"+p.B,[p.relative_upstream_A,p.relative_upstream_B],[p.relative_cumulative_A,p.relative_cumulative_B]);
 const cough=v=>v.pairs.map(p=>pair(p.D+"|"+p.G,[p.D_mother?.total,p.G_mother?.total],[p.D_mother?.good,p.G_mother?.good],p.hold?null:Math.min(p.D_mother.n_hybrid_rows,p.G_mother.n_hybrid_rows,p.D_mother.n_control_rows,p.G_mother.n_control_rows)));
 const mim=v=>Object.values(v.species_pairs).flatMap(s=>s.pairs.map(p=>pair(p.A+"|"+p.B,[p.A_relative[0],p.B_relative[0]],[p.A_relative[1],p.B_relative[1]],null,{u:[p.A_hybrid[0],p.B_hybrid[0]],v:[p.A_hybrid[1],p.B_hybrid[1]]})));
 const panels={
 Boechera:{scale:"absolute fruit-bearing probability per attempted pollination",variants:{absolute:b.paired.pairs.map(p=>pair(p.stricta_mother+"|"+p.retrofracta_mother,[p.A.fruit_per_flower,p.B.fruit_per_flower],[p.A.viablefruit_per_flower,p.B.viablefruit_per_flower]))}},
 Coughlan:{scale:"same-population H/C visual good seeds per recovered fruit",variants:{mother:cough(c.variants.mother),fruit:cough(c.variants.fruit)}},
 Arabis:{scale:"expected H/C seed yield x germination index (separate cohorts)",variants:Object.fromEntries(Object.entries(a.variants).map(([k,v])=>[k,v.population_pairs.map(basic)]))},
 Eunanus:{scale:"H/C visually good seeds per recorded pollination",variants:{same_mother_batch:e.same_mother_batch.reciprocal_pairs.map(basic),all_attempted_crosses:e.all_attempted_crosses.reciprocal_pairs.map(basic)}},
 Mimulus:{scale:"H/C visually viable seeds per observed fruit",variants:{exclude_self:mim(m.variants.exclude_self),include_self:mim(m.variants.include_self)}}};
 const out={thresholds,floors,panels:{}};
 for(const [name,{scale,variants}] of Object.entries(panels)){
 const lists=Object.values(variants);
 for(const v of lists)assert(new Set(v.map(p=>p.id)).size===v.length,"duplicate "+name);
 const primary=lists[0],lookup=lists.map(v=>new Map(v.map(p=>[p.id,p])));
 const common=primary.filter(p=>lookup.every(v=>v.has(p.id)&&valid(v.get(p.id))));
 const q={scale,primary:Object.keys(variants)[0],variants:Object.fromEntries(Object.entries(variants).map(([k,v])=>[k,{total:v.length,admitted:v.filter(valid).length,held:v.filter(p=>!valid(p)).map(p=>p.id)}])),n_common:common.length,thresholds:{}};
 for(const t of thresholds){
  const counts={};for(const p of primary){const k=state(p,t);counts[k]=(counts[k]??0)+1;}
  assert(Object.values(counts).reduce((x,y)=>x+y,0)===primary.length,"denominator");
  const shared=common.filter(p=>lookup.every(v=>state(v.get(p.id),t)==="reversed"&&sign(v.get(p.id).u,t)===sign(p.u,t))).map(p=>{
   const pv=lookup.map(v=>v.get(p.id)),minBest=Math.min(...pv.map(x=>Math.max(...x.v))),minWorst=Math.min(...pv.map(x=>Math.min(...x.v))),supports=pv.map(x=>x.support);
   return {id:p.id,primary_upstream:p.u,primary_final:p.v,min_best_final:minBest,min_worst_final:minWorst,min_raw_records:supports.every(x=>Number.isFinite(x))?Math.min(...supports):null,raw_order_agrees:p.raw?state(pair(p.id,p.raw.u,p.raw.v),t)==="reversed"&&sign(p.raw.u,t)===sign(p.u,t):null};
  });
  const floorSummary=Object.fromEntries(floors.map(f=>[String(f),{best:shared.filter(p=>p.min_best_final>=f).length,both:shared.filter(p=>p.min_worst_final>=f).length}]));
  const support5=name==="Coughlan"?{n_common:common.filter(p=>lookup.every(v=>Number.isFinite(v.get(p.id).support)&&v.get(p.id).support>=5)).length,shared:shared.filter(p=>p.min_raw_records>=5).map(p=>p.id),both_05:shared.filter(p=>p.min_raw_records>=5&&p.min_worst_final>=.05).map(p=>p.id)}:null;
  q.thresholds[String(t)]={primary_states:counts,shared_reversals:shared.length,shared_both_final_positive:shared.filter(p=>p.min_worst_final>0).length,shared_with_one_final_zero_in_any_variant:shared.filter(p=>p.min_worst_final===0).length,opportunity_floors:floorSummary,support5,raw_order_agrees:name==="Mimulus"?shared.filter(p=>p.raw_order_agrees).length:null,pairs:shared};
 }
 out.panels[name]=q;
 }
 assert(out.panels.Boechera.thresholds["1"].primary_states.both_final_zero===85,"Boechera reconciliation");
 assert(out.panels.Coughlan.thresholds["1.25"].support5.shared.length===1,"Coughlan reconciliation");
 assert(out.panels.Arabis.thresholds["1.25"].shared_reversals===0,"Arabis reconciliation");
 assert(out.panels.Eunanus.n_common===5,"missing Eunanus endpoint");
 return out;
}
const [manifestPath,receiptDir]=process.argv.slice(2);
if(!manifestPath||!receiptDir)throw Error('Usage: node scripts/compare_reciprocal_direction_opportunity.mjs MANIFEST RECEIPT_DIR');
const manifest=JSON.parse(readFileSync(manifestPath,'utf8'));
const data=Object.fromEntries(manifest.inputs.map(p=>{const bytes=readFileSync(join(receiptDir,basename(p.path)));const sha=createHash('sha1').update('blob '+bytes.length).update(Buffer.from([0])).update(bytes).digest('hex');if(sha!==p.sha)throw Error('Git blob mismatch: '+p.name);return [p.name,JSON.parse(bytes.toString('utf8'))];}));
process.stdout.write(JSON.stringify(analyze(data),null,2)+'\n');
