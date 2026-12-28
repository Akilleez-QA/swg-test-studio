import test from 'node:test';
import assert from 'node:assert/strict';
import { crossing } from '../swg_test_studio/motion.mjs';

// Synthetic coordinates and limits only. No gameplay fixtures.
const gate = Object.freeze({
  parent: '42', axis: 'x', plane: 2, min: -1, max: 1, maxGapMs: 100, maxStep: 5
});
const point = (position, n, extra = {}) =>
  ({ position, sequence: n, parent: gate.parent, timeMs: 50 * n, ...extra });
const path = (...positions) => positions.map((p, i) => point(p, i));
const left = [1, 0, 0];
const right = [3, 0, 0];
const pair = path(left, right);

test('interpolates at the plane, in both directions and on either horizontal axis', () => {
  const a = [1, 8, -2], b = [4, 8, 2];
  for (const points of [[a, b], [b, a]]) {
    assert.equal(crossing(path(...points), gate), 'crossed');
    const swap = points.map(([x, y, z]) => [z, y, x]);
    assert.equal(crossing(path(...swap), { ...gate, axis: 'z' }), 'crossed');
  }
  // One endpoint is inside the band but the actual intersection is outside.
  assert.equal(crossing(path([0, 0, 0], [3, 0, 3]), gate), 'missing');
});

test('requires opposite sides and strict corridor interior', () => {
  for (const z of [-1, 1, 1.01]) {
    assert.equal(crossing(path([1, 0, z], [3, 0, z]), gate), 'missing');
  }
  const on = [2, 0, 0];
  for (const samples of [[], [pair[0]], path(left, left), path(on, right),
    path(left, on), path(left, on, left), path(left, on, on, right)]) {
    assert.equal(crossing(samples, gate), 'missing');
  }
  assert.equal(crossing(path(left, on, right), gate), 'crossed');
  assert.equal(crossing(path(right, [2, 0, 2], left), gate), 'missing');
});

test('a diagonal touching either edge at 7/25 of a segment does not pass', () => {
  // Eighth-metre local coordinates. Computing t first gives 0.9999999999999999.
  for (const sign of [-1, 1]) {
    const a = [-7/8, 0, sign * 15/8];
    const b = [18/8, 0, -sign * 10/8];
    const onEdge = { ...gate, plane: 0 };
    assert.equal(crossing(path(a, b), onEdge), 'missing');
    assert.equal(crossing(path(b, a), onEdge), 'missing');
    assert.equal(crossing(path(a, [18/8, 0, -sign * 11/8]), onEdge), 'crossed');
  }
});

test('uses signed decimal network IDs without rounding or inferred frames', () => {
  for (const parent of ['0', '-42', '-9223372036854775808', '9223372036854775807']) {
    const samples = pair.map(s => ({ ...s, parent }));
    assert.equal(crossing(samples, { ...gate, parent }), 'crossed');
  }
  for (const parent of [undefined, null, 0, 42, '', ' 42', '042', '-0', 'room01',
    '9223372036854775808', '-9223372036854775809']) {
    const samples = pair.map(s => ({ ...s, parent }));
    assert.equal(crossing(samples, { ...gate, parent }), 'invalid');
  }
  const a = '9007199254740992', b = '9007199254740993';
  assert.equal(crossing([point(left, 0, { parent: a }), point(right, 1, { parent: b })],
    { ...gate, parent: a }), 'invalid');
  assert.equal(crossing(pair, { ...gate, parent: '0' }), 'invalid');
});

test('rejects malformed inputs, missing fields, nonfinite and sparse positions', () => {
  for (const samples of [null, {}, 'bad', [null], [undefined], new Array(2)]) {
    assert.equal(crossing(samples, gate), 'invalid');
  }
  for (const position of [null, {}, [1, 0], [1, 0, 0, 0], [1, , 0], [NaN, 0, 0],
    [1, Infinity, 0], [1, 0, -Infinity], ['1', 0, 0]]) {
    assert.equal(crossing([point(position, 0), pair[1]], gate), 'invalid');
  }
  for (const key of Object.keys(pair[0])) {
    const bad = { ...pair[0] };
    delete bad[key];
    assert.equal(crossing([bad, pair[1]], gate), 'invalid');
  }
  assert.equal(crossing([{ ...pair[0], stale: true }, pair[1]], gate), 'invalid');
});

test('rejects bad gates before examining any samples', () => {
  for (const bad of [null, [], {}, { ...gate, extra: true }]) {
    assert.equal(crossing([], bad), 'invalid');
  }
  for (const key of Object.keys(gate)) {
    const bad = { ...gate };
    delete bad[key];
    assert.equal(crossing(pair, bad), 'invalid');
  }
  for (const overrides of [{ axis: 'y' }, { min: 1 }, { max: -2 }, { maxStep: 0 },
    { maxGapMs: -1 }, { plane: NaN }, { maxGapMs: Infinity }, { maxStep: '5' },
    { min: -Infinity }, { max: null }]) {
    assert.equal(crossing(pair, { ...gate, ...overrides }), 'invalid');
  }
});

test('uses forward uint32 sequence order including wrap, independent of timestamps', () => {
  const samples = (a, b) => [point(left, 0, { sequence: a }), point(right, 1, { sequence: b })];
  assert.equal(crossing(samples(0xffffffff, 0), gate), 'crossed');
  assert.equal(crossing(samples(0, 3), gate), 'crossed');
  for (const [a, b] of [[3, 3], [3, 2], [0, 0xffffffff], [0, 0x80000000],
    [-1, 0], [0, 1.5], [0, 0x100000000], [0, '1'], [0, NaN]]) {
    assert.equal(crossing(samples(a, b), gate), 'invalid');
  }
});

test('bounds elapsed time and 3D displacement, including exact limits', () => {
  const start = point(left, 0, { timeMs: 10.25 });
  const end = point([4, 4, 0], 1, { timeMs: 110.25 });
  assert.equal(crossing([start, end], gate), 'crossed');
  assert.equal(crossing([start, { ...end, position: [4, 4.01, 0] }], gate), 'invalid');
  for (const timeMs of [10.25, 9, 110.26, '60', Infinity, NaN, 2 ** 53]) {
    assert.equal(crossing([start, { ...end, timeMs }], gate), 'invalid');
  }
  assert.equal(crossing([point(left, 0, { timeMs: -1 }), end], gate), 'invalid');
});

test('validates the complete stream, including records after a crossing', () => {
  for (const bad of [point(right, 2, { parent: '43' }), point(right, 1),
    point(right, 2, { timeMs: 500 }), point([100, 0, 0], 2), null]) {
    assert.equal(crossing([...pair, bad], gate), 'invalid');
  }
  const frozen = Object.freeze(path(left, left, right).map(s => {
    Object.freeze(s.position);
    return Object.freeze(s);
  }));
  assert.equal(crossing(frozen, gate), 'crossed');
});
