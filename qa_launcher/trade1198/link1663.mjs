// Inside the one registered worker. The private owner is the only issuer.
import {isDeepStrictEqual as same} from 'node:util'
import {setTimeout as pause} from 'node:timers/promises'
const check=(ok,k)=>{if(!ok)throw Error('gift-link-'+k)}
const roles=['actor','partner']
export function link1663(data,send){
 const ids=structuredClone(data.identities)
 let busy,serial=0,stopped=false,release,roots,grant,controls=structuredClone(data.decisions)
 const end=new Set()
 let lost=null
 function loss(name,field){
   lost??={name,field,expected:true,actual:false}
   return null
 }
 function decision(k){
   const d=controls?.[k],id=ids[k],now=Date.now()
   if(stopped||end.size)return null
   if(!d||!id)return loss(k,'decision')
   if(now<id.openedAt||now>=id.expiresAt)return loss(k,'window')
   if(!same(d,{...id,current:true,ordinary:true,clear:true}))return loss(k,'decision')
   return structuredClone(d)
 }
 function valid(){return roles.every(k=>decision(k))}
 function fail(){
   loss('pair','stopped')
   stopped=true
   busy?.reject(Error('gift-link-stop'))
   busy=null
   release?.()
 }
 async function ask(op,payload){
   check(valid()&&!busy,'overlap')
   return new Promise((resolve,reject)=>{
     busy={id:++serial,op,resolve,reject,payload}
     send({id:serial,op,payload})
   })
 }
 async function receive(m){
   if(m.op==='stop')return fail()
   const entry=busy
   check(entry&&m.id===entry.id,'order')
   controls=structuredClone(m.decisions)
   check(valid(),'veto')
   if(m.op==='converge'){
     check(entry.op==='issue'&&!entry.waiting&&same(entry.payload.reservation,m.reservation)&&
       Array.isArray(m.units)&&new Set(m.units).size===3&&m.units.length===3,'supply')
     entry.waiting=true
     while(valid()&&busy===entry){
       const live=roots.actor.measured(m.units),other=roots.partner.measured(m.units)
       check(other.length===0,'premature')
       if(same(live,m.units)){
         send({op:'measured',id:m.id,units:live})
         return
       }
       await pause(15)
     }
     return fail()
   }
   check(m.op==='response','reply')
   busy=null
   entry.resolve(m.value)
 }
 return Object.freeze({receive,fail,decision,now:Date.now,
   current:g=>valid()&&same(g,grant),
   registerLeave(fn,probes){check(!release&&valid(),'owners');release=fn;roots=probes},
   async bind(bags){
     check(!grant,'duplicate')
     const snapshot=await ask('bind',bags)
     grant=structuredClone(snapshot.grant)
     return snapshot
   },
   exchange:(op,data)=>ask(op,data),
   tick:()=>pause(15),
   loss:()=>structuredClone(lost),
   baseline(row){send({op:'baseline',row})},
   issue(k,phase){send({op:'issue-close',role:k,phase})},
   close(k,row,trace){
     check(roles.includes(k)&&!end.has(k),'duplicate-close')
     loss(k,'closed')
     end.add(k)
     send({op:'close',role:k,row,trace})
     if(busy)fail()
   },
   retainExit(k,row){check(roles.includes(k)&&row===null,'child-exit')},
   ended:()=>end.size===2
 })
}
