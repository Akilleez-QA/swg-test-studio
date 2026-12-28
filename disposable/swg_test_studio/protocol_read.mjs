// Receive-only own-player fields from the pinned d0cd99e package_data.txt.
// BaselinesMessage.h, AutoDeltaMap.h and AutoDeltaSet.h define package tags,
// count/revision pairs and the ADD marker. Never infer absence on a partial map.
const need = value => { if (!value) throw Error('incomplete baseline') }
function series(r, max, fn) {
  const count = r.u32()
  need(count <= max)
  const revision=r.u32()
  for (let i=0; i<count; i++) fn()
  return revision
}

export function baseline(r, tag, commands=false) {
  if (tag === 'OERC') {
    need(r.u16() === 16)
    r.float(); r.float()
    series(r,64,()=>r.int())
    series(r,8192,()=>{ need(r.byte()===0); r.text(); r.int(); r.int() })
    r.float(); r.float(); r.id()
    for (let n=7;n<=12;n++) r.float() // fields 7..12, then the set count
    series(r,4096,()=>{r.id();r.id()}) // group mission object and member pair
    const entries=new Map()
    const revision=series(r,16384,()=>{
      need(r.byte()===0)
      const name=r.text(),value=r.int()
      need(name && !name.includes('\ufffd') && !name.includes('\0') && !entries.has(name) && value>0)
      entries.set(name,value)
    })
    r.int()
    need(r.pos===r.packet.length)
    if(commands==="map")return {entries,revision}
    if(commands) return new Set(entries.keys())
    return entries.has('place_streetlamp') ? 'present' : 'absent'
  }
  need(tag==='YALP' && r.u16()===17)
  r.u32(); r.text(); r.u32(); r.text()
  r.byte(); r.int(); r.float(); r.int(); r.int(); r.int()
  const city=r.text(), role=r.byte()
  need(role<=3 && (!!city === (role!==0)))
  for (let i=0;i<2;i++) { r.text(); r.byte(); r.byte() }
  r.id(); r.text(); r.int(); r.int(); r.text()
  need(r.pos===r.packet.length)
  return ['not_citizen','mayor','militia','citizen'][role]
}
