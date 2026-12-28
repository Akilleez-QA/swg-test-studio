import test from 'node:test';
import assert from 'node:assert/strict';
import { tradePacket, tradeEvent } from '../swg_test_studio/trade_wire.mjs';

// Synthetic vectors only. Opcodes fixed independently from the message names.
// Use IDs above the JS safe number limit to catch conversion through Number.
const a = '9007199254740993';
const b = '258';
const item = '9223372036854775807';
const A = '0100000000002000';
const B = '0201000000000000';
const I = 'ffffffffffffff7f';
const ZERO = '0000000000000000';
const NEGATIVE = 'ffffffffffffffff';
const hex = text => Buffer.from(text.replaceAll(' ', ''), 'hex');
const outbound = '0500 465ece80 23000000 15010000';
const inbound = '0500 465ece80 0b000000 15010000';

function rejected(packet) {
  assert.throws(() => tradeEvent(packet), {name: 'Error', message: 'invalid trade event'});
}

function refused(...args) {
  assert.throws(() => tradePacket(...args), {name: 'TypeError', message: 'invalid trade action'});
}

test('request and join have five members and different controller payloads', () => {
  const request = tradePacket('request', a, b, null, 1);
  const join = tradePacket('join', b, a, undefined, 2);
  assert.deepEqual(request, hex(`${outbound} ${A} 00000000 00000000 ${ZERO} ${B}`));
  assert.deepEqual(join, hex(`${outbound} ${B} 00000000 02000000 ${ZERO} ${ZERO}`));
  // Sequence is local metadata. It does not belong to the controller data.
  assert.deepEqual(tradePacket('request', a, b, null, 0xffffffff), request);
  rejected(request);
  rejected(join);
});

test('offer contains only item, accept/verify/abort contain no fields', () => {
  assert.deepEqual(tradePacket('offer', a, b, item, 1), hex(`0200 56138d1e ${I}`));
  for (const [kind, code] of [['accept', '17ca31b1'], ['verify', 'ee47e29a'], ['abort', '980fa89c']]) {
    assert.deepEqual(tradePacket(kind, b, a, null, 0), hex('0100 ' + code));
  }
});

test('only the six fixed outbound operations and typed parameters are accepted', () => {
  for (const kind of ['money', 'remove', 'unaccept', 'deny', 'complete', 'begin', 'verification',
                       'requested', 'toString', '__proto__', null, 0, {}, ['offer']]) {
    refused(kind, a, b, null, 1);
  }
  for (const kind of ['request', 'join', 'accept', 'verify', 'abort']) {
    for (const extra of [item, 0, '', false, {}]) refused(kind, a, b, extra, 1);
  }
  for (const seq of [undefined, null, '1', -1, 0x100000000, 1.5, Infinity, NaN, true, 2n]) {
    refused('offer', a, b, item, seq);
  }
  refused('request', a, b, null, 1, 2);
});

test('canonical distinct IDs are required even when omitted on wire', () => {
  for (const id of [null, undefined, 1, 1n, ['1'], '', '0', '00', '01', '-1', '+1', '1.0',
                    '1e2', '1 ', '1\n', ' 1', '9223372036854775808', '1'.repeat(100)]) {
    refused('join', id, b, null, 1);
    refused('accept', a, id, null, 1);
    refused('offer', a, b, id, 1);
  }
  refused('verify', a, a, null, 1);
  refused('offer', a, b, a, 1);
  refused('offer', a, b, b, 1);
});

const invite = hex(`${inbound} ${B} 00000000 01000000 ${A} ${B}`);
test('invitation binds recipient, refusals bind initiator', () => {
  assert.deepEqual(tradeEvent(invite), {kind: 'requested', actor: b, partner: a});
  for (const [mode, kind] of [['03', 'denied'], ['04', 'busy'], ['05', 'unreachable']]) {
    const reply = hex(`${inbound} ${A} 00000000 ${mode}000000 ${A} ${B}`);
    assert.deepEqual(tradeEvent(reply), {kind, actor: a, partner: b});
    reply.writeBigInt64LE(BigInt(b), 14);
    rejected(reply);
  }
});

test('rejects wrong destination, flags, controller value and invalid invitation participants', () => {
  for (const [offset, value] of [[6, 0x23], [6, 0], [22, 1], [26, 0], [26, 2],
                                  [26, 6], [26, 7], [26, 0xffffffff]]) {
    const bad = Buffer.from(invite);
    bad.writeUInt32LE(value, offset);
    rejected(bad);
  }
  for (const offset of [14, 30, 38]) {
    for (const id of [0n, -1n]) {
      const bad = Buffer.from(invite);
      bad.writeBigInt64LE(id, offset);
      rejected(bad);
    }
  }
  rejected(hex(`${inbound} ${A} 00000000 01000000 ${A} ${B}`));
  rejected(hex(`${inbound} ${B} 00000000 01000000 ${B} ${B}`));
});

const events = [
  [`0200 d8325932 ${A}`, {kind: 'begin', partner: a}],
  [`0200 56138d1e ${I}`, {kind: 'offer', item}],
  [`0200 d2e1d369 ${I}`, {kind: 'offerFailed', item}],
  [`0200 8baf1744 ${I}`, {kind: 'remove', item}],
  ['0200 e87e52d1 00000000', {kind: 'money'}],
  ['0200 e87e52d1 ffffff7f', {kind: 'money'}],
  ['0100 17ca31b1', {kind: 'accept'}],
  ['0100 82431ee8', {kind: 'unaccept'}],
  ['0100 f51d49e7', {kind: 'verification'}],
  ['0100 ee47e29a', {kind: 'verify'}],
  ['0100 7086c26e', {kind: 'deny'}],
  ['0100 8b0342c5', {kind: 'complete'}],
  ['0100 980fa89c', {kind: 'abort'}],
];

test('incoming message mapping preserves exact event shape without mutable input or amounts', () => {
  for (const [bytes, event] of events) {
    const packet = hex(bytes);
    assert.deepEqual(tradeEvent(packet), event);
    assert.deepEqual(packet, hex(bytes));
  }
});

test('invalid IDs and negative currency are malformed', () => {
  for (const code of ['d8325932', '56138d1e', 'd2e1d369', '8baf1744']) {
    for (const id of [ZERO, NEGATIVE]) rejected(hex(`0200 ${code} ${id}`));
  }
  rejected(hex('0200 e87e52d1 ffffffff'));
});

test('strict lengths and member counts for every recognized layout', () => {
  for (const packet of [invite, ...events.map(([bytes]) => hex(bytes))]) {
    for (let n = 0; n < packet.length; n++) rejected(packet.subarray(0, n));
    rejected(Buffer.concat([packet, Buffer.alloc(1)]));
    const wrongCount = Buffer.from(packet);
    wrongCount.writeUInt16LE(packet.readUInt16LE(0) + 1, 0);
    rejected(wrongCount);
  }
  rejected(null);
  rejected(new Uint8Array(invite));
});

test('unrelated opcodes and other controller traffic are ignored', () => {
  assert.equal(tradeEvent(hex('0100 ffffffff')), null);
  const other = Buffer.from(invite);
  other.writeUInt32LE(278, 10);
  assert.equal(tradeEvent(other), null);
});
