import test from 'node:test';
import assert from 'node:assert/strict';
import { classifyOutpost } from '../swg_test_studio/outpost.mjs';

// Only synthetic mobiles. The registry constants describe the two approved layouts.
const parity = {
  registrySha256: '29e43bf1a7234742b968c23537eaf3ea9fb3fe49def60d1ce3f903da7aa6fe1a',
  marker: '-458804213223369281',
};
const combined = {
  registrySha256: '42a034c70b918ef2a58f0921b643a3c64df760363d7c624b55f8bcbebd989f99',
  marker: '-459085688200079937',
};
const raw = '-1185000001';

function snapshot(layout = parity) {
  const sample = 'fixture.17';
  const base = { sample, spawnedBy: layout.marker, dead: false, incapacitated: false };
  return [
    { sample, scene: 'endor', ...layout, authoritative: true, current: true, complete: true },
    { ...base, id: '201', profile: 'at_st', template: 'object/mobile/atst.iff', level: 90 },
    { ...base, id: '202', profile: 'dark_trooper', template: 'object/mobile/dark_trooper.iff', level: 32 },
    { ...base, id: '203', profile: 'scout_trooper',
      template: 'object/mobile/dressed_scout_trooper_white_white.iff', level: 23 },
  ];
}
function changed(index, patch) {
  const rows = snapshot();
  Object.assign(rows[index], patch);
  return classifyOutpost(rows);
}

test('named export accepts each exact trio in any order, without mutation', () => {
  for (const layout of [parity, combined]) {
    const [h, w, d, s] = snapshot(layout);
    const rows = Object.freeze([h, s, w, d].map(row => Object.freeze(row)));
    assert.equal(classifyOutpost(rows), 'match');
    assert.equal(classifyOutpost(rows), 'match');
  }
});

test('unrelated patrol or visitor lookalikes are ignored only with definite other owners', () => {
  const [h, ...trio] = snapshot(combined);
  const ordinary = trio.map((row, i) => ({ ...row, id: String(301+i), spawnedBy: '41' }));
  const visitor = { ...trio[0], id: '304', spawnedBy: '-458804212782369283' };
  assert.equal(classifyOutpost([h, ...ordinary, ...trio, visitor]), 'match');
  assert.equal(classifyOutpost([h, ...ordinary, visitor]), 'mismatch');
  assert.equal(classifyOutpost([h, ...ordinary, ...trio.slice(1)]), 'mismatch');
  assert.equal(classifyOutpost([h, ...trio, { ...visitor, spawnedBy: null }]), 'incomplete');
});

test('never pool alternate layouts, raw marker or nearby signed IDs', () => {
  for (const wrong of [combined.marker, raw, '-458804213223369280', '41']) {
    assert.equal(changed(0, { marker: wrong }), 'mismatch');
    assert.equal(changed(1, { spawnedBy: wrong }), 'mismatch');
  }
  for (const wrong of [combined.marker, raw]) {
    const rows = snapshot();
    rows.push({ ...rows[1], id: '204', spawnedBy: wrong });
    assert.equal(classifyOutpost(rows), 'mismatch');
  }
  assert.equal(changed(0, { registrySha256: combined.registrySha256 }), 'mismatch');
  assert.equal(changed(0, { registrySha256: 'f'.repeat(64) }), 'incomplete');
});

test('complete observation distinguishes absent, short, duplicate and extra owned cohorts', () => {
  const [h, w, d, s] = snapshot();
  for (const rows of [[h], [h, w, d], [h, w, d, { ...w, id: '204' }],
    [h, w, d, s, { ...w, id: '204' }], [h, w, d, s, { ...w, id: '205', profile: 'other' }]]) {
    assert.equal(classifyOutpost(rows), 'mismatch');
  }
});

test('reject wrong profile, server template, level and nonliving members independently', () => {
  for (const patch of [{ profile: 'eow_gcw_city_at_st_2' }, { level: 65 },
    { template: 'object/mobile/shared_atst.iff' }, { dead: true }, { incapacitated: true }]) {
    assert.equal(changed(1, patch), 'mismatch');
  }
  assert.equal(changed(2, { level: 23 }), 'mismatch');
  assert.equal(changed(3, { template: 'object/mobile/dark_trooper.iff' }), 'mismatch');
});

test('unresolved ownership or incomplete, stale or unauthoritative receipt never matches', () => {
  assert.equal(classifyOutpost([]), 'incomplete');
  assert.equal(changed(0, { marker: null }), 'incomplete');
  assert.equal(changed(2, { spawnedBy: null }), 'incomplete');
  for (const key of ['complete', 'current', 'authoritative']) {
    assert.equal(changed(0, { [key]: false }), 'incomplete');
  }
  assert.equal(changed(3, { sample: 'fixture.16' }), 'invalid');
  assert.equal(changed(0, { scene: 'tatooine' }), 'invalid');
});

test('exact signed decimal strings only and unique mobile IDs across the whole snapshot', () => {
  for (const id of ['0', '-0', '-1', '01', '+7', ' 1', '1.5', '1e2', '1\n', '', '8'.repeat(21),
    '9223372036854775808', '-9223372036854775809', 201, 201n, {}, []]) {
    assert.equal(changed(1, { id }), 'invalid');
    assert.equal(changed(2, { spawnedBy: id }), 'invalid');
    assert.equal(changed(0, { marker: id }), 'invalid');
  }
  assert.equal(changed(1, { id: parity.marker }), 'invalid');
  assert.equal(changed(1, { id: '202' }), 'invalid');
  assert.equal(changed(1, { spawnedBy: '201' }), 'invalid');
  const rows = snapshot();
  rows.push({ ...rows[2], spawnedBy: '42' });
  assert.equal(classifyOutpost(rows), 'invalid');
  assert.equal(changed(3, { id: '9223372036854775807' }), 'match');
});

test('reject malformed, missing or additional fields and noncanonical numbers', () => {
  for (const patch of [{ profile: '' }, { profile: 'at_st ' }, { template: 'atst.iff' },
    { level: 1.5 }, { level: 0 }, { level: 32768 }, { level: NaN }, { level: Infinity },
    { level: '90' }, { dead: 0 }, { incapacitated: 'false' }, { id: null }, { sample: '' },
    { owner: parity.marker }, { template: 2128352281 }]) {
    assert.equal(changed(1, patch), 'invalid');
  }
  for (const patch of [{ sample: 'a'.repeat(65) }, { registrySha256: '' }, { current: 1 },
    { complete: 'true' }, { authoritative: null }, { stage: 'restart' }]) {
    assert.equal(changed(0, patch), 'invalid');
  }
  const rows = snapshot();
  delete rows[3].spawnedBy;
  assert.equal(classifyOutpost(rows), 'invalid');
});

test('dense bounded plain records only, including trailing ordinary rows', () => {
  for (const value of [undefined, null, 'x', {}, [null], [snapshot()[0], null],
    new Array(4), new Array(1202).fill(null), [...snapshot(), {}]]) {
    assert.equal(classifyOutpost(value), 'invalid');
  }
  const rows = snapshot();
  rows.extra = false;
  assert.equal(classifyOutpost(rows), 'invalid');
  const proto = snapshot();
  proto[1] = Object.create(proto[1]);
  assert.equal(classifyOutpost(proto), 'invalid');
});

test('reject accessor ambiguity without evaluating getters', () => {
  const rows = snapshot();
  const accessor = { enumerable: true, get() { throw new Error('unexpected read'); } };
  Object.defineProperty(rows[1], 'level', accessor);
  assert.equal(classifyOutpost(rows), 'invalid');
  Object.defineProperty(rows, '1', accessor);
  assert.equal(classifyOutpost(rows), 'invalid');
});
