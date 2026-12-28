// Synthetic inbound frames and inert, disconnected binding. Load only
// stateless codecs and ordinary projections. No client or sockets.
import test from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {pathToFileURL} from 'node:url'
import {registerHooks} from 'node:module'
import {extend825} from '../transport825.mjs'

const base=pathToFileURL(process.env.STUDIO_TEST_LIBRARY+'/lib/')
const codec=new URL('world-messages.js?solo838',base)
const hooks=registerHooks({
  load(url,c,next){
    return url===codec.href?{format:'module',source:extend825(readFileSync(codec,'utf8')),
      shortCircuit:true}:next(url,c)
  }
})
const {solo838}=await import('../solo838.mjs')
const {emptyOwner}=await import('./owner103.mjs')
const {EntityIndex}=await import(new URL('entities.js',base))
const reader=await import(new URL('login.js',base))
const wire=await import(codec)
hooks.deregister()
const scene='terrain/tatooine.trn',actor='71'
const cat=(...x)=>Buffer.concat(x)
const u=(n,w=4)=>{const b=Buffer.alloc(w);b.writeUIntLE(n,0,w);return b}
const f=x=>{const b=Buffer.alloc(4);b.writeFloatLE(x);return b}
const packet=(name,...data)=>cat(u(5,2),u(reader.opcode(name)),...data)
const id=cat(u(71),u(0))
const load=(position)=>packet('CmdStartScene',u(0,1),id,u(scene.length,2),Buffer.from(scene),...position.map(f),f(0))
let nonce=0
function fixture(route='Imperial'){
  const shared={id:'Controller-P09-68',tester:'W7',slot:'qa02',attempt:String(++nonce).padStart(32,'1'),
    digest:'f'.repeat(64),scope:'d'.repeat(64),generation:'a'.repeat(64),actor_binding:'b'.repeat(64)}
  const task={...shared,profiles:{actor:{characterId:actor}}}
  const tasks={actor:{...shared,role:'actor',scene:'tatooine',kind:'ordinary',plan_kind:'protocol',
    mode:'cache68'+route.toLowerCase(),scope766:'C766AUTO',expires:Math.ceil(Date.now()/1000)+3600}}
  const events={actor:{...shared,control:'enter-world',event:'keypress',source:'tester',processed:Date.now()}}
  let fresh=false
  const failures=[],entry=[],calls=[]
  const c=solo838({task,tasks,events,self:q=>calls.push(q),guard:()=>fresh,fail:r=>failures.push(r)})
  const world={},peer={}
  const attachment={worlds:{actor:world},reader,EntityIndex,wire,peerBound(role,bound){
    assert.equal(role,'actor')
    assert.equal(bound,peer)
  }}
  const host=c.bind(attachment)
  const api=globalThis.studioSolo838
  api.bind(world,peer,{next:()=>1,send:p=>calls.push(p),getStamp:()=>20})
  function feed(p){
    const e=wire.parseWorld(p,{id:actor})
    api.receive(world,p,e)
    return e
  }
  function place(position){
    const event=feed(load(position))
    const e={...event,type:'state',phase:'loading'}
    const transit=host.transit('actor',e)
    host.state('actor',e)
    globalThis.studioInput766.connect(world,scene,p=>entry.push(p))
    host.state('actor',{...e,phase:'ready'})
    return transit
  }
  function baseline(position){
    feed(packet('SceneCreateObjectByCrc',id,...[1,0,0,0,...position].map(f),
      u(reader.opcode('object/creature/player/shared_human_male.iff'))))
    feed(packet('UpdateContainmentMessage',id,Buffer.alloc(8),u(0)))
    const group=(n,b)=>feed(packet('BaselinesMessage',id,Buffer.from('OERC'),Buffer.of(n),u(b.length),b))
    group(3,cat(u(19,2),Buffer.alloc(28),u(0,2),Buffer.alloc(24),Buffer.of(1,0,0),Buffer.alloc(24)))
    group(4,emptyOwner())
    group(6,cat(u(18,2),Buffer.alloc(13+36),u(1,2),Buffer.alloc(8+24+2+8+4+16)))
    feed(packet('SceneEndBaselines',id))
  }
  function close(){
    host.close()
    feed(packet('LogoutMessage'))
    delete globalThis.studioSolo838
  }
  const setup={actor,attempt:task.attempt,generation:task.generation,kind:'entry',recipe:tasks.actor.mode,
    world:[-282,4,route==='Imperial'?-6940:-6930],scene:'tatooine',parent:'0'}
  return {place,baseline,setup,close,entry,feed,host,c,attachment,failures,calls,authorize:()=>{fresh=true}}
}

for(const route of ['Imperial','Rebel'])test(route+' one confirmed exterior placement keeps original entry',()=>{
  const v=fixture(route)
  try{
    assert.throws(()=>v.c.client())
    assert.equal(v.place([145,2,116]),false)
    v.baseline([145,2,116])
    v.authorize()
    assert.throws(()=>v.c.arrived({...v.setup,actor:'72'}))
    assert.equal(v.c.arrived(v.setup),false)
    assert.equal(v.place(v.setup.world),true)
    assert.equal(v.c.arrived(v.setup),false)
    v.baseline(v.setup.world)
    assert.equal(v.c.arrived(v.setup),true)
    assert.deepEqual(v.entry,[Buffer.from([2,0,0xc2,0x91,0x3b,0x17,0])])
    assert.equal(v.c.client().read().stage,'entry')
    assert.throws(()=>v.c.arrived(v.setup))
    assert.equal(v.c.client().read().issue,null)
    assert.throws(()=>v.c.bind(v.attachment))
    assert.deepEqual(v.failures,[])
    assert.deepEqual(v.calls,[])
  }finally{v.close()}
  assert.equal(globalThis.studioInput766,undefined)
})

test('the stock loader receives one peer binding before its timer and only one input hook',()=>{
  const v=fixture()
  try{
    const initial=readFileSync(new URL('world.js',base),'utf8')
    const code=v.c.transformWorld(initial)
    for(const marker of ['studioSolo838.bind','studioSolo838.receive','studioInput766?.connect'])
      assert.equal(code.split(marker).length,2)
    assert.ok(code.indexOf('studioSolo838.bind')<code.indexOf('this.#timer = setInterval'))
    assert.ok(code.indexOf('studioSolo838.receive')<code.indexOf('if (!event) return;'))
    assert.throws(()=>v.c.transformWorld(code))
    assert.ok(v.c.transformWire(readFileSync(codec,'utf8')).includes('function abandon825('))
  }finally{v.close()}
})
test('wrong placement, late replacement, and a malformed earlier prompt fail closed',()=>{
  for(const type of ['wrong','late','prompt']){
    const v=fixture()
    try{
      v.place([0,0,0])
      if(type==='prompt')v.feed(packet('SuiCreatePageMessage'))
      if(type==='late'){v.authorize();v.c.client()}
      assert.equal(v.place([-282,4,type==='wrong'?-6930:-6940]),false)
      assert.deepEqual(v.failures,['cache-owner'])
      assert.deepEqual(v.calls,[])
    }finally{v.close()}
  }
})
