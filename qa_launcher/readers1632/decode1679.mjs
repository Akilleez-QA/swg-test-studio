// SWG-786 only. W8's original sequence and reservation boundary, A1660-style
// current lifetime checks. Studio supplies the only authorized ordinary lane.
import {isDeepStrictEqual as same} from 'node:util'
const id=x=>typeof x==='string'&&/^[1-9]\d{0,18}$/.test(x)&&BigInt(x)>1n&&BigInt(x)<2n**63n
const pos=n=>Number.isSafeInteger(n)&&n>0
const live=o=>o?.present===true&&o.ready===true&&pos(o.life)
const label='@treasure_map/treasure_map:decode'
const root='object/tangible/content/eow/'
const fields=['actor','actorLife','bag','bagLife','session','attempt','generation','build','request_sha','skillTemplate','faction']
export function decode1679(job,{wire,opcode,radial,index,io}){
 const g=structuredClone(job),d=g.disk
 let stage='new',first=null,last=g.opened_ms,pending=null,selection=null,busy=false,phase
 function need(ok,field,expected=true,actual=null){
  if(!ok){first??={phase,field,expected,actual,at:last};throw Error('decode-hold')}
 }
 function run(from,to,fn){
  if(first)return false
  if(busy){first={phase,field:'reentry',at:last};return false}
  busy=true;phase=from
  try{
   need(stage===from,'order',from,stage)
   fn()
   need(!first,'interrupted')
   stage=to
   return true
  }catch{
   first??={phase,field:'missing-or-unreadable',at:last}
   return false
  }finally{busy=false}
 }
 function tick(){
  const t=io.now()
  need(Number.isSafeInteger(t)&&t>=last&&t<g.expires_ms,'clock')
  last=t
 }
 function current(){
  tick()
  const c=io.current()
  need(fields.every(k=>g[k]===c[k])&&c.current===true&&c.ordinary===true&&c.clear===true&&c.capacity===true,'binding')
  need(c.profession==='trader'&&c.noLearnedSchematic===true&&c.eligible===true,'trader')
  need(c.active===true&&c.freezeReached===true&&pos(c.eventEpoch),'active-window')
  need(c.singlePlan===true,'one-plan-only')
  need(c.complete===true&&c.settled===true&&c.compatible===true&&c.revision===c.boundaryRevision&&
   Number.isSafeInteger(c.revision)&&c.revision>=0&&Number.isSafeInteger(c.boundary)&&c.boundary>=0,'settlement')
  const actor=index.get(g.actor),bag=index.get(g.bag)
  need(live(actor)&&actor.id===g.actor&&actor.life===g.actorLife&&live(bag)&&bag.id===g.bag&&
   bag.parent===actor.id&&bag.life===g.bagLife&&bag.template==='object/tangible/inventory/shared_character_inventory.iff','roots')
  need(same(c.disk,d)&&d.trade===false&&d.count>=0&&Number.isInteger(d.count)&&d.count<=1,'original-disk')
  const file='final_data_disk'+(g.faction==='rebel'?'_rebel':'')+'.iff'
  const key='item_eow_'+g.faction+'_data_disk_combined'
  need(d.template===root+file&&(d.key===key||d.key===null||d.key===''),'server-template-key')
  const o=index.get(d.id),shared=root+'shared_'+file
  need(live(o)&&o.id===d.id&&o.life===d.life&&o.visible!==false&&o.parent===d.parent&&o.count===d.count&&
   (o.template===shared||o.template===opcode(shared)),'client-target')
  for(const [r,t] of [[o.nameRef,'static_item_n'],[o.descriptionRef,'static_item_d']]){
   if(d.key)need(r?.table===t&&r.key===key,'static-ref')
   else need(!['static_item_n','static_item_d'].includes(r?.table),'plain-conflict')
  }
  const chain=[],seen=new Set([g.actor,d.id])
  let child=o
  while(child.id!==g.bag){
   need(child.arrangement===-1&&id(child.parent)&&!seen.has(child.parent)&&seen.size<50000,'inventory-chain')
   seen.add(child.parent)
   const p=index.get(child.parent)
   need(live(p)&&p.id===child.parent,'inventory-life')
   chain.push([p.id,p.life]);child=p
  }
  return {chain,revision:c.revision,boundary:c.boundary,eventEpoch:c.eventEpoch}
 }
 function recheck(){
  need(same(current(),pending.pin),'state-changed')
  need(io.menuCurrent(pending.sequence)===true,'menu-current')
  tick()
  need(!first&&last<pending.deadline,'deadline',pending.deadline,last)
 }
 return Object.freeze({
  request:()=>run('new','requested',()=>{
   need(id(g.actor)&&id(g.bag)&&id(d.id)&&new Set([g.actor,g.bag,d.id]).size===3&&
    [g.actorLife,g.bagLife,d.life].every(pos)&&['imperial','rebel'].includes(g.faction)&&
    typeof g.skillTemplate==='string'&&/^trader_0[a-d]$/.test(g.skillTemplate)&&
    ['session','attempt','generation','build','request_sha'].every(k=>typeof g[k]==='string'&&g[k].trim())&&
    g.ordinary===true&&g.fresh===true&&pos(last)&&pos(g.expires_ms)&&last<g.expires_ms,'job')
   const pin=current(),sequence=io.menuSequence()
   need(pos(sequence)&&sequence<=255,'sequence')
   const deadline=io.menuDeadline(sequence)
   need(pos(deadline)&&deadline>last&&deadline<=g.expires_ms&&deadline<=last+3500,'menu-deadline')
   pending={pin,sequence,deadline}
   const packet=wire.menuRequest(g.actor,d.id,sequence,false)
   need(io.spend({action:'decode-menu',id:d.id,life:d.life,sequence})===true,'request-reservation')
   recheck()
   pending.requested_ms=last
   phase='request-dispatch'
   need(io.sendRaw(packet)===true,'request-delivery-unknown')
  }),
  menu:e=>run('requested','ready',()=>{
   recheck()
   need(e?.type==='menu'&&e.id===d.id&&e.sequence===pending.sequence,'menu-correlation')
   const status=radial(e.entries,111)
   need(status==='enabled','availability','enabled',status)
   const r=e.entries.find(x=>x.type===111)
   need(r.parent===0&&r.flags===3&&r.label===label,'decode-only',label,r.label===label?'flags-or-parent':'other-label')
   pending.row={type:r.type,parent:r.parent,flags:r.flags,label:r.label,observed_ms:last}
  }),
  select:()=>run('ready','spent',()=>{
   recheck()
   const {sequence,requested_ms,row}=pending
   const packet=Buffer.alloc(16)
   packet.writeUInt16LE(3);packet.writeUInt32LE(opcode('ObjectMenuSelectMessage::MESSAGE_TYPE'),2)
   packet.writeBigInt64LE(BigInt(d.id),6);packet.writeUInt16LE(111,14)
   const order=io.spend({action:'disk-decode',id:d.id,life:d.life,key:d.key,sequence,type:111})
   need(pos(order)&&order>pending.pin.boundary,'selection-reservation')
   recheck()
   selection={actor:g.actor,actorLife:g.actorLife,id:d.id,life:d.life,key:d.key,template:d.template,
    faction:g.faction,sequence,requested_ms,...row,selected_ms:last,order,once:true,sent:null}
   pending=null
   phase='selection-dispatch'
   need(io.sendRaw(packet)===true,'delivery-unknown')
   selection.sent=true
  }),
  stop(){first??={phase:stage,field:stage==='requested'?'missing-menu-reply':'interrupted',at:last}},
  read:()=>structuredClone({stage,selection,pending,issue:first})
 })
}
