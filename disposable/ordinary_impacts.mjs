const need=ok=>{if(!ok)throw Error('Invalid combat observation')}
const end=r=>need(r.pos===r.packet.length)
const flag=r=>{const n=r.byte();need(n<=1);return n===1}
export const ref=r=>{const table=r.text();r.u32();return {table,key:r.text()}}
// MessageQueueCombatSpamArchive. Never return message text or bystander identities.
export function unpackProse(bytes,Reader){
  if(bytes.length<7)return null
  const p=new Reader(bytes),pad=p.u16()
  if(pad>1||p.byte()!==1||p.int()!==-1)return null
  const message=ref(p)
  for(let i=0;i<3;i++){p.id();ref(p);p.take(2*p.u32())}
  const integer=p.int(),decimal=p.float()
  p.byte();p.take(pad);end(p)
  return {message,integer,decimal}
}

export function combat(r,actor,target,Reader){
  const type=r.byte(),attacker=r.id()
  const vector=()=>[r.float(),r.float(),r.float()]
  const attackerPosition=vector(),defender=r.id(),defenderPosition=vector()
  if(attacker!==actor&&defender!==actor)return
  need(type<=2)
  let attack=null,success=null,damage=null
  let message=null,tick=null,defense=null
  if(type===2){
    const bytes=r.take(2*r.u32())
    const key=/^@([a-zA-Z0-9_/]+):([a-zA-Z0-9_]+)$/.exec(bytes.toString('utf16le'))
    if(key)message={table:key[1],key:key[2]}
    else if(actor===attacker&&defender===target){
      const data=unpackProse(bytes,Reader)
      if(data?.message.table==='dot_message'&&
        /^(bleed|poison|fire|disease|acid|energy|cold|electricity|kinetic)_dmg_atkr$/.test(data.message.key))
        tick=data
    }
  }else{
    if(type===0)r.id();else ref(r)
    attack=ref(r)
    success=flag(r)
    if(success){
      const blockingArmor=r.id()
      damage={blockingArmor,rawDamage:r.int(),damageType:r.int(),elementalDamage:r.int(),elementalDamageType:r.int(),
        bleedDamage:r.int(),critDamage:r.int(),blockedDamage:r.int(),finalDamage:r.int(),hitLocation:r.int()}
      defense={crushing:flag(r),strikethrough:flag(r),strikethroughAmount:r.float(),
        evadeResult:flag(r),evadeAmount:r.float(),blockResult:flag(r),block:r.int()}
    }else defense={dodge:flag(r),parry:flag(r)}
  }
  const critical=flag(r),glancing=flag(r),proc=flag(r),kind=r.int()
  end(r)
  return {attacker,defender,attackerPosition,defenderPosition,type,damage,defense,selectedPair:actor===attacker&&defender===target,
    message,tick,procMessage:proc?message:null,attackerSelf:actor===attacker,defenderSelf:actor===defender,attack,success,critical,glancing,proc,spamType:kind}
}

// The animation action ID is independent of the owner's queue sequence.
export function impacts(r,actor,target,passive=false,pair){
  const actionId=r.u32()
  const attacker=r.id()
  if(!passive&&attacker!==actor)return []
  const weapon=r.id()
  r.take(3)
  const actionNameCrc=r.u32()
  if(flag(r))r.take(20)
  const count=r.u16(),rows=[]
  need(r.packet.length-r.pos===14*count)
  for(let i=0;i<count;i++){
    const defender=r.id()
    r.byte()
    const defense=r.byte(),effect=r.byte(),hitLocation=r.byte(),damageAmount=r.u16()
    if(passive?(attacker===actor||defender===actor||(attacker===pair?.attacker&&defender===pair.target)):defender===target)
      rows.push({attacker,weapon,actionId,actionNameCrc,target:defender,defense,effect,hitLocation,damageAmount})
  }
  return rows
}

// No hit identifier links combat spam to an animation or to a buff change.
export function receivedHits(packet,actor,{Reader,opcode},pair){
  if(!packet||packet.length<26||packet.readUInt16LE()!==5||
    packet.readUInt32LE(2)!==opcode('ObjControllerMessage')||packet.readFloatLE(22)!==0)return []
  const code=packet.readUInt32LE(10),flags=packet.readUInt32LE(6)
  const r=new Reader(packet.subarray(26))
  if(code===204&&flags===27){
    const subject=String(packet.readBigInt64LE(14))
    return impacts(r,actor,null,true,pair).filter(row=>row.attacker===subject)
      .map(row=>({kind:'impact',...row}))
  }
  if(code===308&&(flags===27||flags===11)){
    const row=combat(r,actor,null,Reader)
    if(row){
      const {selectedPair,defender,...fields}=row
      return [{kind:'combat',target:defender,...fields}]
    }
  }
  return []
}
