// One passive Mustafar lottery. All identities and cuts remain private.
import {isDeepStrictEqual as same} from 'node:util'
import {cut1641} from './custody1641.mjs'
const part=/^object\/tangible\/loot\/mustafar\/cube_loot\/shared_cube_loot_(imp|reb)([123])\.iff$/
const disk='object/tangible/loot/npc_loot/shared_datadisk_generic.iff'
const id=x=>typeof x==='string'&&/^[1-9]\d{0,18}$/.test(x)&&BigInt(x)>1n&&BigInt(x)<2n**63n
const positive=n=>Number.isSafeInteger(n)&&n>0
const need=(v,k)=>{if(!v)throw Error(k)}
const roles=['initiator','bidder']
const opposite={imperial:'reb',rebel:'imp'}

// view.complete includes nested bag coverage. Read synchronously at the
// original before and settled boundaries. No new observer or query.
export function bag1659(index,view,custody){
  const cut=cut1641(index,view,custody)
  if(!cut.complete)return cut
  const b=cut.binding,seen=new Set([b.actor,b.bag]),lives=new Set([b.actorLife,b.bagLife])
  const roots=[b.bag],rows=[]
  try{
    for(const root of roots){
      for(const o of index.children(root)){
        need(index.get(o.id)===o&&o.parent===root&&id(o.id)&&!seen.has(o.id)&&
          positive(o.life)&&!lives.has(o.life)&&o.ready===true&&o.present===true&&
          typeof o.template==='string'&&/^object\/(?:[\w-]+\/)+shared_[\w-]+\.iff$/.test(o.template)&&
          rows.length<50000,'tree')
        seen.add(o.id);lives.add(o.life);roots.push(o.id)
        rows.push({id:o.id,parent:root,life:o.life,template:o.template,count:o.count??null})
      }
    }
    for(const o of index.values())if(seen.has(o.parent)&&o.parent!==b.actor)
      need(seen.has(o.id)&&o.id!==b.actor&&o.id!==b.bag,'tree')
    return {binding:b,revision:cut.revision,complete:true,rows}
  }catch{return {complete:false,issue:'tree'}}
}

// authenticate verifies original scope, complete ordered cuts, and attribution
// of every supplied server observation to that same kill and lottery.
export function lottery1659(record,authenticate){
  const out={issue:null,issues:[],roll:null,party:null,entry:null,lanes:{},corpse:null,receipt:null}
  function hold(reason){out.issue??=reason;out.issues.push(reason)}
  let stage='authentication'
  try{
    const {job:j,party,entry,roll,lanes,corpse}=structuredClone(authenticate(record))
    stage='binding'
    need(['attempt','generation','build','lottery'].every(k=>typeof j[k]==='string'&&j[k])&&
      j.scene==='mustafar'&&j.endgame===true&&j.eligible===true,'binding')
    const ids=[j.corpse,j.inventory,...roles.flatMap(k=>[j[k].actor,j[k].bag])]
    need(ids.every(id)&&new Set(ids).size===ids.length,'roots')
    for(const k of roles){
      const a=j[k]
      need([a.session,a.peer].every(s=>typeof s==='string'&&s)&&
        [a.actorLife,a.bagLife,a.epoch].every(positive),'lane')
    }
    need(j.initiator.peer!==j.bidder.peer,'peer')
    const {initiator:i,bidder:b}=j
    out.evidence={party:party??null,entry:entry??null,corpse:corpse??null}
    stage='roll'
    if(roll?.corpse===j.corpse&&Number.isInteger(roll.value)&&roll.value>=1&&roll.value<=100){
      out.roll=roll.value
      if(roll.value>10)hold(entry?'roll-conflict':'roll-miss')
    }else if(roll!=null)hold('roll-coverage')
    stage='party'
    const scope=x=>x&&x.corpse===j.corpse&&x.lottery===j.lottery
    if(scope(party)&&party.complete===true&&party.mode==='lottery'&&party.initiator===i.actor&&
       Array.isArray(party.members)&&party.members.length===2&&roles.every(k=>
         party.members.some(m=>m.actor===j[k].actor&&Object.hasOwn(opposite,m.faction)))){
      out.party=Object.fromEntries(roles.map(k=>[k,party.members.find(m=>m.actor===j[k].actor).faction]))
      if(out.party.initiator===out.party.bidder)hold('same-faction')
    }else hold('party')
    stage='entry'
    if(scope(entry)&&id(entry.id)&&!ids.includes(entry.id)&&entry.parent===j.inventory&&
       entry.template===disk&&entry.pending===true){
      out.entry=entry.id
      if(entry.complete!==true||!same(entry.bidders,[b.actor]))hold('sole-bid')
      if(entry.winner!==b.actor)hold('winner')
      if(out.party&&entry.winnerFaction!==out.party.bidder)hold('winner-faction')
    }else hold('pending-entry')
    const old=new Set(),now=new Set()
    for(const k of roles){
      stage=k
      const lane=lanes?.[k],before=lane?.before,after=lane?.settled
      if(![before,after].every(c=>c?.complete===true&&same(c.binding,{...j[k],job:j})&&
         positive(c.revision)&&Array.isArray(c.rows))||after.revision<before.revision){
        hold(k+'-coverage');continue
      }
      const prior=new Map(before.rows.map(o=>[o.id,o]))
      for(const [cut,set] of [[before,old],[after,now]])for(const row of cut.rows){
        need(id(row.id)&&!ids.includes(row.id)&&!set.has(row.id),'membership')
        set.add(row.id)
        if(row.id===out.entry)hold('escaped-entry')
      }
      const retained=new Set(after.rows.map(o=>o.id))
      const changes=after.rows.filter(o=>!same(o,prior.get(o.id)))
      const fragments=changes.filter(o=>part.test(o.template))
      out.lanes[k]={fragments,changes,removed:before.rows.filter(o=>!retained.has(o.id))}
      if(k==='initiator'&&fragments.length)hold('second-recipient')
      if(k==='bidder'){
        if(fragments.length!==1)hold('fragment-count')
        else{
          const x=fragments[0]
          if(x.count!==null&&(!Number.isInteger(x.count)||x.count<0||x.count>1))hold('fragment-quantity')
          if(old.has(x.id)||x.parent!==b.bag||x.id===out.entry||after.revision<=before.revision)hold('receipt-identity')
          else{
            out.receipt={...x,actor:b.actor}
            if(out.party&&part.exec(x.template)[1]!==opposite[out.party.bidder])hold('fragment-family')
          }
        }
      }
    }
    stage='corpse'
    if(!scope(corpse)||corpse.inventory!==j.inventory||corpse.complete!==true||!out.entry||
       corpse.pending!==out.entry)hold('corpse-coverage')
    else{
      out.corpse=corpse
      if(corpse.destroyed!==true||!same(corpse.pendingMoves,[]))hold('pending-path')
      if(!Array.isArray(corpse.parts)||corpse.parts.length!==1)hold('corpse-parts')
      else{
        const x=corpse.parts[0]
        if(!out.receipt||x.id!==out.receipt.id||x.template!==out.receipt.template||
          x.winner!==b.actor||x.from!==j.inventory||x.to!==b.bag||x.delivered!==true)hold('transfer')
      }
    }
  }catch{hold(stage)}
  return out
}
