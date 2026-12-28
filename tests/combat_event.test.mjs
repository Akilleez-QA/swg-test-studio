import test from 'node:test';
import assert from 'node:assert/strict';
import { combatEvent, duelEligibility, pairedHit } from '../swg_test_studio/combat_event.mjs';

// Synthetic native archives only. No sender, sockets, logs or player data.
const actor = '9223372036854775807', target = '22', weapon = '33', melee = 0xcb8b47ef;
const hex = str => Buffer.from(str.replaceAll(' ', ''), 'hex');
const receipt = hex('0500 465ece80 0b000000 17010000 ffffffffffffff7f 00000000 09000040 0000803e 04000000 ffffffff');
const toActor = hex('0400 26c1a108 13000000 67452381 1600000000000000');
const toTarget = hex('0400 26c1a108 33000000 00000000 ffffffffffffff7f');
const action = hex('0500 465ece80 1b000000 cc000000 ffffffffffffff7f 00000000 12345678 ' +
  'ffffffffffffff7f 2100000000000000 00 21 42 ef478bcb 00 0100 1600000000000000 01 01 03 04 0901');
const replace = (buf, offset, bytes) => {
  const copy = Buffer.from(buf);
  hex(bytes).copy(copy, offset);
  return copy;
};
const invalid = (packet, recipient = actor, parser) =>
  assert.throws(() => combatEvent(packet, recipient, parser), { name: 'Error', message: 'invalid combat event' });
const pair = packet => [combatEvent(packet, actor), combatEvent(packet, target)];
const eligible = events => duelEligibility(events, actor, target);
const match = events => pairedHit(events, actor, target, weapon, melee);

test('command receipt preserves wire sequence, signed detail and enum without claiming a hit', () => {
  const role = { id: actor };
  const expected = { kind:'command', actor, sequence:0x40000009, wait:0.25, result:4, detail:-1 };
  assert.deepEqual(combatEvent(receipt, actor), expected);
  let parsed = false;
  const event = combatEvent(receipt, actor, (buf, recipient) => {
    parsed = buf === receipt && recipient.id === role.id;
    return { type:'result', kind:'say', sequence:0x40000009, wait:0.25, result:4, detail:-1 };
  });
  assert.ok(parsed);
  assert.deepEqual(event, expected);
  assert.equal(combatEvent(receipt, target), null);
  const accepted = replace(receipt, 26, '09000000 00000000 00000000 00000000');
  assert.deepEqual(combatEvent(accepted, actor, () => ({ type:'result', sequence:9, result:0 })),
    { kind:'command', actor, sequence:9, wait:0, result:0, detail:0 });
  assert.equal(combatEvent(replace(receipt, 34, '08'), actor).result, 8);
  invalid(receipt, actor, () => ({ type:'result', sequence:9, result:4, wait:0.25, detail:-1 }));
  invalid(receipt, actor, () => { throw new Error('private parser error'); });
});

test('reciprocal player permissions are evidence only for the specified pair', () => {
  const a = combatEvent(toActor, actor), b = combatEvent(toTarget, target);
  assert.deepEqual(a, { kind:'pvp', actor, target, status:19, faction:0x81234567,
    isPlayer:true, youCanAttack:true, canAttackYou:true });
  assert.equal(eligible([b, a]), 'mutual');
  const clearA = combatEvent(replace(toActor, 6, '1001'), actor);
  const clearB = combatEvent(replace(toTarget, 6, '10'), target);
  assert.equal(eligible([clearA, clearB]), 'clear');
  for (const events of [[], [a], [a, a], [a, clearB], [a, b, b], [a, { ...b, target:'44' }],
    [a, { ...b, canAttackYou:false }], [a, combatEvent(replace(toTarget, 6, '03'), target)],
    [a, combatEvent(replace(toTarget, 6, '11'), target)], [a, combatEvent(receipt, actor)]]) {
    assert.equal(eligible(events), 'incomplete');
  }
});

test('ordinary action has two observers, one direction and explicit unsigned damage and CRC', () => {
  const events = pair(action);
  assert.deepEqual(events[0], { kind:'combat', actor, attacker:actor, defender:target, weapon,
    actionId:0x78563412, actionCrc:melee, defense:1, damage:265, hitLocation:4,
    attackerPosture:0, defenderPosture:1 });
  assert.deepEqual(events[1], { ...events[0], actor:target });
  assert.equal(match(events.reverse()), true);
  assert.equal(combatEvent(action, '44'), null);
  assert.equal(pairedHit(events, target, actor, weapon, melee), false);
  assert.equal(pairedHit(events, actor, target, '44', melee), false);
  assert.equal(pairedHit(events, actor, target, weapon, melee | 0), false);
  assert.equal(pairedHit(events, actor, target, weapon, melee + 1), false);
});

test('duplicates, stale or mismatched views, misses, blocks and incap never match', () => {
  const [a, b] = pair(action);
  for (const events of [[], [a], [a, a], [a, b, b], [a, b, a, b], [a, null],
    [a, combatEvent(receipt, actor)], [a, { ...b, defender:'44' }], [a, { ...b, damage:8 }],
    [a, { ...b, actionId:7 }], [a, { ...b, hitLocation:3 }], [a, { ...b, actor:'022' }]]) {
    assert.equal(match(events), false);
  }
  for (const [offset, bytes] of [[38,'00'], [65,'00'], [65,'02'], [65,'05'], [68,'0000'],
    [46,'ff'], [64,'0d'], [64,'0e'], [49,'00000000']]) {
    assert.equal(match(pair(replace(action, offset, bytes))), false);
  }
  assert.equal(combatEvent(replace(action, 38, '00'), actor).weapon, null);
});

test('participant location, no defenders, self and multi-defender invalidate the window', () => {
  const area = Buffer.concat([action.subarray(0, 53), hex('01'), Buffer.alloc(20), action.subarray(54)]);
  const multiple = Buffer.concat([replace(action, 54, '02'), replace(action.subarray(56), 0, '2c')]);
  for (const buf of [area, multiple, replace(action.subarray(0, 56), 54, '00'),
    replace(action, 56, 'ffffffffffffff7f')]) {
    assert.deepEqual(combatEvent(buf, actor), { kind:'unsupported', actor });
    assert.equal(match(pair(buf)), false);
  }
  assert.deepEqual(combatEvent(multiple, '44'), { kind:'unsupported', actor:'44' });
  assert.equal(combatEvent(multiple, '55'), null);
  invalid(replace(area, 54, '0000c07f'));
  invalid(replace(multiple, 79, '0a'));
});

test('unrelated packets are ignored, noncanonical actor and non-buffer inputs rejected', () => {
  assert.equal(combatEvent(hex('0100 99999999'), actor), null);
  assert.equal(combatEvent(replace(receipt, 10, '71000000'), actor), null);
  for (const bad of [0, 1n, null, '0', '-2', '+22', '022', '22 ', '9223372036854775808']) {
    invalid(receipt, bad);
  }
  invalid(new Uint8Array(receipt));
});

test('all recognized prefixes, trailing bytes and invalid field layouts fail with a fixed error', () => {
  for (const packet of [receipt, toActor, action]) {
    for (let size = 0; size < packet.length; ++size) invalid(packet.subarray(0, size));
    invalid(Buffer.concat([packet, hex('00')]));
    invalid(replace(packet, 0, '03'));
  }
  for (const [offset, bytes] of [[6,'1b'], [14,'0000000000000000'], [22,'0000803f'],
    [26,'00000000'], [30,'0000807f'], [30,'0000c07f'], [30,'000080bf'], [34,'09'], [34,'ffffffff']]) {
    invalid(replace(receipt, offset, bytes));
  }
  for (const [offset, bytes] of [[6,'0b'], [14,'fe'], [30,'fe'], [38,'ffffffffffffffff'],
    [46,'0f'], [53,'02'], [53,'01'], [54,'ffff'], [56,'00'], [64,'0f'], [65,'0a']]) {
    invalid(replace(action, offset, bytes));
  }
  invalid(replace(toActor, 6, '0002'));
  invalid(replace(toActor, 14, '00'));
});

test('negative static tangible status cannot become player evidence or mask bad data', async () => {
  const {visibilityObserver} = await import('../swg_test_studio/action_client.mjs')
  const observer = visibilityObserver(actor, target)
  const prop = replace(replace(toActor, 6, '04'), 14, 'a0ffffffffffffff')
  assert.deepEqual(combatEvent(prop, actor), {kind:'buildout'})
  observer.raw(prop)
  observer.raw(replace(toActor,6,'10'))
  assert.deepEqual(observer.report(), {buildout:true,partnerStatus:'neutral',blocked:null})
  invalid(replace(prop,6,'10'))
  invalid(replace(prop,6,'0002'))
  invalid(replace(prop,14,'0000000000000000'))
  observer.raw(toActor)
  observer.raw(replace(toActor,6,'10'))
  assert.equal(observer.report().blocked,'partner_hostile')
  const bad = visibilityObserver(actor, target)
  bad.raw(replace(prop,6,'10'))
  assert.equal(bad.report().blocked,'status_subject')
})
