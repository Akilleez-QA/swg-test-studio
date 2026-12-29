// Correlate only W2's two current founder sessions. No raw command path.
import {isDeepStrictEqual as equal} from 'node:util'
import {tables1222} from '../guild1222-studio/launch1222.mjs'
import {currentTable292} from '../W8/a1222/currentTable292.mjs'
export const roles=['actor','partner']
export const need=(x,t)=>{if(!x)throw Error(t)}
export const id=x=>typeof x==='string'&&/^[1-9]\d{0,18}$/.test(x)&&BigInt(x)>1n&&BigInt(x)<2n**63n
const pos=x=>Number.isSafeInteger(x)&&x>0
const pin=(v,n=64)=>typeof v==='string'&&v.length===n&&/^[a-f0-9]+$/.test(v)&&!/^(0+)$/.test(v)
const exact=(v,keys)=>v&&equal(Object.keys(v).sort(),keys.slice().sort())
export function owners1223(task,scope,streams,guard){
  need(guard()===true&&task.id==='Controller-P11-292'&&task.tester==='W2'&&task.recipe==='guild292'&&
    pin(task.generation)&&pin(task.attempt,32)&&pin(task.authorization_sha)&&
    exact(task.profiles,roles)&&exact(task.births,roles)&&Array.isArray(scope.owners)&&scope.owners.length===2&&
    ['id','tester','recipe','attempt','generation','authorization_sha'].every(k=>scope[k]===task[k]),'pair')
  const owners={},distinct=new Set([task.attempt,task.generation,task.authorization_sha])
  const checked=structuredClone(scope)
  for(const [i,r] of roles.entries()){
    const o=checked.owners[i],v=streams.view(r)
    need(o.role===r&&id(o.actor)&&task.profiles[r].characterId===o.actor&&
       task.births[r].creation_receipt_sha===o.creation_receipt_sha&&pin(o.creation_receipt_sha)&&
       pin(o.nonce,32)&&pin(o.request_sha)&&pin(o.receipt_sha)&&
       typeof v.peer==='string'&&v.peer.length>0&&v.peer.length<=256&&pos(v.epoch),'founder')
    for(const k of [o.actor,o.nonce,o.request_sha,o.receipt_sha,o.creation_receipt_sha,v.peer]){
      need(!distinct.has(k),'alias');distinct.add(k)
    }
    owners[r]=Object.freeze({actor:o.actor,peer:v.peer,epoch:v.epoch})
  }
  const tables=tables1222(task,r=>streams.readCurrent(r),currentTable292)
  const last={actor:-1,partner:-1}
  let held=false,pending=null
  function checkedCall(fn){
    need(!held,'held')
    try{need(guard()===true&&equal(scope,checked),'custody');return fn()}
    catch(e){held=true;throw e}
  }
  function view(r){return checkedCall(()=>{
    need(roles.includes(r),'role')
    const v=streams.view(r)
    need(v.current===true&&v.ordinary===true&&v.clear===true&&
      ['peer','epoch','actor'].every(k=>v[k]===owners[r][k]),'owner-lifetime')
    return tables.view(r,v)
  })}
  function frame(r,f){return checkedCall(()=>{
    need(!pending&&roles.includes(r)&&f.attempt===checked.attempt&&f.generation===checked.generation&&
      ['peer','epoch','actor'].every(k=>f[k]===owners[r][k])&&
      Number.isSafeInteger(f.cursor)&&f.cursor>last[r],'cursor')
    last[r]=f.cursor
    if(['mutual','credit'].includes(f.event?.type)){
      need(exact(f.event,['type']),'server-data-on-client')
      pending={r,f,copy:structuredClone(f)}
    }
    tables.observe(r,f)
    return view(r)
  })}
  function consume(r,f){return checkedCall(()=>{
    need(pending?.r===r&&pending.f===f&&equal(pending.copy,f),'unmatched-frame')
    pending=null
    return view(r)
  })}
  function members(snapshot){return checkedCall(()=>{
    need(snapshot?.held===false&&snapshot.extensionHeld===false&&snapshot.streams.length===2,'membership')
    const ids={}
    for(const r of roles){
      const v=view(r),s=snapshot.roomState[r],m=snapshot.streams.find(x=>x.role===r)?.membership
      need(pos(v.guild_id)&&v.guild_id===m?.guild&&m.guild===s.guild&&s.joined===true&&s.leader===true&&
        !s.warLeft&&!s.departed&&pos(m.room)&&pos(m.guildRoom)&&m.guildRoom!==m.room,'room-state')
      ids[r]=v.guild_id
    }
    need(ids.actor!==ids.partner,'guild-alias')
    return ids
  })}
  return Object.freeze({view,frame,consume,members,current:()=>!held&&guard()===true&&equal(checked,scope),stop:()=>{held=true}})
}
