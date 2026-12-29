// Private worker. Only typed checks and ordinary leave. No raw client events
// or exception text may enter the supervisor pipe.
import { actionClient, visibilityObserver } from './action_client.mjs'
import { ordinary } from './protocol_read.mjs'
import { interaction } from './gameplay.mjs'
import { createHash } from 'node:crypto'
import {install1596} from './sync1596.mjs'
import { readFileSync, renameSync } from 'node:fs'
import { registerHooks } from 'node:module'
import { createInterface } from 'node:readline'
import { pathToFileURL } from 'node:url'

const input = createInterface({ input: process.stdin, crlfDelay: Infinity })
const check = value => { if (!value) throw new Error('invalid parity observation') }
const mark = (event, data = {}) => {
  if (!process.stdout.destroyed) process.stdout.write(JSON.stringify({ event, ...data }) + '\n')
}
let started = false, ended = false, stopping = false, failed = false
let world, phase, expected, count, socket, challenge, pending, leaving = false
const used = new Set()
const phases = ['connecting', 'authorizing', 'selecting', 'loading', 'ready']
let step = 0, game, checking = false, allow
function authorizeExamine() {
  return new Promise(resolve => {
    const timer = setTimeout(() => { allow = undefined; resolve(false) }, 4000)
    allow = () => { clearTimeout(timer); allow = undefined; resolve(true) }
    mark('examine_gate')
  })
}

function leave() {
  stopping = true
  game?.stop()
  // A clock may be in flight during the ordinary logout countdown. Retire
  // its observation before changing World phase. Never disturb the peer.
  challenge = pending = undefined
  if (!ended && phase === 'ready' && !leaving) {
    leaving = true
    world.action({kind: 'leave'})
  }
}

function fail() {
  if (!failed) mark('failed')
  failed = true
  process.exitCode = 1
  leave()
  if (!world) finish('failure')
}

function finish(reason) {
  if (ended) return
  ended = true
  clearTimeout(watchdog)
  const clean = leaving && phase === 'leaving' && reason === 'loggedOut'
  mark(clean ? 'loggedOut' : 'disconnected')
  process.exitCode = clean && !failed ? 0 : 1
  input.close()
  process.stdin.destroy()
  // The library closes UDP asynchronously after its terminate callback.
}

// Observe only the existing clock exchange in this process. The source on
// disk, transport, packet contents, validation branches and cadence are unchanged.
function loadLibrary(root, hashes, gameplay) {
  const base = pathToFileURL(root + '/')
  const files = new Map()
  for (const [path, digest] of Object.entries(hashes)) {
    const url = new URL(path, base)
    const bytes = readFileSync(url)
    check(createHash('sha256').update(bytes).digest('hex') === digest)
    let source = bytes.toString('utf8')
    if (path === 'lib/game-peer.js') {
      const send = 'this.#clockSent = now;'
      const reply = 'this.#offset = packet.readUInt32BE(4) - (performance.now() + this.#clockSent) / 2;'
      check(source.split(send).length === 2 && source.split(reply).length === 2)
      source = source.replace(send, send + ' globalThis.studioSent(this.#socket, now);')
        .replace(reply, reply + ' globalThis.studioReply(this.#socket, this.#clockSent);')
    }
    if (path === 'lib/world.js') {
      source = install1596(source)
      const actorEvent = 'if (event.id === this.#actor.id) {'
      check(source.split(actorEvent).length === 2)
      source = source.replace(actorEvent, actorEvent +
        " if (event.type === 'object') globalThis.studioActor(event.present);")
    }
    if (gameplay && path === 'lib/world.js') {
      // The public World menu requires the graphical Scene. Use its same
      // bounded serializers and sequence allocator on this assetless peer.
      const receive = 'const event = wire.parseWorld(packet, this.#actor);'
      const ready = "this.#phaseChange('ready', this.#scene);"
      check(source.split(receive).length === 2 && source.split(ready).length === 2)
      source = source.replace(receive, receive + ' globalThis.studioGame.raw?.(packet); if (event) globalThis.studioGame.receive(event);')
        .replace(ready, ready + `
          globalThis.studioGame.bind({
            typed: encode => {
              const seq = ++this.#sequence;
              const packet = encode(seq);
              this.#peer.send(packet);
              return seq;
            },
            terminal: {
              use: id => this.#peer.send(wire.notifyMenu(id, 21)),
              answer: (id,index,values) => this.#peer.send(wire.pageResponse(id,index,values))
            },
            menu: (id, seq) => this.#peer.send(wire.menuRequest(this.#actor.id, id, seq)),
            examine: id => {
              const seq = ++this.#sequence;
              this.#peer.send(wire.attributeRequest(this.#actor.id, id, seq));
              return seq;
            }
          });`)
    }
    files.set(url.href, source)
  }
  registerHooks({load(url, context, next) {
    if (url.startsWith('node:')) return next(url, context)
    check(files.has(url))
    return {format: 'module', source: files.get(url), shortCircuit: true}
  }})
  return Promise.all([import(new URL('lib/exchange.js', base)), import(new URL('lib/world.js', base)),
    gameplay ? import(new URL('lib/entities.js', base)) : null,
    ['ordinary','terminal'].includes(gameplay) ? import(new URL('lib/login.js', base)) : null,
    gameplay === 'terminal' ? import(new URL('lib/sui.js', base)) : null])
}

// A destroyed or replaced actor invalidates the ready generation even if
// other objects remain visible and the transport is still alive.
globalThis.studioActor = present => {
  if (!stopping && (phase === 'ready' || (phase === 'loading' && !present))) queueMicrotask(fail)
}
globalThis.studioSent = (peer, now) => {
  if (!socket) socket = peer
  check(socket === peer)
  const tag = Math.floor(now) & 65535
  pending = challenge && !used.has(tag) ? now : undefined
  used.add(tag)
}
globalThis.studioReply = (peer, sent) => {
  if (stopping || !challenge || sent !== pending) return
  const remote = peer.remoteAddress()
  check(phase === 'ready' && count > 0 && socket === peer && performance.now() - sent < 60000)
  check(remote.address === '127.0.0.1' && remote.port === expected)
  mark('reply', {challenge, port: peer.address().port})
  challenge = pending = undefined
}

// A private random marker under this operation, never a supplied path.
// Both independent Node processes share only this one local decision.
function retire(token, sending) {
  check(typeof token === 'string' && /^[0-9a-f]{32}$/.test(token))
  const path = '../../' + token
  try {
    renameSync(path + '.pending', path + (sending ? '.spent' : '.revoked'))
    return true
  } catch (err) {
    if (err.code === 'ENOENT') return false
    throw err
  }
}

async function start({root, hashes, profile, task}) {
  const [{exchange}, {World}, entities, reader, sui] = await loadLibrary(root, hashes,
    task?.kind === 'ordinary' ? (task.terminal ? 'terminal' : 'ordinary') : !!task)
  if (task) {
    const create = task.kind === 'action' ? actionClient : interaction
    game = globalThis.studioGame = task.kind === 'ordinary'
      ? ordinary(task, profile.characterId, entities.EntityIndex, reader, sui)
      : create(task, profile.characterId, entities.EntityIndex, retire)
    if (task.kind === 'peer' && !game.authorized) {
      Object.assign(game, visibilityObserver(profile.characterId, task.partnerId))
    }
  }
  const target = {host: '127.0.0.1', port: 44453}
  const credentials = {username: profile.username}
  if (stopping) return finish('cancelled')
  const roster = await exchange(target, credentials)
  const matches = roster.galaxies.filter(row => row.name === 'swg' && row.status === 'Online')
  check(matches.length === 1 && roster.characters.length === 1)
  const [actor] = roster.characters
  check(actor.galaxyId === matches[0].id && String(actor.id) === profile.characterId)
  if (stopping) return finish('cancelled')
  const ticket = await exchange(target, credentials, {selection: actor})
  check(ticket.galaxy.name === 'swg' && ticket.galaxy.status === 'Online' &&
        ticket.galaxy.id === actor.galaxyId && ticket.character.galaxyId === actor.galaxyId &&
        String(ticket.character.id) === profile.characterId && [44463, 44464].includes(ticket.gamePort))
  if (stopping) return finish('cancelled')
  expected = ticket.gamePort
  world = new World(ticket, e => {
    if (e.type === 'state') {
      phase = e.phase
      if (phase === 'leaving' && leaving) return mark('leaving')
      const valid = phase === phases[step++] &&
        (!['loading', 'ready'].includes(phase) ||
          (e.scene === 'terrain/' + profile.scene + '.trn' && Array.isArray(e.position) &&
           e.position.length === 3 && e.position.every(Number.isFinite)))
      if (!valid) return fail()
      mark(phase)
      if (stopping) leave()
    } else if (e.type === 'objects' && phase === 'ready') {
      if (!Number.isSafeInteger(e.count) || e.count < 0 || (count && !e.count)) return fail()
      if (!count && e.count) mark('objects', {count: e.count})
      count = e.count
    }
  }, finish)
  world.start({host: target.host, gamePort: expected})
}

const watchdog = setTimeout(fail, 30 * 60 * 1000)
input.on('line', line => {
  try {
    if (!started) {
      started = true
      start(JSON.parse(line)).catch(fail)
    } else if (line === 'leave') leave()
    else if (game && !stopping && phase === 'ready' && !challenge && !checking &&
             ['available', 'replacement'].includes(line)) {
      if (line === 'replacement') game.replacement()
      mark('available', {ready:game.ready(), diagnostic:game.report?.()})
    } else if (game && !stopping && phase === 'ready' && !challenge && !checking && line === 'interact') {
      check(game.authorized)
      checking = true
      game.run(authorizeExamine).then(result => { if (!stopping) mark('interaction', result) }).catch(fail)
    } else if (game?.banner636 && checking && !stopping && phase==='ready' && line.startsWith('banner636 ')) {
      game.banner636(line.slice(10)).then(result=>{if(!stopping) mark('interaction',result)}).catch(fail)
    } else if (allow && !stopping && phase === 'ready' && line === 'examine738') {
      allow()
    } else if (game?.step && !stopping && phase === 'ready' && !challenge && line.startsWith('step ')) {
      mark('step', game.step(JSON.parse(line.slice(5))))
    } else if (game && !stopping && phase === 'ready' && line === 'verify') {
      mark('verified', {stable:game.valid()})
    } else {
      check(!stopping && phase === 'ready' && count > 0 && !challenge && /^[a-f0-9]{32}$/.test(line))
      challenge = line
    }
  } catch { fail() }
})
input.on('close', () => {
  if (!ended) {
    leave()
    if (!started) finish('cancelled')
  }
})
process.stdout.on('error', () => leave())
