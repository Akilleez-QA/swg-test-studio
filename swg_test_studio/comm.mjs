// Receive-only. One reassembled GameNetworkMessage, not a UDP datagram.
// The caller privately scopes the stream to the intended actor, holocron
// and activation. The returned data is for immediate in-process comparison.
const COMM_PLAYER_MESSAGE = 0x594ad258; // Crc::calculate("CommPlayerMessage")
const MAX_MESSAGE = 128 * 1024; // pinned lib/udp.js
const TABLE = Buffer.from('saga_system', 'ascii');
const KEY = Buffer.from('holocron_string_message', 'ascii');

function requireValid(condition) {
  if (!condition) throw new Error('Invalid or unsupported CommPlayerMessage');
}

// Archive.h, NetworkIdArchive.cpp, UnicodeArchive.cpp. The outer wide
// string holds arbitrary packed bytes, so only decode participant text.
function reader(bytes) {
  let offset = 0;
  function take(length) {
    requireValid(length <= bytes.length - offset);
    const start = offset;
    offset += length;
    return start;
  }
  function block(size) {
    const start = take(size);
    return bytes.subarray(start, start + size);
  }
  const byte = () => bytes[take(1)];
  const u16 = () => bytes.readUInt16LE(take(2));
  const u32 = () => bytes.readUInt32LE(take(4));
  const id = () => bytes.readBigInt64LE(take(8));
  function narrow() {
    let size = u16();
    if (size === 0xffff) {
      size = u32();
      requireValid(size >= 0xffff);
    }
    const value = block(size);
    requireValid(!value.includes(0));
    return value;
  }
  const wideBytes = () => block(2 * u32());
  function wideText() {
    const text = wideBytes().toString('utf16le');
    requireValid(text.isWellFormed() && !text.includes('\0'));
    return text;
  }
  return { byte, u16, u32, id, narrow, wideBytes, wideText,
    finish: () => requireValid(offset === bytes.length) };
}

// A participant is a NetworkId, StringId (table, index, key), then a
// Unicode literal. ScriptMethodsChat chooses at most one name source.
function participant(r) {
  const id = r.id();
  const table = r.narrow();
  const index = r.u32();
  const key = r.narrow();
  const text = r.wideText();
  const named = table.length !== 0 || index !== 0 || key.length !== 0;
  if (named) {
    // StringId::isValid, plus no second name representation.
    requireValid(table.length > 0 && (index !== 0 || key.length > 0) && text.length === 0);
  }
  return { id, text };
}

function authoredText(bytes, holocron, recipient) {
  const r = reader(bytes);
  const padding = r.u16();
  // OutOfBandPackager::pack, OT_prosePackage at position -1, exactly once.
  requireValid(padding <= 1 && r.byte() === 1 && r.u32() === 0xffffffff);
  requireValid(r.narrow().equals(TABLE) && r.u32() === 0 && r.narrow().equals(KEY));

  // pgc_quests passes the same player as actor and target. prose.setTO
  // sets the "other" literal. Neither player metadata nor IDs are returned.
  const actor = participant(r);
  const target = participant(r);
  const other = participant(r);
  requireValid(actor.id > 0n && actor.id === target.id && actor.id !== holocron);
  if (recipient !== undefined) requireValid(actor.id.toString() === recipient);
  requireValid(other.id === 0n && other.text.length > 0);
  // Unused integer, float and complex-grammar flag from prose.getPackage.
  requireValid(r.u32() === 0 && r.u32() === 0 && r.byte() === 0);
  if (padding) requireValid(r.byte() === 0);
  r.finish();
  return other.text;
}

export function decodeComm(packet, scope) {
  requireValid(Buffer.isBuffer(packet) && packet.length >= 6 && packet.length <= MAX_MESSAGE);
  const r = reader(packet);
  const members = r.u16();
  if (r.u32() !== COMM_PLAYER_MESSAGE) return null;
  // AutoByteStream members are the command and one nested pair value.
  const flag = r.byte();
  const holocron = r.id();
  requireValid(members === 2 && flag <= 1 && holocron > 0n);
  if (scope !== undefined) requireValid(holocron.toString() === scope.holocron &&
    typeof scope.recipient === 'string');
  const text = authoredText(r.wideBytes(), holocron, scope?.recipient);
  const appearance = r.u32();
  // The specific commPlayerQuest overload supplies no sound and 0.0f.
  requireValid(r.narrow().length === 0 && r.u32() === 0);
  r.finish();
  return { chronicles: flag === 1, appearance, text };
}
