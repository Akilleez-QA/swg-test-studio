import test from 'node:test';
import assert from 'node:assert/strict';
import { combatPacket } from '../swg_test_studio/combat_wire.mjs';

// Synthetic protocol fixtures only. The two command sequences are role-local.
const a = '17';
const b = '34';
const cases = ['challenge', 'accept', 'end', 'attack'];
const invalid = (...args) => assert.throws(() => combatPacket(...args),
  { name: 'Error', message: 'invalid combat packet' });

test('matches the full little-endian controller and enqueue payload', () => {
  const prefix = '0500 465ece80 23000000 16010000 ';
  for (const [kind, actor, partner, seq, payload] of [
    ['challenge', a, b, 32,
      '1100000000000000 00000000 20000000 02388b46 2200000000000000 00000000'],
    ['accept', b, a, 64,
      '2200000000000000 00000000 40000000 02388b46 1100000000000000 00000000'],
    ['end', a, b, 96,
      '1100000000000000 00000000 60000000 d2adc034 2200000000000000 00000000'],
    ['attack', a, b, 128,
      '1100000000000000 00000000 80000040 ef478bcb 2200000000000000 01000000 6300']
  ]) {
    const actual = combatPacket(kind, actor, partner, seq);
    assert.ok(Buffer.isBuffer(actual));
    assert.deepEqual(actual, Buffer.from((prefix + payload).replaceAll(' ', ''), 'hex'));
  }
});

test('challenge and acceptance are the same command, bound to the supplied sender', () => {
  assert.deepEqual(combatPacket('challenge', a, b, 1), combatPacket('accept', a, b, 1));
  const reply = combatPacket('accept', b, a, 1);
  assert.equal(reply.readBigInt64LE(14), 34n);
  assert.equal(reply.readBigInt64LE(34), 17n);
});

test('preserves exact signed-64 character IDs and reserves the normal bit for meleeHit', () => {
  const near = '9007199254740992';
  const max = '9223372036854775807';
  for (const kind of cases) {
    for (const sequence of [1, 32, 0x3fffffff]) {
      const packet = combatPacket(kind, near, max, sequence);
      assert.equal(packet.readBigInt64LE(14), BigInt(near));
      assert.equal(packet.readBigInt64LE(34), BigInt(max));
      assert.equal(packet.readUInt32LE(26), sequence + (kind === 'attack' ? 0x40000000 : 0));
    }
  }
});

test('normalizes only fixed command names and sends exactly one targeted manual strike', () => {
  // Independent bitwise check of the constants against the pinned SWG opcode convention.
  function opcode(name) {
    let word = 0xffffffff;
    for (const char of name) {
      word ^= char.charCodeAt(0) << 24;
      for (let i = 0; i < 8; i++) word = word & 0x80000000 ? (word << 1) ^ 0x04c11db7 : word << 1;
    }
    return (~word) >>> 0;
  }
  for (const [kind, name] of [['challenge','duel'], ['accept','duel'],
    ['end','endduel'], ['attack','meleehit']]) {
    const packet = combatPacket(kind, a, b, 1);
    assert.equal(packet.readUInt32LE(2), opcode('ObjControllerMessage'));
    assert.equal(packet.readUInt32LE(30), opcode(name));
    assert.equal(packet.readBigInt64LE(34), 34n);
    assert.equal(packet.readUInt32LE(42), kind === 'attack' ? 1 : 0);
    assert.equal(packet.subarray(46).toString('utf16le'), kind === 'attack' ? 'c' : '');
    assert.equal(packet.length, kind === 'attack' ? 48 : 46);
  }
});

test('rejects absent, zero, negative, self, lossy or noncanonical bindings', () => {
  const bad = [undefined, null, 1, 1n, NaN, true, {}, ['17'], '', '0', '-1', '+1',
    '01', '1e3', '0x11', '1.0', ' 17', '17\n', '17\0', '9223372036854775808', '9'.repeat(40)];
  for (const kind of cases) {
    invalid(kind, a, a, 1);
    for (const id of bad) {
      invalid(kind, a, id, 1);
      invalid(kind, id, b, 1);
    }
  }
});

test('rejects reserved, pretagged, truncated or noninteger sequences', () => {
  for (const seq of [0, -1, 0.5, NaN, Infinity, '1', 1n, null, undefined, [], 0x40000000,
    0x40000001, 0x80000000, 0xffffffff, 2 ** 32 + 1]) {
    for (const kind of cases) invalid(kind, a, b, seq);
  }
});

test('no generic action, repeat, targetless stop, parameter or coercion path', () => {
  for (const kind of [null, undefined, false, ['attack'], {toString: () => 'attack'},
    '__proto__', 'constructor', 'duel', 'endDuel', 'attack ', 'attack all', 'meleeHit',
    'repeat', 'stop', 'peace', 'command', 'rangedShot', 'autoAttack']) invalid(kind, a, b, 1);
  for (const kind of cases) invalid(kind, a, b, 1, 'extra');
  invalid('end', a);
});

test('no queue, retained state, reused buffer or implicit next sequence', () => {
  const packet = combatPacket('attack', a, b, 99);
  const before = Buffer.from(packet);
  packet.fill(0);
  assert.deepEqual(combatPacket('attack', a, b, 99), before);
});
