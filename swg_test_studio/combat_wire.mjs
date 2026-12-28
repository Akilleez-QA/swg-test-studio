// One ObjControllerMessage / CM_commandQueueEnqueue. No transport or timers.
// The supervisor binds ground roles, fresh consent, sequence, duel state,
// loadout and safety evidence. Encoding alone never authorizes an action.
const controller = 0x80ce5e46;
const duel = 0x468b3802;
const endDuel = 0x34c0add2;
const meleeHit = 0xcb8b47ef;
const normalPriority = 0x40000000;

function character(id) {
  return typeof id === 'string' && /^[1-9][0-9]{0,18}$/.test(id) &&
    BigInt(id) <= 0x7fffffffffffffffn;
}

export function combatPacket(kind, actor, partner, sequence) {
  if (arguments.length !== 4 || !character(actor) || !character(partner) ||
      actor === partner || !Number.isInteger(sequence) ||
      sequence < 1 || sequence >= normalPriority) {
    throw new Error('invalid combat packet');
  }

  let command;
  switch (kind) {
    case 'challenge':
    case 'accept': // Authenticated respondent targets the original challenger.
      command = duel;
      break;
    case 'end':
      command = endDuel;
      break;
    case 'attack':
      command = meleeHit;
      break;
    default:
      throw new Error('invalid combat packet');
  }

  const strike = command === meleeHit;
  const packet = Buffer.alloc(strike ? 48 : 46);
  packet.writeUInt16LE(5, 0); // Controller fields plus opcode, payload follows.
  packet.writeUInt32LE(controller, 2);
  packet.writeUInt32LE(0x23, 6); // SEND | RELIABLE | DEST_AUTH_SERVER
  packet.writeUInt32LE(278, 10);
  packet.writeBigInt64LE(BigInt(actor), 14);
  packet.writeFloatLE(0, 22);
  packet.writeUInt32LE(strike ? sequence | normalPriority : sequence, 26);
  packet.writeUInt32LE(command, 30);
  packet.writeBigInt64LE(BigInt(partner), 34);
  packet.writeUInt32LE(strike ? 1 : 0, 42); // UTF-16 code units.
  if (strike) packet.writeUInt16LE(0x0063, 46); // Fixed manual aim 'c'.
  return packet;
}
