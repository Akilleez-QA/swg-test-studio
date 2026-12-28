// Only for a separately authorized 2011 Lovely Bouquet with verified custody.
// These IDs alone cannot establish ownership, template, slot clearance or consent.
const controller = 0x80ce5e46          // opcode('ObjControllerMessage')
const transferWeapon = 0x335676c7     // normalized transferItemWeapon
const transferMisc = 0x82f75977       // normalized transferItemMisc

function validId(id) {
  return typeof id === 'string' && /^[1-9][0-9]{0,18}$/.test(id) &&
    BigInt(id) <= 0x7fffffffffffffffn
}

function validSequence(value) {
  return Number.isInteger(value) && value >= 1 && value <= 0xffffffff
}

const bouquet = 'object/tangible/holiday/love_day/rewards_11/shared_love_day_prop_2011_flowers.iff'

// Inputs come from verified W7 custody() and handState() in one generation.
// This compatibility gate does not grant permission to send a command.
export function equipPreflight(kind, template, arrangement, custody, hand) {
  if (template !== bouquet) return 'blocked'
  if (kind === 'equip' && arrangement === 4 && custody === 'held') {
    if (hand === 'occupied') return 'occupied'
    if (hand === 'empty') return 'compatible'
  }
  if (kind === 'restore' && arrangement === -1 && custody === 'equipped' && hand === 'target') {
    return 'compatible'
  }
  return 'blocked'
}

export function equipPacket(kind, actor, item, inventory, arrangement, sequence) {
  const equip = kind === 'equip'
  if (arguments.length !== 6 || (!equip && kind !== 'restore') ||
      !validId(actor) || !validId(item) || !validId(inventory) ||
      actor === item || actor === inventory || item === inventory ||
      arrangement !== (equip ? 4 : -1) || !validSequence(sequence)) {
    throw new TypeError('invalid equipment request')
  }

  // ContainerInterface.cpp:314 uses a leading space and three %f coordinates.
  const destination = equip ? actor : inventory
  const params = ' ' + destination + ' ' + arrangement + ' 0.000000 0.000000 0.000000'
  const packet = Buffer.alloc(46 + 2 * params.length)

  // world-messages.js command(): only the outer controller counts as 5.
  packet.writeUInt16LE(5, 0)
  packet.writeUInt32LE(controller, 2)
  packet.writeUInt32LE(0x23, 6)
  packet.writeUInt32LE(278, 10)
  packet.writeBigInt64LE(BigInt(actor), 14)
  packet.writeFloatLE(0, 22)
  packet.writeUInt32LE(sequence, 26)
  packet.writeUInt32LE(equip ? transferWeapon : transferMisc, 30)
  packet.writeBigInt64LE(BigInt(item), 34)
  packet.writeUInt32LE(params.length, 42)
  packet.write(params, 46, 'utf16le')
  return packet
}

// Classify one already-settled operation. The supervisor correlates the session,
// unique pending sequence, item life and fresh, complete custody snapshots.
// An unchanged item is different from a command rejection. Neither proves cleanup.
export function equipOutcome(kind, actor, sequence, receipt, before, after) {
  if ((kind !== 'equip' && kind !== 'restore') || !validId(actor) ||
      !validSequence(sequence) || !receipt || typeof receipt !== 'object' ||
      Reflect.ownKeys(receipt).length !== 6 ||
      !['kind', 'actor', 'sequence', 'wait', 'result', 'detail'].every(key =>
        Object.getOwnPropertyDescriptor(receipt, key)?.value !== undefined) ||
      receipt.kind !== 'command' ||
      receipt.actor !== actor || receipt.sequence !== sequence ||
      !Number.isFinite(receipt.wait) || receipt.wait < 0 ||
      !Number.isInteger(receipt.detail) || receipt.detail < -0x80000000 || receipt.detail > 0x7fffffff ||
      !Number.isInteger(receipt.result) || receipt.result < 0 || receipt.result > 8) {
    return 'unknown'
  }
  const source = kind === 'equip' ? 'held' : 'equipped'
  const destination = kind === 'equip' ? 'equipped' : 'held'
  if (before !== source || (after !== source && after !== destination)) return 'unknown'
  if (after === destination) return receipt.result === 0 ? 'changed' : 'conflict'
  if (receipt.result === 0) return 'unchanged'
  return receipt.result === 8 ? 'cancelled' : 'rejected'
}
