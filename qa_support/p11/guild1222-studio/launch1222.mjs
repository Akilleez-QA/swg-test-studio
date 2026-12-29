import {ordinary1222} from './runtime1222.mjs'
import {pairInput1222} from './input1222.mjs'
import {guild1221} from './host1222.mjs'
import {isDeepStrictEqual as same} from 'node:util'
const roles=['actor','partner']
const need=(x,k)=>{if(!x)throw Error(k)}
const positive=n=>Number.isSafeInteger(n)&&n>0
// Only authenticated snapshots from the two original peers. The war identity
// and actual credit cannot be derived from a displayed name or room message.
export function warLedger(task,read){
  const seen=new Set(),last={actor:-1,partner:-1}
  let round,credit,held=false
  function checked(fn){
    need(!held,'held')
    try{return fn()}catch(e){held=true;throw e}
  }
  function source(r,f,k){
    need(f.actor===task.profiles[r].characterId&&f.attempt===task.attempt&&f.generation===task.generation&&
      typeof f.peer==='string'&&f.peer.length&&positive(f.epoch)&&Number.isSafeInteger(f.cursor)&&f.cursor>last[r],'war-frame')
    last[r]=f.cursor
    const x=read(r,f,k)
    need(roles.includes(r)&&x?.role===r&&x.cursor===f.cursor&&x.actor===task.profiles[r].characterId&&
      x.actor===f.actor&&x.attempt===task.attempt&&x.generation===task.generation&&
      x.peer===f.peer&&x.epoch===f.epoch&&x.current===true&&x.kind===k&&
      typeof x.war==='string'&&x.war.trim().length&&positive(x.own)&&positive(x.enemy)&&x.own!==x.enemy,'war-source')
    return x
  }
  return Object.freeze({
    mutual(r,f){return checked(()=>{
      const x=source(r,f,'mutual')
      need(x.mutual===true&&!seen.has(x.war),'war-reuse')
      round??={war:x.war,guild:{}}
      need(x.war===round.war&&!round.guild[r]&&
        (!round.guild[roles.find(k=>k!==r)]||round.guild[roles.find(k=>k!==r)]===x.enemy)&&
        (!round.enemy||round.enemy===x.own),'crossed')
      round.guild[r]=x.own;round.enemy=x.enemy
      if(roles.every(k=>round.guild[k]))seen.add(x.war)
      return {type:'mutual',own:x.own,enemy:x.enemy,war:x.war,mutual:true}
    })},
    credit(r,f){return checked(()=>{
      const x=source(r,f,'credit'),other=roles.find(k=>k!==r)
      need(!credit&&seen.size===1&&round?.war===x.war&&round.guild[r]===x.own&&round.guild[other]===x.enemy&&
        x.victim===task.profiles[other].characterId&&x.warPvp===true&&x.grounded===true&&x.eligible===true&&
        x.credited===true&&same(x.before,[0,0])&&same(x.after,[1,0]),'credit')
      credit={winner:r,war:x.war}
    })},
    ended(war){return checked(()=>{need(round?.war===war&&seen.has(war),'end');round=null})},
    attribution(snapshot){return checked(()=>{
      if(!credit)return null
      const scores=snapshot.history.find(t=>t.action==='offer'&&t.war===credit.war)
      const expected=credit.winner==='actor'?[1,0]:[0,1]
      if(!scores||!same(scores.actor.data.kills,expected)||!same(scores.partner.data.kills,expected))return null
      return roles.every(r=>snapshot.streams.some(s=>s.role===r&&s.kill?.war===credit.war&&s.kill.winner===credit.winner))?
        structuredClone(credit):null
    })}
  })
}

export function tables1222(task,ui,currentTable292){
  const live=new Map()
  return {
    observe(r,f){
      const e=f.event,tag=e.commands?.[0]?.narrow?.[2]
      if(e.type==='page'&&['onMasterGuildWarTableDictionaryResponse','onInactiveGuildWarTableDictionaryResponse'].includes(tag)){
        need(!live.has(r)&&task.profiles[r].characterId===f.actor,'owner')
        const binding={role:r,attempt:task.attempt,generation:task.generation,actor:f.actor,epoch:f.epoch,peer:f.peer,cursor:f.cursor}
        live.set(r,{page:e.page,get:currentTable292(binding,{...f,role:r},()=>ui(r))})
      }else if(['pageClose','table-closed'].includes(e.type)&&live.has(r)){
        need(Number.isSafeInteger(e.page)&&e.page>=0&&live.get(r).page===e.page&&ui(r)===null,'close')
        live.delete(r)
      }
    },
    view(r,v){
      if(!live.has(r))return v
      const table=live.get(r).get()
      need(table,'live-table-unavailable')
      return {...v,table}
    }
  }
}

// Guarded by the measured release inside ordinary1222. openStreams is the
// trusted client-side decoder for the two worlds, never a generic packet sender.
export async function launch1222(job,host,modules){
  let g,streams,ledger,inputs,hooks,report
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
    const tables=tables1222(task,streams.readCurrent,modules.currentTable292)
    ledger=warLedger(task,streams.authoritative)
    const guard=()=>runtime.current()&&host.guard()===true
    const {wire,opcode,roomSelf,sui,emit}=streams
    g=guild1221({task,tasks,events,approval,guard,now:Date.now,wire,opcode,roomSelf,sui,emit,
      consent:host.consent,verify:host.verify,view:r=>tables.view(r,streams.view(r)),
      subscribe:(r,fn)=>streams.subscribe(r,f=>{
        need(guard(),'expired')
        const v=streams.view(r)
        need(f.epoch===v.epoch&&f.peer===v.peer&&f.actor===v.actor&&v.current===true&&v.ordinary===true,'stream-owner')
        if(f.event.type==='credit'){ledger.credit(r,f);return}
        if(f.event.type==='mutual')f={...f,event:ledger.mutual(r,f)}
        tables.observe(r,f)
        fn(f)
      })},modules)
    const proof=await host.bothReceipts()
    for(const r of roles)g.ready(proof[r].setup)
    g.begin()
    // All responses go through the current one-use adapter ticket.
    await host.interact({menu:g.menu,pending:g.pending,dispatch:g.dispatch,record(){
      const t=g.record()
      if(t.kind==='ended')ledger.ended(t.war)
      return t
    }})
    const snapshot=g.snapshot()
    report={snapshot,credit:ledger.attribution(snapshot),rendered:null}
    return report
  }finally{
    let partial
    try{partial=g?.snapshot()}finally{
      const exits=await runtime.leave()
      host.retain(report??{snapshot:partial,credit:null,rendered:null},exits)
    }
  }
}
