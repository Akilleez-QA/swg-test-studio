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
  // Both complete bag1659 trees, with direct bag and direct cube projections.
  // No owner or destination is inferred from missing children.
  const placement=e?.placed, output=e?.output
  const disk='object/tangible/loot/npc_loot/datadisk_generic.iff'
  const canonical=t=>t==='object/tangible/loot/npc_loot/shared_datadisk_generic.iff'?disk:t
  const now=list(a?.inventory)
  const trees=[]
  check('uninterrupted',true,r?.uninterrupted)
  for(const [phase,x] of [['before',b],['after',a]]){
    const cut=x?.cut,owner=cut?.binding,rows=cut?.rows
    check(phase+'.cut',true,cut?.complete)
    if(!Array.isArray(rows)||rows.length>50000||!owner){
      check(phase+'.tree',true,false,false);return result()
    }
    for(const [k,v] of Object.entries({actor:job.actor.id,actorLife:job.actor.life,bag:job.bag.id,bagLife:job.bag.life,session:job.session}))
      check(phase+'.owner.'+k,v,owner[k])
    for(const k of ['attempt','build','generation'])check(phase+'.job.'+k,job[k],owner.job?.[k],!!job[k]&&!!owner.job?.[k])
    check(phase+'.bidder',owner,{...owner.job?.bidder,job:owner.job},!!owner.job?.bidder)
    check(phase+'.scene','mustafar',owner.job?.scene)
    check(phase+'.peer',true,typeof owner.peer==='string'&&!!owner.peer&&nat(owner.epoch)&&owner.epoch>0,owner.peer!=null&&owner.epoch!=null)
    check(phase+'.revision',true,cut.revision>0,nat(cut.revision))
    const index=new Map(),lives=new Set([job.actor.life,job.bag.life])
    for(const o of rows){
      if(!valid(o)||index.has(o.id)||lives.has(o.life)||[job.actor.id,job.bag.id].includes(o.id)||
        (o.parent!==job.bag.id&&!index.has(o.parent))){
        check(phase+'.tree',true,false);return result()
      }
      index.set(o.id,o);lives.add(o.life)
    }
    const root=index.get(job.cube.id)
    check(phase+'.root',ref(job.cube),ref(root))
    check(phase+'.cubeTemplate','object/tangible/container/loot/shared_som_cube.iff',root?.template)
    const chain=[]
    for(let o=root;o;o=index.get(o.parent))chain.push(ref(o))
    trees.push({index,chain,lives})
    for(const [label,parent] of [['inventory',job.bag.id],['parts',job.cube.id]]){
      const projected=list(x[label])
      check(phase+'.'+label+'.size',rows.filter(o=>o.parent===parent).length,projected.length)
      for(const item of projected){
        const original=index.get(item?.id)
        check(phase+'.'+label+'.life',ref(item),ref(original))
        check(phase+'.'+label+'.parent',parent,original?.parent)
        check(phase+'.'+label+'.observedParent',parent,item?.parent)
        if(parent===job.cube.id && original?.count!=null)
          check(phase+'.units.'+original.id,item?.units,Math.max(1,original.count),nat(original.count))
        if(parent===job.cube.id && item?.id!==output?.id)
          check(phase+'.partTemplate',serverPart(original?.template),serverPart(item?.template))
      }
    }
  }
  const [old,current]=trees
  check('owner.continuity',b.cut.binding,a.cut.binding)
  check('cube.continuity',old.chain,current.chain)
  check('revision.advanced',true,a.cut.revision>b.cut.revision)
  check('effect.output',true,valid(output),output!=null)
  check('generated.fresh',true,valid(output)&&!old.index.has(output.id)&&!old.lives.has(output.life)
    &&unique([job.actor,job.bag,job.cube,...inputs,output]),valid(output))
  check('generated.key',key,output?.key)
  check('generated.template',disk,canonical(output?.template))
  check('generated.origin',job.bag.id,output?.parent)
  check('placed.identity',ref(output),ref(placement))
  check('placed.key',key,placement?.key)
  check('placed.template',disk,canonical(placement?.template))
  check('placed.destination',true,[job.cube.id,job.bag.id].includes(placement?.parent),placement?.parent!=null)
  const added=[...current.index.values()].filter(o=>!equal(ref(o),ref(old.index.get(o.id))))
  check('newItems',1,added.length)
  check('generated',ref(output),ref(added[0]))
  const found=current.index.get(output?.id)
  check('settled.identity',ref(output),ref(found))
  check('settled.parent',placement?.parent,found?.parent)
  check('settled.template',disk,canonical(found?.template))
  if(found?.count!=null)check('settled.count',1,Math.max(1,found.count),nat(found.count))
  const candidates=[...now,...remaining].filter(o=>valid(output)&&o?.id===output.id)
  check('output.unique',1,candidates.length)
  const out=candidates[0]
  check('output.identity',ref(output),ref(out))
  check('output.key',key,out?.key)
  check('output.parent',placement?.parent,out?.parent)
  check('output.units',1,out?.units)
  check('output.template',disk,canonical(out?.template))
  check('remaining',survivors.length+(placement?.parent===job.cube.id?1:0),a?.parts?.length,Array.isArray(a?.parts))
  for(const p of inputs)if(valid(p)&&p.units===1)check('retired.'+p.id,false,current.index.has(p.id))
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
