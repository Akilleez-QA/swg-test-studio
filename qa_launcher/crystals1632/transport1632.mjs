// Studio owns both lanes, all receipts, signed scope, current controls and cleanup.
// Nothing here enrolls, opens, signs, grants or substitutes a client operation.
import {host1500} from './host1632.mjs'
import {isDeepStrictEqual as same} from 'node:util'
const snaps=['issued','tuned','locked','released','persisted','received']
const admin=['supply1469','seal','retire1469','absence','exit','retirePair']
const pair=['owner','peer']
const clone=structuredClone
const live=o=>o?.present===true&&o.ready===true&&o.visible!==false&&Number.isSafeInteger(o.life)&&o.life>0
export function transport1632(grant,port,dep){
 const g=clone(grant), prior=new Map(), sequences=new Map()
 let used=false,first=null,ordinal=0,owner,peer,issued,offer=false,last=-1,phase='scope'
 function check(ok,field){
   if(!ok){first??=field;throw Error('crystal-hold')}
 }
 function now(){
   const at=port.now()
   check(Number.isSafeInteger(at)&&at>=last&&at>=g.issuedAt&&at<g.expiresAt,'clock')
   return last=at
 }
 function current(){
   check(port.current(g.sha,g.generation)===true,'current')
   now()
 }
 function views(epoch,onlyPeer=false){
   current()
   const lanes=port.lanes(epoch)
   check(lanes?.peer&&(!peer||peer===lanes.peer),'peer-replaced')
   peer=lanes.peer
   const result={}
   for(const role of onlyPeer?['peer']:pair){
     const lane=lanes[role],session=role==='owner'?epoch:g.peerSession
     check(lane&&typeof lane.view==='function'&&typeof lane.typed==='function','lane')
     if(role==='owner'){
       check(lane!==peer&&['selectCurrent','confirmCurrent','question','leave'].every(k=>typeof lane[k]==='function'),'owner-controls')
       owner=lane
     }
     const v=lane.view()
     check(v?.actor===g[role]&&v.session===session&&v.generation===g.generation&&v.attempt===g.sha&&
       v.current===true&&v.clear===true&&v.ordinary===true&&v.complete===true&&v.scene==='tatooine'&&
       typeof v.peer==='string'&&v.peer&&Number.isSafeInteger(v.epoch)&&v.epoch>0,role+'-view')
     const roots=[g.owner,g.peer,g[role+'Bag']].map(k=>v.index.get(k))
     if(onlyPeer)roots.shift()
     check(roots.every(live)&&roots.at(-1).parent===g[role],role+'-roots')
     const old=prior.get(session)
     const lives=roots.map(o=>o.life)
     if(old)check(old.lane===lane&&old.index===v.index&&old.peer===v.peer&&old.epoch===v.epoch&&
       old.lives[2]===lives.at(-1)&&old.lives[1]===lives.at(-2)&&
       (role==='peer'||old.lives[0]===lives[0]),role+'-life')
     else{
       check(!onlyPeer&&![...prior.values()].some(x=>x.lane===lane||x.index===v.index||x.peer===v.peer),'lane-reuse')
       prior.set(session,{lane,index:v.index,peer:v.peer,epoch:v.epoch,lives})
     }
     result[role]=v
   }
   return result
 }
 function direct(v,id){
   const obj=v.owner.index.get(id)
   check(live(obj)&&obj.id===id&&obj.parent===g.ownerBag&&obj.arrangement===-1,'giver-item')
   return obj
 }
 async function consumeOnce(q){
   const {kind:key,epoch,maul,windu,args}=q
   check(same(q.scope,g)&&q.key===g.sha+'/'+(++ordinal)+'/'+key,'order')
   check(issued?maul===issued.maul&&windu===issued.windu:key==='supply1469','issued-ids')
   current()
   phase=key+'-reserve'
   const reservation=await port.reserve(clone(q))
   check(reservation?.key===q.key,'reservation')
   const baseline=/^reload[12]-baseline$/.test(key)
   phase=key+'-lane'
   const v=key==='retirePair'?null:views(epoch,baseline)
   const ctx=()=>[clone(reservation),clone(q)]
   phase=key+'-provider'
   let x
   if(admin.includes(key))x=await port.lifecycle(...ctx())
   else if(snaps.includes(key))x=await port.observe1469(...ctx(),v)
   else if(key==='nonowner')x=await port.visibleMenu(...ctx(),v.peer)
   else if(key==='question')x=await owner.question(...ctx())
   else if(key==='tune'||key==='remove'||key==='ok'){
     check(args.actor===g.owner,'selection-actor')
     direct(v,maul)
     if(key==='ok')check(args.button==='OK'&&Number.isSafeInteger(args.pid)&&args.pid>0,'page')
     else check(args.item===maul&&args.menu.id===maul&&args.type===(key==='tune'?283:157),'selection')
     check(port.beforeSend(...ctx(),v)===true,'current-control')
     x=await (key==='ok'?owner.confirmCurrent(...ctx()):owner.selectCurrent(...ctx()))
   }else if(/^reload[12]-logout$/.test(key)){
     check(args.actor===g.owner,'logout-owner')
     x=await owner.leave(...ctx())
   }else if(baseline)x=await port.ownerBaseline(...ctx())
   else if(key==='gift-observe'||key==='gift-settled'){
     check(args.item===maul,'gift-target')
     x=await port.tradeObservation(...ctx(),v)
   }else{
     check(key==='gift-dispatch'&&args.item===maul&&['a','b'].includes(args.role),'operation')
     const a=args.role==='a',action=args.action,lane=a?owner:peer
     check((a?['request','offer','accept','verify']:['join','accept','verify']).includes(action),'action')
     const sender=a?g.owner:g.peer,target=a?g.peer:g.owner
     const item=action==='offer'?maul:null
     if(item){check(!offer,'duplicate-offer');offer=true}
     let sequence,at
     const sent=lane.typed(n=>{
       check(sequence===undefined&&Number.isSafeInteger(n)&&n>(sequences.get(lane)??0)&&n<=0xffffffff,'sequence')
       sequence=n
       const packet=dep.tradePacket(action,sender,target,item,n)
       const fresh=views(epoch)
       direct(fresh,maul)
       check(Buffer.isBuffer(packet)&&port.beforeSend(...ctx(),fresh)===true,'trade-control')
       at=now();sequences.set(lane,n)
       return packet
     })
     check(sequence!==undefined&&sequence===sent,'uncertain-send')
     x={sequence,at,sender,target,item,action}
   }
   current()
   phase=key+'-commit'
   const r=await port.commit(...ctx(),x)
   check(port.verifyReceipt(clone(q),clone(r))===true,'receipt')
   if(key==='gift-dispatch')check(r.wire?.action===x.action&&r.wire.role===args.role&&r.at===x.at&&
     r.wire.step===args.index&&r.sender===x.sender&&r.target===x.target,'sent-receipt')
   if(key==='supply1469')issued={maul:r.maul,windu:r.windu}
   phase=key+'-result'
   return r
 }
 return Object.freeze({async run(){
   if(used)throw Error('spent-1199')
   used=true
   const result=await host1500(g,{now,consumeOnce,verifyFreshPair:async scope=>{
     check(!('ticket' in g||'a' in g||'b' in g)&&g.caseId==='SWG-1199','case')
     check(['now','current','lanes','reserve','commit','verifyReceipt','verifyFreshPair','lifecycle',
       'observe1469','visibleMenu','beforeSend','tradeObservation','ownerBaseline'].every(k=>typeof port?.[k]==='function')
       &&typeof dep.tradePacket==='function','unsupported-port')
     check(await port.verifyFreshPair(scope)===true&&same(scope,g),'binding')
     views(g.ownerSession)
     return true
   }},dep)
   return {...result,winduTrade:null,ordinal,firstIssue:first??result.reason??(result.state==='hold'?phase:null)}
 }})
}
