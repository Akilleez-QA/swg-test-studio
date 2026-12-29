// One W7 lottery. Studio alone operates the existing native mediator. No send,
// automatic page handling, generic UI access, or raw input construction.
import {isDeepStrictEqual as same} from 'node:util'
const disk='object/tangible/loot/npc_loot/shared_datadisk_generic.iff'
const id=x=>typeof x==='string'&&/^[1-9]\d{0,18}$/.test(x)&&BigInt(x)>1n&&BigInt(x)<2n**63n
const pos=x=>Number.isSafeInteger(x)&&x>0
const ref=x=>({id:x.id,life:x.life})
class Hold extends Error{}
function need(ok,field){if(!ok)throw new Hold(field)}
function header(p,code,actor){
 return Buffer.isBuffer(p)&&p.length>=26&&p.readUInt16LE()===5&&p.readUInt32LE(2)===0x80ce5e46&&
  p.readUInt32LE(10)===code&&String(p.readBigInt64LE(14))===actor&&p.readUInt32LE(22)===0
}
export function bid1667(job,verified){
 const j=structuredClone(job)
 let next='choose',stamp,first=null,confirmed=false,observed=false
 function once(stage,fn){
  try{
   need(next===stage,'already-used-or-out-of-order')
   next=null
   const w=verified(stage)
   need(same(w.job,j)&&w.ordinary===true&&w.complete===true&&w.bound===true,'window-binding')
   return fn(w)
  }catch(e){
   next=null
   first??={stage,field:e instanceof Hold?e.message:'missing-input'}
   return null
  }
 }
 function current(w,selected){
  const a=j.initiator,b=j.bidder
  const ids=[a.actor,b.actor,a.bag,b.bag,j.corpse,j.inventory]
  need(j.scene==='mustafar'&&j.endgame===true&&j.eligible===true&&ids.every(id)&&new Set(ids).size===6&&
   [j.attempt,j.generation,j.build,j.lottery,a.session,b.session,a.peer,b.peer].every(k=>typeof k==='string'&&k.trim())&&
   a.session!==b.session&&a.peer!==b.peer&&[a,b].every(l=>pos(l.actorLife)&&pos(l.bagLife)&&pos(l.epoch)),'job')
  const {party:p,entry:e,window:v}=w
  need(w.current===true&&w.active===true&&w.reserved===true&&w.noPriorResponse===true&&
    same(w.lane,b)&&p.complete===true&&p.mode==='lottery'&&p.lottery===j.lottery&&p.corpse===j.corpse&&
    p.initiator===a.actor&&p.members.length===2&&[a,b].every(l=>p.members.some(m=>m.actor===l.actor))&&
    same(p.members.map(m=>m.faction).sort(),['imperial','rebel']),'opposite-bidder')
  need(e.pending===true&&e.corpse===j.corpse&&e.lottery===j.lottery&&e.parent===j.inventory&&
   e.template===disk&&id(e.id)&&!ids.includes(e.id)&&pos(e.life)&&w.uniquePending===true,'pending-marker')
  need(v.kind==='SwgCuiGroupLootLottery'&&v.live===true&&v.unobstructed===true&&v.responded===false&&
   v.closing===false&&v.container===j.inventory&&v.parent===j.corpse&&pos(v.life)&&pos(v.containerLife)&&
   pos(v.corpseLife)&&pos(v.openOrder)&&pos(w.order)&&v.openOrder<w.order&&
   header(v.open,1085,b.actor)&&v.open.readUInt32LE(6)===0x0b&&v.open.length===34&&String(v.open.readBigInt64LE(26))===j.inventory,'native-window')
  need([v.openMs,v.until,w.ms].every(Number.isFinite)&&v.openMs>=0&&v.openMs<=w.ms&&w.ms<v.until&&
    v.until<=v.openMs+30000,'deadline')
  const choices=v.rows.filter(r=>r.id===e.id)
  need(choices.length===1&&choices[0].life===e.life&&choices[0].template===disk&&choices[0].parent===j.inventory&&
   choices[0].name==='Data Disk Fragment'&&choices[0].visible===true&&choices[0].selectable===true,'visible-fragment')
  need(same(v.selection,selected?[ref(e)]:[]),'selection')
  const k={pending:ref(e),actor:b.actor,inventory:j.inventory,containerLife:v.containerLife,corpseLife:v.corpseLife,
    windowLife:v.life,openOrder:v.openOrder,openMs:v.openMs,until:v.until,party:structuredClone(p)}
  if(!selected){
   stamp={k,order:w.order,ms:w.ms}
   next='confirm'
   return {windowLife:v.life,container:j.inventory,choice:ref(e)}
  }
  need(same(k,stamp.k)&&w.order>stamp.order&&w.ms>=stamp.ms,'changed-window')
  need(v.buttonSelection?.visible===true&&v.buttonSelection.enabled===true,'selection-unavailable')
  stamp.order=w.order;stamp.ms=w.ms;confirmed=true;next='observe'
  return {windowLife:v.life,container:j.inventory,choice:ref(e),control:'buttonSelection'}
 }
 return Object.freeze({
  choose:()=>once('choose',w=>current(w,false)),
  confirm:()=>once('confirm',w=>current(w,true)),
  // Always retain cancellation independently of transport. A timeout or a
  // server close can submit RM_selection, even without a button press.
  observe(){
   const out={sent:null,explicit:null,cancelled:null,delivery:null,order:null,issue:null}
   if(stamp&&!observed)next='observe'
   observed=true
   once('observe',w=>{
    const k=stamp.k
    need(same(w.lane,j.bidder)&&same(w.pending,k.pending)&&w.windowLife===k.windowLife&&
     w.containerLife===k.containerLife&&w.openOrder===k.openOrder&&w.uninterrupted===true,'receipt-window')
    if(typeof w.cancelled==='boolean')out.cancelled=w.cancelled
    out.explicit=w.trigger==='buttonSelection'?true:['timeout','server-close','buttonNone','cancel'].includes(w.trigger)?false:null
    need(Array.isArray(w.results)&&w.results.length===1,'missing-or-duplicate-result')
    const r=w.results[0],p=r.packet
    need(r.outbound===true&&pos(r.order)&&r.order>stamp.order&&Number.isFinite(r.ms)&&r.ms>=stamp.ms&&
      header(p,1088,k.actor)&&p.readUInt32LE(6)===0x23&&p.length>=38&&String(p.readBigInt64LE(26))===k.inventory,'close-binding')
    const n=p.readUInt32LE(34)
    need(n<=1&&p.length===38+n*8,'selection-count')
    if(!n){out.sent=false;need(false,'empty-result')}
    need(String(p.readBigInt64LE(38))===k.pending.id,'other-entry')
    out.sent=true;out.order=r.order
    need(confirmed&&out.explicit===true&&out.cancelled===false&&r.ms<k.until,'unconfirmed-or-late-control')
   })
   out.issue=structuredClone(first)
   return out
  },
  issue:()=>structuredClone(first)
 })
}
