// SWG-701. Passive, single-scene observation only. The caller binds the
// current CREO4 map and supplies only visible, ready, live direct children.
import {components, pilotNames, shipEvidence, skillSet} from './ship_observe.mjs'

const need = value => { if(!value) throw Error('Incomplete pilot observation') }

// Decode the sibling max attributes vector without retaining personal values.
// SETALL counts both the operation and each element in the update span.
function skipAttributes(r) {
  const count=r.u32()
  need(count<=128)
  r.u32()
  for(let i=0;i<count;i++) {
    const code=r.byte()
    need(code<=4)
    if(code===4)continue
    const index=r.u16()
    need(index<=32)
    if(code===1 || code===2)r.int()
    if(code===3) {
      i+=index
      need(i<count)
      r.take(index*4)
    }
  }
}

function updateSkills(r,current) {
  const fields=r.u16(), seen=new Set()
  need(current && fields>0 && fields<=4)
  for(let i=0;i<fields;i++) {
    const field=r.u16()
    need(field<4 && !seen.has(field))
    seen.add(field)
    if(field<2)r.int()
    else if(field===2) skipAttributes(r)
    else {
      // AutoDeltaSet differs from the command map. No ADD byte on
      // baseline entries, no value on CLEAR, one name on erase or insert.
      const count=r.u32(), revision=r.u32(), names=new Set(current.names)
      need(count>0 && count<=4096 && revision===current.revision+count)
      for(let j=0;j<count;j++) {
        const op=r.byte()
        if(op===2) {names.clear(); continue}
        const name=r.text()
        need(name && !name.includes('\ufffd') && !name.includes('\0'))
        if(op===0) need(names.delete(name))
        else {
          need(op===1 && !names.has(name) && names.size<4096)
          names.add(name)
        }
      }
      current={names,revision}
    }
  }
  need(r.pos===r.packet.length)
  return current
}

export function pilot151(actor,{Reader,opcode}) {
  const base=opcode('BaselinesMessage'), delta=opcode('DeltasMessage')
  let owner, overflow=false
  const packages=new Map()
  function raw(packet) {
    if(!Buffer.isBuffer(packet) || packet.length<19)return
    const op=packet.readUInt32LE(2)
    if(op!==base && op!==delta)return
    const id=String(packet.readBigInt64LE(6)), tag=packet.toString('latin1',14,18), pack=packet[18]
    const skills=id===actor && tag==='OERC' && pack===1
    if(!skills && (tag!=='PIHS' || id===actor || (pack!==3 && pack!==6)))return
    if(!skills && !packages.has(id) && packages.size>=1024)overflow=true
    if(!skills && overflow)return
    const parts=packages.get(id)??{}
    try {
      need(packet.readUInt16LE(0)===5 && packet.readUInt32LE(19)===packet.length-23)
      const r=new Reader(packet.subarray(23))
      if(skills) {
        if(op===base)need(owner===undefined)
        owner=op===base ? skillSet(r) : updateSkills(r,owner)
      } else {
        need(op===base && !(pack in parts))
        parts[pack]=components(r,pack)
      }
    } catch {
      // A malformed update or recreated package cannot silently fall back
      // to an earlier reading, or invalidate another hull's observation.
      if(skills)owner=null
      else parts[pack]=null
    }
    if(!skills)packages.set(id,parts)
  }
  function read({pad,children,commandSet,ordinary,mark}) {
    const result=shipEvidence({pad,children,mark,packages:overflow?new Map():packages,
      commandSet,pilotSkills:owner ? pilotNames(owner.names) : null})
    return {...result, mode:'pilot701', ordinary, device_scope:'visible_direct_only',
      atmospheric_launch:'unknown', interior:'unknown'}
  }
  return {raw,read}
}
