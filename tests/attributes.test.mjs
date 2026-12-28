import test from 'node:test'
import assert from 'node:assert/strict'
import { attributes } from '../swg_test_studio/attributes.mjs'

const anchor = { key: 'sample', value: '42' }
const flag = { key: 'no_trade', value: '' }
const absent = { key: 'no_trade', absent: true }
const basic = [['sample', '42']]

test('exact values and absence are conjunctive and independent of row order', () => {
  const rows = [['extra', 'anything'], ['sample', '42'], ['second', 'yes']]
  const checks = [absent, {key: 'second', value: 'yes'}, anchor]
  assert.equal(attributes(rows, checks), 'match')
  assert.equal(attributes(rows.toReversed(), checks.toReversed()), 'match')
  assert.equal(attributes(basic, checks), 'mismatch')
  assert.equal(attributes([['sample', '41']], [anchor, absent]), 'mismatch')
  assert.equal(attributes([['other', '42']], [anchor, absent]), 'mismatch')
})

test('flag presence with the exact empty value is positive evidence', () => {
  const rows = [['no_trade', ''], ['no_trade_removable', '']]
  assert.equal(attributes(rows, [flag, {key: 'no_trade_removable', value: ''}]), 'match')
  assert.equal(attributes(basic, [flag]), 'mismatch')
  assert.equal(attributes([['no_trade', ' ']], [flag]), 'mismatch')
  assert.equal(attributes([...basic, ...rows], [anchor, absent]), 'mismatch')
  assert.equal(attributes(basic, [anchor, absent]), 'match')
})

test('empty, absent-only or missing inputs cannot establish a match', () => {
  for (const missing of [null, undefined, '', {}, [], new Array(2)]) {
    assert.equal(attributes(missing, [anchor]), 'invalid')
    assert.equal(attributes(basic, missing), 'invalid')
  }
  assert.equal(attributes(basic, [absent]), 'invalid')
  assert.equal(attributes([['no_trade', '']], [absent]), 'invalid')
})

test('reject ambiguous duplicates throughout the reply or checks', () => {
  for (const value of ['', 'different']) {
    assert.equal(attributes([...basic, ['unused', ''], ['unused', value]], [anchor]), 'invalid')
  }
  for (const checks of [[anchor, anchor], [flag, absent], [anchor, absent, absent],
    [anchor, {key: 'sample', value: '17'}]]) {
    assert.equal(attributes(basic, checks), 'invalid')
  }
})

test('malformed rows anywhere invalidate even a known mismatch', () => {
  for (const bad of [null, {}, 'ab', [], ['k'], ['k', 'v', 'extra'], ['k', ,],
    ['k', undefined], ['k', null], ['k', 0], ['k', {}], ['k', /x/], ['k', '\0'], ['k', '\ud800']]) {
    assert.equal(attributes([...basic, bad], [anchor]), 'invalid')
    assert.equal(attributes([...basic, bad], [flag]), 'invalid')
  }
})

test('both sides require nonempty, well-formed raw key strings', () => {
  for (const key of [null, 1, true, /x/, '', ' ', ' x', 'x ', 'x\ny', 'x\0y', '\udfff', 'x\ufffd']) {
    assert.equal(attributes([...basic, [key, 'z']], [anchor]), 'invalid')
    assert.equal(attributes(basic, [anchor, {key, absent: true}]), 'invalid')
  }
})

test('reject regexes, unknown fields, coerced booleans and mixed modes', () => {
  for (const bad of [null, [], 'a', {}, {key: 'a'}, {value: 'a', absent: true},
    {key: 'a', absent: 1}, {key: 'a', absent: false}, {key: 'a', absent: 'true'},
    {key: 'a', value: 42}, {key: 'a', value: /42/}, {key: 'a', regex: '.*'},
    {key: 'a', value: '42', absent: true}, {...absent, value: undefined},
    {...absent, optional: false}, {...absent, [Symbol('other')]: true}]) {
    assert.equal(attributes(basic, [anchor, bad]), 'invalid')
    assert.equal(attributes(basic, [flag, bad]), 'invalid')
  }
})

test('no localization, normalization, case folding, pattern interpretation or trimming', () => {
  const key = 'category.@table:key'
  const exact = value => attributes([[key, 'é.42 ']], [{key, value}])
  assert.equal(exact('é.42 '), 'match')
  for (const value of ['É.42 ', 'é.42', 'e\u0301.42 ', '.*', 'é.4']) {
    assert.equal(exact(value), 'mismatch')
  }
  assert.equal(attributes([['Sample', '42']], [anchor]), 'mismatch')
})

test('reject inherited fields, getters, sparse rows or stale envelope metadata', () => {
  const inherited = Object.assign(Object.create({value: '42'}), {key: 'sample'})
  const getter = {key: 'sample', get value() { assert.fail('accessor called') }}
  const row = ['sample', '42']
  Object.defineProperty(row, 1, {get() { assert.fail('accessor called') }})
  assert.equal(attributes(basic, [inherited]), 'invalid')
  assert.equal(attributes(basic, [getter]), 'invalid')
  assert.equal(attributes([row], [anchor]), 'invalid')
  assert.equal(attributes([, ...basic], [anchor]), 'invalid')
  assert.equal(attributes(basic, [anchor, ,]), 'invalid')
  assert.equal(attributes({rows: basic, status: 'cached'}, [anchor]), 'invalid')
  assert.equal(attributes(Object.assign([...basic], {stale: true}), [anchor]), 'invalid')
})

test('frozen inputs and collision-prone literal keys remain data', () => {
  const rows = Object.freeze([Object.freeze(['__proto__', 'ok']), Object.freeze(['constructor', 'ok'])])
  const check = Object.freeze(Object.assign(Object.create(null), {key: '__proto__', value: 'ok'}))
  const checks = Object.freeze([check, Object.freeze({key: 'constructor', value: 'ok'})])
  assert.equal(attributes(rows, checks), 'match')
  assert.equal(attributes(rows, checks), 'match')
})

test('honor the pinned decoder limit without silently truncating', () => {
  const rows = Array.from({length: 1024}, (_, i) => ['field' + i, 'x'])
  const checks = [{key: 'field1023', value: 'x'}]
  assert.equal(attributes(rows, checks), 'match')
  assert.equal(attributes([...rows, ...basic], checks), 'invalid')
})
