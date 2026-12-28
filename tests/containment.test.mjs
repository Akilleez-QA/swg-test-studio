import test from 'node:test';
import assert from 'node:assert/strict';
import { containment } from '../swg_test_studio/containment.mjs';

const player = 'object/creature/player/shared_human_female.iff';
const bag = 'object/tangible/inventory/shared_character_inventory.iff';
const coat = 'object/tangible/wearables/jacket/shared_coat.iff';
const pack = 'object/tangible/wearables/backpack/shared_pack.iff';
const item = 'object/tangible/test/shared_item.iff';

// Synthetic current rows in EntityIndex.get/children shape. No client imports.
function fixture() {
  const rows = new Map();
  let life = 0;
  function add(id, template, parent = '0', extra = {}) {
    const row = { id, template, parent, life: ++life, present: true, ready: true, ...extra };
    rows.set(id, row);
    return row;
  }
  const index = {
    get: id => rows.get(id),
    *children(id) {
      for (const child of rows.values()) if (child.parent === id) yield child;
    },
  };
  add('1', player);
  add('2', bag, '1');
  add('3', item, '2', { arrangement: -1 });
  add('4', player);
  add('5', bag, '4');
  return { rows, add, index, observe: (id = '3', actor = '1') => containment(index, id, actor) };
}

test('only descendants of the authorized inventory are held, including nested bags', () => {
  const { rows, add, observe } = fixture();
  assert.equal(observe(), 'held');
  assert.equal(observe('2'), 'other');
  assert.equal(observe('3', '4'), 'other');
  add('6', pack, '2');
  rows.get('3').parent = '6';
  assert.equal(observe(), 'held');
  rows.get('6').parent = '5';
  assert.equal(observe(), 'other');
  assert.equal(observe('3', '4'), 'held');
  rows.delete('4');
  assert.equal(observe(), 'unknown');
});

test('direct attachments require positive wearable evidence and a valid arrangement', () => {
  const { add, observe } = fixture();
  assert.equal(observe('1'), 'unknown');
  add('3', item, '1', { arrangement: 0 });
  assert.equal(observe(), 'unknown');
  const worn = add('3', coat, '1');
  for (const value of [undefined, null, -1, -2, '0', 0.5, Infinity, 64]) {
    worn.arrangement = value;
    assert.equal(observe(), 'unknown');
  }
  worn.arrangement = 0;
  assert.equal(observe(), 'equipped');
  assert.equal(observe('3', '4'), 'other');
  worn.arrangement = 1;
  assert.equal(observe(), 'equipped');
  worn.parent = '2';
  worn.arrangement = -1;
  assert.equal(observe(), 'held');
});

test('worn pack contents, bank and appearance inventory do not establish held or equipped', () => {
  const { add, observe } = fixture();
  add('7', pack, '1', { arrangement: 0 });
  add('3', coat, '7');
  assert.equal(observe('7'), 'equipped');
  assert.equal(observe(), 'other');
  for (const path of ['object/tangible/bank/shared_bank.iff',
                      'object/tangible/inventory/shared_appearance_inventory.iff']) {
    add('7', path, '1', { arrangement: 0 });
    assert.equal(observe(), 'other');
  }
  add('7', 'object/tangible/inventory/shared_character_inventory_copy.iff', '1');
  assert.equal(observe(), 'unknown');
});

test('default zero, detached, unseen and malformed parents cannot prove any classification', () => {
  const { rows, observe } = fixture();
  for (const value of ['0', '8', null, undefined, 2, '', '02', ' 2', '2\n', '2.0']) {
    rows.get('3').parent = value;
    assert.equal(observe(), 'unknown');
  }
  rows.get('3').parent = '2';
  rows.get('2').parent = '0';
  assert.equal(observe(), 'unknown');
});

test('stale or incomplete item, bag or actor invalidates the path', () => {
  for (const key of ['3', '2', '1']) {
    for (const patch of [{ ready: false }, { present: false }, { ready: 1 }, { present: 1 },
                         { life: 0 }, { life: undefined }, { id: '999' }, { template: undefined },
                         { template: 4915 }, { template: 'object/../shared_fake.iff' }]) {
      const { rows, observe } = fixture();
      Object.assign(rows.get(key), patch);
      assert.equal(observe(), 'unknown');
    }
    const { rows, observe } = fixture();
    rows.delete(key);
    assert.equal(observe(), 'unknown');
  }
});

test('destroyed parent detaches children until explicit reparenting on a new lifetime', () => {
  const { rows, add, observe } = fixture();
  rows.get('3').parent = null;
  add('2', bag, '1');
  assert.equal(observe(), 'unknown');
  rows.get('3').parent = '2';
  assert.equal(observe(), 'held');
  rows.clear();
  assert.equal(observe(), 'unknown');
});

test('reject self links, cycles, repeated lifetimes and conflicting inventory slots', () => {
  for (const [key, parent] of [['3','3'], ['2','3'], ['1','2'], ['1','3']]) {
    const { rows, observe } = fixture();
    rows.get(key).parent = parent;
    assert.equal(observe(), 'unknown');
  }
  const { add, rows, observe } = fixture();
  rows.get('2').life = rows.get('3').life;
  assert.equal(observe(), 'unknown');
  add('2', bag, '1');
  add('8', bag, '1');
  assert.equal(observe(), 'unknown');
});

test('only canonical nonzero signed 64-bit string IDs are accepted without numeric conversion', () => {
  const { add, observe } = fixture();
  for (const id of ['9223372036854775807', '-9223372036854775808', '9007199254740993']) {
    add(id, item, '2');
    assert.equal(observe(id), 'held');
  }
  for (const id of ['9223372036854775808', '-9223372036854775809', '0', '-0', '03',
                    '+3', '3x', '3\n', '', null, 3, 3n, {}, ['3']]) {
    add(id, item, '2');
    assert.equal(observe(id), 'unknown');
    assert.equal(observe('3', id), 'unknown');
  }
});

test('depth is bounded to the inventory snapshot budget', () => {
  const { add, observe } = fixture();
  let parent = '2';
  for (let i = 10; i <= 22; i++) {
    add(String(i), pack, parent);
    parent = String(i);
  }
  assert.equal(observe('21'), 'held');
  assert.equal(observe('22'), 'unknown');
});

test('invalid index and inconsistent references fail closed without mutating inputs', () => {
  const { index, rows, observe } = fixture();
  for (const row of rows.values()) Object.freeze(row);
  assert.equal(observe(), 'held');
  for (const invalid of [null, {}, {get() { throw Error(); }},
                         {get: index.get, children: () => []},
                         {get: id => ({...index.get(id)})}]) {
    assert.equal(containment(invalid, '3', '1'), 'unknown');
  }
});

test('personal inventory nested under a second bag cannot prove ownership', () => {
  const { add, rows, observe } = fixture();
  add('6', bag, '2');
  rows.get('3').parent = '6';
  assert.equal(observe(), 'unknown');
  add('6', 'object/tangible/inventory/shared_appearance_inventory.iff', '2');
  assert.equal(observe(), 'unknown');
  add('6', pack, '2');
  rows.get('2').parent = '6';
  assert.equal(observe(), 'unknown');
});

test('an unresolved actor cannot establish even a foreign control result', () => {
  const { rows, observe } = fixture();
  rows.get('3').parent = '5';
  for (const parent of [null, '1', '00', undefined]) {
    rows.get('1').parent = parent;
    assert.equal(observe(), 'unknown');
  }
  rows.get('1').parent = '0';
  rows.get('4').template = item;
  assert.equal(observe(), 'unknown');
});

test('direct gear without a live identity and inventory with an unreadable index are unknown', () => {
  const { add, index, observe } = fixture();
  const gear = add('3', coat, '1', { arrangement: 0, ready: false });
  assert.equal(observe(), 'unknown');
  gear.ready = true;
  gear.present = false;
  assert.equal(observe(), 'unknown');
  const broken = { get get() { throw Error(); } };
  assert.equal(containment(broken, '3', '1'), 'unknown');
  add('3', item, '2');
  assert.equal(containment({get: index.get}, '3', '1'), 'held');
});
