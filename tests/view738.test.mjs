import {test} from 'node:test'
import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
import {interaction} from '../swg_test_studio/gameplay.mjs'

const attempt = 'a'.repeat(32), generation = 'b'.repeat(64), watch = 'd'.repeat(64)
const template = 'object/tangible/wearables/bandolier/shared_lifeday_08_bandolier.iff'
const base = {stage:'watch', attempt, generation, watch, bag:'2'}
const bound = {...base,stage:'bind',item:'3',before:'e'.repeat(64),
  tag:createHash('sha256').update(attempt+':3').digest('hex')}
const target = {type:'object',id:'3',parent:'2',template,present:true,ready:true,life:3}
const menu = {type:'menu',id:'3',sequence:1,entries:[{item:1,parent:0,type:7,flags:1,label:''}]}
class ExactIndex extends Map {
  constructor() { super() }
  apply(event) { this.set(event.id,event) }
  children() { throw Error('no inventory enumeration allowed') }
}

function setup() {
  const calls=[]
  const task = {kind:'view738',attempt,generation,expires:2**32,template,menu:[157,'absent'],
                checks:[{key:'no_trade',absent:true},{key:'volume',value:'1'}]}
  const game=interaction(task,'1',ExactIndex)
  game.bind({
    menu(id,sequence) { calls.push(['menu',id,sequence]); game.receive(menu) },
    examine(id) { calls.push(['attributes',id]); game.receive({type:'attributes',id,rows:[['volume','1']]}) },
    typed() { throw Error('no typed operation allowed') },
  })
  game.receive({...target,id:'1',life:1,parent:'0',template:'object/creature/player/shared_human_male.iff'})
  game.receive({...target,id:'2',life:2,parent:'1',template:'object/tangible/inventory/shared_character_inventory.iff'})
  return {game,calls}
}

test('only the one issued item, its two reads and a fresh gate before Examine', async () => {
  const {game,calls}=setup()
  assert.equal(game.ready(),false)
  assert.equal(game.step(base).accepted,true)
  game.receive(target)
  assert.equal(game.step(bound).accepted,true)
  assert.equal(game.ready(),true)
  assert.equal((await game.run(() => true)).passed,true)
  assert.equal((await game.run(() => true)).passed,false)
  assert.deepEqual(calls,[['menu','3',1],['attributes','3']])
  assert.equal(game.step(bound).accepted,false)
})

test('reject stale, replaced, unsolicited, preexisting and wrongly scoped identities before any request',async () => {
  const variants=[{attempt:'x'},{generation:'x'},{watch:'x'},{tag:'x'},{item:'4'},{bag:'4'}]
  for(const variant of variants) {
    const {game,calls}=setup()
    game.step(base)
    game.receive(target)
    assert.equal(game.step({...bound,...variant}).accepted,false)
    assert.equal((await game.run(() => true)).passed,false)
    assert.equal(calls.length,0)
  }
  for(const condition of ['prior','duplicate','destroy','wrongParent','template','attributes','menu','actor','scene']) {
    const {game,calls}=setup()
    if(condition==='prior') game.receive(target)
    game.step(base)
    if(condition!=='prior') game.receive({...target,parent:condition==='wrongParent'?'9':'2',
                                         template:condition==='template'?'another':template})
    if(condition==='duplicate') game.receive({...target,life:4})
    if(condition==='destroy') game.receive({...target,present:false})
    if(condition==='attributes') game.receive({type:'attributes',id:'3',rows:[['volume','1']]})
    if(condition==='menu') game.receive(menu)
    if(condition==='actor') game.receive({...target,id:'1',present:false})
    if(condition==='scene') game.receive({type:'scene'})
    game.step(bound)
    assert.equal((await game.run(()=>true)).passed,false,condition)
    assert.equal(calls.length,0,condition)
  }
})

test('a veto or holder loss between responses prevents the second read',async () => {
  for (const veto of [true,false]) {
    const {game,calls}=setup()
    game.step(base)
    game.receive(target)
    game.step(bound)
    const result=await game.run(()=>{
      if(!veto) game.receive({...target,id:'2',present:false})
      return !veto
    })
    assert.equal(result.passed,false)
    assert.deepEqual(calls,[['menu','3',1]])
  }
})
