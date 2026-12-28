// One authorized ordinary SWG-89/90 input. IDs and the observation are private
// to the two evidence adapters. No transport, target search, retry or verdict.
import {combatEvent} from './swg_test_studio/combat_event.mjs'

// command_table.tab:155,169–182,199–203 and combat_data.tab:187–188,
// 201–214,232–236. The rank is part of each learned command, not a parameter.
const buff='fs_saber_reflect_buff', reflected=0x502c2c5a
const allowed=new Map([[buff,0xc7f26116]])
for(const [base,crcs] of [
  ['fs_flurry',[0xd5928d94,0xd8d1ab4d,0xdc10b6fa,0xc257e6ff,0xc696fb48,0xcbd5dd91,0xcf14c026]],
  ['fs_dm',[0xa7a4dd48,0xaae7fb91,0xae26e626,0xb061b623,0xb4a0ab94,0xb9e38d4d,0xbd2290fa]],
  ['fs_dm_cc_crit',[0x49f66877,0x44b54eae,0x40745319,0x5e33031c,0x5af21eab]]
]) crcs.forEach((crc,i)=>allowed.set(base+'_'+(i+1),crc))

const need=ok=>{if(!ok)throw Error('Unavailable ordinary Jedi action')}
const id=x=>typeof x==='string'&&/^[1-9][0-9]{0,18}$/.test(x)&&BigInt(x)<=0x7fffffffffffffffn
const normal=0x40000000

// Exact pinned world-messages.js command() layout. ClientCommandQueue.cpp
// 70,330–334,709–741: visible normal queue, failSpecialAttack manual aim.
function enqueue({actor,npc,action,sequence,actionCrc}){
  const b=Buffer.alloc(48)
  b.writeUInt16LE(5,0)
  b.writeUInt32LE(0x80ce5e46,2)
  b.writeUInt32LE(0x23,6)
  b.writeUInt32LE(278,10)
  b.writeBigInt64LE(BigInt(actor),14)
  b.writeUInt32LE(sequence,26)
  b.writeUInt32LE(actionCrc,30)
  b.writeBigInt64LE(action===buff?0n:BigInt(npc),34)
  b.writeUInt32LE(1,42)
  b.writeUInt16LE(0x63,46)
  return b
}

export function jedi442({scope,actor,npc,weapon,action,opcode,current,typed,authorize}){
  need(typeof scope==='string'&&/^[0-9a-f]{64}$/.test(scope))
  const ids=[actor,npc,weapon]
  need(ids.every(id)&&new Set(ids).size===3&&allowed.has(action))
  const actionCrc=allowed.get(action)
  need(opcode(action)===actionCrc&&opcode('ObjControllerMessage')===0x80ce5e46)
  need([current,typed,authorize].every(f=>typeof f==='function'))
  const pin={scope,actor,npc,weapon,action,actionCrc}
  let attempted=false,sent=false,sequence=null,ack=null,fault=null,pvp,identity
  const displays=[]
  function stable(s){
    const rows=[s.actor,s.npc,s.weapon]
    need(rows.every((r,i)=>r?.id===ids[i]&&r.present===true&&r.ready===true&&
      Number.isSafeInteger(r.life)&&r.life>0))
    need(s.weapon.parent===actor&&s.ordinary===true&&s.npc.isPlayer!==true)
    need(typeof s.scene==='string'&&s.scene&&typeof s.generation==='string'&&s.generation)
    const stamp=[s.scene,s.generation,...rows.map(r=>r.life)]
    if(identity)need(identity.every((v,i)=>v===stamp[i]))
    return stamp
  }
  function ready(){
    const s=current()
    identity=stable(s)
    need(!fault&&s.eligible===true&&s.learned instanceof Map&&!s.learned.has('admin')&&
      Number.isInteger(s.learned.get(action))&&s.learned.get(action)>0)
    if(action.startsWith('fs_dm_cc_crit_'))need(s.isolatedCone===true)
    if(action===buff)need(s.inStance===true)
    else need(s.inRange!==false&&s.lineOfSight!==false)
    // The first status can precede activation. A cached raw frame must belong
    // to this exact NPC lifetime on this connection. A later raw update wins.
    const row=pvp??s.pvp
    need(row?.life===s.npc.life)
    const status=combatEvent(row.packet,actor)
    need(status?.kind==='pvp'&&status.target===npc&&!status.isPlayer&&status.youCanAttack)
  }
  function send(){
    need(!attempted)
    attempted=true
    try{
      ready()
      const logical=typed(n=>{
        need(sequence===null&&Number.isInteger(n)&&n>0&&n<normal)
        sequence=n|normal
        const request=Object.freeze({...pin,sequence})
        ready()
        need(authorize(request)===true)
        ready()
        return enqueue(request)
      })
      need(sequence!==null&&logical===sequence-normal)
      sent=true
      return sequence
    }catch{
      fault??='send'
      throw Error('Unavailable ordinary Jedi action')
    }
  }
  function raw(packet){
    try{
      const e=combatEvent(packet,actor)
      if(!e||e.kind==='buildout')return
      if(e.kind==='pvp'){
        if(e.target===npc){
          const n=current()?.npc
          pvp={packet:Buffer.from(packet),life:n?.id===npc&&n.present?n.life:null}
          if(e.isPlayer)fault??='player'
        }
        return
      }
      if(sequence===null)return
      stable(current())
      if(e.kind==='command'){
        if(e.sequence!==sequence||ack)fault??='receipt'
        else ack=e
        return
      }
      if(e.kind!=='combat'||displays.length>=64){fault??='unsupported';return}
      const outgoing=e.attacker===actor&&e.defender===npc
      const incoming=e.attacker===npc&&e.defender===actor
      if(!outgoing&&!incoming){fault??='participant';return}
      // Retain each actual display, even misses or repeated animation IDs.
      // A CM204 action ID is not a CM279 sequence or an individual damage roll.
      displays.push(e)
      if(outgoing&&(e.weapon!==weapon||e.actionCrc!==(action===buff?reflected:actionCrc)))
        fault??='action'
    }catch{fault??='packet'}
  }
  function observation(){
    if(sent)try{stable(current())}catch{fault??='identity'}
    return {...pin,sequence,sent,ack:ack&&{...ack},displays:displays.map(e=>({...e})),fault}
  }
  return {raw,send,observation}
}
