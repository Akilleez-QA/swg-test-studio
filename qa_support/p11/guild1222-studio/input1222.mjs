// C616 input semantics for the single admitted C766 actor and World.
// A processed foreground Enter World control is the only source of activity.
// No roster, clock, poll or gameplay event renews its age.
const fields=['id','tester','slot','attempt','scope','generation','digest','actor_binding']
const need=ok=>{if(!ok)throw Error('Missing or stale fresh Enter World action')}
const hex=(s,n=64)=>typeof s==='string'&&s.length===n&&/^[a-f0-9]+$/.test(s)&&!/^0+$/.test(s)
const admitted=new Set()
function control(task,event,group){
  need(group instanceof Map&&task.id==='Controller-P11-292'&&task.mode==='guild292'&&
    task.tester==='W2'&&task.kind==='ordinary'&&
    task.plan_kind==='protocol'&&task.scene==='tatooine'&&task.scope766==='C766AUTO'&&
    ['W2','W3','W7','W8'].includes(task.tester)&&/^qa(?:0[1-9]|10)$/.test(task.slot)&&
    hex(task.attempt,32)&&fields.slice(4).every(k=>hex(task[k]))&&
    Number.isSafeInteger(task.expires)&&task.expires*1000>Date.now())
  need(event&&Object.keys(event).length===fields.length+4&&fields.every(k=>event[k]===task[k])&&
    event.control==='enter-world'&&event.event==='keypress'&&event.source==='tester'&&
    Number.isSafeInteger(event.processed)&&event.processed>0&&!admitted.has(task.attempt))
  const age=Date.now()-event.processed, then=performance.now()-age
  need(age>=0&&age<120000)
  if(!group)admitted.add(task.attempt)
  const pinned=fields.map(k=>task[k]), deadline=task.expires*1000
  let owner, used=false, closed=false, sent=false, timer, originalPeer, relocated=false
  const immutable=value=>{
    const copy={...value}, keys=Object.keys(copy)
    return ()=>keys.length===Object.keys(value).length&&keys.every(k=>value[k]===copy[k])
  }
  const sameTask=immutable(task),sameEvent=immutable(event)
  function fresh(){
    return !closed&&Date.now()<deadline&&performance.now()-then<120000&&
      fields.every((k,i)=>task[k]===pinned[i])&&sameTask()&&sameEvent()
  }
  function enter(world){
    need(!used&&fresh()&&world&&typeof world==='object'&&!globalThis.studioInput766)
    used=true
    owner=world
    if(group)group.set(world,enter)
    else globalThis.studioInput766=enter
  }
  enter.connect=(world,scene,send,peer)=>{
    need(owner&&owner===world&&scene==='terrain/tatooine.trn'&&!closed)
    if(sent)return // a second same-zone scene never refreshes inactivity
    need(fresh()&&typeof send==='function')
    sent=true
    // C605: uint16 count, ClientInactivityMessage CRC32, one native bool.
    const publish=idle=>send(Buffer.from([2,0,0xc2,0x91,0x3b,0x17,Number(idle)]))
    try{publish(false)}catch(error){enter.close();throw error}
    timer=setTimeout(()=>{
      if(!closed){try{publish(true)}catch{enter.close()}}
    },Math.max(0,Math.ceil(900000-(performance.now()-then))))
    timer.unref()
  }
  enter.close=()=>{
    closed=true
    clearTimeout(timer)
    if(globalThis.studioInput766===enter)delete globalThis.studioInput766
    owner=originalPeer=undefined
  }
  return Object.freeze(enter)
}

// One ordinary Enter action per World, using the same supervisor. Bind
// both before any login. A signal for one client never marks the other active.
export function pairInput1222(tasks,events,worlds){
  const roles=['actor','partner'], routes=new Map()
  for(const x of [tasks,events,worlds])need(x&&Object.keys(x).sort().join(',')==='actor,partner')
  const {actor:a,partner:b}=tasks
  need(!globalThis.studioInput766&&worlds.actor!==worlds.partner&&a.slot!==b.slot&&
    a.actor_binding!==b.actor_binding&&a.digest!==b.digest&&a.attempt===b.attempt&&
    a.scope===b.scope&&a.generation===b.generation&&a.expires===b.expires)
  for(const role of roles){
    const t=tasks[role]
    need(t.id==='Controller-P11-292'&&t.mode===a.mode&&t.mode==='guild292'&&
      t.tester==='W2'&&t.role===role)
    control(t,events[role],routes)(worlds[role])
  }
  admitted.add(a.attempt)
  const controller=Object.freeze({
    connect(world,scene,send){
      need(routes.has(world))
      routes.get(world).connect(world,scene,send)
    },
    close(){
      for(const enter of routes.values())enter.close()
      routes.clear()
      if(globalThis.studioInput766===controller)delete globalThis.studioInput766
    }
  })
  globalThis.studioInput766=controller
  return controller
}

// Only transform the verified lib/world.js for a fresh assignment. This is
// the same reliable peer and synchronous boundary as C616, before SceneReady.
export function world766(source){
  const marker='this.#peer.send(wire.sceneReady());'
  need(source.split(marker).length===2&&!source.includes('studioInput766'))
  return source.replace(marker,
    '((peer)=>globalThis.studioInput766?.connect(this,this.#scene?.scene??this.#scene,packet=>peer.send(packet),peer))(this.#peer); '+marker)
}
