import { test } from 'node:test'
import assert from 'node:assert/strict'
import { deliveries } from '../swg_test_studio/delivery.mjs'

// Synthetic request markers and decimal appearance CRCs from W8/ROUTE726.md.
const veers = Object.freeze({chronicles: true, appearance: 548983473, text: 'Amber one'})
const ghost = Object.freeze({chronicles: true, appearance: 2142734860, text: 'Blue two'})

test('only the exact two-event sequence matches, without modifying inputs', () => {
  const events = Object.freeze([veers, ghost])
  assert.equal(deliveries(events), 'match')
  assert.equal(deliveries(events), 'match')
  assert.equal(deliveries([Object.assign(Object.create(null), veers), ghost]), 'match')
})

test('empty or correct partial capture is incomplete, contradictory first event mismatches', () => {
  assert.equal(deliveries([]), 'incomplete')
  assert.equal(deliveries([veers]), 'incomplete')
  assert.equal(deliveries([ghost]), 'mismatch')
})

test('reversal, duplication and extra deliveries cannot be rescued by filtering', () => {
  for (const events of [[ghost, veers], [veers, veers], [ghost, ghost],
    [veers, ghost, ghost], [veers, veers, ghost], [ghost, veers, ghost]]) {
    assert.equal(deliveries(events), 'mismatch')
  }
})

test('require the Chronicles flag on each delivery without truthiness coercion', () => {
  assert.equal(deliveries([{...veers, chronicles: false}, ghost]), 'mismatch')
  assert.equal(deliveries([veers, {...ghost, chronicles: false}]), 'mismatch')
  for (const chronicles of [0, 1, 'true', null, undefined]) {
    assert.equal(deliveries([{...veers, chronicles}, ghost]), 'invalid')
  }
})

test('appearance CRCs must match their respective positions and be unsigned integers', () => {
  for (const appearance of [0, 0xffffffff, ghost.appearance, 0x5291a0d8]) {
    assert.equal(deliveries([{...veers, appearance}, ghost]), 'mismatch')
  }
  assert.equal(deliveries([veers, {...ghost, appearance: veers.appearance}]), 'mismatch')
  for (const appearance of [-1, veers.appearance - 2 ** 32, veers.appearance + 2 ** 32,
    0.5, Infinity, NaN, '548983473', 548983473n, null]) {
    assert.equal(deliveries([{...veers, appearance}, ghost]), 'invalid')
  }
})

test('compare exact resolved marker text without formatting, folding or trimming', () => {
  for (const text of ['', 'amber one', 'Amber one ', 'Amber  one', 'Amber one\n', ghost.text]) {
    assert.equal(deliveries([{...veers, text}, ghost]), 'mismatch')
  }
  assert.equal(deliveries([veers, {...ghost, text: veers.text}]), 'mismatch')
  for (const text of [null, undefined, 42, /Blue two/, '\ud800', 'Blue two\0']) {
    assert.equal(deliveries([veers, {...ghost, text}]), 'invalid')
  }
})

test('reject missing fields, unexpected metadata and malformed events even after a mismatch', () => {
  for (const bad of [null, undefined, {}, [], 1, 'text', {appearance: 0, text: ''},
    {chronicles: true, text: ghost.text}, {chronicles: true, appearance: ghost.appearance},
    {...ghost, extra: true}, {...ghost, [Symbol('extra')]: true}, Object.create(ghost)]) {
    assert.equal(deliveries([veers, bad]), 'invalid')
    assert.equal(deliveries([ghost, bad]), 'invalid')
  }
})

test('reject sparse, decorated, accessor and non-array inputs without invoking getters', () => {
  const accessor = {...ghost, get text() { assert.fail('unexpected event access') }}
  const events = [veers, ghost]
  Object.defineProperty(events, 0, {get() { assert.fail('unexpected index access') }})
  for (const bad of [null, undefined, {}, 'ab', veers, new Array(2), [, ghost],
    [veers, accessor], events, Object.assign([veers, ghost], {stale: true})]) {
    assert.equal(deliveries(bad), 'invalid')
  }
})
