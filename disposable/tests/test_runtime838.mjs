// In-memory fixtures only. No stock World, ticket, socket, timer cadence,
// profile directory, operator input or character session is opened.
import {createHash} from 'node:crypto'
import {readFileSync} from 'node:fs'
import test from 'node:test'
import assert from 'node:assert/strict'

// Exercise internal pure guards and lifetime hooks without adding any way
// to substitute a transport in the deployed runtime.
const source=readFileSync(new URL('../runtime838.mjs',import.meta.url),'utf8')
const {validated,lifecycle}=await import('data:text/javascript;base64,'+
  Buffer.from(source+'\nexport {validated,lifecycle}').toString('base64'))
const sha=o=>createHash('sha256').update(JSON.stringify(o)).digest('hex')
const location={position:[1,2,3],scene:'terrain/tatooine.trn'}
function fixture(pair=true,options={}){
  const roles=pair?['actor','partner']:['actor']
  const task={id:pair?'Controller-P09-400':'Controller-P09-68',tester:pair?'W2':'W7',
    generation:'a'.repeat(64),attempt:'c'.repeat(32),authorization_sha:'d'.repeat(64),
    scene:'tatooine',bindings:{},births:{},profiles:{}}
  const tasks={},events={},now=Date.now(),end=[],fails=[],log=[],worlds={}
  for(const [i,k] of roles.entries()){
    const slot=task.bindings[k]='qa0'+(i+1)
    const p=task.profiles[k]={characterId:String(70+i),scene:task.scene,username:'qa'+String(i).repeat(13)}
    const actor_binding=sha(['object',p.characterId])
    const b=task.births[k]={attempt:task.attempt,slot,status:'created',roster_confirmed:true,
      creation_receipt_sha:sha(['fixture',k]),actor:'actor_'+actor_binding,
      account:'account_'+sha(['user',p.username]),profile:sha(p)}
    const shared={id:task.id,slot,tester:task.tester,attempt:task.attempt,generation:task.generation,
      scope:task.authorization_sha,digest:sha(k),actor_binding}
    tasks[k]={...shared,kind:'ordinary',plan_kind:'protocol',role:k,scene:task.scene,profile:b.profile,
      scope766:'C766AUTO',mode:pair?'burst400':'cache68rebel',expires:Math.ceil(now/1000)+600}
    events[k]={...shared,control:'enter-world',event:'keypress',source:'tester',processed:now}
  }
  const active=validated(task,tasks,events)
  const galaxy={name:'swg',status:'Online',id:1}
  async function exchange(target,choice,handoff){
    assert.deepEqual(target,{host:'127.0.0.1',port:44453})
    const key=roles.find(k=>task.profiles[k].username===choice.username)
    const character={id:task.profiles[key].characterId,galaxyId:1}
    if(!handoff)return {galaxies:[galaxy],characters:options.extra?[character,character]:[character]}
    assert.deepEqual(handoff.selection,character)
    return {character,galaxy,gamePort:options.port??44463}
  }
  let attached,closed=0
  class FakeWorld{
    constructor(ticket,emit,finish){
      this.id=ticket.character.id;this.emit=emit;this.finish=finish
      this.role=roles.find(k=>task.profiles[k].characterId===this.id)
      this.local=50000+roles.indexOf(this.role)
      this.remote=44463
      this.socket={address:()=>({port:this.local}),remoteAddress:()=>({address:'127.0.0.1',port:this.remote})}
      this.peer={};this.calls=0
    }
    phase(phase){this.emit({type:'state',phase,...location})}
    clock(stamp,reply=true){
      const cb=globalThis.studio838
      cb.sent(this.peer,this.socket,stamp)
      if(reply)cb.reply(this.peer,this.socket,stamp)
    }
    spawn(present=true){globalThis.studio838.actor(this,{type:'object',id:this.id,present})}
    load(){
      this.phase('loading')
      this.spawn()
      this.phase('ready')
      this.emit({type:'objects',count:12})
    }
    start(target){
      assert.ok(attached)
      assert.deepEqual(target,{host:'127.0.0.1',gamePort:44463})
      this.phase('connecting')
      attached(this.role,this.peer)
      this.clock(1)
      this.phase('authorizing')
      this.phase('selecting')
      this.load()
      worlds[this.role]=this
    }
    action(which){
      assert.deepEqual(which,{kind:'leave'})
      assert.equal(++this.calls,1)
      this.phase('leaving')
      this.finish(this.role===options.drop?'closed':'loggedOut')
    }
  }
  const runtime=lifecycle(active,{World:FakeWorld,exchange},{
    async bind({worlds:w,peerBound}){
      assert.deepEqual(Object.keys(w),roles)
      assert.equal(Object.keys(worlds).length,0)
      attached=peerBound
      return {state:(role,e)=>log.push([role,e.phase??e.count]),
        transit:(k,e)=>options.allow===k,close(){closed++}}
    },end:r=>end.push(r),fail:r=>fails.push(r)
  })
  async function begin(){
    const starting=runtime.start()
    const caught=starting.catch(()=>false)
    await new Promise(resolve=>setImmediate(resolve))
    return {started:caught}
  }
  return {task,tasks,events,begin,worlds,runtime,end,fails,log,closed:()=>closed}
}
test('current roles, QA identity, exact event, birth and slot must all match before admission',()=>{
  for(const mutate of [f=>f.task.bindings.partner='qa01',f=>f.task.tester='W7',
    f=>f.task.profiles.actor.characterId='88',f=>f.tasks.actor.mode='cache68imperial',
    f=>f.task.births.actor.roster_confirmed=false,f=>f.events.partner.processed-=121000,
    f=>f.events.actor.digest=f.events.partner.digest,f=>f.task.births.partner.actor=f.task.births.actor.actor,
    f=>delete f.tasks.partner]){
    const f=fixture()
    mutate(f)
    assert.throws(()=>validated(f.task,f.tasks,f.events))
  }
})
test('both Worlds require two distinct post-ready replies each and leave independently',async()=>{
  const f=fixture(),{started}=await f.begin()
  for(const w of Object.values(f.worlds)){
    w.clock(2)
    globalThis.studio838.reply(w.peer,w.socket,2)
    w.clock(2)
  }
  assert.equal(f.runtime.current(),false)
  f.worlds.actor.clock(3)
  assert.equal(f.runtime.current(),false)
  f.worlds.partner.clock(3)
  assert.equal(await started,true)
  assert.equal(f.runtime.current(),true)
  assert.equal(await f.runtime.settle(),true)
  const exit={actor:'loggedOut',partner:'loggedOut'}
  assert.deepEqual(await f.runtime.leave(),exit)
  assert.equal(f.runtime.current(),false)
  assert.deepEqual(await f.runtime.leave(),exit)
  assert.equal(f.closed(),1)
  assert.deepEqual(f.end,[exit])
  assert.deepEqual(f.fails,[])
  await assert.rejects(f.runtime.start())
})
test('one approved initial Cache reload invalidates every old challenge',async()=>{
  const f=fixture(false,{allow:'actor'}),{started}=await f.begin()
  const w=f.worlds.actor
  w.clock(2)
  w.clock(3,false)
  w.spawn(false)
  w.emit({type:'objects',count:0})
  w.load()
  globalThis.studio838.reply(w.peer,w.socket,3)
  w.clock(4)
  assert.equal(f.runtime.current(),false)
  w.clock(5)
  assert.equal(await started,true)
  w.phase('loading')
  assert.equal(f.runtime.current(),false)
  w.phase('ready')
  assert.deepEqual(f.fails,['state'])
  assert.deepEqual(f.end,[{actor:'loggedOut'}])
})
test('Cache setup remains open after startup and waits for two new replies after a delayed load',async()=>{
  const f=fixture(false,{allow:'actor'}),{started}=await f.begin()
  const w=f.worlds.actor
  w.clock(2);w.clock(3)
  assert.equal(await started,true)
  w.clock(4,false)
  w.spawn(false)
  const placed=f.runtime.placed()
  w.emit({type:'objects',count:0})
  w.load()
  globalThis.studio838.reply(w.peer,w.socket,4)
  w.clock(5)
  assert.equal(f.runtime.current(),false)
  w.clock(6)
  await placed
  assert.equal(f.runtime.current(),true)
  await assert.rejects(f.runtime.placed())
  assert.deepEqual(f.fails,[])
  assert.deepEqual(await f.runtime.leave(),{actor:'loggedOut'})
})
test('Cache setup without a reload still closes the transit window',async()=>{
  const f=fixture(false,{allow:'actor'}),{started}=await f.begin()
  const w=f.worlds.actor
  w.clock(2);w.clock(3)
  assert.equal(await started,true)
  await f.runtime.placed()
  w.spawn(false)
  assert.deepEqual(f.fails,['actor'])
  assert.deepEqual(f.end,[{actor:'loggedOut'}])
})
test('Burst can settle once per approved placement and cannot relabel another leg',async()=>{
  const f=fixture(true,{allow:'partner'}),{started}=await f.begin()
  for(const w of Object.values(f.worlds)){w.clock(2);w.clock(3)}
  assert.equal(await started,true)
  await assert.rejects(f.runtime.placed())
  const w=f.worlds.partner
  w.load()
  const wait=f.runtime.settle()
  w.clock(4)
  assert.equal(f.runtime.current(),false)
  w.clock(5)
  assert.equal(await wait,true)
  w.phase('loading')
  w.phase('ready')
  assert.deepEqual(f.fails,['state'])
  assert.deepEqual(f.end,[{actor:'loggedOut',partner:'loggedOut'}])
})
test('unapproved replacement, cross-socket, changed port and disappearing population are terminal',async()=>{
  for(const change of [f=>f.worlds.actor.spawn(false),
    f=>globalThis.studio838.reply(f.worlds.actor.peer,f.worlds.partner.socket,2),
    f=>{f.worlds.partner.remote=44464;f.worlds.partner.clock(4)},
    f=>f.worlds.actor.emit({type:'objects',count:0})]){
    const f=fixture(),{started}=await f.begin()
    change(f)
    assert.equal(await started,false)
    assert.equal(f.runtime.current(),false)
    assert.equal(f.fails.length,1)
    assert.deepEqual(f.end,[{actor:'loggedOut',partner:'loggedOut'}])
  }
})
test('unexpected close preserves the disconnected side and leaves only the surviving ready role',async()=>{
  const f=fixture(),{started}=await f.begin()
  f.worlds.partner.finish('loggedOut')
  assert.equal(await started,false)
  assert.equal(f.worlds.partner.calls,0)
  assert.equal(f.worlds.actor.calls,1)
  assert.deepEqual(f.end,[{partner:'disconnected',actor:'loggedOut'}])
  assert.deepEqual(f.fails,['disconnected'])
})
test('unverified roster or alternate endpoint bars both Worlds, never reports logout',async()=>{
  for(const option of [{port:44465},{extra:true}]){
    const f=fixture(true,option)
    await assert.rejects(f.runtime.start())
    assert.deepEqual(f.worlds,{})
    assert.deepEqual(f.fails,['startup'])
    assert.deepEqual(f.end,[{actor:'notStarted',partner:'notStarted'}])
  }
})
