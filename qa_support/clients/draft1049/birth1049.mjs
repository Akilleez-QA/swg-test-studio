// Dormant C1049HUNT mappings. No account, creation, roster, key reader or
// World launcher here. The caller owns admission and continuous actor proof.
import {world766} from '../common1032-studio/fresh_input.mjs'

const id='P20-79-HUNT', tester='W8', recipe='hunt79'
const need=ok=>{if(!ok)throw Error('Invalid hunt79 entry')}
const ordinary=Object.freeze([null,'combat_marksman','class_commando_phase1_novice'])
const bound=['id','tester','slot','attempt','scope','generation','digest','actor_binding']
const taskKeys=[...bound,'mode','scope766','kind','plan_kind','scene','expires',
  'profile','setup','build','player_utility']
const eventKeys=[...bound,'control','event','source','processed']
const seen=new Set()
const hex=(value,size=64)=>typeof value==='string'&&value.length===size&&
  /^[0-9a-f]+$/.test(value)&&!/^0+$/.test(value)

function exact(obj,keys){
  return !!obj&&Object.getPrototypeOf(obj)===Object.prototype&&
    Reflect.ownKeys(obj).length===keys.length&&keys.every(key=>{
      const d=Object.getOwnPropertyDescriptor(obj,key)
      return d?.enumerable===true&&Object.hasOwn(d,'value')
    })
}

// Matches fresh_create.mjs request(): null selects its commando_1a fallback
// and its fixed mos_eisley token. No claimed profession or arrival on Corellia.
export function starter1049(ticket){
  need(exact(ticket,['id','tester','recipe','profession','expires'])&&ticket.id===id&&
    ticket.tester===tester&&ticket.recipe===recipe&&ticket.profession===null&&
    Number.isSafeInteger(ticket.expires)&&Number.isSafeInteger(ticket.expires*1000)&&ticket.expires*1000>Date.now())
  return ordinary
}

// One foreground event from the guarded C616 path, never a creation reply.
// Same call convention as pending766 plus the underlying GamePeer in connect().
export function pending1049(task,event){
  need(exact(task,taskKeys)&&task.id===id&&task.tester===tester&&task.mode===recipe&&
    task.kind==='ordinary'&&task.plan_kind==='protocol'&&task.scope766==='C766AUTO'&&
    task.scene==='tatooine'&&typeof task.slot==='string'&&/^qa(?:0[1-9]|10)$/.test(task.slot)&&
    hex(task.attempt,32)&&!seen.has(task.attempt)&&
    [...bound.slice(4),'profile','setup','build','player_utility'].every(k=>hex(task[k]))&&
    Number.isSafeInteger(task.expires)&&Number.isSafeInteger(task.expires*1000)&&task.expires*1000>Date.now())
  need(exact(event,eventKeys)&&bound.every(k=>event[k]===task[k])&&
    event.source==='tester'&&event.control==='enter-world'&&event.event==='keypress'&&
    Number.isSafeInteger(event.processed)&&event.processed>0)
  const age=Date.now()-event.processed, then=performance.now()-age
  need(age>=0&&age<120000)
  seen.add(task.attempt)
  const frozen={...task}, selected={...event}
  let world, peer, timer, closed=false, scenes=0
  function close(){
    closed=true
    clearTimeout(timer)
    if(globalThis.studioInput766===enter)delete globalThis.studioInput766
    world=peer=undefined
  }
  function current(ok){
    if(!ok||closed||Date.now()>=frozen.expires*1000||
       !exact(task,taskKeys)||!taskKeys.every(k=>task[k]===frozen[k])||
       !exact(event,eventKeys)||!eventKeys.every(k=>event[k]===selected[k])||
       (!scenes&&performance.now()-then>=120000)){
      close()
      need(false)
    }
  }
  function enter(owner){
    current(!world&&owner&&typeof owner==='object'&&!globalThis.studioInput766)
    world=owner
    globalThis.studioInput766=enter
  }
  enter.connect=(owner,scene,send,transport)=>{
    current(world&&owner===world&&globalThis.studioInput766===enter&&
      transport&&typeof transport==='object'&&typeof send==='function'&&
      (scenes===0&&scene==='terrain/tatooine.trn'||
       (scenes===1||scenes===2)&&peer===transport&&scene==='terrain/corellia.trn'))
    if(++scenes!==1)return
    peer=transport
    // The native ClientInactivityMessage for this one action. The original
    // inactivity deadline never moves on the Corellia SceneReady boundaries.
    const publish=idle=>send(Buffer.from([2,0,0xc2,0x91,0x3b,0x17,Number(idle)]))
    try{
      publish(false)
      timer=setTimeout(()=>{
        if(!closed){try{publish(true)}catch{close()}}
      },Math.max(0,Math.ceil(900000-(performance.now()-then))))
      timer.unref()
    }catch{close();need(false)}
  }
  enter.close=close
  return Object.freeze(enter)
}

// Apply at the stock verified lib/world.js hook. All scene boundaries
// supply the actual peer. Capture it for the original idle timer as well.
export function world1049(source){
  const marked=world766(source)
  const hook='globalThis.studioInput766?.connect(this,this.#scene?.scene??this.#scene,packet=>this.#peer.send(packet));'
  need(marked.split(hook).length===2)
  return marked.replace(hook,
    '((peer)=>globalThis.studioInput766.connect(this,this.#scene?.scene??this.#scene,packet=>peer.send(packet),peer))(this.#peer);')
}
