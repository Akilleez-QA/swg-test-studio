// One original ordinary solo pickup. No action, roll or collection verdict.
import {isDeepStrictEqual as same} from 'node:util'
export {bag1659 as huntBag1691} from './lottery1659.mjs'
const kinds={
  '904':['blackscale','blackscale_scale',22703],
  '908':['hutt_transponder','hutt_transponder',22707],
  '909':['blacksun_scanner','blacksun_scanner',22708],
  '910':['huurton_tooth','huurton_tooth',22704]
}
const id=x=>typeof x==='string'&&/^[1-9]\d{0,18}$/.test(x)&&BigInt(x)>1n&&BigInt(x)<2n**63n
const pos=x=>Number.isSafeInteger(x)&&x>0
const text=x=>typeof x==='string'&&!!x.trim()
const units=n=>n===0?1:n

// authenticate binds the job, original issuance and ordered cuts to one
// uninterrupted encounter and verifies real solo rights and source mapping.
export function hunt1691(record,authenticate){
  const out={issue:null,issued:null,corpse:null,move:null,received:null}
  let stage='authentication'
  function need(ok,why){stage=why;if(!ok)throw Error()}
  try{
    const {job:j,captures,distribution:d,lane}=structuredClone(authenticate(record))
    stage='job'
    const a=j.owner, roots=[j.corpse,j.inventory,a.actor,a.bag]
    need(roots.every(id)&&new Set(roots).size===4&&j.endgame===true&&j.eligible===true&&
      [j.attempt,j.generation,j.build,j.encounter,j.corpseLife,j.inventoryLife,a.session,a.peer].every(text)&&
      [a.actorLife,a.bagLife,a.epoch].every(pos)&&typeof j.ticket==='string'&&Object.hasOwn(kinds,j.ticket),'job')
    const [suffix,file,slot]=kinds[j.ticket]
    const key='eow_scavenger_collection_'+suffix
    const prefix='object/tangible/loot/creature_loot/collections/'
    const template=prefix+'eow_'+file+'.iff',shared=prefix+'shared_eow_'+file+'.iff'
    need(j.key===key&&j.template===template&&j.slot===slot,'mapping')
    function cut(name){
      const rows=captures.filter(e=>e.phase===name),e=rows[0]
      need(rows.length===1&&same(e.job,j)&&pos(e.ordinal)&&e.corpse===j.corpse&&
        e.inventory===j.inventory&&e.complete===true&&e.authoritative===true&&Array.isArray(e.rows)&&
        e.rows.every(o=>id(o.id)&&!roots.includes(o.id))&&new Set(e.rows.map(o=>o.id)).size===e.rows.length,
        name+'-coverage')
      return e
    }
    stage='captures'
    const c=cut('created')
    need(c.requested===key&&id(c.award),'factory-result')
    const x=c.rows.find(o=>o.id===c.award)
    need(x?.key===key&&x.template===template&&[0,1].includes(x.count),'issued-unit')
    out.issued=x
    const body=cut('corpse')
    need(body.ordinal>c.ordinal&&captures.length===2&&body.credit===a.actor,'corpse-credit')
    const pool=body.rows.filter(o=>o.key===key||o.template===template||o.id===x.id)
    need(pool.length===1&&same(pool[0],x),'corpse-unit')
    out.corpse=pool[0]
    need(d&&same(d.job,j)&&d.complete===true&&d.ordinary===true&&d.credit===a.actor&&
      pos(d.ordinal)&&d.ordinal>body.ordinal&&Array.isArray(d.pool)&&d.pool.filter(v=>v===x.id).length===1&&
      Array.isArray(d.moves),'distribution')
    const edges=d.moves.filter(m=>m.id===x.id),m=edges[0]
    need(edges.length===1&&m.success===true&&m.from===j.inventory&&m.actor===a.actor&&m.to===a.bag,'pickup')
    out.move=m
    const before=lane?.before,after=lane?.after
    need(same(lane?.owner,a)&&[before,after].every(c=>c?.complete===true&&same(c.binding,{...a,job:j})&&
      pos(c.revision)&&pos(c.ordinal)&&Array.isArray(c.rows)&&new Set(c.rows.map(o=>o.id)).size===c.rows.length)&&
      before.ordinal<d.ordinal&&d.ordinal<after.ordinal&&after.revision>before.revision,'bag-coverage')
    need(!before.rows.some(o=>o.id===x.id),'old-source')
    const z=m.merge,dest=z==null?x.id:z.destination
    const held=after.rows.find(o=>o.id===dest)
    need(id(dest)&&!roots.includes(dest)&&held?.parent===a.bag&&held.template===shared&&
      pos(held.life)&&Number.isSafeInteger(held.count)&&held.count>=0,'settled-item')
    if(z!=null){
      const prev=before.rows.find(o=>o.id===dest)
      need(dest!==x.id&&z.source===x.id&&z.key===key&&z.destinationKey===key&&z.destroyed===true&&
        !after.rows.some(o=>o.id===x.id)&&prev?.life===held.life&&prev.parent===a.bag&&
        prev.template===shared&&Number.isSafeInteger(prev.count)&&prev.count>=0&&
        held.count===units(prev.count)+1,'stack-link')
    }else need(units(held.count)===1,'quantity')
    out.received={job:j,actor:a.actor,bag:a.bag,item:held,source:x.id,key,slot,revision:after.revision,ordinal:after.ordinal}
  }catch{out.issue=stage}
  return out
}
