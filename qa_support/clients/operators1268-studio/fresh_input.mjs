// C616 input semantics for the single admitted C766 actor and World.
// A processed foreground Enter World control is the only source of activity.
// No roster, clock, poll or gameplay event renews its age.
import {current1198,ENT,SHOP} from './release1198.mjs'
const modes=new Map([['Controller-P03-727','medic725'],['W3-1002-scout','scout1002'],
  ['Controller-P01-77','palace723'],['Controller-P02-89','jedi89']])
const fields=['id','tester','slot','attempt','scope','generation','digest','actor_binding']
const marketFields=new Set([...fields,'mode','scope766','kind','plan_kind','scene','expires',
  'profile','setup','build','player_utility'])
const visitor=t=>t?.id==='Controller-P14-769'&&t.mode==='market769'&&t.tester==='W7'&&
  t.generation!=='27f51008ec92be9f716d6487f6f60a79158b4f3c49e61a0eba2b79afbdd60bae'&&
    t.generation!=='ef03c63719f2f4c2af06ddccf5f346a01d55e31aa9e03d3528c78894d572c4a6'&&
  Object.keys(t).every(k=>marketFields.has(k))
const need=ok=>{if(!ok)throw Error('Missing or stale fresh Enter World action')}
const hex=(s,n=64)=>typeof s==='string'&&s.length===n&&/^[a-f0-9]+$/.test(s)&&!/^0+$/.test(s)
const admitted=new Set()
export function pending766(task,event){
  return control(task,event,null)
}

function control(task,event,group){
  const p13=task?.id===ENT||task?.id===SHOP
  if(p13)need(!group&&current1198(task)&&
    Object.keys(task).length===marketFields.size&&Object.keys(task).every(k=>marketFields.has(k))&&
    hex(task.profile)&&hex(task.player_utility)&&Number.isSafeInteger(task.expires*1000)&&
    task.build==='154056d8f5b0ffef927bf6442fc507421defa7d48d4c0e6c8e337e4815ed224e'&&
    task.setup==='3a89e0ffdc99c52b545698163b4df440231eb717cccfdf248f4d777feb16385f')
  const market=visitor(task)
  const proc=task?.id==='Controller-P06-403'&&task.mode==='medic403'&&task.tester==='W8'&&
    Object.keys(task).every(k=>marketFields.has(k))
  const train=task?.id==='Controller-P07-407'&&task.mode==='medic407'&&task.tester==='W3'&&
    !Object.hasOwn(task,'role')&&!Object.hasOwn(task,'command')&&
    task.scope756===undefined&&task.scope762===undefined
  const cache=task?.id==='Controller-P09-68'&&task.tester==='W7'&&task.role==='actor'&&
    ['cache68imperial','cache68rebel'].includes(task.mode)
  const sm=task?.id==='Controller-P05-687'&&task.tester==='W3'&&task.mode==='smuggler687'&&
     Object.keys(task).length===marketFields.size&&Object.keys(task).every(k=>marketFields.has(k))
  need((group!==null||market||cache||train||proc||sm||p13||(modes.has(task?.id)&&modes.get(task.id)===task.mode))&&task.kind==='ordinary'&&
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
    return !closed&&Date.now()<deadline&&(p13&&sent||performance.now()-then<120000)&&(!market||visitor(task))&&
      fields.every((k,i)=>task[k]===pinned[i])&&(!p13||sameTask()&&sameEvent())
  }
  function enter(world){
    need(!used&&fresh()&&world&&typeof world==='object'&&!globalThis.studioInput766)
    used=true
    owner=world
    if(group)group.set(world,enter)
    else globalThis.studioInput766=enter
  }
  enter.connect=(world,scene,send,peer)=>{
    if(p13){
      // Initial entry must be on Tatooine. A single same-peer setup scene
      // can follow, without another activity report or a reset of its age.
      const expected=sent&&task.id===SHOP?'terrain/corellia.trn':'terrain/tatooine.trn'
      if(!owner||owner!==world||globalThis.studioInput766!==enter||!peer||typeof peer!=='object'||
         typeof send!=='function'||scene!==expected||
         !fresh()||relocated||(sent&&peer!==originalPeer)){
        enter.close()
        need(false)
      }
      if(sent){relocated=true;return}
      originalPeer=peer
    }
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
export function pairInput825(tasks,events,worlds){
  const roles=['actor','partner'], routes=new Map()
  for(const x of [tasks,events,worlds])need(x&&Object.keys(x).sort().join(',')==='actor,partner')
  const {actor:a,partner:b}=tasks
  need(!globalThis.studioInput766&&worlds.actor!==worlds.partner&&a.slot!==b.slot&&
    a.actor_binding!==b.actor_binding&&a.digest!==b.digest&&a.attempt===b.attempt&&
    a.scope===b.scope&&a.generation===b.generation&&a.expires===b.expires)
  for(const role of roles){
    const t=tasks[role]
    need(t.id==='Controller-P09-400'&&t.mode===a.mode&&['burst400','burst400out'].includes(t.mode)&&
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
