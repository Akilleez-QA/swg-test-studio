// Offline observer for one supervisor-bound EntityIndex. No transport or actions.
// Never infer occupancy from arrangement numbers across different templates.
const INVENTORY = 'object/tangible/inventory/shared_character_inventory.iff';
const BOUQUET = 'object/tangible/holiday/love_day/rewards_11/shared_love_day_prop_2011_flowers.iff';
const PLAYER = /^object\/creature\/player\/shared_[a-z0-9_-]+\.iff$/;
const SHARED = /^object\/(?:[a-z0-9_-]+\/)+shared_[a-z0-9_-]+\.iff$/;
const positive = n => Number.isSafeInteger(n) && n > 0;
const id = s => typeof s === 'string' && /^[1-9][0-9]{0,18}$/.test(s) &&
  (s.length < 19 || s <= '9223372036854775807');
const path = s => typeof s === 'string' && s.length <= 1024 && SHARED.test(s);
const slotted = n => Number.isInteger(n) && n >= 0 && n < 64;
const receipts = new WeakMap();

function check(ok) {
  if (!ok) throw new TypeError('Incomplete custody evidence');
}

// Decoded quantity is optional, but a supplied value must be a signed int32.
function quantity(row) {
  if (row.count === undefined) return null;
  check(Number.isInteger(row.count) && row.count >= -2147483648 && row.count <= 2147483647);
  return row.count;
}

function live(index, key) {
  const row = index.get(key);
  check(id(key) && row?.id === key && row.present === true && row.ready === true &&
    positive(row.life) && path(row.template) &&
    (row.parent === '0' || id(row.parent)) && row.parent !== key);
  return row;
}

// Reconcile both index views. A stale reference or an omitted direct child
// must not create a phantom free hand or a successful restoration.
function contents(index, actor, bag) {
  const rows = new Map();
  const lives = new Set([actor.life]);
  for (const root of [actor, bag]) {
    for (const child of index.children(root.id)) {
      check(rows.size < 50000 && child.parent === root.id &&
        !rows.has(child.id) && !lives.has(child.life) &&
        live(index, child.id) === child && child.id !== actor.parent);
      if (child.template === INVENTORY) check(child === bag);
      rows.set(child.id, child);
      lives.add(child.life);
    }
  }
  let count = 0;
  let confirmed = 0;
  for (const row of index.values()) {
    check(++count <= 50000);
    if (row.parent === actor.id || row.parent === bag.id) {
      check(rows.get(row.id) === row);
      confirmed++;
    }
  }
  check(confirmed === rows.size && rows.get(bag.id) === bag);
  return rows;
}

// Elsewhere requires a positive alternative location, never absence.
// A parent-only transform or an unattached root cannot prove a transfer.
function elsewhere(index, row, actor, bag) {
  const visited = new Set();
  while (visited.size < 14) {
    check(!visited.has(row.id));
    visited.add(row.id);
    if (row === actor) return true;
    if (PLAYER.test(row.template)) return !visited.has(row.parent);
    check(id(row.parent) && (row.arrangement === -1 || slotted(row.arrangement)));
    const parent = live(index, row.parent);
    check(parent.life !== row.life);
    if (row === bag) check(parent === actor);
    row = parent;
  }
  return false;
}

function slotsFor(map, template, arrangement) {
  check(map instanceof Map && slotted(arrangement));
  const choices = map.get(template);
  check(Array.isArray(choices) && choices.length <= 64 && Object.hasOwn(choices, arrangement));
  const names = choices[arrangement];
  check(Array.isArray(names) && names.length > 0 && names.length <= 64);
  for (const name of names) check(typeof name === 'string' && /^[a-z0-9_]{1,50}$/.test(name));
  check(new Set(names).size === names.length);
  return names;
}

function observe(index, b, current, requireHand) {
  try {
    check(current.complete === true && positive(current.revision) &&
      positive(b.generation) && b.generation === current.generation);
    const {actor, inventory, item, template, arrangement} = b;
    check(new Set([actor, inventory, item]).size === 3 &&
      (arrangement === -1 || (template === BOUQUET && arrangement === 4)));
    const self = live(index, actor);
    const bag = live(index, inventory);
    const target = live(index, item);
    check(PLAYER.test(self.template) && self.life === b.actorLife &&
      bag.template === INVENTORY && bag.parent === actor && slotted(bag.arrangement) &&
      bag.life === b.inventoryLife && target.life === b.itemLife &&
      target.template === template && template !== INVENTORY && !PLAYER.test(template) &&
      new Set([self.life, bag.life, target.life]).size === 3);
    const rows = contents(index, self, bag);
    const direct = target.parent === inventory || target.parent === actor;
    check(direct ? rows.get(item) === target : !rows.has(item));
    const held = target.parent === inventory;
    if (held) check(target.arrangement === -1 && current.hold_r !== item);
    if (!direct) {
      check(!requireHand && elsewhere(index, target, self, bag));
      return { state: 'elsewhere' };
    }
    if (held && !requireHand) return { state: 'held' };

    // A claim of an empty slot needs both a complete attachment map and
    // a matching independent server observation for the same revision.
    check(arrangement === 4 && Object.hasOwn(current, 'hold_r') &&
      (current.hold_r === null || id(current.hold_r)));
    const approved = slotsFor(current.slots, template, arrangement);
    check(approved.length === 1 && approved[0] === 'hold_r');
    const occupied = new Map();
    const others = [];
    for (const child of rows.values()) {
      let slots = [];
      if (child.parent === actor) {
        slots = slotsFor(current.slots, child.template, child.arrangement);
        for (const name of slots) {
          check(!occupied.has(name));
          occupied.set(name, child.id);
        }
      } else check(child.arrangement === -1);
      if (child !== target) {
        others.push([child.id, child.life, child.parent, child.template, child.arrangement, quantity(child), ...slots]);
      }
    }
    const right = occupied.get('hold_r') ?? null;
    check(occupied.get('inventory') === inventory && right === current.hold_r);
    const hand = right === null ? 'empty' : right === item ? 'target' : 'occupied';
    const state = held ? 'held' :
      target.arrangement === arrangement && hand === 'target' ? 'equipped' : 'elsewhere';
    // Keep a private immutable value snapshot. EntityIndex rows mutate in place.
    others.sort((a, b) => a[0] < b[0] ? -1 : 1);
    const stamp = JSON.stringify([b.generation, actor, self.life, self.template, self.parent,
      inventory, bag.life, item, target.life, template, quantity(target), arrangement, others]);
    return { state, hand, stamp, revision: current.revision };
  } catch {
    return null;
  }
}

export function custody(index, binding, current) {
  return observe(index, binding, current, false)?.state ?? 'unknown';
}

export function handState(index, binding, current) {
  return observe(index, binding, current, true)?.hand ?? 'unknown';
}

// Receipts are process-local tokens. The caller controls their attempt lifetime.
function receipt(index, row) {
  const token = Object.freeze({});
  receipts.set(token, {index, ...row});
  return token;
}

function consume(index, row, token, previous) {
  const prior = receipts.get(token);
  if (!prior || prior.index !== index || prior.state !== previous ||
      row.revision <= prior.revision || row.stamp !== prior.stamp) return false;
  receipts.delete(token);
  return true;
}

export function equipBaseline(index, binding, current) {
  const row = observe(index, binding, current, true);
  return row?.state === 'held' && row.hand === 'empty' ? receipt(index, row) : null;
}

export function equipWitness(index, binding, current, baseline) {
  const row = observe(index, binding, current, true);
  return row?.state === 'equipped' && consume(index, row, baseline, 'held') ? receipt(index, row) : null;
}

export function restored(index, binding, current, witness) {
  const row = observe(index, binding, current, true);
  return row?.state === 'held' && row.hand === 'empty' && consume(index, row, witness, 'equipped');
}
