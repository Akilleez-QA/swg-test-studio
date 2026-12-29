import {pair1574} from './pair1574.mjs'
import {buses1574} from './buses1574.mjs'
import {setup1594} from './setup1594.mjs'
import {isDeepStrictEqual as same} from 'node:util'

// Connect each raw stream once, before passing control to the two ordinary peers.
export function joint1590(grant,port,wire){
 const bound=structuredClone(grant)
 const bus=buses1574(bound,wire)
 let used=false,issued=false
 const control=Object.create(port)
 control.current=attempt=>!bus.issue()&&port.current(attempt)===true
 control.settled=(res,ids,views,valid)=>port.settled(res,ids,views,()=>!bus.issue()&&valid())
 const setup=setup1594(bound)
 let consumed=false,verified=null,issue=null
 const check=(ok,field)=>{
   if(!ok){issue??={field,expected:true,actual:false};throw Error('pair-setup')}
 }
 function sample(phase,data){
   const v={a:bus.lanes.actor.view(),b:bus.lanes.partner.view()}
   const at=port.now()
   check(!bus.issue()&&port.current(bound.attempt)===true,'current')
   const result=setup[phase](v,at,data)
   if(!result.ok)issue??=result
   check(result.ok,phase)
   return result
 }
 control.commit=async(reservation,q,evidence)=>{
   if(q.kind!=='pair-arm')return port.commit(reservation,q,evidence)
   check(!consumed&&reservation.key===q.key&&evidence===undefined,'pair-reservation')
   consumed=true
   check(typeof port.inspectPair==='function','inspect-pair-port')
   sample('before')
   // Sole issuance, authenticated inspection and convergence belong to Studio.
   // Never pass a draft to the bus or mutate either authenticated raw receipt.
   const draft=structuredClone(await port.inspectPair(structuredClone(reservation),structuredClone(q)))
   check(draft?.key===q.key&&draft.usedA===q.args.text&&draft.usedB===q.args.text&&
     !Object.hasOwn(draft,'baseline')&&!Object.hasOwn(draft,'inventory'),'issued-draft')
   for(const [raw,row] of [[draft.rawA,draft.give],[draft.rawB,draft.receive]]){
     let decoded
     if(typeof raw==='string'&&/^[ -~]{1,4096}$/.test(raw)){
       try{decoded=JSON.parse(raw)}catch{}
     }
     check(decoded&&same(decoded,row),'issued-original')
   }
   const {baseline,inventory}=sample('issued',draft)
   const witness={...draft,baseline,inventory}
   const receipt=await port.commit(reservation,q,structuredClone(witness))
   check(Object.keys(witness).every(k=>same(receipt?.[k],witness[k])),'issued-seal')
   verified=structuredClone(receipt)
   return receipt
 }
 control.verifyReceipt=(q,r)=>{
   if(port.verifyReceipt(q,r)!==true)return false
   if(q.kind==='pair-arm'){
     if(issued||!verified||!same(verified,r))return false
     issued=true
     bus.issued(q,r)
   }
   return true
 }
 return Object.freeze({workers:bus.workers,async run(){
   if(used)throw Error('spent-pair')
   used=true
   const answer=await pair1574(bound,bus.lanes,control,wire)
   answer.diagnostic.bus=bus.issue()??null
   if(issue)answer.diagnostic.setup1594=issue
   return answer
 }})
}
