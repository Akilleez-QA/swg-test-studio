import test from 'node:test';
import assert from 'node:assert/strict';
import { radial } from '../swg_test_studio/radial.mjs';

function row(item, type, flags = 1, parent = 0, label = '') {
  return { item, parent, type, flags, label };
}

test('uses numbers only, accepts unordered parents and leaves input untouched', () => {
  const menu = Object.freeze([
    Object.freeze(row(255, 157, 3, 4, '112')),
    Object.freeze(row(4, 111, 1, 20)),
    Object.freeze(row(20, 11, 3, 0, '112')),
  ]);
  for (const type of [157, 111, 11]) assert.equal(radial(menu, type), 'enabled');
  assert.equal(radial(menu, 112), 'absent');
});

test('all flag combinations, including notify alone and enabled but out of range', () => {
  for (let flags = 0; flags <= 7; flags++) {
    const expected = flags === 1 || flags === 3 ? 'enabled' : 'disabled';
    const entries = [row(4, 111, flags), row(1, 112, 3, 4), row(7, 157, 1, 1), row(8, 11)];
    for (const type of [111, 112, 157]) assert.equal(radial(entries, type), expected);
    assert.equal(radial(entries, 11), 'enabled');
  }
});

test('a disabled child leaves siblings and its parent enabled', () => {
  const entries = [row(2, 111), row(3, 112, 0, 2), row(4, 11, 1, 2)];
  assert.equal(radial(entries, 112), 'disabled');
  assert.equal(radial(entries, 111), 'enabled');
  assert.equal(radial(entries, 11), 'enabled');
  assert.equal(radial(entries, 157), 'absent');
});

test('invalidates duplicates anywhere, including repeated types under different parents', () => {
  for (const duplicate of [row(5, 112), row(9, 111, 0, 1), row(2, 157)]) {
    const entries = [row(1, 157), row(5, 111), duplicate];
    for (const type of [157, 111, 11]) assert.equal(radial(entries, type), 'invalid');
  }
});

test('rejects orphan, self-parent and cyclic branches even behind disabled nodes', () => {
  for (const branch of [
    [row(2, 111, 1, 255)],
    [row(2, 111, 0, 2)],
    [row(2, 111, 0, 3), row(3, 112, 3, 4), row(4, 11, 1, 2)],
  ]) {
    const entries = [row(1, 157), ...branch];
    for (const type of [157, 111, 7]) assert.equal(radial(entries, type), 'invalid');
  }
});

test('honors the pinned twelve-parent and 255-entry bounds', () => {
  const chain = Array.from({length: 13}, (_, i) => row(i + 1, i + 1, 1, i));
  assert.equal(radial(chain, 13), 'enabled');
  assert.equal(radial([...chain, row(14, 14, 1, 13)], 14), 'invalid');
  const roots = Array.from({length: 255}, (_, i) => row(i + 1, i + 1));
  assert.equal(radial(roots, 255), 'enabled');
  assert.equal(radial([...roots, row(1, 256)], 157), 'invalid');
});

test('missing, empty, malformed and non-wire entries cannot establish absence', () => {
  const entry = row(1, 11);
  const inherited = Object.create(entry);
  const accessor = {...entry, get label() { throw new Error('unexpected access'); }};
  for (const entries of [null, undefined, {}, 'menu', [], Array(1), [null], [[]],
    [inherited], [accessor], [{...entry, extra: true}], [{...entry, label: 111}]]) {
    assert.equal(radial(entries, 112), 'invalid');
  }
  for (const key of Object.keys(entry)) {
    const incomplete = {...entry};
    delete incomplete[key];
    assert.equal(radial([incomplete], 112), 'invalid');
  }
});

test('rejects non-integral, reserved and out-of-domain values without coercion', () => {
  const badTypes = [undefined, null, 0, -1, 65535, 65536, 1.5, NaN, Infinity, '157', true];
  for (const type of badTypes) assert.equal(radial([row(1, 157)], type), 'invalid');
  for (const [field, values] of Object.entries({
    type: badTypes, item: [0, -1, 256, 1.5, '1'], parent: [-1, 256, 1.5, '0'],
    flags: [-1, 8, 9, 255, 256, 1.5, '1', null, false],
  })) {
    for (const value of values) {
      assert.equal(radial([{...row(1, 157), [field]: value}], 157), 'invalid');
    }
  }
  assert.equal(radial([row(255, 65534)], 65534), 'enabled');
});
