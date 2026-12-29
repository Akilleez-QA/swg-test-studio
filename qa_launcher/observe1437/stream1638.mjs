// Pure adapter for provider1632. The trusted supervisor owns complete ordered
// coverage, current connection/index identity, expiry and proof authentication.
// Rows are original observations from that connection, never reconstructed.
import {isDeepStrictEqual as same} from 'node:util'

function need(ok, phase, expected, actual) {
  if (!ok) throw Object.assign(new Error('718-stream-' + phase), {phase, expected, actual})
}

export function reader1638(setup, {verified, opcode, combatEvent}) {
  const original = structuredClone(setup)
  const {grant, ids, prior_sha} = original
  const [actor,,,target] = ids
  let used = false
  return function authenticate(g, p, prior, sequence) {
    need(!used, 'consumed', false, used)
    used = true
    need(same(g, grant) && same(ids, p) && prior === prior_sha &&
      Number.isInteger(sequence) && sequence > 0x40000000 && sequence < 0x80000000,
      'binding', 'original grant, ids, setup and normal sequence', 'missing or crossed')
    // No requested sequence or expected values supplied to the evidence source.
    const w = verified()
    need(w?.complete === true && w.current === true && w.beforeArm === true &&
      same(w.setup, original), 'window', 'complete current pre-arm stream', 'unverified')
    const rows = w.rows
    need(Array.isArray(rows), 'rows', 'ordered records', null)
    let lives, command, ack, returned = false, settled = false
    for (const [i, row] of rows.entries()) {
      const refs = row?.lifetimes
      need(Array.isArray(refs) && refs.length === 5, 'entities', 5, refs?.length)
      const now = ids.map((id, j) => {
        const e = refs[j]
        need(e?.id === id && e.present === true && e.ready === true &&
          Number.isSafeInteger(e.life) && e.life > 0, 'entity-'+i+'-'+j, 'ready original id', 'missing or changed')
        if (lives) need(e.life === lives[j], 'life-'+i+'-'+j, lives[j], e.life)
        return e.life
      })
      lives ??= now
      const kind = row.kind
      const expected = ['prior','spend','send'][i] ?? (returned && ack ? 'settled' :
        returned ? 'ack' : ack ? 'returned' : 'returned or ack')
      need(!settled && (expected === 'returned or ack' ?
        kind === 'returned' || kind === 'ack' : kind === expected), 'order-'+i, expected, kind)
      if (kind === 'spend') {
        need(row.durable === true && row.action === 'rangedShot' && row.target === target &&
          row.sequence === sequence, 'spend', 'durable matching rangedShot', 'missing or crossed')
      } else if (kind === 'send') {
        const b = row.packet
        need(Buffer.isBuffer(b) && b.length === 48 && b.readUInt16LE() === 5 &&
          b.readUInt32LE(2) === opcode('ObjControllerMessage') && b.readUInt32LE(6) === 35 &&
          b.readUInt32LE(10) === 278 && b.readBigInt64LE(14) === BigInt(actor) &&
          b.readUInt32LE(22) === 0 && b.readUInt32LE(30) === opcode('rangedshot') &&
          b.readBigInt64LE(34) === BigInt(target) && b.readUInt32LE(42) === 1 &&
          b.readUInt16LE(46) === 99, 'send', 'owner CM278 rangedShot c to target', 'invalid')
        need(b.readUInt32LE(26) === sequence,'encoded',sequence,b.readUInt32LE(26))
        command = Buffer.from(b)
      } else if (kind === 'returned') {
        need(row.index === sequence - 0x40000000,'returned',sequence - 0x40000000,row.index)
        returned = true
      } else if (kind === 'ack') {
        const b = row.packet
        need(Buffer.isBuffer(b) && b.length === 42 && b.readUInt32LE(10) === 279,
          'ack', 'CM279', 'invalid')
        let event
        try { event = combatEvent(b,actor) } catch { /* malformed owner packet */ }
        need(event?.kind === 'command' && event.actor === actor, 'owner', 'owner CM279', 'invalid')
        need(event.sequence === sequence,'ack-sequence',sequence,event.sequence)
        need(event.result === 0,'ack-result',0,event.result)
        ack = Buffer.from(b)
      } else if (kind === 'settled') settled = true
    }
    need(settled,'coverage',6,rows.length)
    need(typeof w.evidence_sha === 'string' && /^[a-f0-9]{64}$/.test(w.evidence_sha) &&
      w.proof?.evidence_sha === w.evidence_sha, 'receipt', 'retained read.3 digest', 'missing or crossed')
    return {complete:true, sameLifetimes:true, beforeArm:true, spend:1,
      commands:[command], acks:[ack], proof:structuredClone(w.proof)}
  }
}
