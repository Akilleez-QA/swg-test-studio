// One actor lifetime, one scene, one ordered motion stream. The caller binds
// identity and freshness before projecting the data into these exact records.
const sampleKeys = ['position', 'parent', 'sequence', 'timeMs'];
const gateKeys = ['parent', 'axis', 'plane', 'min', 'max', 'maxGapMs', 'maxStep'];

function record(value, keys) {
  return value !== null && typeof value === 'object' && !Array.isArray(value) &&
    Object.keys(value).length === keys.length &&
    keys.every(key => Object.hasOwn(value, key));
}

// Reader.id() preserves signed 64-bit IDs as decimal strings. Explicit '0'
// denotes a world-frame event. Never supply a default from a partial entity.
function frame(id) {
  if (typeof id !== 'string' || id.length > 20 || !/^(?:0|-?[1-9][0-9]*)$/.test(id)) return false;
  return BigInt.asIntN(64, BigInt(id)).toString() === id;
}

function validSample(s, parent) {
  if (!record(s, sampleKeys) || s.parent !== parent) return false;
  const { position, sequence, timeMs } = s;
  return Array.isArray(position) && position.length === 3 &&
    [0, 1, 2].every(i => Object.hasOwn(position, i) && Number.isFinite(position[i])) &&
    Number.isInteger(sequence) && sequence >= 0 && sequence <= 0xffffffff &&
    Number.isFinite(timeMs) && timeMs >= 0 && timeMs <= Number.MAX_SAFE_INTEGER;
}

export function crossing(samples, gate) {
  if (!Array.isArray(samples) || !record(gate, gateKeys)) return 'invalid';
  const { parent, axis, plane, min, max, maxGapMs, maxStep } = gate;
  if (!frame(parent) || (axis !== 'x' && axis !== 'z') ||
      ![plane, min, max, maxGapMs, maxStep].every(Number.isFinite) ||
      min >= max || maxGapMs <= 0 || maxStep <= 0) return 'invalid';

  const along = axis === 'x' ? 0 : 2;
  const across = 2 - along;
  let previous;
  let beforePlane;
  let crossed = false;
  for (const sample of samples) {
    if (!validSample(sample, parent)) return 'invalid';
    if (previous) {
      // Match EntityIndex's uint32 forward ordering, including wraparound.
      const delta = (sample.sequence - previous.sequence) >>> 0;
      const dt = sample.timeMs - previous.timeMs;
      const a = previous.position;
      const b = sample.position;
      if (!delta || delta >= 0x80000000 || dt <= 0 || dt > maxGapMs ||
          Math.hypot(b[0] - a[0], b[1] - a[1], b[2] - a[2]) > maxStep) return 'invalid';

      // One sample exactly on the plane counts only between opposite sides.
      // A touch, a run along the plane or a corridor edge is inconclusive.
      const start = a[along] === plane ? beforePlane : a[along];
      if ((start < plane && b[along] > plane) || (start > plane && b[along] < plane)) {
        // Compare the interpolated offsets without dividing by the segment
        // width. Rounding a fractional t can turn an edge touch into a pass.
        const da = Math.abs(a[along] - plane);
        const db = Math.abs(b[along] - plane);
        const lower = (a[across] - min) * db + (b[across] - min) * da;
        const upper = (a[across] - max) * db + (b[across] - max) * da;
        if (!Number.isFinite(lower) || !Number.isFinite(upper)) return 'invalid';
        if (lower > 0 && upper < 0) crossed = true;
      }
      beforePlane = a[along];
    }
    previous = sample;
  }
  // A later invalid record must veto even an earlier apparent crossing.
  return crossed ? 'crossed' : 'missing';
}
