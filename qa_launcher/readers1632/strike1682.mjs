// Private, one encounter. Reuse the original complete inventory observer.
export {bag1659 as bag1682} from './lottery1659.mjs'
import {isDeepStrictEqual as same} from 'node:util'
const disk='object/tangible/loot/npc_loot/datadisk_generic.iff'
const key=/^item_eow_(imperial|rebel)_data_disk_([1-5])$/
const aug=/^object\/tangible\/component\/weapon\/new_weapon\/enhancement_(melee|ranged)_slot_one_s(0[1-9]|1[0-8])\.iff$/
const oid=x=>typeof x==='string'&&/^[1-9]\d{0,18}$/.test(x)&&BigInt(x)>1n&&BigInt(x)<2n**63n
const pos=n=>Number.isSafeInteger(n)&&n>0
const text=x=>typeof x==='string'&&x.length>0
const units=x=>x===0?1:x
const shared=x=>x.replace(/[^/]+$/,'shared_$&')
const blank=()=>({grant:null,corpse:null,distribution:null,received:null,issue:null})
export function strike1682(record,authenticate){
  const report={augmentation:blank(),disk:blank(),issue:null}
  let stage='authentication'
  function need(ok,k){stage=k;if(!ok)throw Error()}
  try{
    const {job:j,captures,distribution:d,lanes}=structuredClone(authenticate(record))
    stage='binding'
    const roots=[j.leader,j.inventory,j.group]
    need(roots.every(oid)&&new Set(roots).size===3&&j.endgame===true&&
      [j.attempt,j.build,j.generation,j.encounter,j.leaderLife,j.inventoryLife].every(text)&&
      ['imperial','rebel'].includes(j.faction),'binding')
    need(Array.isArray(captures)&&captures.every((e,i)=>same(e.job,j)&&pos(e.ordinal)&&
      (!i||e.ordinal>captures[i-1].ordinal)),'capture-order')
    const rows=p=>captures.filter(x=>x.phase===p)
    function cut(phase){
      const events=rows(phase),e=events[0]
      need(events.length===1&&e.authoritative===true&&e.leader===j.leader&&e.inventory===j.inventory&&
        e.flag===1&&e.faction===j.faction&&e.complete===true&&Array.isArray(e.rows)&&
        new Set(e.rows.map(x=>x.id)).size===e.rows.length&&
        e.rows.every(x=>oid(x.id)&&!roots.includes(x.id)&&text(x.template))&&
        (phase==='before'||e.credit===j.group),phase+'-coverage')
      return e
    }
    for(const [name,out] of [['augmentation',report.augmentation],['disk',report.disk]]){
      try{
        const isDisk=name==='disk'
        stage=name+'-source'
        if(!rows(isDisk?'created':'before').length){
          if(isDisk&&rows('corpse').length===1&&cut('corpse').rolled===true)
            stage='disk-rolled-no-create-observed'
          throw Error()
        }
        const origin=cut(isDisk?'created':'before')
        if(isDisk&&rows('before').length===1)
          need(rows('before')[0].ordinal<origin.ordinal,'death-order')
        need(oid(origin.award),'no-award-observed')
        const x=origin.rows.find(o=>o.id===origin.award)
        need(x,'grant-identity')
        out.grant=x
        if(isDisk){
          need(origin.rolled===true&&x.template===disk&&key.exec(x.key)?.[1]===j.faction&&
            x.key===origin.requested&&[0,1].includes(x.count),'numbered-key')
        }else need(aug.test(x.template),'slot-one')
        const body=cut('corpse')
        need(body.ordinal>origin.ordinal,'corpse-order')
        const item=body.rows.find(o=>o.id===x.id)
        need(item&&item.template===x.template&&item.count===x.count,'retention')
        out.corpse=item
        if(isDisk)need(body.rolled===true&&item.key===x.key&&
          body.rows.filter(o=>key.test(o.key)).length===1,'numbered-corpse')
        else need(body.rows.filter(o=>aug.test(o.template)).length===1,'augmentation-ambiguity')
        need(d&&same(d.job,j)&&d.complete===true&&d.ordinary===true&&d.group===j.group&&
          pos(d.ordinal)&&d.ordinal>body.ordinal&&Array.isArray(d.members)&&d.members.length>1&&
          d.members.every(oid)&&new Set(d.members).size===d.members.length&&
          Array.isArray(d.pool)&&Array.isArray(d.moves),'distribution-coverage')
        need(d.pool.filter(v=>v===x.id).length===1,'pool')
        const moves=d.moves.filter(m=>m.id===x.id)
        need(moves.length===1&&moves[0].from===j.inventory&&moves[0].success===true&&
          d.members.includes(moves[0].actor)&&oid(moves[0].to),'recipient')
        const m=moves[0]
        out.distribution=m
        need(Array.isArray(lanes),'party-coverage')
        const recipients=[m.actor,...d.members.filter(a=>a!==m.actor)]
        const dest=m.merge?.destination??x.id
        for(const actor of recipients){
          const matches=lanes.filter(l=>l.owner?.actor===actor)
          need(matches.length===1,'party-member')
          const {before,after,owner}=matches[0]
          need(oid(owner.bag)&&[owner.epoch,owner.actorLife,owner.bagLife].every(pos)&&
            text(owner.session)&&text(owner.peer)&&[before,after].every(v=>v?.complete===true&&
            same(v.binding,{...owner,job:j})&&pos(v.revision)&&Array.isArray(v.rows))&&
            after.revision>=before.revision,'bag-coverage')
          need(!before.rows.some(o=>o.id===x.id),'old-id')
          if(actor!==m.actor){
            need(!after.rows.some(o=>o.id===x.id||o.id===dest),'second-owner')
            continue
          }
          const held=after.rows.find(o=>o.id===dest)
          need(m.to===owner.bag&&after.revision>before.revision&&held?.parent===owner.bag&&
            held.template===shared(x.template)&&pos(held.life),'settled-item')
          if(m.merge){
            const prior=before.rows.find(o=>o.id===dest),z=m.merge
            need(isDisk&&oid(dest)&&dest!==x.id&&z.source===x.id&&z.key===x.key&&
              z.destinationKey===x.key&&z.destroyed===true&&!after.rows.some(o=>o.id===x.id)&&
              prior?.template===held.template&&prior.life===held.life&&Number.isInteger(prior.count)&&
              prior.count>=0&&held.count===units(prior.count)+1,'stack-link')
          }else if(isDisk)need([0,1].includes(held.count),'disk-quantity')
          out.received={actor,bag:owner.bag,item:held}
        }
        need(lanes.length===d.members.length&&new Set(lanes.map(l=>l.owner.bag)).size===lanes.length&&
          new Set(lanes.map(l=>l.owner.peer)).size===lanes.length,'party-coverage')
        need(out.received,'receipt')
      }catch{out.issue=stage}
    }
  }catch{report.issue=stage}
  return report
}
