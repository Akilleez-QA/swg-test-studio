// Private RPC belongs to the admitted host. No setup, clock generation, files,
// login, exits or retries here. Both original World streams remain live on waits.
import {isDeepStrictEqual as same} from 'node:util'
import {setImmediate as flush,setTimeout as pause} from 'node:timers/promises'

const pending=new WeakMap(),active=new WeakSet(),spent=new WeakSet()
const need=ok=>{if(!ok)throw Error('Paired observation unavailable')}

// Pass pairGuard838(guard) to owners838 and the same synchronous guard to
// pair838. A reply authorizes just its local callback, never a later callback.
export function pairGuard838(guard){
  need(typeof guard==='function')
  return (kind,value)=>{
    const token=pending.get(guard)
    if(!token)return false
    pending.delete(guard)
    if(kind!==token.kind||!same(value,token.value))return false
    token.check()
    token.used=true
    return true
  }
}

export async function pair838({owners,call,guard}){
  need(typeof call==='function'&&typeof guard==='function'&&!spent.has(owners)&&!active.has(guard))
  active.add(guard)
  spent.add(owners)
  let limit=Date.now()+180000,stage='arrival',prior=null
  function check(){
    const ok=guard()
    need((ok===undefined||ok===true)&&Date.now()<limit&&!owners.status().issue)
  }
  function once(kind,value,run){
    check()
    const token={kind,value:structuredClone(value),check,used:false}
    pending.set(guard,token)
    try{
      const result=run()
      need(token.used)
      return result
    }finally{pending.delete(guard)}
  }
  async function request(op,args){
    stage=op
    check()
    // Observe asynchronous failures even during a silent operator interval.
    // The timer only stops this request. It cannot authorize or reissue one.
    let timer
    try{
      const reply=await new Promise((resolve,reject)=>{
        timer=setInterval(()=>{try{check()}catch(e){reject(e)}},25)
        Promise.resolve(call(op,structuredClone(args))).then(resolve,reject)
      })
      check()
      return structuredClone(reply)
    }finally{clearInterval(timer)}
  }
  async function waitFor(phase,ready){
    stage=ready?'placement':'arrival'
    for(;;){
      check()
      const s=owners.status(ready)
      need(s.phase===phase&&!s.issue)
      if(ready?s.settled===true:s.eligible===true)return
      await pause(20)
    }
  }
  try{
    for(const phase of ['inside','outside']){
      const outside=phase==='outside',n=outside?2:1
      await waitFor(phase)
      const reservation=owners.reserve()
      need(reservation?.step===(outside?'ready-out':'ready-in'))
      const ready=await request('arm',{phase,...reservation})
      need(ready?.sequence===reservation.sequence&&ready.step===reservation.step&&
        ready.medic===reservation.actor&&ready.ally===reservation.target&&
        ready.go?.sequence===ready.sequence&&ready.go.arm_sha===ready.arm_sha&&
        Number.isSafeInteger(ready.expires_ms))
      limit=Math.min(limit,ready.expires_ms)
      await waitFor('moving',ready)
      const gate=once('ready',ready,()=>owners.begin(ready))
      need(gate&&gate.receipt===ready.receipt_sha&&gate.sequence===reservation.sequence)
      need(await request('issue',{phase,...gate})===true)
      need(once('issue',gate,()=>owners.issue(gate))===true)
      // The paired, authenticated terminal reply is the end condition. Drain
      // already queued peer frames before closing the one-shot measurement.
      const proof=await request('effects',{phase})
      need(proof?.server?.sequence===gate.sequence)
      await flush()
      const report=once('finish',{gate,proof},()=>owners.finish(proof))
      need(report.issue===null&&report.issue_uncertain===false&&report.measured===outside&&
        report.stage===(outside?'done':'outside')&&report.attempted===n&&report.sent===n&&
        report.casts.length===n&&report.casts[n-1].sequence===gate.sequence&&
        report.casts[n-1].complete===true&&(!outside||same(prior,report.casts[0])))
      const ack=await request('complete',{phase,report})
      const {stage:next,measured,issue}=report
      need(same(ack,report)||same(ack,{stage:next,measured,issue}))
      if(outside)return report
      prior=structuredClone(report.casts[0])
    }
  }catch{
    const report=owners.report()
    const partial=owners.stop()
    return {...partial,measured:false,issue:report.issue??('pair-'+stage)}
  }finally{
    pending.delete(guard)
    active.delete(guard)
  }
}
