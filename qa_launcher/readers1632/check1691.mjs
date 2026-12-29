import assert from 'node:assert/strict'
import {hunt1691,huntBag1691} from './hunt1691.mjs'
import {custody} from '../../swg_test_studio/custody.mjs'
const a={actor:'11',bag:'12',session:'one',peer:'solo',actorLife:1,bagLife:2,epoch:1}
function record(ticket,suffix,slot,merge){
 const key='eow_scavenger_collection_'+suffix
 const template='object/tangible/loot/creature_loot/collections/eow_'+suffix+(ticket==='904'?'_scale':'')+'.iff'
 const shared=template.replace('/eow_','/shared_eow_')
 const job={ticket,key,slot,template,owner:a,attempt:'a',generation:'g',build:'b',encounter:'e',corpse:'21',
  inventory:'22',corpseLife:'c',inventoryLife:'i',eligible:true,endgame:true}
 const base={job,corpse:'21',inventory:'22',complete:true,authoritative:true,credit:'11',
  rows:[{id:'31',key,template,count:0}]}
 const captures=[{...base,phase:'created',ordinal:1,award:'31',requested:key},{...base,phase:'corpse',ordinal:2}]
 const edge={id:'31',from:'22',to:'12',actor:'11',success:true}
 if(merge)edge.merge={source:'31',destination:'32',key,destinationKey:key,destroyed:true}
 const distribution={job,ordinal:4,ordinary:true,complete:true,credit:'11',pool:['31'],moves:[edge]}
 function cut(after){
  const i=new Map()
  i.children=p=>[...i.values()].filter(o=>o.parent===p)
  function add(id,parent,life,template,arrangement=-1,count=0){
    i.set(id,{id,parent,life,template,arrangement,count,ready:true,present:true})
  }
  add('11','0',1,'object/creature/player/shared_human_female.iff')
  add('12','11',2,'object/tangible/inventory/shared_character_inventory.iff',1)
  if(merge||after)add(merge?'32':'31','12',3,shared,-1,merge&&after?2:0)
  return {...huntBag1691(i,{binding:{...a,job},revision:after?2:1,complete:true,ordinary:true,current:true},custody),ordinal:after?5:3}
 }
 return {job,captures,distribution,lane:{owner:a,before:cut(false),after:cut(true)}}
}
const read=r=>hunt1691(r,x=>x)
for(const args of [['904','blackscale',22703],['908','hutt_transponder',22707],['909','blacksun_scanner',22708],['910','huurton_tooth',22704]]){
 for(const merge of [false,true]){
  const o=read(record(...args,merge))
  assert.equal(o.issue,null)
  assert.equal(o.received.source,'31')
  assert.equal(o.received.item.id,merge?'32':'31')
  assert.equal(o.received.item.count,merge?2:0)
 }
 for(const mutate of [
  r=>r.captures.shift(),r=>r.captures[1].credit='13',r=>r.captures[0].award='99',
  r=>r.captures[1].inventory='23',r=>r.captures[0].requested='other',r=>r.job.slot++,
  r=>r.distribution.moves.push(r.distribution.moves[0]),r=>r.distribution.moves[0].actor='14',
  r=>r.distribution.moves[0].success=false,r=>r.lane.after.ordinal=3,r=>r.lane.after.complete=false,
  r=>r.lane.after.rows[0].parent='14',r=>r.lane.after.rows[0].count=3,r=>r.lane.before.rows[0].life++,
  r=>r.distribution.moves[0].merge.destroyed=false,r=>r.distribution.moves[0].merge.destinationKey='other']){
  const r=record(...args,true)
  mutate(r)
  const o=read(r)
  assert.ok(o.issue)
  assert.equal(o.received,null)
 }
}
console.log('4 families, 8 direct/merged receipts, 64 holds')
