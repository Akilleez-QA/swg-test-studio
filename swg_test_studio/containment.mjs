// The caller binds the authorized actor and item to this scene and their
// current EntityIndex lifetimes. This is a single synchronous observation.
const inventory = 'object/tangible/inventory/shared_character_inventory.iff';
const player = /^object\/creature\/player\/[a-z0-9_-]+\.iff$/;
const wearable = /^object\/tangible\/wearables\//;
const special = /^object\/tangible\/(?:bank|datapad|hair|mission_bag|player_quest|crafting_station_internal)\//;
const appearance = 'object/tangible/inventory/shared_appearance_inventory.iff';

// Reader.id() returns signed decimal strings. Zero is also the index default.
function networkId(id) {
  if (typeof id !== 'string' || !/^-?[1-9][0-9]{0,18}$/.test(id)) return false;
  const n = BigInt(id);
  return BigInt.asIntN(64, n) === n;
}

function live(row, id) {
  return row?.id === id && row.present === true && row.ready === true &&
    Number.isSafeInteger(row.life) && row.life > 0 &&
    typeof row.template === 'string' &&
    /^object\/(?:[a-z0-9_-]+\/)+[a-z0-9_-]+\.iff$/.test(row.template) &&
    (row.arrangement === undefined ||
      (Number.isInteger(row.arrangement) && row.arrangement >= -1 && row.arrangement < 64));
}

function livePlayer(row, id) {
  return live(row, id) && player.test(row.template) && row.parent !== id &&
    (row.parent === '0' || networkId(row.parent));
}

function attached(index, root, owner, id, actor) {
  if (root.template === inventory) {
    // A conflicting inventory slot prevents proving which one is current.
    if (typeof index.children === 'function') {
      let found = false;
      for (const child of index.children(owner.id)) {
        if (child.template !== inventory) continue;
        if (found || child !== root) return 'unknown';
        found = true;
      }
      if (!found) return 'unknown';
    }
    if (root.id === id) return 'other'; // The inventory itself is not its contents.
    return owner.id === actor ? 'held' : 'other';
  }
  if (root.template === appearance || special.test(root.template)) return 'other';
  // Only a direct wearable with a reported slotted arrangement qualifies.
  // A worn backpack's contents are neither worn nor inside the inventory.
  if (wearable.test(root.template) && root.arrangement >= 0) {
    return owner.id === actor && root.id === id ? 'equipped' : 'other';
  }
  return 'unknown';
}

export function containment(index, id, actor) {
  if (!networkId(id) || !networkId(actor) || id === actor) return 'unknown';
  try {
    if (typeof index?.get !== 'function') return 'unknown';
    const self = index.get(actor);
    if (!livePlayer(self, actor)) return 'unknown';
    const seen = new Set();
    const lives = new Set();
    let child;
    // Same depth budget as Inventory.snapshot, plus the player at the root.
    let key = id;
    while (seen.size < 14) {
      const row = index.get(key);
      if (!live(row, key) || seen.has(key) || lives.has(row.life)) return 'unknown';
      if (key === actor ? row !== self : row.life === self.life) return 'unknown';
      seen.add(key);
      lives.add(row.life);
      if (player.test(row.template)) {
        if (!child || seen.has(row.parent) || !livePlayer(row, key)) return 'unknown';
        return attached(index, child, row, id, actor);
      }
      // Personal inventory slots must terminate immediately at a live player.
      if (child && (child.template === inventory || child.template === appearance ||
                    special.test(child.template))) return 'unknown';
      if (!networkId(row.parent)) return 'unknown';
      child = row;
      key = row.parent;
    }
  } catch {
    // An unreadable or invalid index cannot support a containment assertion.
  }
  return 'unknown';
}
