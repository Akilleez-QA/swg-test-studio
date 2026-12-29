// W2 gamma, own CREO6 regular wearables only. No control, menu or game sends.
// Archive/AutoDeltaVector.h 396, 535, 707. A SETALL occupies 1 + size
// counter positions but only one operation tag. WearableEntry.cpp 88-117.
import {createHash} from 'node:crypto'

const need=b=>{if(!b)throw Error('Unverified wearable state')}
const hash=bytes=>createHash('sha256').update(bytes).digest('hex')

function wearable(r,base){
  const start=r.pos
  r.text() // customization is arbitrary binary, never compare decoded text
  const arrangement=r.int(),id=r.id(),template=r.u32(),weapon=r.byte()
  need(id!=='0'&&weapon<=1)
  if(weapon)for(const pack of [3,6]){
    need(r.u16()===5&&r.u32()===base&&r.id()===id)
    const tag=r.take(4)
    need(tag.length===4&&r.byte()===pack)
    const n=r.u32()
    need(n>=2&&r.take(n).length===n)
  }
  return {arrangement,id,template,weapon,hash:hash(r.packet.subarray(start,r.pos))}
}
function pad(rows,crc){
  need(rows.length<=128&&new Set(rows.map(r=>r.id)).size===rows.length)
  const matches=rows.filter(o=>o.template===crc)
  if(!matches.length)return
  const o=matches[0]
  need(matches.length===1&&!o.weapon&&o.arrangement>=0&&o.arrangement<64&&/^[1-9][0-9]*$/.test(o.id))
  return o
}
export function equipment484(r,base,crc){
  // Reader at the start of field 23 after the ordinary combat6 prefix.
  const count=r.u32(),revision=r.u32()
  need(count<=128)
  const rows=Array.from({length:count},()=>wearable(r,base))
  return {rows,crc,pad:pad(rows,crc),revision,initial:revision,history:new Map()}
}

function decode(r,base,count){
  const revision=r.u32()
  need(count>0&&count<=1024&&revision>=count)
  const commands=[]
  for(let i=0;i<count;){
    const offset=r.pos,op=r.byte(),index=op===4?0:r.u16()
    need(op<=4&&index<=128)
    const size=op===3?index:op===1||op===2?1:0
    const first=revision-count+i+1
    i+=op===3?1+size:1
    need(i<=count)
    const rows=Array.from({length:size},()=>wearable(r,base))
    const end=revision-count+i
    commands.push({first,end,op,index,rows,hash:hash(r.packet.subarray(offset,r.pos))})
  }
  return {commands,revision}
}

// Used only for typed alignment of subsequent sibling fields. The owner
// independently applies the operations to its own verified vector.
export function skipEquipment484(r,base,count){decode(r,base,count);return true}

export function delta484(previous,r,base,count){
  need(previous)
  const {commands,revision}=decode(r,base,count),{crc,initial}=previous
  need(revision>=previous.revision&&revision-count<=previous.revision)
  let rows=previous.rows.slice(),current=previous.pad,at=previous.revision
  const history=new Map(previous.history)
  for(const c of commands){
    const {op,index,first,end}=c
    if(end<=at){
      // Match overlap by complete operation boundaries and exact wire bytes.
      // A dirty prefix predating the very first baseline can be anchored only
      // by the actual baseline itself, never by a later inferred state.
      const known=history.get(first)
      if(known)need(known===c.hash)
      else{
        need(previous.revision===initial&&end<=initial&&revision>=initial)
        if(op===3)need(c.rows.length===rows.length&&c.rows.every((v,j)=>v.hash===rows[j].hash))
        else need((op===1||op===2)&&c.rows[0].hash===rows[index]?.hash)
        history.set(first,c.hash)
      }
      continue
    }
    need(first===at+1) // no gap or bisected SETALL
    if(op===0){
      need(index<rows.length)
      rows.splice(index,1)
    }else if(op===1){
      need(index<=rows.length)
      rows.splice(index,0,c.rows[0])
    }else if(op===2){
      // Native set suppresses an unchanged NetworkId. A hole would
      // introduce default, invalid entries that cannot establish ownership.
      need(index<=rows.length&&rows[index]?.id!==c.rows[0].id)
      rows[index]=c.rows[0]
    }else if(op===3)rows=c.rows.slice()
    else{need(rows.length);rows=[]}
    const next=pad(rows,crc)
    // Never let a remove/reinsert or slot change within the same delta
    // resurrect a former datapad. Other rows may change or reorder.
    if(current)need(next?.id===current.id&&next.arrangement===current.arrangement)
    current=next
    at=end
    history.set(first,c.hash)
  }
  need(at===revision&&history.size<=4096)
  return {rows,crc,pad:current,revision,initial,history}
}
