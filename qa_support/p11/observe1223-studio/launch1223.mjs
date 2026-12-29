import {creditGate} from "./credit1315.mjs"
import {port1223} from './port1223.mjs'
// Isolated inactive E1222 World lifecycle, narrowed to the authenticated E1223 observer.
import {ordinary1222} from '../guild1222-studio/runtime1222.mjs'
import {pairInput1222} from '../guild1222-studio/input1222.mjs'
import {guild1221} from '../guild1222-studio/host1222.mjs'
import {owners1223,roles,need} from './client1223.mjs'
import {observer1223} from './observer1223.mjs'
import {pair292} from '../W8/a1220/guild292.mjs'
import {extend292} from '../W8/a1221/guild1221.mjs'
// Guarded by the measured release inside ordinary1222. openStreams is the
// trusted client-side decoder for the two worlds, never a generic packet sender.
export async function launch1223(job,host){
  let credit,port,g,streams,ledger,session,inputs,hooks,report
  const {task,tasks,events,approval}=job
  const runtime=await ordinary1222({...job,guard:host.guard,fail:host.fail,end:host.end,
    async bind(lib){
      const role=w=>roles.find(r=>lib.worlds[r]===w)
      const peers=new Map()
      need(!globalThis.guild1222,'busy')
      streams=host.openStreams(lib)
      inputs=pairInput1222(tasks,events,lib.worlds)
      hooks=Object.freeze({
        open(w,p,id){
          const r=role(w)
          need(r&&!peers.has(r)&&String(id)===task.profiles[r].characterId&&host.guard(),'peer')
          lib.peerBound(r,p);peers.set(r,p)
        },
        frame(w,packet,event){
          const r=role(w)
          need(peers.has(r)&&host.guard(),'binding')
          streams.ingest(r,packet,event)
        }
      })
      globalThis.guild1222=hooks
      return {state:(r,e)=>streams.state(r,e),close(){
        try{g?.close();streams.close()}finally{
          inputs.close()
          if(globalThis.guild1222===hooks)delete globalThis.guild1222
        }
      }}
    }})
  try{
    await runtime.start()
    const proof=await host.bothReceipts()
    const native=host.observe(proof)
    port=port1223(native)
    const active=()=>runtime.current()&&host.guard()===true
    session=owners1223(task,port.scope,streams,active)
    const guard=()=>session.current()
    ledger=observer1223(task,session,port,()=>g.snapshot())
    credit=creditGate(guard)
    need(native.onApplied(credit.allow)===true,"missing afterUpdate binding")
    const {wire,opcode,roomSelf,sui,emit}=streams
    g=guild1221({task,tasks,events,approval,guard,now:Date.now,wire,opcode,roomSelf,sui,emit,
      consent:host.consent,verify:host.verify,view:session.view,
      subscribe:(r,fn)=>streams.subscribe(r,f=>{
        need(guard(),'expired')
        try{
          if(f.event?.type==="credit")credit.take(r)
          session.frame(r,f)
          if(f.event.type==='credit'){ledger.credit(r,f);return}
          if(f.event.type==='mutual')f={...f,event:ledger.mutual(r,f)}
          fn(f)
        }catch(error){session.stop();throw error}
      })},{pair292,extend292,Reader:streams.Reader})
    for(const r of roles)g.ready(proof[r].setup)
    g.begin()
    // All responses go through the current one-use adapter ticket.
    await host.interact({menu(r,action,seq){ledger.beforeMenu(r,action);g.menu(r,action,seq)},pending:g.pending,dispatch:g.dispatch,record(){
      const t=g.record()
      if(t.kind==='ended')ledger.ended(t.war)
      return t
    }})
    const snapshot=g.snapshot()
    report={snapshot,server:ledger.evidence(),credit:ledger.attribution(),rendered:null}
    return report
  }finally{
    let partial,server
    try{partial=g?.snapshot();server=ledger?.evidence()}finally{
      credit?.close()
      session?.stop()
      try{if(ledger)ledger.close();else port?.close()}finally{
        const exits=await runtime.leave()
        host.retain(report??{snapshot:partial,server,credit:null,rendered:null},exits)
      }
    }
  }
}
