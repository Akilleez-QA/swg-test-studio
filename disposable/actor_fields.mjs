// Feed only the connected owner's CREO packages. Never treat table modifiers as observations.
import {skillSet} from './swg_test_studio/ship_observe.mjs'
const need=b=>{if(!b)throw Error('Invalid owner update')}
function vector(r){
  let n=r.u32()
  need(n<=1024)
  r.u32()
  while(n--){
    const op=r.byte()
    need(op<=4)
    if(op===4)continue
    const index=r.u16()
    if(op===1||op===2)r.int()
    if(op===3){need(index<=n);n-=index;r.take(index*4)}
  }
}
function update(r,prior,map){
  const count=r.u32(),revision=r.u32()
  need(prior&&count>0&&count<=8192&&revision>=count&&revision-count<=prior.revision)
  const entries=new Map(prior.entries)
  for(let i=revision-count+1;i<=revision;i++){
    const op=r.byte()
    need(op<=2)
    if(!map&&op===2){if(i>prior.revision)entries.clear();continue}
    const key=r.text()
    need(key&&!key.includes('\0')&&!key.includes('\ufffd'))
    const value=map?{base:r.int(),bonus:r.int()}:true
    if(i<=prior.revision)continue
    if(map?op===1:op===0)entries.delete(key)
    else entries.set(key,value)
  }
  need(entries.size<=8192)
  return {entries,revision:Math.max(prior.revision,revision)}
}

export function actorFields(actor,{Reader,opcode}){
  const base=opcode('BaselinesMessage'),delta=opcode('DeltasMessage')
  let skills,mods
  function raw(packet){
    if(!packet||packet.length<23)return
    const op=packet.readUInt32LE(2),pack=packet[18]
    if((op!==base&&op!==delta)||![1,4].includes(pack)||String(packet.readBigInt64LE(6))!==actor)return
    need(packet.toString('ascii',14,18)==='OERC'&&packet.readUInt32LE(19)===packet.length-23)
    const r=new Reader(packet.subarray(23))
    if(op===base){
      if(pack===1){
        need(!skills)
        const {names,revision}=skillSet(r)
        skills={entries:new Map([...names].map(n=>[n,true])),revision}
      }else{
        need(!mods&&r.u16()===16)
        r.take(8)
        const size=r.u32()
        need(size<=64)
        r.take(4+4*size)
        const count=r.u32(),revision=r.u32(),entries=new Map()
        need(count<=8192)
        for(let i=0;i<count;i++){
          need(r.byte()===0)
          const key=r.text()
          need(key&&!entries.has(key))
          entries.set(key,{base:r.int(),bonus:r.int()})
        }
        mods={entries,revision}
      }
      return
    }
    const count=r.u16(),seen=new Set()
    need(count>0&&count<=(pack===1?4:16))
    for(let i=0;i<count;i++){
      const field=r.u16()
      need(!seen.has(field)&&field<(pack===1?4:16))
      seen.add(field)
      if(field===2)vector(r)
      else if(field===3){
        if(pack===1)skills=update(r,skills,false)
        else mods=update(r,mods,true)
      }else if(field===6)r.id()
      else if(field===13||field===14){
        const n=r.u32()
        need(n<=16384)
        r.u32()
        for(let j=0;j<n;j++){
          const op=r.byte()
          need(op<=2)
          if(field===14){r.text();r.int()}
          else if(op!==2)r.take(16)
        }
      }else r.take(4)
    }
    need(r.pos===r.packet.length)
  }
  return {raw,read(){
    return {skills:skills?[...skills.entries.keys()]:null,revision:skills?.revision,
      modifiers:mods?structuredClone(Object.fromEntries(mods.entries)):null,modifierRevision:mods?.revision}
  }}
}
