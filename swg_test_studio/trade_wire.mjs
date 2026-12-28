// SecureTradeMessages and MessageQueueSecureTrade, client-tools 71012840.
// The caller owns connection/attempt binding, phase, approval and custody.
// No operation here opens a session, sends a packet or changes client state.
const MAX_ID = 0x7fff_ffff_ffff_ffffn;
const CM_SECURE_TRADE = 277;
const TO_SERVER = 0x23; // SEND | RELIABLE | DEST_AUTH_SERVER
const TO_CLIENT = 0x0b; // SEND | RELIABLE | DEST_AUTH_CLIENT

// lib/login.js opcode, applied only to the fixed message names below.
function opcode(name) {
  let crc = -1;
  for (const byte of Buffer.from(name, 'ascii')) {
    crc ^= byte << 24;
    for (let i = 0; i < 8; i++) crc = (crc << 1) ^ (crc < 0 ? 0x04c11db7 : 0);
  }
  return ~crc >>> 0;
}

const CONTROLLER = opcode('ObjControllerMessage');
const ADD = opcode('AddItemMessage');
const ACCEPT = opcode('AcceptTransactionMessage');
const VERIFY = opcode('VerifyTradeMessage');
const ABORT = opcode('AbortTradeMessage');

function canonicalId(id) {
  return typeof id === 'string' && /^[1-9][0-9]{0,18}$/.test(id) && BigInt(id) <= MAX_ID;
}

function message(members, code, size) {
  const packet = Buffer.alloc(size);
  packet.writeUInt16LE(members, 0);
  packet.writeUInt32LE(code, 2);
  return packet;
}

// The sequence is a local correlation value. SecureTrade does not serialize
// a command queue sequence or transaction ID. Join accepts the pending invite.
export function tradePacket(kind, actor, partner, item, sequence) {
  if (arguments.length !== 5 || !canonicalId(actor) || !canonicalId(partner) ||
      actor === partner || !Number.isInteger(sequence) || sequence < 0 || sequence > 0xffff_ffff ||
      (kind === 'offer' ? !canonicalId(item) || item === actor || item === partner : item != null)) {
    throw new TypeError('invalid trade action');
  }

  switch (kind) {
    case 'request':
    case 'join': {
      // The three packed controller payload fields do not add archive members.
      const packet = message(5, CONTROLLER, 46);
      packet.writeUInt32LE(TO_SERVER, 6);
      packet.writeUInt32LE(CM_SECURE_TRADE, 10);
      packet.writeBigInt64LE(BigInt(actor), 14);
      // Zero float at 22 and invalid initiator at 30 are intentional.
      packet.writeInt32LE(kind === 'request' ? 0 : 2, 26);
      if (kind === 'request') packet.writeBigInt64LE(BigInt(partner), 38);
      return packet;
    }
    case 'offer': {
      const packet = message(2, ADD, 14);
      packet.writeBigInt64LE(BigInt(item), 6);
      return packet;
    }
    case 'accept': return message(1, ACCEPT, 6);
    case 'verify': return message(1, VERIFY, 6);
    case 'abort': return message(1, ABORT, 6);
    default: throw new TypeError('invalid trade action');
  }
}

const inbound = new Map([
  [opcode('BeginTradeMessage'), ['begin', 'partner']],
  [ADD, ['offer', 'item']],
  [opcode('AddItemFailedMessage'), ['offerFailed', 'item']],
  [opcode('RemoveItemMessage'), ['remove', 'item']],
  [opcode('GiveMoneyMessage'), ['money']],
  [ACCEPT, ['accept']],
  [opcode('UnAcceptTransactionMessage'), ['unaccept']],
  [opcode('BeginVerificationMessage'), ['verification']],
  [VERIFY, ['verify']],
  [opcode('DenyTradeMessage'), ['deny']],
  [opcode('TradeCompleteMessage'), ['complete']],
  [ABORT, ['abort']],
]);

function check(valid) {
  if (!valid) throw new Error('invalid trade event');
}

function readId(packet, offset) {
  const id = packet.readBigInt64LE(offset);
  check(id > 0n);
  return id.toString();
}

function invitation(packet, members) {
  check(packet.length >= 14);
  if (packet.readUInt32LE(10) !== CM_SECURE_TRADE) return null;
  check(members === 5 && packet.length === 46 && packet.readUInt32LE(6) === TO_CLIENT &&
        packet.readUInt32LE(22) === 0);
  const actor = readId(packet, 14);
  const mode = packet.readInt32LE(26);
  const initiator = readId(packet, 30);
  const recipient = readId(packet, 38);
  check(initiator !== recipient);
  if (mode === 1) {
    check(actor === recipient);
    return {kind: 'requested', actor, partner: initiator};
  }
  // Only denial responses go to the initiator. Request, join and the internal
  // reversed request are not valid incoming server notifications.
  check(actor === initiator && (mode === 3 || mode === 4 || mode === 5));
  const kind = mode === 3 ? 'denied' : mode === 4 ? 'busy' : 'unreachable';
  return {kind, actor, partner: recipient};
}

// Takes one reassembled inbound message. Some bidirectional messages have
// identical bytes. The receiving connection must establish their direction.
export function tradeEvent(packet) {
  check(Buffer.isBuffer(packet) && packet.length >= 6);
  const members = packet.readUInt16LE(0);
  const code = packet.readUInt32LE(2);
  if (code === CONTROLLER) return invitation(packet, members);
  const definition = inbound.get(code);
  if (!definition) return null;

  const [kind, field] = definition;
  if (field) {
    check(members === 2 && packet.length === 14);
    return {kind, [field]: readId(packet, 6)};
  }
  if (kind === 'money') {
    // Any money signal disqualifies the exchange, even zero. No amount exposed.
    check(members === 2 && packet.length === 10 && packet.readInt32LE(6) >= 0);
    return {kind};
  }
  check(members === 1 && packet.length === 6);
  return {kind};
}
