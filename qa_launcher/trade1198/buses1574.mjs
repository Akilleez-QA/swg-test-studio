// Bind locally inside the two approved ordinary peer owners. W2 pair1574 is
// the sole coordinator, A1504/A1480 the sole ledger. No transport or launch.
import {isDeepStrictEqual as same} from 'node:util'
const need=(x,why)=>{if(!x)throw Error('gift-bus-'+why)}
export function buses1574(grant,{tradeEvent,tradePacket}){
 const g=structuredClone(grant),owners=new Set(),sides=new Set(),lanes={},workers={}
 let fault=null,supply
 const check=(ok,why)=>{if(!ok)fault??=why;need(!fault,fault)}
 need(g.ticket==='SWG-1198'&&g.scene==='tatooine'&&g.a.recipe==='give1198'&&g.b.recipe==='receive1198'&&
   [g.a,g.b].every(p=>p.tester==='W8'&&p.fresh===true&&p.ordinary===true&&p.approved===true)&&
   g.a.actor!==g.b.actor&&g.a.session!==g.b.session,'binding')
 for(const [name,role,other,ops] of [['actor','a','b',['request','offer','offer','offer','accept','verify']],
                                      ['partner','b','a',['join','accept','verify']]]){
   const who=g[role]
   let peer,typed,listener,idx=0,last=0,closed=false,ever=false,busy=false
   function view(){
     check(peer&&!closed&&typed,'not-bound')
     const v=peer.view()
     check(v?.attempt===g.attempt&&v.generation===g.generation&&v.session===who.session&&
       v.actor===who.actor&&v.scene==='tatooine'&&v.ordinary===true&&v.current===true&&v.clear===true,'view')
     return v
   }
   workers[name]=Object.freeze({
     attach(owner){
       check(!peer&&owner&&!owners.has(owner)&&typeof owner.view==='function'&&typeof owner.leave==='function','owner')
       owners.add(owner);peer=owner
     },
     bind(api){
       check(!closed&&!typed&&typeof api?.typed==='function'&&!sides.has(api.typed),'sender')
       sides.add(api.typed);typed=api.typed
     },
     raw(packet){
       if(closed||fault)return
       try{
         const e=tradeEvent(packet)
         if(!e)return
         check(listener&&(!e.actor||e.actor===who.actor)&&(!e.partner||e.partner===g[other].actor),'unexpected-input')
         listener(Buffer.from(packet))
       }catch{fault??='receive-'+role}
     }
   })
   lanes[name]=Object.freeze({
     view,
     subscribe(fn){
       check(!closed&&!ever&&typeof fn==='function','subscription')
       ever=true;listener=fn
       return ()=>{listener=null}
     },
     typed(encode){
       check(!busy&&listener&&supply&&idx<ops.length&&typeof encode==='function','send')
       view()
       busy=true
       const i=idx++,op=ops[i],item=op==='offer'?supply[i-1]:null
       let used=false
       try{
         const n=typed(sequence=>{
           check(busy&&!used&&Number.isSafeInteger(sequence)&&sequence>last,'sequence')
           used=true;last=sequence
           const expected=tradePacket(op,who.actor,g[other].actor,item,sequence)
           const actual=encode(sequence)
           check(Buffer.isBuffer(actual)&&actual.equals(expected),'packet-'+role+'-'+op)
           view()
           return actual
         })
         check(used&&n===last,'uncertain-send')
         busy=false
         return n
       }catch(err){fault??='typed-'+role;throw err}
     },
     leave(){
       need(peer&&!closed,'leave')
       closed=true;listener=null
       return peer.leave()
     }
   })
 }
 function issued(request,receipt){
   check(!supply&&request.kind==='pair-arm'&&request.key===g.attempt+'/2/pair-arm'&&
     same(request.grant,g)&&receipt.key===request.key,'supply')
   const {give,receive}=receipt
   for(const [row,p] of [[give,g.a],[receive,g.b]]){
     check(row.status==='ready'&&row.phase==='issued'&&row.actor===p.actor&&row.nonce===p.session&&
       row.request_sha===p.requestSha&&row.recipe===p.recipe&&row.attempt===g.attempt&&
       row.generation===g.generation&&row.from===g.a.bag&&row.to===g.b.bag&&
       row.giver===g.a.actor&&row.receiver===g.b.actor,'supply-actor')
   }
   check(Array.isArray(give.units)&&give.units.length===3&&same(give.units,receive.units)&&
     new Set([...give.units,g.a.bag,g.b.bag,g.a.actor,g.b.actor]).size===7,'supply-items')
   supply=Object.freeze([...give.units])
 }
 return Object.freeze({workers:Object.freeze(workers),lanes:Object.freeze(lanes),issued,issue:()=>fault})
}
