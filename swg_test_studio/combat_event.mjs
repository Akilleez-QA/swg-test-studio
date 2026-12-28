// Incoming game messages only. The caller binds the recipient to a connection
// and isolates one phase of one attempt. No clocks, commands or transport.
const CONTROLLER = 0x80ce5e46; // login.js opcode('ObjControllerMessage')
const PVP = 0x08a1c126;        // opcode('UpdatePvpStatusMessage')
const COMBAT = 204;
const REMOVE = 279;

function check(condition) {
  if (!condition) throw new Error('invalid combat event');
}

function id(value) {
  return typeof value === 'string' && /^[1-9][0-9]{0,18}$/.test(value)
    && BigInt(value) <= 0x7fffffffffffffffn;
}

function readId(packet, offset, optional = false) {
  const value = packet.readBigInt64LE(offset);
  if (optional && value === 0n) return null;
  check(value > 0n);
  return String(value);
}

function pvp(packet, actor) {
  check(packet.length === 22 && packet.readUInt16LE(0) === 4);
  const status = packet.readUInt32LE(6);
  check(status <= 0x1ff); // PvpData.h defines bits 0 through 8.
  // ServerObject.cpp assigns negative NetworkIds to static buildout objects.
  // PvpUpdateObserver broadcasts status for every nearby tangible object.
  // Keep those non-players out of eligibility. A player must still have a
  // canonical positive ID, and zero is never a valid status subject.
  const subject = packet.readBigInt64LE(14);
  if (subject < 0n && !(status & 16)) return { kind: 'buildout' };
  return { kind: 'pvp', actor, target: readId(packet, 14), status,
    faction: packet.readUInt32LE(10), isPlayer: Boolean(status & 16),
    youCanAttack: Boolean(status & 1), canAttackYou: Boolean(status & 2) };
}

function command(packet, actor, owner, parseWorld) {
  check(packet.length === 42 && packet.readUInt32LE(6) === 0x0b);
  const sequence = packet.readUInt32LE(26), wait = packet.readFloatLE(30);
  const result = packet.readInt32LE(34), detail = packet.readInt32LE(38);
  check(sequence > 0 && Number.isFinite(wait) && wait >= 0 && result >= 0 && result <= 8);
  if (actor !== owner) return null;
  // The pinned parser labels every 279 'say' and tolerates missing detail.
  // Enforce the complete native record even when supplied with that parser.
  if (parseWorld !== undefined) {
    let receipt;
    try {
      receipt = parseWorld(packet, { id: actor });
    } catch {
      check(false);
    }
    check(receipt?.type === 'result' && receipt.sequence === sequence &&
      receipt.result === result && (receipt.wait ?? 0) === wait &&
      (receipt.detail ?? 0) === detail);
  }
  return { kind: 'command', actor, sequence, result, wait, detail };
}

function posture(value) {
  return Number.isInteger(value) && value >= -1 && value <= 14;
}

function action(packet, actor, owner) {
  check(packet.length >= 56 && packet.readUInt32LE(6) === 0x1b);
  const attacker = readId(packet, 30), weapon = readId(packet, 38, true);
  const attackerPosture = packet.readInt8(46), location = packet[53];
  check(owner === attacker && posture(attackerPosture) && location <= 1);
  // Optional Vector and NetworkId precede the defender vector, even when
  // location-targeted results are ineligible for a paired ground observation.
  const first = location ? 76 : 56;
  check(packet.length >= first);
  if (location) {
    for (const offset of [54, 58, 62]) check(Number.isFinite(packet.readFloatLE(offset)));
    readId(packet, 66, true);
  }
  const count = packet.readUInt16LE(first - 2);
  check(packet.length === first + 14 * count);
  let relevant = actor === attacker;
  let defender, defenderPosture, defense;
  for (let start = first; start < packet.length; start += 14) {
    defender = readId(packet, start);
    defenderPosture = packet.readInt8(start + 8);
    defense = packet[start + 9];
    check(posture(defenderPosture) && defense <= 9);
    if (defender === actor) relevant = true;
  }
  if (!relevant) return null;
  // Invalidate this window rather than silently losing an additional action.
  if (location || count !== 1 || attacker === defender) {
    return { kind: 'unsupported', actor };
  }
  return { kind: 'combat', actor, attacker, defender, weapon,
    actionId: packet.readUInt32LE(26), actionCrc: packet.readUInt32LE(49),
    defense, damage: packet.readUInt16LE(first + 12), hitLocation: packet[first + 11],
    attackerPosture, defenderPosture };
}

export function combatEvent(packet, actor, parseWorld) {
  check(Buffer.isBuffer(packet) && packet.length >= 6 && id(actor));
  const opcode = packet.readUInt32LE(2);
  if (opcode === PVP) return pvp(packet, actor);
  if (opcode !== CONTROLLER) return null;
  check(packet.length >= 14);
  const code = packet.readUInt32LE(10);
  if (code !== REMOVE && code !== COMBAT) return null;
  check(packet.length >= 26 && packet.readUInt16LE(0) === 5 && packet.readFloatLE(22) === 0);
  const owner = readId(packet, 14);
  return code === REMOVE ? command(packet, actor, owner, parseWorld) : action(packet, actor, owner);
}

// Require two independent recipient views. These are evidence predicates,
// never duel authorization, timing proof or confirmation of applied damage.
function paired(events, actor, partner) {
  if (!id(actor) || !id(partner) || actor === partner ||
      !Array.isArray(events) || events.length !== 2) return false;
  const [a, b] = events;
  return (a?.actor === actor && b?.actor === partner) ||
    (a?.actor === partner && b?.actor === actor);
}

function uint(value, max) {
  return Number.isInteger(value) && value >= 0 && value <= max;
}

export function duelEligibility(events, actor, partner) {
  if (!paired(events, actor, partner)) return 'incomplete';
  for (const e of events) {
    if (e.kind !== 'pvp' || e.target !== (e.actor === actor ? partner : actor) ||
        !uint(e.status, 0x1ff) || !uint(e.faction, 0xffffffff) ||
        !(e.status & 16) || e.isPlayer !== true ||
        e.youCanAttack !== Boolean(e.status & 1) || e.canAttackYou !== Boolean(e.status & 2)) {
      return 'incomplete';
    }
  }
  if (events.every(e => (e.status & 3) === 3)) return 'mutual';
  if (events.every(e => (e.status & 3) === 0)) return 'clear';
  return 'incomplete';
}

export function pairedHit(events, attacker, defender, weapon, actionCrc) {
  if (!paired(events, attacker, defender) || !id(weapon) ||
      weapon === attacker || weapon === defender || !uint(actionCrc, 0xffffffff) || !actionCrc) return false;
  const [a, b] = events;
  return events.every(e => e.kind === 'combat' && e.attacker === attacker &&
    e.defender === defender && e.weapon === weapon && e.actionCrc === actionCrc &&
    e.defense === 1 && uint(e.damage, 65535) && e.damage > 0 &&
    uint(e.actionId, 0xffffffff) && uint(e.hitLocation, 255) &&
    uint(e.attackerPosture, 12) && uint(e.defenderPosture, 12)) &&
    a.actionId === b.actionId && a.damage === b.damage && a.hitLocation === b.hitLocation &&
    a.attackerPosture === b.attackerPosture && a.defenderPosture === b.defenderPosture;
}
