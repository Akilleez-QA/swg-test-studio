// SWG-1185. Source registry SHA-256 -> converted buildout NetworkId.
// The second layout includes the already-staged visitor and is test-only.
const layouts = new Map([
  ['29e43bf1a7234742b968c23537eaf3ea9fb3fe49def60d1ce3f903da7aa6fe1a', '-458804213223369281'],
  ['42a034c70b918ef2a58f0921b643a3c64df760363d7c624b55f8bcbebd989f99', '-459085688200079937'],
]);
const outpostIds = new Set([...layouts.values(), '-1185000001']);
const roles = new Map([
  ['at_st', ['object/mobile/atst.iff', 90]],
  ['dark_trooper', ['object/mobile/dark_trooper.iff', 32]],
  ['scout_trooper', ['object/mobile/dressed_scout_trooper_white_white.iff', 23]],
]);

const header = ['sample', 'scene', 'registrySha256', 'marker', 'authoritative', 'current', 'complete'];
const mobile = ['sample', 'id', 'spawnedBy', 'profile', 'template', 'level', 'dead', 'incapacitated'];
const maxMobiles = 1200; // Input bound only. The tester must certify coverage independently.

function record(value, fields) {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return false;
  const proto = Object.getPrototypeOf(value);
  return (proto === null || proto === Object.prototype) &&
    Reflect.ownKeys(value).length === fields.length &&
    fields.every(key => {
      const descriptor = Object.getOwnPropertyDescriptor(value, key);
      return descriptor?.enumerable && Object.hasOwn(descriptor, 'value');
    });
}

function networkId(value) {
  if (typeof value !== 'string' || value.length > 20 || !/^-?[1-9][0-9]*$/.test(value)) return false;
  const id = BigInt(value);
  return id !== -1n && id >= -(1n << 63n) && id < (1n << 63n);
}

function sample(value) {
  return typeof value === 'string' && /^[A-Za-z0-9._-]{1,64}$/.test(value);
}

function validMobile(row) {
  return record(row, mobile) && sample(row.sample) && networkId(row.id) &&
    !outpostIds.has(row.id) && row.id !== row.spawnedBy &&
    (row.spawnedBy === null || networkId(row.spawnedBy)) &&
    typeof row.profile === 'string' && /^[a-z0-9_]{1,128}$/.test(row.profile) &&
    typeof row.template === 'string' && row.template.length <= 256 &&
    /^object\/(?:[a-z0-9_]+\/)+[a-z0-9_]+\.iff$/.test(row.template) &&
    Number.isInteger(row.level) && row.level > 0 && row.level <= 32767 &&
    typeof row.dead === 'boolean' && typeof row.incapacitated === 'boolean';
}

// One private worker receipt: header, then all relevant current server mobiles.
// sample binds attempt + tick. A null owner is unresolved, never an ordinary NPC.
// Neither receipt provenance nor event activation can be inferred from this list.
export function classifyOutpost(rows) {
  if (!Array.isArray(rows) || rows.length > maxMobiles + 1 ||
      Reflect.ownKeys(rows).length !== rows.length + 1) return 'invalid';
  if (!rows.length) return 'incomplete';
  for (let i = 0; i < rows.length; i++) {
    const entry = Object.getOwnPropertyDescriptor(rows, i);
    if (!entry?.enumerable || !Object.hasOwn(entry, 'value')) return 'invalid';
  }

  const meta = rows[0];
  if (!record(meta, header) || !sample(meta.sample) || meta.scene !== 'endor' ||
      typeof meta.registrySha256 !== 'string' || !/^[0-9a-f]{64}$/.test(meta.registrySha256) ||
      (meta.marker !== null && !networkId(meta.marker)) ||
      typeof meta.authoritative !== 'boolean' || typeof meta.current !== 'boolean' ||
      typeof meta.complete !== 'boolean') return 'invalid';

  const expected = layouts.get(meta.registrySha256);
  let incomplete = !expected || !meta.marker || !meta.authoritative || !meta.current || !meta.complete;
  let mismatch = meta.marker !== expected;
  const seen = new Set();
  const remaining = new Map(roles);
  for (let i = 1; i < rows.length; i++) {
    const row = rows[i];
    if (!validMobile(row) || seen.has(row.id) || row.sample !== meta.sample) return 'invalid';
    seen.add(row.id);
    if (row.spawnedBy === null) {
      incomplete = true;
      continue;
    }
    if (row.spawnedBy !== expected) {
      // Never silently ignore an unconverted marker or a second layout's cohort.
      if (outpostIds.has(row.spawnedBy)) mismatch = true;
      continue;
    }
    const role = remaining.get(row.profile);
    if (!role || role[0] !== row.template || role[1] !== row.level ||
        row.dead || row.incapacitated) mismatch = true;
    remaining.delete(row.profile);
  }
  if (incomplete) return 'incomplete';
  return mismatch || remaining.size ? 'mismatch' : 'match';
}
