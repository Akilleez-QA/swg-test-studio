// One Studio-bound normal selection. No sender, activation or effect verdict.
// prepare is only for a consumed Studio reservation at the final send boundary.
// observe independently requires the actual authenticated outbound evidence.
import {isDeepStrictEqual as same} from 'node:util'
const id=x=>typeof x==='string'&&/^[1-9]\d{0,18}$/.test(x)&&BigInt(x)>1n&&BigInt(x)<2n**63n
const pos=x=>Number.isSafeInteger(x)&&x>0
const ref=x=>({id:x.id,life:x.life})
const matches=(x,y)=>x?.id===y.id&&x.life===y.life
const cube='object/tangible/container/loot/shared_som_cube.iff'
const prefix='object/tangible/loot/mustafar/cube_loot/'
const aliases=new Map(['reb','imp'].flatMap(k=>[1,2,3].flatMap(i=>{
 const name='cube_loot_'+k+i+'.iff',t=prefix+'shared_'+name
 return [[prefix+name,t],[t,t]]
})))
const shared=t=>aliases.get(t)
const family={imperial:['reb','rebel'],rebel:['imp','imperial']}
class Hold extends Error{}
function need(ok,field){if(!ok)throw new Hold(field)}
function frame(target){
 const p=Buffer.alloc(16)
 p.writeUInt16LE(3);p.writeUInt32LE(0x7ca18726,2)
 p.writeBigInt64LE(BigInt(target),6);p.writeUInt16LE(111,14)
 return p
}
export function select1660(job,{verified,wire,radial}){
 const j=structuredClone(job)
 let next='prepare',stamp,first
 function once(stage,run){
  try{
   need(stage===next,'spent-or-unprepared')
   next=null
   const x=verified(stage)
   need(same(x.binding,j)&&x.ordinary===true&&x.current===true&&x.active===true&&x.compatible===true,'binding')
   return run(x)
  }catch(e){
   first??={stage,field:e instanceof Hold?e.message:'incomplete-input'}
   next=null
   throw Error('combine-464-hold')
  }
 }
 function prepare(){
  return once('prepare',x=>{
   const {actor,bag,winner}=j,roots=[actor,bag,j.cube,winner]
   need(['attempt','generation','build','session','evidence'].every(k=>typeof j[k]==='string'&&j[k].trim())&&
    Object.hasOwn(family,j.bidder)&&roots.every(r=>id(r.id)&&pos(r.life))&&new Set(roots.map(r=>r.id)).size===4,'scope')
   const [part,faction]=family[j.bidder]
   const recipe='item_eow_'+faction+'_chugon_disk_4'
   const l=x.lottery,h=x.lotteryJob,b=h.bidder
   need(h.attempt===j.attempt&&h.build===j.build&&h.generation===j.generation&&h.scene==='mustafar'&&
    b.actor===actor.id&&b.actorLife===actor.life&&b.session===j.session&&b.bag===bag.id&&b.bagLife===bag.life&&
    l.issue===null&&l.party.bidder===j.bidder&&l.party.initiator===faction&&l.receipt.actor===b.actor&&
    winner.actor===actor.id&&matches(l.receipt,winner)&&l.receipt.parent===bag.id&&l.receipt.template===shared(winner.template),'lottery-winner')
   const {cut,before:v,request:q,reply:r}=x
   need(cut.complete===true&&same(cut.binding,{...b,job:h})&&pos(cut.revision)&&x.uninterrupted===true&&x.reserved===true&&
    x.ready===true&&x.single===true&&pos(x.ordinal)&&pos(v.order)&&x.ordinal>v.order,'current-cut')
   need(v.complete===true&&v.active===true&&v.registered===recipe&&v.owned===true&&
    matches(v.actor,actor)&&matches(v.cube,j.cube)&&matches(v.bag,bag),'preimage')
   const index=new Map(cut.rows.map(o=>[o.id,o]))
   need(index.size===cut.rows.length&&!index.has(actor.id)&&!index.has(bag.id),'inventory')
   let root=index.get(j.cube.id)
   need(matches(root,j.cube)&&root.template===cube,'cube')
   const ancestors=new Set()
   while(root.parent!==bag.id){
    need(!ancestors.has(root.id),'cycle');ancestors.add(root.id)
    root=index.get(root.parent)
    need(root&&id(root.id)&&pos(root.life),'owner-chain')
   }
   const actual=cut.rows.filter(o=>o.parent===j.cube.id)
   const required=new Set([1,2,3].map(n=>shared(prefix+'cube_loot_'+part+n+'.iff')))
   need(actual.length===3&&v.parts.length===3&&new Set(v.parts.map(o=>o.id)).size===3,'trio-count')
   for(const p of v.parts){
    const o=index.get(p.id)
    need(id(p.id)&&pos(p.life)&&matches(o,p)&&o.parent===j.cube.id&&p.parent===o.parent&&
     pos(p.units)&&(o.count===null||(Number.isSafeInteger(o.count)&&o.count>=0&&Math.max(1,o.count)===p.units))&&
     required.delete(shared(p.template))&&o.template===shared(p.template),'ingredient')
   }
   need(v.parts.some(p=>matches(p,winner)&&shared(p.template)===shared(winner.template)),'winner-in-cube')
   need(q.sent===true&&q.unique===true&&matches(q.cube,j.cube)&&matches(r.cube,j.cube)&&
    matches(q.actor,actor)&&matches(r.actor,actor)&&pos(q.sequence)&&q.sequence<=255&&
    Buffer.isBuffer(q.packet)&&wire.menuRequest(actor.id,j.cube.id,q.sequence).equals(q.packet),'request')
   need(pos(q.order)&&q.order<r.order&&pos(r.order)&&r.order<x.ordinal&&r.fresh===true&&
    [q.ms,r.ms,x.ms,x.until].every(Number.isFinite)&&q.ms>=0&&q.ms<=r.ms&&r.ms<q.ms+3500&&
    r.ms<=x.ms&&x.ms<x.until&&x.until<=r.ms+30000,'menu-window')
   const menu=wire.parseWorld(r.packet,{id:actor.id})
   need(menu?.type==='menu'&&menu.id===j.cube.id&&menu.sequence===q.sequence,'reply')
   need(radial(menu.entries,111)==='enabled'&&menu.entries.some(z=>z.type===111&&z.parent===0&&
    z.label==='@item_n:republic_assembly_tool_menu'),'enabled-combine')
   stamp={actor:ref(actor),cube:ref(j.cube),parts:v.parts.map(ref),order:x.ordinal,menu:111,
    sequence:q.sequence,replyOrder:r.order,ms:x.ms,until:x.until}
   next='observe'
   return frame(j.cube.id)
  })
 }
 function observe(){
  return once('observe',x=>{
   need(x.sent===true&&x.once===true&&x.uninterrupted===true&&Number.isFinite(x.ms)&&
    x.ms>=stamp.ms&&x.ms<stamp.until&&same(x.actor,stamp.actor)&&same(x.cube,stamp.cube)&&
    x.order===stamp.order&&x.replyOrder===stamp.replyOrder&&x.sequence===stamp.sequence&&
    Array.isArray(x.parts)&&x.parts.length===3&&stamp.parts.every(p=>x.parts.some(z=>matches(z,p)))&&
    Buffer.isBuffer(x.packet)&&frame(j.cube.id).equals(x.packet),'outbound')
   return structuredClone({actor:stamp.actor,cube:stamp.cube,parts:stamp.parts,order:x.order,
    menu:stamp.menu,sent:x.sent,once:x.once})
  })
 }
 return Object.freeze({prepare,observe,issue:()=>structuredClone(first??null)})
}
