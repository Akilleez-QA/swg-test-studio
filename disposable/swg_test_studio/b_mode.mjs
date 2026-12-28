// Native CREO4 owner package. CreatureObject registers fields 0..15.
// A non-mode delta is harmless only when the whole frame can be consumed.
import {need} from './festival_transit.mjs'
import {baseline} from './protocol_read.mjs'

function changes(r,max,read,vector=false){
  const n=r.u32()
  need(n<=max)
  r.u32()
  for(let i=0;i<n;i++){
    const op=r.byte()
    if(vector&&op===3){
      const size=r.u16()
      need(size<=64&&size<=n-i-1)
      for(let k=0;k<size;k++)r.int()
      i+=size
    }else read(op)
  }
}

// AutoDeltaMap<string,int> sends a cumulative mutation count. The native
// client consumes the old prefix without replaying it. Unlike a display
// client we cannot advance past a missing or wrapped interval.
function updateCommands(r,current){
  if(!current?.entries)return {stop:'owner-map-unbound'}
  const count=r.u32(),revision=r.u32(),prior=current.revision
  if(!count||count>16384||revision<count||prior+count>0xffffffff)
    return {stop:'owner-counter-invalid'}
  if(revision>prior+count)return {stop:'owner-command-gap'}
  const skip=Math.min(count,prior+count-revision)
  const {initial,base}=current
  const entries=new Map(current.entries),history=new Map(current.history)
  const old=new Map()
  // A dirty prefix may have been queued before the first full package.
  // Only attribute unknown records to it when they reach that exact
  // baseline and reproduce the observed last value for every touched key.
  for(let i=0;i<count;i++){
    const op=r.byte(),name=r.text(),value=r.int()
    need(op<=2&&name&&!name.includes('\ufffd')&&!name.includes('\0')&&value>0)
    const seq=revision-count+i+1,known=history.get(seq)
    if(i<skip){
      if(known){
        if(known.op!==op||known.name!==name||known.value!==value)return {stop:'owner-replay-conflict'}
        if(seq<=initial)old.set(name,op===1?undefined:value)
        continue
      }
      if(seq>initial||revision<initial)return {stop:'owner-replay-unbound'}
    }
    if(name==='admin')return {stop:op===1?'owner-admin-unconfirmed':'owner-admin'}
    history.set(seq,{op,name,value})
    if(seq<=initial){
      old.set(name,op===1?undefined:value)
      continue
    }
    if(op===1)entries.delete(name)
    else entries.set(name,value)
    need(entries.size<=16384)
  }
  if(revision>=initial){
    for(const [key,end] of old)if(base.get(key)!==end)return {stop:'owner-replay-conflict'}
  }
  if(history.size>32768)return {stop:'owner-history-limit'}
  return {entries,revision:Math.max(prior,revision),initial,base,history}
}

export function bMode(packet,reader,initial,tracker){
  let next
  const b=packet.readUInt32LE(2)===reader.opcode('BaselinesMessage')
  if(packet.length<25||packet.readUInt16LE(0)!==5||packet.readUInt32LE(19)!==packet.length-23)
    return 'owner-frame'
  try{
    const r=new reader.Reader(packet.subarray(23))
    if(b){
      if(initial)return 'owner-recreated'
      const decoded=baseline(r,'OERC','map')
      if(decoded.entries.has('admin'))return 'owner-admin'
      if(tracker)tracker.current={...decoded,base:decoded.entries,initial:decoded.revision,history:new Map()}
      return null
    }
    if(!initial)return 'owner-delta-before-base'
    const count=r.u16(),seen=new Set()
    need(count>=1&&count<=16)
    for(let i=0;i<count;i++){
      const field=r.u16()
      need(field<16&&!seen.has(field))
      seen.add(field)
      switch(field){
        case 2: // AutoDeltaVector<Attributes::Value>
          changes(r,1024,op=>{
            need(op<=4)
            if(op===4)return
            need(r.u16()<64)
            if(op===1||op===2)r.int()
          },true)
          break
        case 3: // AutoDeltaMap<string,pair<int,int>>
          changes(r,8192,op=>{need(op<=2);r.text();r.int();r.int()})
          break
        case 6:r.id();break
        case 13: // AutoDeltaSet<pair<NetworkId,NetworkId>>
          changes(r,4096,op=>{need(op<=2);if(op!==2){r.id();r.id()}})
          break
        case 14:
          next=updateCommands(r,tracker?.current)
          if(next.stop)return next.stop
          break
        case 15:r.int();break
        default:need(Number.isFinite(r.float()))
      }
    }
    need(r.pos===r.packet.length)
    if(next)tracker.current=next // commit only after all sibling fields and trailing bytes validate
    return null
  }catch{return b?'owner-baseline-format':'owner-delta-format'}
}
