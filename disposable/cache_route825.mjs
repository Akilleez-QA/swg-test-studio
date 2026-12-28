// A831 and A827. In-memory checks of the three measured locations only.
// verify(kind, opaque, binding) belongs to the authenticated host. It verifies
// the exact original W7 permit, freshness and one-use leg before returning a
// normalized *post-arrival* projection. These are not proposed wire fields.
// No movement, location selection, clock or authority is provided here.
const cave='object/building/tatooine/cave_tatooine_legacy_darklighter.iff'
const pad='object/tangible/quest/legacy_darklighter_pallet1_datapad.iff'
const localPad=[44.5428,-81.0157,-236.401] // buildout tatooine_4_1.tab:272
const triple=v=>Array.isArray(v)&&v.length===3&&v.every(Number.isFinite)
const distance=(a,b)=>Math.hypot(...a.map((v,i)=>v-b[i]))
const near=(a,b,m=.12)=>triple(a)&&triple(b)&&distance(a,b)<=m
const digest=(s,n=64)=>typeof s==='string'&&s.length===n&&/^[a-f0-9]+$/.test(s)&&!/^0+$/.test(s)
const valid=s=>typeof s==='string'&&/^[1-9][0-9]{0,18}$/.test(s)&&BigInt(s)<2n**63n
const requireMatch=ok=>{if(!ok)throw Error('unverified Cache arrival')}

// The cave is tilted. Palace yaw-only transforms do not apply.
function world(building,point) {
  const q=building.rotation
  requireMatch(triple(building.position)&&Array.isArray(q)&&q.length===4&&q.every(Number.isFinite)
    &&Math.abs(Math.hypot(...q)-1)<.0001&&triple(point))
  const [x,y,z,w]=q, [i,j,k]=point
  const u=2*(y*k-z*j), v=2*(z*i-x*k), t=2*(x*j-y*i)
  return [i+w*u+y*t-z*v,j+w*v+z*u-x*t,k+w*t+x*v-y*u].map((n,a)=>n+building.position[a])
}

export function cacheRoute825({actor,route,index,verify}) {
  requireMatch(valid(actor)&&['Imperial','Rebel'].includes(route)&&typeof verify==='function')
  const recipe='cache68'+route.toLowerCase()
  const prefix=route==='Imperial'?'quest/legacy_button_':'quest/legacy_button_reb_'
  const goal=route==='Imperial'?[-304,-6940]:[-260,-6930]
  let phase='entry', life, origin, session, pending=null, prior=null, observed=-1
  const seen=new Set()
  function live(id) {
    const o=index.get(id)
    requireMatch(valid(id)&&o?.id===id&&o.present===true&&o.ready===true&&o.visible!==false&&
      Number.isSafeInteger(o.life)&&o.life>0)
    return o
  }
  function remember(now) {
    requireMatch(phase==='draci'&&live(actor).life===life&&now.parent==='0'&&triple(now.world))
    origin=[...now.world]
    phase='terminal'
  }
  // Only invoked by action825 after the corresponding real journal edge.
  // The host can consume this descriptor once to arm the fixed leg. No XYZ.
  function arm(kind,revision) {
    requireMatch(!pending&&phase===kind&&(kind==='terminal'||kind==='return')&&
      Number.isSafeInteger(revision)&&revision>=0&&live(actor).life===life)
    pending=Object.freeze({kind,recipe,revision,previous:prior,
      active_mask:kind==='terminal'?0x1f08:0x1e08,done_mask:kind==='terminal'?7:0x107})
  }
  function accept(kind,now,revision) {
    requireMatch(kind===phase&&Number.isSafeInteger(revision)&&revision>=0)
    phase='spent'
    const binding=kind==='entry'?Object.freeze({kind,recipe,revision,previous:null,
      active_mask:2,done_mask:1}):pending
    requireMatch(binding?.kind===kind&&revision>=binding.revision)
    pending=null
    const p=verify(kind,now.positioning,binding)
    const self=live(actor)
    life??=self.life
    requireMatch(self.life===life&&p?.actor===actor&&p.recipe===recipe&&p.kind===kind&&
      p.revision===binding.revision&&p.previous===prior&&digest(p.receipt)&&!seen.has(p.receipt)&&
      p.scene==='tatooine'&&p.posture===0&&p.parent===now.parent&&p.parent===self.parent&&
      p.clear===true&&p.floor===true&&near(p.world,now.world)&&near(p.local,self.position,.15)&&
      Number.isSafeInteger(p.observed_ms)&&p.observed_ms>observed)
    if(kind==='entry'){
      const j=p.journal
      requireMatch(digest(p.attempt,32)&&digest(p.generation)&&digest(p.nonce,32)&&
        p.attempt!==p.nonce&&digest(p.request_sha)&&
        j?.completed===prefix+'valarian'&&j.normal_grant===prefix+'darklighter'&&
        j.grant_count===1&&j.other_cache_absent===true&&j.terminal_credit===false&&
        Math.hypot(p.world[0]-goal[0],p.world[2]-goal[1])>20)
      session={attempt:p.attempt,generation:p.generation,nonce:p.nonce,request_sha:p.request_sha}
    }
    requireMatch(Object.entries(session).every(([k,v])=>p[k]===v))
    if(kind==='terminal') {
      const t=now.terminal
      const cell=live(now.parent), building=live(cell.parent), item=live(t.id)
      requireMatch(p.cell===11&&cell.index===11&&p.building===building.id&&
        p.building_template===cave&&building.parent==='0'&&p.target===item.id&&
        item.parent===cell.id&&item.life===t.life&&t.template===pad&&p.target_template===pad&&
        near(item.position,localPad)&&near(item.position,t.local)&&near(now.local,p.local)&&
        near(world(building,p.local),p.world,.15)&&distance(p.local,localPad)<5&&
        distance(now.local,item.position)<5&&p.sight===true)
    }else{
      requireMatch(p.parent==='0'&&near(p.local,p.world))
      if(kind==='return')requireMatch(near(p.world,origin)&&near(now.world,origin))
    }
    seen.add(p.receipt)
    prior=p.receipt
    observed=p.observed_ms
    phase=kind==='entry'?'draci':kind==='terminal'?'return':'done'
    return true
  }
  return Object.freeze({arm,remember,accept,pending:()=>pending})
}
