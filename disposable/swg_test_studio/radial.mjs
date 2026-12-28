// ObjectMenuRequestData flags. Server notification does not grant availability.
const ENABLED = 1;
const NOTIFY = 2;
const OUT_OF_RANGE = 4;
const FIELDS = ['item', 'parent', 'type', 'flags', 'label'];
const MAX_PARENTS = 12; // Same traversal limit as lib/interactions.js.

function integer(value, min, max) {
  return Number.isInteger(value) && value >= min && value <= max;
}

function validEntry(entry) {
  return entry !== null && typeof entry === 'object' && !Array.isArray(entry) &&
    Reflect.ownKeys(entry).length === FIELDS.length &&
    FIELDS.every(key => {
      const field = Object.getOwnPropertyDescriptor(entry, key);
      return field?.enumerable && Object.hasOwn(field, 'value');
    }) &&
    integer(entry.item, 1, 255) && integer(entry.parent, 0, 255) &&
    integer(entry.type, 1, 65534) &&
    integer(entry.flags, 0, ENABLED | NOTIFY | OUT_OF_RANGE) &&
    typeof entry.label === 'string';
}

// Accept a correlated, current parseWorld menu only. The caller owns the
// request sequence, target lifetime and deadline. Never pass timeout defaults.
export function radial(entries, type) {
  if (!integer(type, 1, 65534) || !Array.isArray(entries) ||
      entries.length === 0 || entries.length > 255) return 'invalid';

  const byItem = new Map();
  const types = new Set();
  for (const entry of entries) {
    if (!validEntry(entry) || byItem.has(entry.item) || types.has(entry.type)) {
      return 'invalid';
    }
    byItem.set(entry.item, entry);
    types.add(entry.type);
  }

  // Check the whole forest, including unrelated branches, before reporting
  // even a negative result. A parent may occur after its children on the wire.
  let result = 'absent';
  for (const entry of byItem.values()) {
    const seen = new Set();
    let available = true;
    let node = entry;
    while (true) {
      if (!node || seen.has(node.item) || seen.size > MAX_PARENTS) return 'invalid';
      seen.add(node.item);
      if (!(node.flags & ENABLED) || (node.flags & OUT_OF_RANGE)) available = false;
      if (node.parent === 0) break;
      node = byItem.get(node.parent);
    }
    if (entry.type === type) result = available ? 'enabled' : 'disabled';
  }
  return result;
}
