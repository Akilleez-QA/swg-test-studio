import test from 'node:test';
import assert from 'node:assert/strict';
import { decodeComm } from '../swg_test_studio/comm.mjs';

// Hand-written archive examples. No transport, send path or capture data.
// Empty name metadata, nine UTF-16 units, 136 bytes of packed prose.
const veers = Buffer.from(`
  0200 58d24a59 01 1100000000000000 44000000
  0000 01 ffffffff
  0b00 736167615f73797374656d 00000000 1700 686f6c6f63726f6e5f737472696e675f6d657373616765
  2200000000000000 0000 00000000 0000 00000000
  2200000000000000 0000 00000000 0000 00000000
  0000000000000000 0000 00000000 0000 09000000 41006d0062006500720020006f006e006500
  00000000 00000000 00
  b1d2b820 0000 00000000
`.replace(/\s/g, ''), 'hex');

// Exercise both participant name representations and one zero pad byte.
// The synthetic names have no role in recipient correlation.
const ghost = Buffer.from(`
  0200 58d24a59 01 1100000000000000 46000000
  0100 01 ffffffff
  0b00 736167615f73797374656d 00000000 1700 686f6c6f63726f6e5f737472696e675f6d657373616765
  2200000000000000 0200 7878 00000000 0100 79 00000000
  2200000000000000 0000 00000000 0000 01000000 4b00
  0000000000000000 0000 00000000 0000 08000000 42006c00750065002000740077006f00
  00000000 00000000 00 00
  0c8ab77f 0000 00000000
`.replace(/\s/g, ''), 'hex');

function invalid(input) {
  assert.throws(() => decodeComm(input), {
    name: 'Error', message: 'Invalid or unsupported CommPlayerMessage',
  });
}

test('only three normalized fields for both archive examples, no input mutation', () => {
  const originals = [Buffer.from(veers), Buffer.from(ghost)];
  assert.deepEqual(decodeComm(veers), { chronicles: true, appearance: 0x20b8d2b1, text: 'Amber one' });
  assert.deepEqual(decodeComm(ghost), { chronicles: true, appearance: 0x7fb78a0c, text: 'Blue two' });
  assert.deepEqual([veers, ghost], originals);
});

test('preserves negative evidence including false, zero override, unsigned high bit and literal Unicode', () => {
  const sample = Buffer.from(veers);
  sample[6] = 0;
  sample.fill(0, 155, 159);
  assert.deepEqual(decodeComm(sample), { chronicles: false, appearance: 0, text: 'Amber one' });
  sample.fill(255, 155, 159);
  sample.set([0x3d, 0xd8, 0x00, 0xde], 128);
  assert.deepEqual(decodeComm(sample), { chronicles: false, appearance: 4294967295, text: '😀ber one' });
});

test('unrelated opcode ignored, invalid types, short headers and oversize rejected', () => {
  assert.equal(decodeComm(Buffer.from('020058d24a58', 'hex')), null);
  for (const x of [null, undefined, [], 'text', new Uint8Array(veers), Buffer.alloc(131073)]) invalid(x);
});

test('every proper prefix fails with the same generic error, as does extra data', () => {
  for (const sample of [veers, ghost]) {
    for (let i = 0; i < sample.length; i++) invalid(sample.subarray(0, i));
    invalid(Buffer.concat([sample, Buffer.of(0)]));
    invalid(Buffer.concat([sample, sample]));
  }
});

test('wrong membership, bool, source, size, padding, package kind, position or localization key', () => {
  for (const [offset, value] of [
    [0, 1], [1, 1], [6, 2], [7, 0], [14, 128], [15, 67], [15, 69], [18, 255],
    [19, 1], [19, 2], [20, 1], [21, 2], [22, 0], [26, 10], [28, 0], [28, 83],
    [39, 1], [43, 24], [45, 72],
  ]) {
    const sample = Buffer.from(veers);
    sample[offset] = value;
    invalid(sample);
  }
  for (const [offset, value] of [[19, 0], [158, 1]]) {
    const sample = Buffer.from(ghost);
    sample[offset] = value;
    invalid(sample);
  }
});

test('participant shape, identity and nonempty valid literal required', () => {
  for (const [offset, value] of [
    [68, 0], [75, 128], [78, 1], [88, 2], [108, 1], [118, 1],
    [124, 0], [124, 8], [124, 10], [127, 255], [128, 0], [129, 216], [145, 220],
  ]) {
    const sample = Buffer.from(veers);
    sample[offset] = value;
    invalid(sample);
  }
  const same = Buffer.from(veers);
  same[7] = same[68];
  invalid(same);
  const both = Buffer.from(ghost);
  // Replace only the actor name with both an indexed StringId and a literal.
  both.set([1, 0, 120, 1, 0, 0, 0, 0, 0, 1, 0, 0, 0, 75, 0], 76);
  invalid(both);
});

test('noncanonical and oversized narrow string lengths and unused fields fail closed', () => {
  for (const offset of [146, 150, 154, 159, 161]) {
    const sample = Buffer.from(veers);
    sample[offset] = 1;
    invalid(sample);
  }
  for (const size of [0, 65534, 65535, 0xffffffff]) {
    const sample = Buffer.from(veers);
    sample.fill(255, 76, 78);
    sample.writeUInt32LE(size, 78);
    invalid(sample);
  }
});

import { compare } from '../swg_test_studio/capture.mjs'
test('one authorized recipient and activation, exactly two scrolled deliveries in order', () => {
  const data = {recipient:'34', holocron:'17', messages:[veers, ghost].map(x=>x.toString('hex'))}
  const review = fields => compare('SWG-726', {...data,...fields})
  assert.equal(review({}), 'match')
  assert.equal(review({recipient:null, holocron:'', messages:[]}), 'invalid')
  assert.equal(review({messages:[]}), 'incomplete')
  assert.equal(review({recipient:'35'}), 'invalid')
  assert.equal(review({holocron:'18'}), 'invalid')
  assert.equal(review({messages:[data.messages[0]]}), 'incomplete')
  assert.equal(review({messages:data.messages.slice().reverse()}), 'mismatch')
  assert.equal(review({messages:['020000000000', ...data.messages]}), 'invalid')
  assert.equal(review({messages:[...data.messages, data.messages[0]]}), 'mismatch')
})
