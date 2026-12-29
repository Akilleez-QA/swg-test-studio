// Single supervisor-owned channel for one existing pair. No general command bridge.
import {isDeepStrictEqual as same} from 'node:util'
const copy=structuredClone
export function port1640(grant,channel) {
 const g=copy(grant),records=[],exits=new Set()
 let pending=null,spent=false,active=false,failed=false,last=g.openedAt
 function need(ok,field){if(!ok){failed=true;throw Error('gift-port-'+field)}}
 function now(){
   const t=channel.now()
   need(Number.isSafeInteger(t)&&t>=last&&t<g.expiresAt,'clock')
   return last=t
 }
 function current(attempt){
   return !failed&&attempt===g.attempt&&channel.current(copy(g))===true
 }
 async function send(op,data) {
   need(!active&&current(g.attempt),'lifetime')
   active=true
   try{
     now()
     const result=await channel.exchange(op,copy(data))
     need(current(g.attempt),'ownership')
     now()
     return copy(result)
   }catch(e){failed=true;throw e}finally{active=false}
 }
 function match(res,q){
   need(pending&&same(pending.reservation,res)&&same(pending.request,q),'reservation')
 }
 return Object.freeze({
   current,now,originals:()=>copy(records),
   verifyReceipt(q,r){
     const row=records.at(-1)
     return !!row&&current(g.attempt)&&same(row.request,q)&&same(row.reply,r)
   },
   async reserve(request){
     const q=copy(request)
     need(!pending&&records.length<37&&same(q.grant,g)&&
       q.key===g.attempt+'/'+(records.length+1)+'/'+q.kind,'order')
     const res=await send('reserve',{request:q})
     need(res.key===q.key&&Number.isSafeInteger(res.at)&&res.at>=g.openedAt&&res.at<=last,'reservation')
     pending={request:q,reservation:copy(res)}
     spent=false
     return res
   },
   async inspectPair(reservation,request){
     match(reservation,request)
     need(request.kind==='pair-arm'&&!spent,'supply')
     spent=true
     return send('issue',{request,reservation})
   },
   async arm(reservation,args){
     const request=pending?.request
     match(reservation,request)
     need(request.kind==='dispatch'&&same(request.args,args)&&!pending.permit,'arm')
     const permit=await send('arm',{request,reservation})
     need(permit.key===request.key&&permit.stockEnabled===true&&permit.money===false,'controls')
     return pending.permit=Object.freeze(permit)
   },
   retire(permit,used){
     need(permit&&pending?.permit===permit&&!spent&&current(g.attempt)&&used===true,'retire')
     now()
     spent=true
     return true
   },
   async commit(reservation,request,evidence){
     match(reservation,request)
     need(!['dispatch','pair-arm'].includes(request.kind)||spent,'not-consumed')
     const reply=await send('commit',{request,reservation,evidence:evidence??null})
     need(reply.key===request.key,'commit')
     if(request.kind==='seal'){
       need(Array.isArray(reply.bytes)&&reply.bytes.length>0&&reply.bytes.every(n=>Number.isInteger(n)&&n>=0&&n<=255),'seal')
       reply.bytes=Uint8Array.from(reply.bytes)
     }
     records.push(copy({request,reservation,reply}))
     pending=null
     return reply
   },
   async retainExit(name,record){
     if(!['actor','partner'].includes(name)||exits.has(name))throw Error('gift-port-exit')
     exits.add(name)
     return channel.retainExit(name,copy(record))
   }
 })
}
