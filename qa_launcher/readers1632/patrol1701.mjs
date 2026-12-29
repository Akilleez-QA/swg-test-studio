// Private observation only. Studio supplies verified registry and current outpost-style
// [header,...mobiles] receipts augmented with actual source and peer observations.
const eggs = [['-919000007',5],['-919000008',4]]
const id = x => typeof x==='string' && /^-?[1-9]\d{0,18}$/.test(x) &&
  BigInt(x)>=-(1n<<63n) && BigInt(x)<(1n<<63n) && x!=='-1'
const pin = x => typeof x==='string' && /^[a-f0-9]{64}$/.test(x)
const tag = x => typeof x==='string' && /^[\w.-]{1,128}$/.test(x)
const pose = x => Array.isArray(x) && x.length===3 && [0,1,2].every(i=>Number.isFinite(x[i]))
export function project919(binding, cuts) {
  const issues=[], snapshots=[], motion=[]
  const result={snapshots,motion,issues}
  function note(phase,field,expected,actual) {
    issues.push({phase,field,expected,actual:actual??null})
  }
  const markers=eggs.map(([key])=>binding?.markers?.[key])
  if (!pin(binding?.registrySha256)||!tag(binding.build)||!tag(binding.attempt)||
      !id(binding.observer)||!markers.every(m=>id(m)&&m.startsWith('-')&&!eggs.some(([k])=>k===m))||
      new Set(markers).size!==2) {
    note('binding','source','verified build, observer and two converted markers',binding)
    return result
  }
  result.binding=binding
  if(!Array.isArray(cuts)||cuts.length!==3) note('series','cuts',3,cuts?.length)
  const seenSamples=new Set()
  let previous=-1, tile
  for (const [i,phase] of ['settled','movement','reload'].entries()) {
    const rows=cuts?.[i]
    if(!Array.isArray(rows)||!rows[0]) {note(phase,'receipt','current snapshot');continue}
    const [h,...members]=rows
    const snap={phase,header:h,groups:[],unresolved:[]}
    snapshots.push(snap)
    const check=(field,expected,actual)=>{if(actual!==expected)note(phase,field,expected,actual)}
    for(const key of ['attempt','build','observer','registrySha256'])check(key,binding[key],h[key])
    check('phase',phase,h.phase)
    check('scene','talus',h.scene)
    check('starport','4965638',h.starport)
    for(const key of ['ordinary','neutral','authoritative','current','complete','startupSettled'])check(key,true,h[key])
    if(!tag(h.sample)||seenSamples.has(h.sample))note(phase,'sample','distinct sample',h.sample)
    seenSamples.add(h.sample)
    if(!Number.isSafeInteger(h.ms)||h.ms<=previous)note(phase,'ms','increasing observation time',h.ms)
    else previous=h.ms
    if(!tag(h.tileLifetime))note(phase,'tileLifetime','observed lifetime',h.tileLifetime)
    if(i===0)tile=h.tileLifetime
    if(i===1)check('tileLifetime',tile,h.tileLifetime)
    if(i===2){
      check('ordinaryReload',true,h.ordinaryReload)
      check('unloadedLifetime',tile,h.unloadedLifetime)
      if(!tile||tile===h.tileLifetime)note(phase,'reload','distinct loaded lifetime',h.tileLifetime)
    }
    if(issues.some(x=>x.phase===phase)){snap.unresolved=members;continue}
    for(const key of ['collectorClear','shuttleClear','factionNormal'])check(key,true,h[key])
    const seen=new Set()
    for(const m of members){
      if(!id(m?.id)||markers.includes(m.id)||m.id===binding.observer||seen.has(m.id)||m.sample!==h.sample||!markers.includes(m.spawnedBy)){
        snap.unresolved.push(m)
        note(phase,'member','unique current member of either source',m)
      }
      seen.add(m?.id)
    }
    for(const [j,[raw,count]] of eggs.entries()){
      const marker=markers[j]
      const sources=Array.isArray(h.sources)?h.sources.filter(s=>s?.raw===raw):[]
      const group=members.filter(m=>m?.spawnedBy===marker)
      const g={raw,marker,expected:count,observed:group.length,members:group}
      snap.groups.push(g)
      check(raw+'.sources',1,sources.length)
      check(raw+'.count',count,group.length)
      if(sources.length!==1)continue
      const s=sources[0]
      g.leader=s.leader
      g.bound=s.marker===marker&&id(s.leader)&&group.filter(m=>m.id===s.leader).length===1
      check(raw+'.marker',marker,s.marker)
      if(i===1)check(raw+'.leaderContinuity',snapshots[0]?.groups[j]?.leader,s.leader)
      check(raw+'.leader',1,group.filter(m=>id(s.leader)&&m.id===s.leader).length)
      const owners=group.map(m=>m.id).sort()
      if(!Array.isArray(s.myCreations)||JSON.stringify([...s.myCreations].sort())!==JSON.stringify(owners))
        note(phase,raw+'.myCreations',owners,s.myCreations)
      for(const m of group){
        const k=m.id+'.'
        for(const [key,value] of Object.entries({profile:'stormtrooper',dead:false,incapacitated:false,
          exterior:true,grounded:true,visible:true,stuck:false}))check(k+key,value,m[key])
        if(!pose(m.xyz))note(phase,k+'xyz','finite world XYZ',m.xyz)
        if(!tag(m.lifetime))note(phase,k+'lifetime','current peer lifetime',m.lifetime)
        if(i!==1)continue
        const initial=snapshots[0]?.groups[j]
        const from=initial?.members.filter(a=>a.id===m.id&&a.lifetime===m.lifetime)
        const entry={id:m.id,raw,leader:m.id===s.leader,distanceXZ:null}
        motion.push(entry)
        if(from?.length!==1||!tag(m.lifetime)||!pose(from[0].xyz)||!pose(m.xyz)||
           !initial.bound||!g.bound||initial.leader!==s.leader||initial.marker!==s.marker||!id(m.id)||[snapshots[0],snap].some(c=>c.unresolved.length)){
          note(phase,k+'movement','same resolved lifetime and source',null)
          continue
        }
        entry.distanceXZ=Math.hypot(m.xyz[0]-from[0].xyz[0],m.xyz[2]-from[0].xyz[2])
        if(entry.distanceXZ===0)note(phase,k+'distanceXZ','observed displacement',0)
      }
    }
    check('sources',2,h.sources?.length)
  }
  return result
}
