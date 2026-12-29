// Private, passive projection over one Studio-authenticated original Combine.
// "verified" must bind all joined records, their lifetimes and one causal interval.
import {isDeepStrictEqual as equal} from 'node:util'
const recipes={
  imperial:['reb','rebel',22762,'eow_chugon_cube_imperial_disk',22761],
  rebel:['imp','imperial',22761,'eow_chugon_cube_rebel_disk',22762]
}
const nat=n=>Number.isSafeInteger(n)&&n>=0
const valid=x=>typeof x?.id==='string'&&/^[1-9]\d{0,18}$/.test(x.id)&&BigInt(x.id)>1n&&BigInt(x.id)<2n**63n&&nat(x.life)&&x.life>0
const ref=x=>valid(x)?{id:x.id,life:x.life}:null
// Only the three exact shared asset names in this registered family alias server templates.
const serverPart=t=>typeof t==='string'?t.replace(/^object\/tangible\/loot\/mustafar\/cube_loot\/shared_(cube_loot_(?:imp|reb)[123]\.iff)$/, 'object/tangible/loot/mustafar/cube_loot/$1'):null
const list=x=>Array.isArray(x)?x:[]
const unique=xs=>xs.every(valid)&&new Set(xs.map(x=>x.id)).size===xs.length
export function combine1658(job,record,verified){
  if(typeof verified!=='function'||verified(job,record)!==true)
    return {status:'unverified',action:null,first:{field:'original',expected:true,actual:null}}
  const r=structuredClone(record), issues=[]
  function check(field,expected,actual,known=actual!=null){
    if(!known||!equal(expected,actual)) issues.push({field,expected,actual:actual??null,kind:known?'discrepancy':'unmeasured'})
  }
  const {before:b,selection:s,effect:e,after:a}=r??{}
  function result(){
    return {status:issues.length?issues.some(i=>i.kind==='unmeasured')?'incomplete':'discrepancy':'matched',
      first:issues[0]??null,issues,action:e?.entered??null,sent:s?.sent??null,observed:r}
  }
  check('binding',job,r?.binding)
  for(const k of ['attempt','build','session','evidence']) check(k,true,typeof job?.[k]==='string'&&job[k].length>0,job?.[k]!=null)
  const recipe=Object.hasOwn(recipes,job?.bidder)?recipes[job.bidder]:null
  check('bidder',true,!!recipe,job?.bidder!=null)
  check('identities',true,unique([job?.actor,job?.cube,job?.bag,job?.winner]),[job?.actor,job?.cube,job?.bag,job?.winner].every(valid))
  if(issues.length)return result()
  const [part,faction,slot,name,other]=recipe
  const key='item_eow_'+faction+'_chugon_disk_4'
  const templates=[1,2,3].map(n=>'object/tangible/loot/mustafar/cube_loot/cube_loot_'+part+n+'.iff')
  let order=-1
  for(const [phase,x] of Object.entries({before:b,selection:s,effect:e,after:a})){
    for(const k of ['actor','cube'])check(phase+'.'+k,ref(job[k]),ref(x?.[k]))
    check(phase+'.order',true,x?.order>order,nat(x?.order))
    if(nat(x?.order))order=x.order
  }
  for(const [phase,x] of Object.entries({before:b,after:a})){
    check(phase+'.bag',ref(job.bag),ref(x?.bag))
    check(phase+'.complete',true,x?.complete)
    check(phase+'.owned',true,x?.owned)
    check(phase+'.inventory',true,unique(list(x?.inventory)),Array.isArray(x?.inventory))
    check(phase+'.parts',true,unique(list(x?.parts)),Array.isArray(x?.parts))
  }
  check('before.active',true,b?.active)
  check('before.registered',key,b?.registered)
  check('selection.sent',true,s?.sent)
  check('selection.once',true,s?.once)
  check('selection.menu',111,s?.menu)
  check('effect.entered',true,e?.entered)
  check('effect.selection',s?.order,e?.selection)
  check('effect.active',true,e?.active)
  check('effect.recipe',key,e?.recipe)
  check('after.settled',true,a?.settled)
  const inputs=list(b?.parts), remaining=list(a?.parts), consumed=list(e?.consumed)
  check('trio',templates,inputs.map(p=>serverPart(p?.template)).sort(),Array.isArray(b?.parts)&&inputs.every(p=>p?.template))
  check('winner.identity',true,inputs.some(p=>equal(ref(p),ref(job.winner))),b?.complete===true&&unique(inputs))
  check('winner.actor',job.actor.id,job.winner.actor)
  check('winner.template',serverPart(job.winner.template),serverPart(inputs.find(p=>equal(ref(p),ref(job.winner)))?.template))
  check('input.identities',true,unique([job.actor,job.bag,job.cube,...inputs]),inputs.every(valid))
  check('selection.parts',true,Array.isArray(s?.parts)&&s.parts.length===3&&inputs.every(p=>s.parts.some(q=>equal(ref(p),ref(q)))),Array.isArray(s?.parts))
  check('consumed.length',3,e?.consumed?.length,Array.isArray(e?.consumed))
  check('consumed.unique',true,unique(consumed),Array.isArray(e?.consumed))
  const survivors=[]
  for(const p of inputs.slice(0,3)){
    const field='part.'+p?.id
    const c=consumed.find(x=>equal(ref(x),ref(p)))
    check(field+'.parent',job.cube.id,p?.parent)
    check(field+'.units',true,p?.units>0,nat(p?.units))
    check(field+'.decrement',1,c?.units)
    if(p?.units===1)check(field+'.retired',true,c?.retired)
    if(p?.units>1){
      survivors.push(ref(p))
      const left=remaining.find(x=>equal(ref(p),ref(x)))
      check(field+'.retired',false,c?.retired)
      check(field+'.remaining',p.units-1,left?.units)
      check(field+'.template',serverPart(p.template),serverPart(left?.template))
      check(field+'.custody',job.cube.id,left?.parent)
    }
  }
  check('remaining',survivors.length,a?.parts?.length,Array.isArray(a?.parts))
  const prior=list(b?.inventory),now=list(a?.inventory)
  const added=now.filter(x=>!prior.some(y=>equal(ref(x),ref(y))))
  check('newItems',1,added.length,Array.isArray(b?.inventory)&&Array.isArray(a?.inventory))
  const out=added.find(x=>equal(ref(x),ref(e?.output)))
  check('effect.output',true,valid(e?.output),e?.output!=null)
  check('generated',ref(e?.output),ref(added.length===1?added[0]:out))
  check('generated.fresh',true,unique([job.actor,job.bag,job.cube,...inputs,e?.output]),valid(e?.output))
  check('generated.key',key,e?.output?.key)
  check('output.key',key,out?.key)
  check('output.bag',job.bag.id,out?.parent)
  check('output.units',1,out?.units)
  check('output.template','object/tangible/loot/npc_loot/datadisk_generic.iff',
    out?.template==='object/tangible/loot/npc_loot/shared_datadisk_generic.iff'?'object/tangible/loot/npc_loot/datadisk_generic.iff':out?.template)
  check('slot.initial',0,b?.slots?.[slot])
  check('slot.name',name,e?.credit?.name)
  check('slot.id',slot,e?.credit?.id)
  check('slot.delta',1,e?.credit?.delta)
  check('slot.observed',1,e?.credit?.after)
  check('slot.settled',1,a?.slots?.[slot])
  check('opposite.initial',true,nat(b?.slots?.[other]),b?.slots?.[other]!=null)
  check('opposite.settled',b?.slots?.[other],a?.slots?.[other])
  return result()
}
