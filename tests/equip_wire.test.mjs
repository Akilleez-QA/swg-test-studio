import test from 'node:test'
import assert from 'node:assert/strict'
import { equipPacket, equipOutcome, equipPreflight } from '../swg_test_studio/equip_wire.mjs'

// Synthetic only. Independent bit-by-bit Crc::calculate check for fixed names.
function opcode(name) {
  let state = 0xffffffffn
  for (const byte of Buffer.from(name, 'ascii')) {
    state ^= BigInt(byte) << 24n
    for (let b = 0; b < 8; ++b) {
      const feedback = state & 0x80000000n ? 0x04c11db7n : 0n
      state = ((state << 1n) ^ feedback) & 0xffffffffn
    }
  }
  return Number(state ^ 0xffffffffn)
}

const actor = '9223372036854775807'
const item = '9007199254740993'
const inventory = '37'
const equip = ['equip', actor, item, inventory, 4, 1]
const restore = ['restore', actor, item, inventory, -1, 0xffffffff]

function checkFrame(bytes, sequence, command, params) {
  assert.ok(Buffer.isBuffer(bytes))
  assert.equal(bytes.readUInt16LE(0), 5)
  assert.equal(bytes.readUInt32LE(2), opcode('ObjControllerMessage'))
  assert.equal(bytes.readUInt32LE(6), 0x23)
  assert.equal(bytes.readUInt32LE(10), 278)
  assert.equal(bytes.readBigInt64LE(14).toString(), actor)
  assert.equal(bytes.readFloatLE(22), 0)
  assert.equal(bytes.readUInt32LE(26), sequence)
  assert.equal(bytes.readUInt32LE(30), opcode(command.toLowerCase()))
  assert.equal(bytes.readBigInt64LE(34).toString(), item)
  assert.equal(bytes.readUInt32LE(42), params.length)
  assert.equal(bytes.length, 46 + 2 * params.length)
  assert.deepEqual(bytes.subarray(46), Buffer.from(params, 'utf16le'))
}

test('equip targets the exact item and sends the actor and hold_r arrangement', () => {
  checkFrame(equipPacket(...equip), 1, 'transferItemWeapon',
    ' 9223372036854775807 4 0.000000 0.000000 0.000000')
})

test('restore targets the same item and only the bound volume container', () => {
  checkFrame(equipPacket(...restore), 0xffffffff, 'transferItemMisc',
    ' 37 -1 0.000000 0.000000 0.000000')
})

function invalid(args) {
  assert.throws(() => equipPacket(...args), {name: 'TypeError', message: 'invalid equipment request'})
}

test('reject all alternate operations, slots, user strings and additional arguments', () => {
  for (const kind of ['weapon', 'armor', 'transferItemMisc', 'equip ', 'EQUIP', null]) {
    invalid(equip.with(0, kind))
  }
  for (const slot of [0, 1, 3, 5, -2, 4.1, '4', '-1', undefined, NaN, true]) {
    invalid(equip.with(4, slot))
    invalid(restore.with(4, slot))
  }
  invalid(equip.with(4, -1))
  invalid(restore.with(4, 4))
  invalid(equip.slice(0, 5))
  invalid([...equip, 'extra'])
})

test('canonical signed-64 positive IDs only, including the unused direction ID', () => {
  for (const id of ['0', '01', '-1', '+1', '1.0', '1e3', '1 ', '1\n', '1 4 0 0 0',
    '9223372036854775808', '18446744073709551615', '', undefined, 1, 1n, null, {}]) {
    for (const index of [1, 2, 3]) {
      invalid(equip.with(index, id))
      invalid(restore.with(index, id))
    }
  }
  invalid(equip.with(2, actor))
  invalid(equip.with(3, actor))
  invalid(restore.with(3, item))
})

test('a nonzero uint32 is required for correlation, with no truncation', () => {
  for (const sequence of [0, -1, 0x100000000, 1.25, '1', null, Infinity, NaN, 1n]) {
    invalid(equip.with(5, sequence))
  }
})

const bouquet = 'object/tangible/holiday/love_day/rewards_11/shared_love_day_prop_2011_flowers.iff'

test('only a known empty right hand allows the bouquet and an occupied hand refuses locally', () => {
  const check = (state, hand) => equipPreflight('equip', bouquet, 4, state, hand)
  assert.equal(check('held', 'empty'), 'compatible')
  assert.equal(check('held', 'occupied'), 'occupied')
  for (const hand of ['target', 'unknown', null, undefined]) {
    assert.equal(check('held', hand), 'blocked')
  }
  for (const state of ['equipped', 'elsewhere', 'unknown']) {
    assert.equal(check(state, 'empty'), 'blocked')
    assert.equal(check(state, 'occupied'), 'blocked')
  }
  assert.equal(equipPreflight('equip', bouquet.replace('2011', '2010'), 4, 'held', 'empty'), 'blocked')
  assert.equal(equipPreflight('equip', bouquet, -1, 'held', 'empty'), 'blocked')
})

test('restore requires this same bouquet in the authorized hand, never a replacement', () => {
  assert.equal(equipPreflight('restore', bouquet, -1, 'equipped', 'target'), 'compatible')
  for (const hand of ['empty', 'occupied', 'unknown', undefined]) {
    assert.equal(equipPreflight('restore', bouquet, -1, 'equipped', hand), 'blocked')
  }
  assert.equal(equipPreflight('restore', bouquet, 4, 'equipped', 'target'), 'blocked')
  assert.equal(equipPreflight('restore', bouquet, -1, 'held', 'target'), 'blocked')
})

const response = {kind: 'command', actor, sequence: 1, result: 0, wait: 0, detail: 0}
const outcome = (event, before, after) => equipOutcome('equip', actor, 1, event, before, after)

test('queue success requires an independently established change in each direction', () => {
  assert.equal(outcome(response, 'held', 'equipped'), 'changed')
  assert.equal(outcome(response, 'held', 'held'), 'unchanged')
  assert.equal(equipOutcome('restore', actor, 1, response, 'equipped', 'held'), 'changed')
  assert.equal(equipOutcome('restore', actor, 1, response, 'equipped', 'equipped'), 'unchanged')
})

test('distinguish refusal, cancellation and contradictory mutation', () => {
  for (let result = 1; result <= 8; ++result) {
    const event = {...response, result}
    assert.equal(outcome(event, 'held', 'held'), result === 8 ? 'cancelled' : 'rejected')
    assert.equal(outcome(event, 'held', 'equipped'), 'conflict')
  }
})

test('missing or unrelated completion and uncertain custody give no credit', () => {
  for (const bad of [null, {}, {actor: inventory}, {kind: 'say'}, {sequence: 2}, {result: 9},
    {result: -1}, {result: 1.5}, {result: '0'}, {wait: -1}, {wait: NaN}, {wait: undefined}, {detail: 0x80000000},
    {detail: undefined}, {detail: -0x80000001}, {stale: true}]) {
    const event = bad && Object.keys(bad).length ? {...response, ...bad} : bad
    assert.equal(outcome(event, 'held', 'equipped'), 'unknown')
  }
  for (const [before, after] of [['unknown', 'equipped'], ['held', 'unknown'],
    ['equipped', 'equipped'], ['held', 'elsewhere']]) {
    assert.equal(outcome(response, before, after), 'unknown')
  }
})
