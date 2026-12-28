import test from 'node:test'
import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
import {readFileSync} from 'node:fs'
import {join} from 'node:path'
import {world766,pending766} from '../fresh_input.mjs'
const modes=['medic725','palace723','scout1002','jedi89']
function fixture(i,b='a'){
  const fields={id:['Controller-P03-727','Controller-P01-77','W3-1002-scout','Controller-P02-89'][i],
    slot:'qa0'+(i+1),tester:['W3','W8','W7','W2'][i],attempt:b.repeat(31)+i,scope:'1'.repeat(64),
    actor_binding:'2'.repeat(64),generation:'3'.repeat(64),digest:'4'.repeat(64)}
  return [{...fields,mode:modes[i],scope766:'C766AUTO',kind:'ordinary',plan_kind:'protocol',
    scene:'tatooine',expires:Math.floor(Date.now()/1000)+180},
    {...fields,source:'tester',event:'keypress',control:'enter-world',processed:Date.now()}]
}

test('all four bindings publish one real selection only on their own World',()=>{
  for(let i=0;i<modes.length;++i){
    const [task,event]=fixture(i)
    const active=pending766(task,event)
    const world={},log=[],send=packet=>log.push(packet)
    try{
      active(world)
      assert.throws(()=>active(world))
      assert.throws(()=>active.connect({},'terrain/tatooine.trn',send))
      assert.throws(()=>active.connect(world,'terrain/naboo.trn',send))
      assert.equal(log.length,0)
      active.connect(world,'terrain/tatooine.trn',send)
      active.connect(world,'terrain/tatooine.trn',send)
      assert.deepEqual(log,[Buffer.from([2,0,0xc2,0x91,0x3b,0x17,0])])
      assert.throws(()=>pending766(task,event))
    }finally{active.close()}
    assert.throws(()=>active.connect(world,'terrain/tatooine.trn',send))
    assert.equal(log.length,1)
  }
})

test('no event or stale, changed, unrelated or legacy controls cannot publish',()=>{
  const [task,event]=fixture(1,'b')
  for(const patch of [{processed:Date.now()-120001},{processed:Date.now()+6000},{actor_binding:'1'.repeat(64)},
    {attempt:'c'.repeat(32)},{source:'manual'},{event:'synthetic'},{active:true},{control:'other'}])
    assert.throws(()=>pending766(task,{...event,...patch}))
  for(const slot of ['qa11','qa00','beta','eta','iota','kappa'])assert.throws(()=>pending766({...task,slot},{...event,slot}))
  assert.throws(()=>pending766(task))
  const bind=pending766(task,event)
  task.scope='4'.repeat(64)
  assert.throws(()=>bind({}))
})

const lib=process.env.STUDIO_TEST_LIBRARY
test('pinned World sends the event before sceneReady without starting a session',{skip:!lib},()=>{
  const pins=JSON.parse(readFileSync(new URL('../swg_test_studio/parity_modules.json',import.meta.url)))
  const file='lib/world.js',source=readFileSync(join(lib,file),'utf8')
  assert.equal(createHash('sha256').update(source).digest('hex'),pins[file])
  const code=world766(source).replace(/^import .*$/gm,'').replace(/^export /gm,'')
    .replace('class World {',`class World {
      fixture(peer){this.#peer=peer;this.#phase='selecting';this.#receive(null)}
    `)
  let log=[]
  const World=Function('globalThis','wire','EntityIndex',code+'\nreturn World')(
    globalThis,{sceneReady:()=> 'ready',parseWorld:()=>({type:'scene',scene:'terrain/tatooine.trn',position:[0,0,0]})},class{clear(){}})
  const w=new World({},e=>log.push(e.phase)),enter=pending766(...fixture(0,'c'))
  try{
    enter(w)
    w.fixture({send:b=>log.push(b)})
    assert.deepEqual(log,['loading',Buffer.from([2,0,0xc2,0x91,0x3b,0x17,0]),'ready'])
  }finally{enter.close()}
})
