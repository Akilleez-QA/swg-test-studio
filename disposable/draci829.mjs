// Receive-only, one P09-68 actor and branch. No transport, clock or file access.
// Commands are observed by the host. They cannot be issued by this module.
const branches = {
  Imperial: {path:'quest/legacy_button_darklighter', cache:0xeb8dab25, prior:[0xd0151a4d,0x4f26bc33]},
  Rebel: {path:'quest/legacy_button_reb_darklighter', cache:0x5ff84267, prior:[0xeeb03749,0xfb535571]}
}
const valid = id => typeof id === 'string' && /^[1-9][0-9]{0,18}$/.test(id) && BigInt(id) < 2n**63n
function need(ok) { if (!ok) throw Error('Unverified directed reply') }

// chat._chat puts a single OT_prosePackage at -1. Its actor and target
// have IDs only. Compare canonical bytes, never decode rendered player text.
function guardProse(bytes, Reader, source, actor) {
  const p = new Reader(bytes)
  const padding = p.u16()
  need(padding <= 1 && p.byte() === 1 && p.int() === -1)
  function literal(s) {
    need(p.u16() === s.length && p.take(s.length).equals(Buffer.from(s,'ascii')))
  }
  literal('conversation/legacy_darklighter_guard')
  need(p.u32() === 0)
  literal('s_20')
  for (const id of [source, actor, '0']) {
    need(p.id() === id && p.u16() === 0 && p.u32() === 0 && p.u16() === 0 && p.u32() === 0)
  }
  need(p.u32() === 0 && p.u32() === 0 && p.byte() === 0)
  if (padding) need(p.byte() === 0)
  need(p.pos === bytes.length)
}

// Match a real directed spatial-chat controller packet, never CM221–224,
// a display string, the client chat projection or a different recipient.
function match(packet, Reader, controller, actor, draci) {
  if (!packet) return false
  need(Buffer.isBuffer(packet) && packet.length >= 6)
  if (packet.readUInt32LE(2) !== controller) return false
  const r = new Reader(packet)
  const fields = r.u16()
  r.u32()
  const envelope = r.u32()
  if (r.u32() !== 244 || r.id() !== actor) return false
  const value = r.u32()
  if (r.id() !== draci || r.id() !== actor) return false
  need(fields === 5 && envelope === 11 && value === 0 && r.u32() === 0)
  const flags = r.u32()
  need(flags === 8 || flags === 9) // F_targetOnly, optional F_isPrivate
  r.take(6) // volume, chat type, mood
  need(r.byte() === 0)
  guardProse(r.take(2 * r.u32()), Reader, draci, actor)
  r.take(2 * r.u32()) // discard source label
  need(r.pos === packet.length)
  return true
}

export function draci829({actor, route, reader, index, cache825, journal464}) {
  need(valid(actor) && typeof route === 'string' && Object.hasOwn(branches, route))
  const selected = branches[route]
  const other = branches[route === 'Imperial' ? 'Rebel' : 'Imperial']
  const controller = reader.opcode('ObjControllerMessage')
  let log
  const view = cache825({actor, route, reader, journal464(options) {
    need(!log && options.actor === actor && options.scope === 'P09-68')
    log = journal464(options)
    return log
  }})
  let state = 'observing', credit, draci, actorLife, speakerLife, initialRevision
  function live(id) {
    const o = index.get(id)
    need(o?.id === id && o.present === true && o.ready === true && o.visible !== false &&
      Number.isSafeInteger(o.life) && o.life > 0)
    return o.life
  }
  function current() {
    const c = view.read()
    need(c.status === 'current' && c.route === route && Number.isInteger(c.revision) &&
      c.revision === log.read().revision && live(actor) === actorLife &&
      log.quest(other.cache).present === false && other.prior.every(k => log.quest(k).present === false))
    const earned = selected.prior.filter(k => log.quest(k).present === true)
    need(earned.length === 1 && log.quest(earned[0]).completed === true)
    credit ??= earned[0]
    need(credit === earned[0] && log.quest(selected.cache).present === c.present)
    return c
  }
  function progressed(c) {
    need(c.active === true && c.task3_active === true && c.terminals_completed === 1 &&
      c.active_mask === 0x1e08 && c.done_mask === 0x107 && c.phase === 'tracking' && c.past_900 === true)
  }
  function invalidate() { state = 'unknown'; view.stop() }
  function abandonObserved(e) {
    try {
      need(state === 'observing' && e.actor === actor && e.quest === selected.path &&
        valid(e.draci) && e.draci !== actor)
      actorLife = live(actor)
      const c = current()
      progressed(c)
      need(e.revision === c.revision)
      initialRevision = c.revision
      draci = e.draci // trusted launch speaker, never a display name or a guessed spawn
      state = 'awaiting-removal'
    } catch { invalidate() }
  }
  function converseObserved(e) {
    try {
      need(state === 'removed' && e.actor === actor && e.target === draci)
      const c = current()
      need(e.revision === c.revision && c.present === false)
      speakerLife = live(draci)
      state = 'awaiting-reply'
    } catch { invalidate() }
  }
  function receive(packet, event) {
    if (state === 'stopped' || state === 'unknown') return
    try {
      view.receive(packet, event)
      const status = view.read().status
      need(status === 'current' || status === 'loading')
      if (state === 'observing') return
      const c = current()
      if (state === 'awaiting-removal' && c.present) {
        progressed(c)
      } else {
        need(c.revision > initialRevision && c.present === false)
        if (state === 'awaiting-removal') state = 'removed'
      }
      if (speakerLife !== undefined) need(live(draci) === speakerLife)
      if (match(packet, reader.Reader, controller, actor, draci)) {
        need(state === 'awaiting-reply')
        state = 'observed'
      }
    } catch { invalidate() }
  }
  function read() {
    return {route, state, response:state === 'observed' ? 's_20' : null}
  }
  function stop() { state = 'stopped'; view.stop() }
  return Object.freeze({receive, read, stop, cache:() => view.read(), abandonObserved, converseObserved})
}
