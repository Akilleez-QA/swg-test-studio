// Synchronous private inventory witnesses for pair1574 only. Studio authenticates
// both lane owners, the issued IDs, peer reservation and trade state. No sends.
import {isDeepStrictEqual as same} from 'node:util'

const templates = [
  'object/tangible/event_perk/shared_halloween_bat_pheromone.iff',
  'object/tangible/event_perk/shared_halloween_spider_pheromone.iff',
  'object/tangible/veteran_reward/shared_item_trick_treat_2.iff'
]
const valid = s => typeof s === 'string' && /^[1-9][0-9]{0,18}$/.test(s) && BigInt(s)<2n**63n
const positive = n => Number.isSafeInteger(n) && n>0
const live = o => o?.ready===true && o.present===true && o.visible!==false && positive(o.life)
export function inventory1613(grant,lanes,{now,outOfTrade}) {
  const g=structuredClone(grant)
  let first, initial, spent=false, last=g.openedAt
  function need(ok,field,expected=true,actual=null) {
    if(!ok) {
      first??={field,expected,actual}
      throw Error('inventory1613-'+first.field)
    }
  }
  function observe(ids,reservation,final) {
    need(!first && !spent,'order')
    if(final) {
      spent=true
      need(initial && typeof reservation?.key==='string' && reservation.key.length>0,'reservation')
    }
    const all=[g.a.actor,g.b.actor,g.a.bag,g.b.bag,...ids]
    need(g.ticket==='SWG-1198' && Array.isArray(ids) && all.length===7 &&
      all.every(valid) && new Set(all).size===7 && (!initial || same(initial.ids,ids)),'issued-order')
    const views={a:lanes.actor.view(),b:lanes.partner.view()}
    need(views.a.index!==views.b.index && views.a.peer!==views.b.peer,'distinct')
    const roots=[], rows=[], departed=[], directB=[], life=[]
    for(const r of ['a','b']) {
      const v=views[r], p=g[r], index=v.index, owner=final?r==='b':r==='a'
      need(v.actor===p.actor && v.session===p.session && v.generation===g.generation &&
        v.attempt===g.attempt && v.current===true && v.ordinary===true && v.clear===true &&
        v.scene==='tatooine' && positive(v.epoch) && typeof v.peer==='string' && v.peer.length,r+'.binding')
      need(v.complete===true,r+'.complete',true,v.complete)
      const actor=index.get(p.actor),bag=index.get(p.bag)
      need(live(actor) && live(bag) && bag.parent===p.actor,r+'.root')
      roots.push([v.peer,v.epoch,actor.life,bag.life])
      const direct=new Map()
      for(const o of index.children(p.bag)) {
        need(direct.size<50000 && o.parent===p.bag && index.get(o.id)===o &&
          !direct.has(o.id) && live(o),r+'.children')
        direct.set(o.id,o)
        if(templates.includes(o.template)) need(owner && ids.includes(o.id),r+'.extra')
      }
      let seen=0,count=0
      for(const o of index.values()) {
        need(++seen<=50000,r+'.size')
        if(o.parent===p.bag) {
          need(direct.get(o.id)===o,r+'.membership')
          count++
        }
      }
      need(count===direct.size,r+'.cardinality',direct.size,count)
      for(const [i,id] of ids.entries()) {
        const o=index.get(id), tag=r+'.unit'+i
        if(!owner) {
          need(!direct.has(id) && (!o || (o.parent!==p.bag && o.parent!==p.actor)),tag+'.residual')
          if(final) departed.push(id)
          continue
        }
        need(live(o) && o.id===id && direct.get(id)===o && o.arrangement===-1,tag+'.direct')
        need(o.template===templates[i],tag+'.template',templates[i],o.template)
        if(i<2 && o.count!==undefined) need(o.count===1,tag+'.count',1,o.count)
        if(!final) life.push(o.life)
        else {
          directB.push(o.id)
          const {parent,arrangement,ready,present}=o
          rows.push({id:o.id,parent,arrangement,ready,present})
        }
      }
      if(final) {
        const out=outOfTrade?.(r,v,reservation)
        need(out===true,r+'.outOfTrade',true,typeof out==='boolean'?out:null)
      }
    }
    const at=now()
    need(Number.isSafeInteger(at) && at>=last && at<g.expiresAt,'clock',[last,g.expiresAt],at)
    last=at
    if(initial) need(same(initial.roots,roots),'root-lifetime')
    if(final) return {at,bothOut:true,departed,directB,rows}
    if(initial) need(same(initial.life,life),'unit-lifetime',initial.life,life)
    initial??={ids:[...ids],roots,life}
    return true
  }
  function run(ids,reservation,final) {
    try {return observe(ids,reservation,final)}
    catch(e) {
      first??={field:'provider',expected:'readable current views',actual:String(e?.message??e)}
      if(final) throw e
      return false
    }
  }
  return Object.freeze({held:ids=>run(ids,null,false),
    settled:(reservation,ids)=>run(ids,reservation,true),issue:()=>structuredClone(first??null)})
}
