// E819 passive view for P09-68. No I/O, time source, command or character lookup.
const cache = Object.freeze({Imperial: 0xeb8dab25, Rebel: 0x5ff84267})
const playerTemplate = 'object/player/shared_player.iff'
function requireFrame(ok) {
  if (!ok) throw new Error('Unverified Cache observation')
}

// E819 expertise756.mjs:231-262 layout, with the unsigned counter at 9.
// Deltas may contain unrelated variable-length siblings before or after it.
function played(r, delta) {
  const count = r.u16(), seen = new Set()
  requireFrame(delta ? count > 0 && count <= 20 : count === 20)
  let value
  for (let i = 0; i < count; ++i) {
    const field = delta ? r.u16() : i
    requireFrame(field < 20 && !seen.has(field))
    seen.add(field)
    switch (field) {
      case 0: r.float(); break
      case 1: r.text(); r.u32(); r.text(); break
      case 2: r.take(2 * r.u32()); break
      case 5: case 6: {
        const size = r.int()
        requireFrame(size >= 0 && size <= Math.floor((r.packet.length - r.pos) / 4))
        r.take(4 * size)
        break
      }
      case 7: case 11: r.text(); break
      case 9: value = r.u32(); break
      case 14: r.take(8); break
      case 16: case 17: {
        const bytes = r.int(), bits = r.int()
        requireFrame(bits >= 0 && bytes === Math.ceil(bits / 8))
        r.take(bytes)
        break
      }
      case 18: case 19: requireFrame(r.byte() <= 1); break
      default: r.take(4)
    }
  }
  requireFrame(r.pos === r.packet.length)
  return value
}

function progress(log, key) {
  const q = log.quest(key, 3)
  requireFrame(typeof q.present === 'boolean')
  const out = {present: q.present, active: q.active, completed: q.completed,
    task3_active: q.task_active, task3_completed: q.task_completed,
    active_mask: null, done_mask: null, terminals_completed: null}
  // journal464 marks all tasks completed for a completed quest. Never turn
  // that shortcut into a terminal count or evidence of an active task.
  if (!q.active) return out
  let active = 0, done = 0, count = 0
  for (let i = 0; i < 16; ++i) {
    const t = log.quest(key, i)
    requireFrame(t.active && typeof t.task_active === 'boolean' &&
      typeof t.task_completed === 'boolean' && !(t.task_active && t.task_completed))
    if (t.task_active) active |= 1 << i
    if (t.task_completed) {
      done |= 1 << i
      if (i >= 8 && i <= 12) ++count
    }
  }
  return {...out, active_mask: active, done_mask: done,
    terminals_completed: q.task_active ? count : null}
}

export function cache825({actor, reader, journal464, route}) {
  requireFrame(typeof route === 'string' && Object.hasOwn(cache, route))
  const log = journal464({actor, reader, scope: 'P09-68'})
  const {Reader, opcode} = reader
  const key = cache[route], other = route === 'Imperial' ? cache.Rebel : cache.Imperial
  const base = opcode('BaselinesMessage'), delta = opcode('DeltasMessage')
  const template = opcode(playerTemplate), players = new Map()
  let owner, issue, sample, anchor, phase = 'waiting'

  // Mirror only PLAY lifetime and parent association. journal464 independently
  // gates actor, scene, EndBaselines, PLAY8 and complete replacement revisions.
  function clock(packet, e) {
    if (e?.type === 'object' && e.id !== actor &&
        (players.has(e.id) || e.template === playerTemplate || e.template === template)) {
      requireFrame(e.id !== owner && players.size < 512)
      players.set(e.id, {invalid: players.has(e.id) || e.present !== true})
    } else if (e?.type === 'parent' && players.has(e.id)) {
      const p = players.get(e.id)
      if (e.parent === actor) {
        requireFrame(!p.invalid && (!owner || owner === e.id) && (!p.parent || p.parent === actor))
        owner = e.id
      } else requireFrame(e.id !== owner)
      p.parent = e.parent
    }
    if (!Buffer.isBuffer(packet) || packet.length < 6) return false
    const op = packet.readUInt32LE(2)
    if (op !== base && op !== delta) return false
    requireFrame(packet.length >= 14)
    const id = String(packet.readBigInt64LE(6)), p = players.get(id)
    if (!p || p.invalid || (p.parent && p.parent !== actor)) return false
    try {
      requireFrame(packet.length >= 19)
      const view = packet[18]
      if (view !== 3 && view !== 8) return false
      requireFrame(packet.length >= 25 && packet.readUInt16LE(0) === 5 &&
        packet.toString('latin1', 14, 18) === 'YALP' &&
        packet.readUInt32LE(19) === packet.length - 23)
      if (view === 8) {
        requireFrame((op === base) === !p.mapSeen)
        p.mapSeen = true
        return false
      }
      requireFrame((op === base) === (p.seconds === undefined))
      const value = played(new Reader(packet.subarray(23)), op === delta)
      if (value === undefined || value === p.seconds) return false
      if (op === delta) requireFrame(value === p.seconds + 30)
      p.seconds = value
      return id === owner && op === delta
    } catch {
      p.invalid = true
      requireFrame(id !== owner)
      return false
    }
  }

  function stop(reason = 'stopped') {
    issue ??= reason
    sample = undefined
    players.clear()
    log.stop()
  }
  function receive(packet, event) {
    if (issue) return
    try {
      log.receive(packet, event)
      const journal = log.read()
      if (journal.status === 'invalid' || journal.status === 'stopped') return stop(journal.status)
      const tick = clock(packet, event)
      if (journal.status !== 'current') {
        requireFrame(!sample)
        return
      }
      const p = players.get(owner)
      requireFrame(p?.mapSeen && !p.invalid && p.parent === actor)
      const q = progress(log, key)
      const single = log.quest(other).present === false
      const launch = single && q.active_mask === 0x1f08 && q.done_mask === 7
      const first = single && q.active_mask === 0x1e08 && q.done_mask === 0x107
      if (phase === 'waiting') {
        if (launch) phase = 'launched'
        else if (q.task3_active && q.terminals_completed > 0) phase = 'unanchored'
      } else if (phase === 'launched') {
        if (first) phase = 'awaiting-tick'
        else if (!launch) phase = 'changed'
      } else if (phase === 'awaiting-tick' || phase === 'tracking') {
        if (!first) phase = 'changed'
        else if (phase === 'awaiting-tick' && tick) {
          anchor = p.seconds
          phase = 'tracking'
        }
      }
      const elapsed = phase === 'tracking' ? p.seconds - anchor : null
      sample = {status: 'current', route, revision: journal.revision, ...q,
        played_seconds: p.seconds ?? null, phase, elapsed_seconds: elapsed,
        past_900: elapsed === null ? null : elapsed > 900}
    } catch {
      stop('invalid')
    }
  }
  function read() {
    return sample ? {...sample} : {status: issue ?? 'loading', route, revision: null,
      present: null, active: null, completed: null, task3_active: null,
      task3_completed: null, active_mask: null, done_mask: null, terminals_completed: null,
      played_seconds: null, phase: null, elapsed_seconds: null, past_900: null}
  }
  return Object.freeze({receive, read, stop: () => stop()})
}
