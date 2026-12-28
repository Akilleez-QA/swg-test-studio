// Pure contract tests. Except for the public datapad anchor, all vectors and
// IDs here are arbitrary test inputs. They are not path samples or a floor.
import test from 'node:test'
import assert from 'node:assert/strict'
import {cacheRoute825} from '../cache_route825.mjs'

const actor='70',parent='81',building='80',target='82'
const template='object/tangible/quest/legacy_darklighter_pallet1_datapad.iff'
const itemLocal=[44.5428,-81.0157,-236.401]
const local=[itemLocal[0]+2,itemLocal[1],itemLocal[2]]
const site=[12,13,14], home=[2,3,4]
// A synthetic 90 degree X rotation distinguishes a true 3D transform from yaw.
const world=[local[0]+5,6-local[2],7+local[1]]
function fixture(route='Imperial') {
  const index=new Map()
  function entity(id,life,extra={}) {
    index.set(id,{id,life,present:true,ready:true,parent:'0',...extra})
  }
  entity(actor,1,{position:site})
  entity(building,2,{position:[5,6,7],rotation:[Math.SQRT1_2,0,0,Math.SQRT1_2]})
  entity(parent,3,{index:11,parent:building})
  entity(target,4,{parent,position:itemLocal})
  const actorEntity=index.get(actor)
  const recipe='cache68'+route.toLowerCase()
  const session={actor,recipe,attempt:'a'.repeat(32),generation:'b'.repeat(64),
    nonce:'c'.repeat(32),request_sha:'d'.repeat(64),scene:'tatooine',posture:0,clear:true,floor:true}
  const prefix='quest/legacy_button_'+(route==='Imperial'?'':'reb_')
  const entry={...session,kind:'entry',receipt:'e'.repeat(64),previous:null,revision:4,
    world:site,local:site,parent:'0',observed_ms:10,journal:{completed:prefix+'valarian',
      normal_grant:prefix+'darklighter',grant_count:1,other_cache_absent:true,terminal_credit:false}}
  const arrive={...session,kind:'terminal',receipt:'f'.repeat(64),previous:entry.receipt,
    revision:7,observed_ms:20,parent,building,cell:11,world,local,target,target_template:template,
    building_template:'object/building/tatooine/cave_tatooine_legacy_darklighter.iff',sight:true}
  const back={...session,kind:'return',receipt:'1'.repeat(64),previous:arrive.receipt,
    revision:9,observed_ms:30,parent:'0',world:home,local:home}
  const verify=(kind,row,binding)=>{
    assert.equal(kind,binding.kind)
    assert.ok(Object.isFrozen(binding))
    return row
  }
  const motion=cacheRoute825({actor,route,index,verify})
  const start=()=>motion.accept('entry',{parent:'0',world:site,positioning:entry},4)
  function launch() {
    start()
    motion.remember({parent:'0',world:home})
    motion.arm('terminal',7)
    Object.assign(actorEntity,{parent,position:local})
  }
  const visit=()=>motion.accept('terminal',{world,local,parent,positioning:arrive,
    terminal:{id:target,life:4,template,local:itemLocal}},7)
  function progress() {
    launch()
    visit()
    motion.arm('return',9)
    Object.assign(actorEntity,{parent:'0',position:home})
  }
  const confirm=()=>motion.accept('return',{world:home,parent:'0',positioning:back},9)
  return {motion,index,entry,arrive,back,actorEntity,start,launch,visit,progress,confirm}
}

test('both routes require one linked terminal and one linked return',()=>{
  for(const route of ['Imperial','Rebel']) {
    const x=fixture(route)
    assert.equal(x.motion.pending(),null)
    assert.throws(()=>x.motion.arm('return',9))
    x.launch()
    assert.deepEqual(x.motion.pending(),{kind:'terminal',recipe:x.entry.recipe,revision:7,
      previous:x.entry.receipt,active_mask:0x1f08,done_mask:7})
    assert.throws(()=>x.motion.arm('terminal',7))
    assert.equal(x.visit(),true)
    assert.throws(x.visit)
    x.motion.arm('return',9)
    assert.equal(x.motion.pending().previous,x.arrive.receipt)
    assert.equal(x.motion.pending().active_mask,0x1e08)
    assert.equal(x.motion.pending().done_mask,0x107)
    Object.assign(x.actorEntity,{parent:'0',position:home})
    assert.equal(x.confirm(),true)
    assert.equal(x.motion.pending(),null)
    assert.throws(x.confirm)
  }
})
test('wrong branch, v2, reward progress and invalid starting state refuse',()=>{
  for(const change of [{completed:'quest/legacy_button_valarian_v2'},
    {normal_grant:'quest/legacy_button_reb_darklighter'},{grant_count:2},
    {other_cache_absent:false},{terminal_credit:true}]) {
    const x=fixture()
    Object.assign(x.entry.journal,change)
    assert.throws(x.start)
  }
})
test('wrong clock, parent, arrival, floor, patrol clearance, target, sight or binding cannot authorize use',()=>{
  for(const change of [{observed_ms:10},{parent:'0'},{world:local},{floor:null},
    {clear:false},{sight:false},{target:'100'},{cell:10},{building:'-19'},
    {actor:'100'},{attempt:'9'.repeat(32)},{request_sha:'a'.repeat(64)},
    {generation:'8'.repeat(64)},{recipe:'cache68rebel'},{previous:'a'.repeat(64)},
    {receipt:'e'.repeat(64)},{revision:6}]) {
    const x=fixture()
    x.launch()
    Object.assign(x.arrive,change)
    assert.throws(x.visit)
    assert.equal(x.motion.pending(),null)
    assert.throws(x.visit)
  }
})
test('actual scene observations must match including orientation and runtime cell',()=>{
  for(const [id,change] of [[actor,{parent:'0'}],[actor,{life:999}],[actor,{position:world}],
    [parent,{index:-130}],[parent,{ready:false}],[target,{position:home}],
    [building,{rotation:[0,0,0,1]}],[building,{present:false}]]) {
    const x=fixture()
    x.launch()
    Object.assign(x.index.get(id),change)
    assert.throws(x.visit)
  }
})
test('return cannot reuse an earlier receipt or land on a different exterior',()=>{
  for(const change of [{receipt:'e'.repeat(64)},{world:site,local:site},
    {previous:'e'.repeat(64)},{clear:null},{observed_ms:19}]) {
    const x=fixture()
    x.progress()
    Object.assign(x.back,change)
    assert.throws(x.confirm)
  }
})
