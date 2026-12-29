// Private passive cuts only. The saved raid origin and loot interpretation
// remain with W10. No transport, trade controls or event-state predicate.
import {isDeepStrictEqual as same} from 'node:util'
import {cut1641} from './custody1641.mjs'
const id=x=>typeof x==='string'&&/^[1-9]\d{0,18}$/.test(x)&&BigInt(x)>1n&&BigInt(x)<2n**63n
const pos=x=>Number.isSafeInteger(x)&&x>0
const text=x=>typeof x==='string'&&x.length>0
const shared=x=>typeof x==='string'&&/^object\/(?:[\w-]+\/)+shared_[\w-]+\.iff$/.test(x)
const path=n=>'object/tangible/item/shared_rare_loot_chest_'+n+'.iff'

// Existing observer invokes at the original direct-bag boundaries only.
export function bag1665(index,view,custody){
  const c=cut1641(index,view,custody)
  if(!c.complete)return c
  return {binding:c.binding,complete:true,revision:c.revision,children:c.children}
}

function delta(before,after){
  const added=[],removed=[],changed=[]
  for(const [key,x] of before){
    const y=after.get(key)
    if(!y)removed.push(x)
    else if(!same(x,y))changed.push({before:x,after:y})
  }
  for(const [key,x] of after)if(!before.has(key))added.push(x)
  return {added,removed,changed}
}

export function chest1665(record,authenticate){
  const out={issue:null,award:null,pickup:null,handoff:null,opener:null,changes:null,
    removedFromBag:null,destroyed:null,items:[],observed:null}
  let stage='authentication'
  function need(ok,field){stage=field;if(!ok)throw Error()}
  try{
    const {job,award,pickup,handoff,opening,settled}=structuredClone(authenticate(record))
    stage='binding'
    const {winner:w,recipient:r,chest,quality,corpse,inventory}=job
    const transferred=w.actor!==r.actor
    const roots=[chest,corpse,inventory,w.actor,w.bag,...(transferred?[r.actor,r.bag]:[])]
    need([job.attempt,job.build,job.generation,job.raid].every(text)&&id(job.controller)&&pos(job.ordinal)&&
      roots.every(id)&&new Set(roots).size===roots.length&&[1,2,3].includes(quality)&&
      [w,r].every(o=>[o.actorLife,o.bagLife,o.epoch].every(pos)&&o.actorLife!==o.bagLife&&
        text(o.session)&&text(o.peer))&&(transferred?w.peer!==r.peer:same(w,r)),'binding')
    const bound=e=>same(e?.job,job)&&e.chest===chest&&pos(e.sequence)
    const row=award?.row
    need(same(award?.job,job)&&pos(award.sequence)&&award.ordinal===job.ordinal&&
      row?.chest===chest&&row.inventory===inventory&&row.holder===corpse&&
      row.quality===quality&&row.reservationPresent===true&&row.reserved===w.actor&&row.player===w.actor&&row.target===corpse&&row.controller===job.controller&&
      row.template===path(quality).replace('/shared_','/')&&row.key==='rare_loot_chest_quality_'+quality,'award')
    out.award=row
    function bag(c,o,key){
      need(c?.complete===true&&same(c.binding,{...o,job})&&pos(c.revision)&&Array.isArray(c.children),key)
      const m=new Map(),lives=new Set([o.actorLife,o.bagLife])
      for(const x of c.children){
        need(id(x.id)&&!m.has(x.id)&&(!roots.includes(x.id)||x.id===chest)&&pos(x.life)&&
          !lives.has(x.life)&&shared(x.template)&&(x.count===null||Number.isInteger(x.count)),key)
        m.set(x.id,x);lives.add(x.life)
      }
      return m
    }
    function receive(e,owner,prior,key){
      need(bound(e)&&e.sequence>prior&&e.to===owner.bag&&e.recipient===owner.actor&&
        e.complete===true&&e.moved===true,key)
      const a=bag(e.before,owner,key+'-before'),b=bag(e.after,owner,key+'-after')
      need(e.after.revision>e.before.revision&&!a.has(chest)&&b.get(chest)?.template===path(quality),key+'-item')
      return {actor:owner.actor,bag:owner.bag,item:b.get(chest),changes:delta(a,b)}
    }
    need(pickup?.from===inventory,'pickup-source')
    out.pickup=receive(pickup,w,award.sequence,'pickup')
    let held=out.pickup,last=pickup
    if(transferred){
      need(handoff?.from===w.bag&&handoff.sender===w.actor,'handoff-source')
      const released=bag(handoff.released,w,'sender')
      need(handoff.released.revision>pickup.after.revision&&!released.has(chest)&&
        handoff.senderLife===held.item.life,'release')
      held=receive(handoff,r,pickup.sequence,'handoff')
      out.handoff={...held,senderChanges:delta(bag(pickup.after,w,'sender-before'),released)}
      last=handoff
    }else need(handoff==null,'unexpected-handoff')
    need(bound(opening)&&opening.sequence>last.sequence&&opening.actor===r.actor&&
      opening.action==='ITEM_USE'&&opening.life===held.item.life,'opening')
    const pre=bag(opening.before,r,'open-before')
    need(opening.before.revision>=last.after.revision&&same(pre.get(chest),held.item)&&
      (opening.before.revision!==last.after.revision||same(opening.before,last.after)),'chest-life')
    out.opener={actor:r.actor,bag:r.bag,item:held.item}
    need(bound(settled)&&settled.sequence>opening.sequence&&settled.actor===r.actor&&
      settled.openSequence===opening.sequence&&settled.complete===true,'settlement')
    const after=bag(settled.after,r,'open-after')
    need(settled.after.revision>opening.before.revision,'settled-revision')
    out.changes=delta(pre,after)
    out.removedFromBag=!after.has(chest)
    out.destroyed=typeof settled.destroyed==='boolean'?settled.destroyed:null
    out.observed=settled.items??null
    need(out.removedFromBag&&out.destroyed===true,'chest-consumption')
    // Original showLootBox IDs only. An unrelated new direct child is not an award.
    need(Array.isArray(settled.items)&&settled.items.length>0,'loot-list')
    const seen=new Set()
    for(const k of settled.items){
      const x=after.get(k),old=pre.get(k)
      need(id(k)&&!seen.has(k)&&!roots.includes(k)&&x,'loot-owner')
      need(!old||(old.life===x.life&&old.template===x.template&&
        Number.isInteger(old.count)&&Number.isInteger(x.count)&&x.count>old.count),'loot-change')
      seen.add(k)
      out.items.push({item:x,previous:old??null})
    }
  }catch{out.issue=stage}
  return out
}
