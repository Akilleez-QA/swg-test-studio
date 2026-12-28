// One disposable process, one Cache actor or the two roles of one Burst.
// The caller owns the two typed source transformations, real entry actions,
// signed scope and controls. No commands except stock leave originate here.
import {createHash} from 'node:crypto'
import {readFileSync} from 'node:fs'
import {registerHooks} from 'node:module'
import {pathToFileURL} from 'node:url'

const sha=x=>createHash('sha256').update(x).digest('hex')
const pin=(s,n=64)=>typeof s==='string'&&s.length===n&&/^[a-f0-9]+$/.test(s)&&!/^0+$/.test(s)
const exact=(obj,list)=>obj&&Object.keys(obj).length===list.length&&list.every(k=>Object.hasOwn(obj,k))
const need=ok=>{if(!ok)throw Error('Unverified ordinary World')}
const phases=['connecting','authorizing','selecting','loading','ready']
const scene='terrain/tatooine.trn'
const pairs='Controller-P09-400'
const endpoint=Object.freeze({host:'127.0.0.1',port:44453})
const once=(s,marker,extra)=>{
  need(typeof s==='string'&&s.split(marker).length===2)
  return s.replace(marker,()=>marker+extra)
}
function validated(task,tasks,events){
  const pair=task.id===pairs, roles=pair?['actor','partner']:['actor']
  need((pair?task.tester==='W2':task.id==='Controller-P09-68'&&task.tester==='W7')&&
    task.scene==='tatooine'&&pin(task.attempt,32)&&pin(task.generation)&&pin(task.authorization_sha)&&
    [task.bindings,task.profiles,task.births,tasks,events].every(obj=>exact(obj,roles)))
  const profiles={}
  for(const role of roles){
    const t=tasks[role],p=task.profiles[role],b=task.births[role],e=events[role]
    need(t.role===role&&t.kind==='ordinary'&&t.plan_kind==='protocol'&&t.scope766==='C766AUTO'&&
      (pair?t.mode==='burst400':['cache68imperial','cache68rebel'].includes(t.mode))&&
      ['tester','id','scene','attempt','generation'].every(k=>t[k]===task[k])&&
      pin(t.digest)&&t.scope===task.authorization_sha&&Number.isSafeInteger(t.expires)&&
      t.expires===tasks.actor.expires&&t.expires*1000>Date.now()&&
      t.slot===task.bindings[role]&&/^qa(0[1-9]|10)$/.test(t.slot)&&
      b.status==='created'&&b.roster_confirmed===true&&b.slot===t.slot&&b.attempt===task.attempt&&
      pin(b.creation_receipt_sha)&&exact(p,['username','scene','characterId'])&&
      typeof p.username==='string'&&/^qa[0-9a-z]{13}$/.test(p.username)&&p.scene===t.scene&&
      typeof p.characterId==='string'&&/^[1-9][0-9]{0,18}$/.test(p.characterId)&&
      BigInt(p.characterId)>1n&&BigInt(p.characterId)<2n**63n&&
      t.profile===b.profile&&t.profile===sha(JSON.stringify(p,['characterId','scene','username']))&&
      t.actor_binding===sha(JSON.stringify(['object',p.characterId]))&&b.actor==='actor_'+t.actor_binding&&
      b.account==='account_'+sha(JSON.stringify(['user',p.username])))
    const fields=['id','tester','slot','attempt','scope','generation','digest','actor_binding']
    need(exact(e,[...fields,'control','event','source','processed'])&&fields.every(k=>e[k]===t[k])&&
      e.control==='enter-world'&&e.event==='keypress'&&e.source==='tester'&&Number.isSafeInteger(e.processed)&&
      e.processed<=Date.now()&&Date.now()-e.processed<120000)
    profiles[role]=Object.freeze({...p})
  }
  if(pair)need(['slot','actor','account','profile','creation_receipt_sha'].every(
    k=>task.births.actor[k]!==task.births.partner[k])&&tasks.actor.digest!==tasks.partner.digest)
  return {roles,profiles,expires:tasks.actor.expires*1000}
}

// Pin the complete parity_modules.json path/digest set before reading any
// library source. Do not admit a caller-chosen path via the hash map.
async function library(root,hashes,transformWorld,transformWire){
  need(sha(JSON.stringify(Object.entries(hashes).sort()))===
    '04aba779ae24f3261ef1a36a0da01d1fa039ada70d7ef4b1a07bbe9ac2c42dfa')
  const files=new Map(),base=pathToFileURL(root+'/')
  for(const [path,digest] of Object.entries(hashes)){
    const url=new URL(path,base), bytes=readFileSync(url)
    need(sha(bytes)===digest)
    let source=bytes.toString('utf8')
    if(path==='lib/world-messages.js')source=transformWire(source)
    if(path==='lib/world.js'){
      source=transformWorld(source)
      source=once(source,'if (event.id === this.#actor.id) {',
        " if(event.type==='object') globalThis.studio838.actor(this,event);")
    }
    if(path==='lib/game-peer.js'){
      // Observe the actual native exchange. Do not change packet shape,
      // reply matching, retransmission, clock offsets or polling cadence.
      source=once(source,'this.#clockSent = now;',
        ' globalThis.studio838.sent(this,this.#socket,now);')
      source=once(source,'this.#offset = packet.readUInt32BE(4) - (performance.now() + this.#clockSent) / 2;',
        ' globalThis.studio838.reply(this,this.#socket,this.#clockSent);')
    }
    need(typeof source==='string')
    files.set(url.href,source)
  }
  const hook=registerHooks({load(url,context,next){
    if(url.startsWith('node:'))return next(url,context)
    need(files.has(url))
    return {format:'module',source:files.get(url),shortCircuit:true}
  }})
  try{
    const [{exchange},{World},{EntityIndex},login,status,wire]=await Promise.all(
      ['exchange','world','entities','login','status','world-messages'].map(k=>import(new URL('lib/'+k+'.js',base))))
    return {exchange,World,EntityIndex,reader:{...login,...status},wire}
  }finally{hook.deregister()}
}

// parity_worker roster selection. Never accept a substituted character,
// galaxy, additional character, supplied endpoint or alternate service.
async function selected(exchange,profile,active){
  const credentials={username:profile.username}
  need(active())
  const roster=await exchange(endpoint,credentials)
  const matches=roster.galaxies.filter(row=>row.name==='swg'&&row.status==='Online')
  need(matches.length===1&&roster.characters.length===1)
  const [actor]=roster.characters
  need(actor.galaxyId===matches[0].id&&String(actor.id)===profile.characterId&&active())
  const ticket=await exchange(endpoint,credentials,{selection:actor})
  need(ticket.galaxy.name==='swg'&&ticket.galaxy.status==='Online'&&
    ticket.galaxy.id===actor.galaxyId&&ticket.character.galaxyId===actor.galaxyId&&
    String(ticket.character.id)===profile.characterId&&[44463,44464].includes(ticket.gamePort)&&active())
  return ticket
}

function lifecycle({roles,profiles,expires},{World,exchange,EntityIndex,reader,wire},{bind,end,fail}){
  const rows=roles.map(role=>({role,count:0,phase:null,used:new Set(),matches:0}))
  const worlds={},waiting=new Set(),exits={}
  const pair=roles.length===2
  let attached,started=false,usable=false,initial=!pair,stopping=false,failed=false,done=false
  let finish
  const ended=new Promise(resolve=>{finish=resolve})
  const active=()=>!stopping&&!failed&&Date.now()<expires
  const current=()=>active()&&rows.every(r=>r.phase==='ready'&&r.count>0&&r.matches===2&&
    !r.retired&&!r.exit&&r.socket&&r.peer)
  function notify(){
    for(const f of waiting)f()
  }
  function settle(){
    need(started)
    return new Promise((resolve,reject)=>{
      const timer=setTimeout(()=>abort('clock-timeout'),Math.max(1,Math.min(155000,expires-Date.now())))
      function test(){
        if(active()&&!current())return
        waiting.delete(test)
        clearTimeout(timer)
        if(!current())reject(Error('Ordinary World unavailable'))
        else resolve(true)
      }
      waiting.add(test)
      test()
    })
  }
  function complete(){
    if(done||rows.some(r=>!r.exit))return
    done=true
    if(globalThis.studio838===hooks)delete globalThis.studio838
    const result=Object.freeze({...exits})
    try{end(result)}finally{finish(result)}
  }
  function endedRole(r,reason){
    if(r.exit)return
    exits[r.role]=r.exit=r.leaving&&r.phase==='leaving'&&reason==='loggedOut'?'loggedOut':'disconnected'
    if(!stopping)abort('disconnected')
    complete()
  }
  function leaveRole(r){
    if(r.exit||r.leaving)return
    if(!r.opened){exits[r.role]=r.exit='notStarted';return}
    // Prior to ready, action(leave) cancels the library instead of sending
    // ordinary leave. Wait for actual ready or the library's own terminal event.
    if(r.phase==='ready'){
      r.leaving=true
      try{worlds[r.role].action({kind:'leave'})}catch{abort('leave')}
    }
  }
  function leave(){
    if(!stopping){
      stopping=true
      notify()
      try{attached?.close()}catch{abort('controls')}
      for(const r of rows)leaveRole(r)
      complete()
    }
    return ended
  }
  function abort(reason){
    if(failed)return
    failed=true
    try{fail(reason)}finally{leave()}
  }
  function checked(reason,fn){
    try{fn()}catch{abort(reason)}
  }
  function bound(role,peer){
    const r=rows.find(x=>x.role===role)
    need(r?.opened&&peer&&typeof peer==='object'&&!r.peer&&!rows.some(x=>x.peer===peer))
    r.peer=peer
  }
  function endpointCheck(r,socket){
    const remote=socket.remoteAddress(),local=socket.address()
    need(remote.address===endpoint.host&&remote.port===r.port&&
      Number.isInteger(local.port)&&local.port>0&&local.port<=65535&&
      !rows.some(x=>x!==r&&(x.socket===socket||x.local===local.port)))
    if(r.socket)need(r.socket===socket&&r.local===local.port)
    else{r.socket=socket;r.local=local.port}
  }
  // First-scene clocks permit asking for Cache setup. They do not mean
  // the delayed ordinary placement has already reached this World.
  const canMove=r=>!r.moved&&(pair?usable:initial)&&['ready','loading'].includes(r.phase)
  async function placed(){
    need(initial&&usable&&active())
    await settle()
    need(initial&&current())
    initial=false
  }
  const hooks=Object.freeze({
    sent(peer,socket,now){
      if(stopping)return
      checked('clock',()=>{
        const r=rows.find(x=>x.peer===peer)
        need(r&&Number.isFinite(now))
        endpointCheck(r,socket)
        const tag=Math.floor(now)&65535
        r.pending=r.phase==='ready'&&r.count>0&&!r.retired&&!r.used.has(tag)?now:null
        r.used.add(tag)
      })
    },
    reply(peer,socket,sent){
      if(stopping)return
      checked('clock',()=>{
        const r=rows.find(x=>x.peer===peer)
        need(r&&r.socket===socket)
        endpointCheck(r,socket)
        if(r.pending==null||r.pending!==sent)return
        r.pending=null
        const age=performance.now()-sent
        need(r.phase==='ready'&&r.count>0&&!r.retired&&age>=0&&age<60000)
        r.matches=Math.min(2,r.matches+1)
        notify()
      })
    },
    actor(world,e){
      if(stopping)return
      checked('actor',()=>{
        const r=rows.find(x=>worlds[x.role]===world)
        need(r&&e.id===profiles[r.role].characterId&&!r.retired)
        if(e.present===true){need(!r.spawned&&r.phase==='loading');r.spawned=true;return}
        need(e.present===false&&r.spawned&&canMove(r)&&attached.transit?.(r.role,e)===true)
        r.retired=true;r.pending=null;r.matches=0
      })
    }
  })
  function state(r,e){
    if(e.type==='state'){
      const from=r.phase,to=e.phase
      r.phase=to
      if(stopping){
        if(to==='ready')leaveRole(r)
        return
      }
      if(to==='ready'||to==='loading')need(e.scene===scene&&Array.isArray(e.position)&&
        e.position.length===3&&e.position.every(Number.isFinite))
      if(to==='loading'&&(from==='ready'||from==='loading')){
        need(canMove(r)&&attached.transit?.(r.role,e)===true)
        r.moved=true;r.retired=false;r.spawned=false;r.count=0;r.matches=0;r.pending=null
      }else need(to===phases[phases.indexOf(from)+1]&&!r.retired)
      attached.state(r.role,e)
    }else if(!stopping&&e.type==='objects'&&r.phase==='ready'){
      need(Number.isSafeInteger(e.count)&&e.count>=0&&(!r.count||e.count||r.retired))
      r.count=e.count
      attached.state(r.role,e)
    }
  }
  async function start(){
    need(!started&&active()&&!globalThis.studio838)
    started=true
    globalThis.studio838=hooks
    try{
      const tickets=await Promise.all(roles.map(k=>selected(exchange,profiles[k],active)))
      need(active())
      for(const [i,r] of rows.entries()){
        r.port=tickets[i].gamePort
        worlds[r.role]=new World(tickets[i],e=>checked('state',()=>state(r,e)),reason=>endedRole(r,reason))
      }
      attached=await bind({worlds:Object.freeze(worlds),reader,EntityIndex,wire,peerBound:bound})
      need(typeof attached?.state==='function'&&typeof attached.close==='function')
      for(const r of rows){
        need(active())
        r.opened=true
        worlds[r.role].start({host:endpoint.host,gamePort:r.port})
        need(r.peer)
      }
      await settle()
      need(current())
      usable=true
      return true
    }catch{
      if(!stopping)abort('startup')
      throw Error('Ordinary World unavailable')
    }
  }
  return Object.freeze({start,settle,placed,current,leave})
}

export async function runtime838({root,hashes,task,tasks,events,bind,end,fail,transformWorld,transformWire}){
  const admission=validated(task,tasks,events)
  need([bind,end,fail,transformWorld,transformWire].every(f=>typeof f==='function'))
  const lib=await library(root,hashes,transformWorld,transformWire)
  return lifecycle(admission,lib,{bind,end,fail})
}
