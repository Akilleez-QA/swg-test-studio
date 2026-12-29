// Staged receiving side only. guard, authenticated receipt projection, container views
// and both event subscriptions belong to the existing scoped C766 host.
import {validatePair} from './admission.mjs'
import {isDeepStrictEqual as same} from 'node:util'
const need=(ok,stage)=>{if(!ok)throw Error(stage)}
const id=s=>typeof s==='string'&&/^[1-9]\d{0,18}$/.test(s)&&BigInt(s)>1n&&BigInt(s)<2n**63n
const pin=(s,n=64)=>typeof s==='string'&&s.length===n&&/^[a-f0-9]+$/.test(s)&&!/^0+$/.test(s)
const fields='status recipe actor attempt generation nonce request_sha observed_ms registry inventory remote datapad screen_room guild_id'.split(' ').sort()
const paths={registry:'object/tangible/furniture/technical/guild_registry_initial.iff',remote:'object/intangible/data_item/guild_stone.iff'}
const used=new Set()
export function founders({task,tasks,events,approval,guard,now,view,verify,pair292,sui,subscribe,consent,wire,opcode,emit}){
  const {roles,profiles,expires}=validatePair(task,tasks,events,approval,now())
  const {attempt,generation}=task
  need(!used.has(attempt)&&guard()===true,'admission')
  used.add(attempt)
  const owner=r=>profiles[r].characterId
  const receipts={},streams={},lives={},detach=[],seen=new Set([attempt,...roles.map(owner)])
  let status='binding',serial=0,adapter
  function run(fn){
    try{
      need(status!=='held'&&status!=='closed'&&guard()===true&&now()<expires,'scope')
      return fn()
    }catch(e){status='held';throw e}
  }
  function ready(opaque){return run(()=>{
    need(status==='waiting','phase')
    // verify checks the signed channel, raw digest, matching setup.used and time window.
    const {row,receipt_sha}=verify(opaque)
    const role=roles.find(r=>owner(r)===row.actor)
    need(role&&!receipts[role]&&same(Object.keys(row).sort(),fields)&&row.status==='ready'&&
      row.recipe==='guild292'&&row.attempt===attempt&&row.generation===generation&&
      Number.isSafeInteger(row.observed_ms)&&row.observed_ms>=1e12&&row.observed_ms<=now()&&
      row.guild_id===0&&Number.isSafeInteger(row.screen_room)&&row.screen_room>0&&
      pin(row.nonce,32)&&pin(row.request_sha)&&pin(receipt_sha),'ready')
    const ids=[row.registry,row.inventory,row.remote,row.datapad]
    need(ids.every(id),'object')
    for(const v of [...ids,row.nonce,row.request_sha,receipt_sha]){
      need(!seen.has(v),'alias');seen.add(v)
    }
    receipts[role]=structuredClone(row)
  })}
  function current(r){
    const v=view(r)
    need(v.actor===owner(r)&&v.peer===streams[r].peer&&v.epoch===streams[r].epoch&&
      v.current===true&&v.ordinary===true&&v.clear===true,'current')
    return v
  }
  function begin(){return run(()=>{
    need(status==='waiting'&&roles.every(r=>receipts[r]),'both-ready')
    for(const role of roles){
      const x=receipts[role],v=current(role)
      need(v.guild_id===0&&v.screen_room>0&&Number.isSafeInteger(v.screen_room)&&
        v.inventory===x.inventory&&v.datapad===x.datapad,'inventory')
      lives[role]={}
      for(const [k,parent] of [['registry',x.inventory],['remote',x.datapad]]){
        const o=v.index.get(x[k])
        need(o?.id===x[k]&&o.present===true&&o.ready===true&&o.parent===parent&&
          o.template===paths[k]&&Number.isSafeInteger(o.life)&&o.life>0,'direct-item')
        lives[role][k]=o.life
      }
    }
    const binding={attempt,generation,cluster:approval.cluster}
    for(const r of roles){
      const {registry,inventory,remote,datapad,screen_room,guild_id}=receipts[r]
      const {peer,epoch}=streams[r],{name,abbrev}=approval.names[r]
      binding[r]={owner:owner(r),peer,epoch,registry,inventory,remote,datapad,screen_room,guild_id,
        name,abbrev,character:current(r).character}
    }
    adapter=pair292(binding,sui)
    need(adapter.bind(structuredClone(receipts))===true,'adapter')
    status='observing'
  })}
  function receive(role,f){return run(()=>{
    const s=streams[role]
    need(s&&f.actor===owner(role)&&f.peer===s.peer&&f.epoch===s.epoch&&Number.isSafeInteger(f.cursor)&&f.cursor>s.cursor,'stream')
    s.cursor=f.cursor
    if(status!=='observing'){
      need(f.type==='initial'&&f.passive===true,'early-event')
      return
    }
    need(f.attempt===attempt&&f.generation===generation,'event-binding')
    current(role)
    need(adapter.receive(role,structuredClone(f),++serial)===true,'observation')
  })}
  function close(){status='closed';for(const off of detach.splice(0))off()}
  try{
    for(const r of roles){
      const {peer,epoch}=view(r)
      need(typeof peer==='string'&&peer.length&&Number.isSafeInteger(epoch)&&epoch>0,'peer')
      streams[r]={peer,epoch,cursor:-1}
      current(r)
      const off=subscribe(r,f=>receive(r,f))
      need(typeof off==='function','subscription')
      detach.push(off)
    }
    need(streams.actor.peer!==streams.partner.peer&&status==='binding','distinct')
    status='waiting'
  }catch(e){close();throw e}
  function scope(r){
    need(status==='observing'&&roles.includes(r),'observation-scope')
    const v=current(r),x=receipts[r],o=v.index.get(x.remote)
    need(o?.id===x.remote&&o.present===true&&o.ready===true&&o.parent===x.datapad&&
      v.datapad===x.datapad&&o.life===lives[r].remote&&o.template===paths.remote,'remote')
    return v
  }
  function checkTarget(r,action){
    const v=scope(r),x=receipts[r]
    if(action==='create'){
      const o=v.index.get(x.registry)
      need(v.guild_id===0&&v.inventory===x.inventory&&v.screen_room>0&&o?.id===x.registry&&
        o.life===lives[r].registry&&o.template===paths.registry&&o.parent===x.inventory&&o.present===true&&o.ready===true,'registry')
    }
  }
  function request(r,action,sequence){return run(()=>{
    checkTarget(r,action)
    need(consent(r,{action,sequence,kind:'menu-request',attempt,generation})===true,'request')
    checkTarget(r,action)
    need(guard()===true&&now()<expires&&status==='observing','request-scope')
    return adapter.request(r,action,sequence)
  })}
  function take(r,ticket){return run(()=>{
    checkTarget(r,ticket.action)
    return adapter.take(r,ticket,t=>{
      const ok=consent(r,t)
      checkTarget(r,t.action)
      return ok===true&&guard()===true&&now()<expires&&status==='observing'
    })
  })}
  function publish(r,bytes){
    need(Buffer.isBuffer(bytes)&&bytes.length>0&&status==='observing'&&guard()===true&&now()<expires,'transport')
    current(r)
    need(emit(r,bytes)===true,'delivery-unknown')
  }
  function menu(r,action,seq){return run(()=>{
    const q=request(r,action,seq)
    publish(r,wire.menuRequest(q.character,q.target,q.sequence,false))
  })}
  function dispatch(r,ticket){return run(()=>{
    const t=take(r,ticket)
    if(t.display===true)return {display:true,page:t.page}
    if(t.target!==undefined){
      const expected=new Map([['create',268],['enemies',272],['disband',274],['active',122],['ended',123]])
      const x=receipts[r]
      need(expected.get(t.step)===t.type&&t.target===(t.step==='create'?x.registry:x.remote),'radial')
      const bytes=Buffer.alloc(16)
      bytes.writeUInt16LE(3)
      const op=opcode('ObjectMenuSelectMessage::MESSAGE_TYPE')
      need(Number.isInteger(op)&&op!==0&&op>=-2147483648&&op<=4294967295,'opcode')
      bytes.writeUInt32LE(op>>>0,2)
      bytes.writeBigInt64LE(BigInt(t.target),6)
      bytes.writeUInt16LE(t.type,14)
      publish(r,bytes)
    }else{
      need(Number.isSafeInteger(t.page)&&[0,1].includes(t.index)&&Array.isArray(t.values),'response')
      publish(r,wire.pageResponse(t.page,t.index,t.values))
    }
  })}
  return Object.freeze({ready,begin,close,status:()=>status,menu,dispatch,
    pending:r=>run(()=>{scope(r);return adapter.pending(r)}),
    record:()=>run(()=>{need(status==='observing'&&adapter.ready(),'not-paired');return adapter.record()}),
    snapshot:()=>adapter?.snapshot()})
}
