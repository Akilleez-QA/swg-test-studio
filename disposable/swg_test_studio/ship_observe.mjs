// Owner CREO 1 and 4, directly contained ShipObject SHIP 3/6. See pinned
// package_data.txt, SkillObjectArchive, AutoDeltaMap, AutoDeltaSet, BitArray.
import {devices, hulls} from './ship_catalog.mjs'
const need = value => { if (!value) throw Error('Incomplete ship evidence') }
const list = (r, max, read) => {
  const count=r.u32()
  need(count<=max)
  const revision=r.u32()
  for(let i=0;i<count;i++) read()
  return revision
}
export function indexShips(index, opcode) {
  const add = (path, code) => {
    index.set(path,code)
    index.set(opcode(path),code)
  }
  for (const key of devices) add('object/intangible/ship/shared_'+key+'.iff','device:'+key)
  for (const key of Object.keys(hulls)) add('object/ship/player/shared_'+key+'.iff','hull:'+key)
}
export function skillSet(r) {
  need(r.u16()===4)
  r.take(8) // do not report bank or cash
  list(r,32,()=>r.int())
  const names=new Set()
  const revision=list(r,4096,()=>{
    const s=r.text()
    need(s && !s.includes('\ufffd') && !s.includes('\0') && !names.has(s))
    names.add(s)
  })
  need(r.pos===r.packet.length)
  return {names,revision}
}
export function pilotNames(names) {
  return [...names].filter(s=>/^pilot_[a-z0-9_]{1,80}$/.test(s)).sort()
}
export function skills(r) {
  return pilotNames(skillSet(r).names)
}
function map(r) {
  const result=new Map()
  list(r,128,()=>{
    need(r.byte()===0)
    const key=r.int()
    need(!result.has(key))
    result.set(key,r.u32())
  })
  return result
}
export function components(r, pack) {
  need(r.u16()===(pack===3 ? 24 : 29))
  r.u32(); r.text(); r.u32(); r.text()
  let result
  if(pack===3) {
    r.wide(); r.int(); r.take(8); r.text()
    list(r,1024,()=>r.int())
    r.take(17+16)
    for(let i=0;i<4;i++) map(r)
    result=map(r)
    r.take(8)
  } else {
    need(pack===6)
    r.byte()
    list(r,1024,()=>r.id())
    r.u32()
    list(r,1024,()=>r.id())
    list(r,1024,()=>r.int())
    list(r,1024,()=>{need(r.byte()===0);r.text();r.text();r.text();r.take(16)})
    r.take(2+9*4+8+4)
    const n=r.int(), bits=r.int()
    need(n>=0 && n<=1024 && bits>=0 && bits<=n*8)
    r.take(n)
    result=map(r)
    for(let i=0;i<4;i++)r.text()
    r.take(12)
  }
  need(r.pos===r.packet.length)
  return result
}
export function shipEvidence({pad,children,mark,packages,commandSet,pilotSkills}) {
  const certs=commandSet ? [...commandSet].filter(s=>/^(cert_starships_|private_neutral_novice$)[a-z0-9_]{0,80}$/.test(s)).sort() : null
  const result={mode:'pilot',pilot_skills:pilotSkills??null,certification_commands:certs,
    datapad_source:!pad?'unresolved':pad.packed?'packed_slot':'direct_slot',
    visible_devices:[],flight_eligibility:'unknown'}
  if(!pad)return result
  for(const d of children(pad.id)) {
    if(!d.template?.startsWith('device:'))continue
    const row={device:d.template.slice(7),tag:mark(d.id),hull:null,certification:'unknown',reactor:'unknown',engine:'unknown'}
    result.visible_devices.push(row)
    const contained=children(d.id)
    if(contained.length!==1 || !contained[0].template?.startsWith('hull:'))continue
    const h=contained[0]
    row.hull=h.template.slice(5)
    const requirements=hulls[row.hull]
    if(commandSet && requirements)row.certification=requirements.every(c=>commandSet.has(c))?'met':'missing'
    const parts=packages.get(h.id)
    for(const [i,k] of ['reactor','engine'].entries()) {
      if(parts?.[6]?.get(i) && parts?.[3]?.has(i))
        row[k] = parts[3].get(i)&1 ? 'disabled' : 'installed_enabled'
    }
    if(row.reactor==='installed_enabled' && row.engine==='installed_enabled' && row.certification==='met')
      result.flight_eligibility='observed_prerequisites'
  }
  // Visibility cannot prove an empty server datapad or authorize a launch.
  return result
}
