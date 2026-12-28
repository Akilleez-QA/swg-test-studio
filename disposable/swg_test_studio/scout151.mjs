// SWG-1002. Passive observations for one ordinary actor lifetime only.
const pieces=['bicep_camo_r','bracer_camo_l','bracer_camo_r','helmet_camo','chest_plate_camo','gloves_camo']
const keys=pieces.map(piece=>'armor_scouttrooper_'+piece+'_04_01')
export function indexScout(kinds,opcode){
  for(const [i,piece] of pieces.entries()){
    const path='object/tangible/wearables/armor/scout_trooper/shared_armor_scout_trooper_'+piece+'.iff'
    kinds.set(path,keys[i])
    kinds.set(opcode(path),keys[i])
  }
}

const need=x=>{if(!x)throw Error('incomplete Scout observation')}
function stringId(r){r.text();r.u32();r.text()}

// Pinned world-messages.js details() skips CREO3 allegiance and duty.
// Read those two fields and the signed CREO6 level on the same owner.
function prefix(r,pack){
  const count=r.u16()
  need(count>=(pack===3?6:9)&&count<=64)
  r.u32();stringId(r)
  if(pack===3){
    r.take(r.u32()*2);r.int()
    return {faction:r.u32()|0,type:r.int()}
  }
  const list=read=>{
    const size=r.u32()
    need(size<=1024)
    r.u32()
    for(let i=0;i<size;i++)read()
  }
  r.byte();list(()=>r.take(8));r.u32()
  list(()=>r.take(8));list(()=>r.u32())
  list(()=>{need(r.byte()===0);r.text();r.text();r.text();r.take(16)}) // AutoDeltaMap ADD
  return {level:r.take(2).readInt16LE()}
}

// Same bounded attribute vector as the pinned status.js readPool.
function pool(r){
  const count=r.u32()
  need(count<=128)
  r.u32()
  for(let i=0;i<count;i++){
    const op=r.byte()
    need(op<=4)
    if(op===4)continue
    const n=r.u16()
    if(op===1||op===2)r.int()
    if(op===3){need(n<=32&&i+n<count);r.take(n*4);i+=n}
  }
}

// Account for unrelated login deltas only when their boundaries are known.
// A changed reading, unsupported field or truncated frame invalidates that
// package's facts, never a fallback to another character or a prior baseline.
function unchanged(r,pack,row){
  const count=r.u16(),seen=new Set()
  need(count>0&&count<=64)
  for(let i=0;i<count;i++){
    const f=r.u16()
    need(!seen.has(f))
    seen.add(f)
    if(f===0)r.u32()
    else if(f===1)stringId(r)
    else if(pack===3){
      if(f===4)need((r.u32()|0)===row.faction)
      else if(f===5)need(r.int()===row.type)
      else if(f===2)r.take(r.u32()*2)
      else if(f===6)r.take(r.u16())
      else if([3,8,9,10,11,16,17].includes(f))r.u32()
      else if([12,13,14].includes(f))r.byte()
      else if(f===15||f===18)r.take(8)
      else need(false)
    }else if(f===8)need(r.take(2).readInt16LE()===row.level)
    else if(f===2||f===18)r.byte()
    else if([4,9,15,19,20].includes(f))r.u32()
    else if(f===10||f===11)r.text()
    else if([12,13,16,17].includes(f))r.take(8)
    else if(f===14){r.take(8);r.text();r.take(8)}
    else if(f===21||f===22)pool(r)
    else need(false)
  }
  need(r.pos===r.packet.length)
}

export function scout151(actor,{Reader,opcode}){
  const base=opcode('BaselinesMessage'),delta=opcode('DeltasMessage'),samples={}
  function raw(packet){
    if(!Buffer.isBuffer(packet)||packet.length<14)return
    const op=packet.readUInt32LE(2)
    if((op!==base&&op!==delta)||String(packet.readBigInt64LE(6))!==actor)return
    if(packet.length<19){samples[3]=samples[6]=null;return}
    const pack=packet[18]
    if(pack!==3&&pack!==6)return
    try{
      need(packet.toString('ascii',14,18)==='OERC'&&packet.readUInt16LE(0)===5&&
        packet.readUInt32LE(19)===packet.length-23)
      const r=new Reader(packet.subarray(23))
      if(op===base){
        need(!(pack in samples))
        samples[pack]=prefix(r,pack)
      }else{
        need(samples[pack])
        unchanged(r,pack,samples[pack])
      }
    }catch{samples[pack]=null}
  }
  function read({bag,children,faction,ordinary}){
    const p=samples[3],status=faction?.status
    const personal=p&&[0,1,2].includes(p.type)
    const agrees=personal&&p.faction===faction?.faction&&
      Number.isInteger(status)&&(status&16)&&!(status&192)&&Boolean(status&4)===(p.type===2)
    const level=samples[6]?.level>0?samples[6].level:null
    const visible=bag?children(bag.id):null
    const scout=Object.fromEntries(keys.map(key=>[key,bag?{visible:0,unresolved:0}:null]))
    for(const {template,nameRef,descriptionRef} of visible??[]){
      if(!keys.includes(template))continue
      const exact=nameRef?.table==='static_item_n'&&nameRef.key===template&&
        descriptionRef?.table==='static_item_d'&&descriptionRef.key===template
      scout[template][exact?'visible':'unresolved']++
    }
    return {mode:'scout1002',level,ordinary:typeof ordinary==='boolean'?ordinary:null,
      personal_faction:personal?p.faction:null,personal_type:personal?p.type:null,
      faction:agrees?p.faction:null,faction_type:agrees?p.type:null,
      imperial:agrees?p.faction===-615855020:null,on_duty:agrees?p.type!==0:null,
      level_90:level===null?null:level===90,gear_minimum_met:level===null?null:level>=80,
      visible_direct:visible?.length??null,scout,
      inventory_complete:null,bio_link_pending:null,wearable:null}
  }
  return {raw,read}
}
