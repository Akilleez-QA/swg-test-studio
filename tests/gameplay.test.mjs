import { test } from 'node:test'
import assert from 'node:assert/strict'
import { interaction } from '../swg_test_studio/gameplay.mjs'

class Index extends Map {
  constructor() { super() }
  apply(row) { this.set(row.id, row) }
}
function ready(task, send) {
  const game = interaction({kind:'peer', partnerId:'2', ...task}, '1', Index)
  game.bind({menu:send})
  for (const life of [1, 2]) {
    game.receive({type:'object', id:String(life), present:true, life, ready:true, parent:'0',
                  position:[life,0,0]})
  }
  return game
}
const approved = {menu:[7,'enabled'],expires:2**32}
const reply = {type:'menu', id:'2', sequence:1, entries:[{item:1,parent:0,type:7,flags:1,label:''}]}

test('a witness and an expired permission cannot send a menu', async () => {
  let calls = 0
  for (const task of [{},{...approved, expires:1}]) {
    const game = ready(task, () => calls++)
    assert.equal((await game.run()).passed, false)
  }
  assert.equal(calls, 0)
})

test('unexpected, stale-sequence and duplicate menus fail the interaction', async () => {
  for (const invalid of [{...reply,sequence:2},{...reply,entries:[]},reply]) {
    const game = ready(approved, () => {game.receive(invalid); game.receive(reply)})
    assert.equal((await game.run()).passed, false)
  }
})

test('replacing a target between authorization and its reply invalidates the request', async () => {
  const game = ready(approved, () => {
    game.receive({type:'object',id:'2',present:false})
    game.receive(reply)
  })
  assert.equal(game.ready(), true)
  assert.equal((await game.run()).passed, false)
  assert.equal(game.valid(), false)
})

test('cancellation retires an in-flight request and denies future sends', async () => {
  let calls = 0
  const game = ready(approved, () => calls++)
  const response = game.run()
  game.stop()
  game.receive(reply)
  assert.equal((await response).passed, false)
  assert.equal((await game.run()).passed, false)
  assert.equal(calls, 1)
})
