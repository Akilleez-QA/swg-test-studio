// Private worker. Only typed checks and ordinary leave. No raw client events
// or exception text may enter the supervisor pipe.
import { actionClient, visibilityObserver } from './action_client.mjs'
import { flight166, extendFlight166 } from './flight166.mjs'
import { compare209 } from './compare209.mjs'
import { direct194 } from './direct194.mjs'
import { extendTravel } from './travel_wire.mjs'
import { travelClient } from './travel_client.mjs'
import { ordinary } from './protocol_read.mjs'
import { scoutPeer236 } from './scout_worker236.mjs'
import { extendArmor236 } from './armor236.mjs'
import { interaction } from './gameplay.mjs'
import { createHash } from 'node:crypto'
import {install1596} from '../../../../swg_test_studio/sync1596.mjs'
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
let scoutGate, scoutMode=false
function authorizeScout({action,step,item,previous,page,reply,piece,attempt,id,tester,slot,generation,build,expires,actorHash}) {
  return new Promise(resolve=>{
    if (scoutGate || stopping || ended || !checking || !scoutMode) return resolve(false)
    const timer=setTimeout(()=>{scoutGate=undefined;resolve(false)},9000)
    scoutGate=ok=>{clearTimeout(timer);scoutGate=undefined;resolve(ok)}
    mark('scout_gate',{action,step,item,previous,page,reply,piece,attempt,id,tester,slot,generation,build,expires,actorHash})
  })
}
function authorizeExamine() {
  return new Promise(resolve => {
    const timer = setTimeout(() => { allow = undefined; resolve(false) }, 4000)
    allow = () => { clearTimeout(timer); allow = undefined; resolve(true) }
    mark('examine_gate')
  })
}

let flightGo, pendingLeave=false
function authorizeFlight(){
  return new Promise(resolve=>{
    const timer=setTimeout(()=>{flightGo=undefined;resolve(false)},3000)
    flightGo=ok=>{clearTimeout(timer);flightGo=undefined;resolve(ok)}
    mark('flight_armed')
  })
}

function leave() {
  scoutGate?.(false)
  if(game?.activeFlight?.()){
    pendingLeave=true
    game.stop()
    return
  }
  flightGo?.(false)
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
  game?.disconnect?.()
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
    if (gameplay === 'scout236' && path === 'lib/world-messages.js') source=extendArmor236(source)
    if (gameplay === 'flight166' && path === 'lib/world-messages.js') source=extendFlight166(source)
    if (gameplay === 'travel' && path === 'lib/world-messages.js') source=extendTravel(source)
    if (gameplay === 'reserve' && path === 'lib/world-messages.js') {
      // Bind one fixed self-only command to the pinned serializer in memory.
      check(source.includes("function command(character, sequence, name, params = '', target = 0)"))
      source += "\nexport const studioReserve = (actor, seq) => command(actor, seq, 'chroniclergetreserve');\n"
    }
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
      if (gameplay === 'compare209') {
        source = source.replace(receive,receive + ' globalThis.studioGame.raw(packet); if(event) globalThis.studioGame.receive(event);')
          .replace(ready,ready + `
            let comparisonSequence=0;
            globalThis.studioGame.bind({
              stand:()=>this.#peer.send(wire.stand(this.#actor.id,++this.#sequence)),
              move:(pose,speed)=>{
                const stamp=this.#peer.stamp;
                if(!Number.isInteger(stamp))throw Error('No current peer clock');
                this.#peer.send(wire.movement(this.#actor.id,++comparisonSequence,stamp,pose,speed));
              }
            });`)
      } else if (gameplay === 'scout236') {
        source=source.replace(receive,receive+' globalThis.studioGame.raw(packet); if(event) globalThis.studioGame.receive(event);')
          .replace(ready,ready+`
            globalThis.studioGame.bind({armor:{
              name:this.#actor.name,
              equip:(item,piece)=>{const seq=++this.#sequence;this.#peer.send(wire.equip236(this.#actor.id,item,piece,seq));return seq},
              store:(item,bag)=>{const seq=++this.#sequence;this.#peer.send(wire.store236(this.#actor.id,item,bag,seq));return seq},
              attributes:item=>{const seq=++this.#sequence;this.#peer.send(wire.attributeRequest(this.#actor.id,item,seq));return seq},
              answer:(page,index,values)=>this.#peer.send(wire.pageResponse(page,index,values))
            }});`)
      } else if (gameplay === 'direct194') {
        // Receive only. World itself owns the normal actor ACK and logout.
        source = source.replace(receive,receive + ' globalThis.studioGame.raw(packet); if(event) globalThis.studioGame.receive(event);')
          .replace(ready,ready + ' globalThis.studioGame.bind();')
      } else if (gameplay === 'flight166') {
        source = source.replace(receive,receive + ' globalThis.studioGame.raw(packet); if(event) globalThis.studioGame.receive(event);')
          .replace(ready,ready + `
            globalThis.studioGame.bind({flight:{
              stand:()=>this.#peer.send(wire.stand(this.#actor.id,++this.#sequence)),
              menu:(id,seq)=>this.#peer.send(wire.menuRequest(this.#actor.id,id,seq)),
              launch:id=>this.#peer.send(wire.launch166(id)),
              land:id=>this.#peer.send(wire.land166(id)),
              ack:(id,seq)=>this.#peer.send(wire.teleportAck(id,seq))
            }});`)
      } else source = source.replace(receive, receive + ' globalThis.studioGame.raw?.(packet); if (event) globalThis.studioGame.receive(event);')
        .replace(ready, ready + `
          globalThis.studioGame.bind({
            typed: encode => {
              const seq = ++this.#sequence;
              const packet = encode(seq);
              this.#peer.send(packet);
              return seq;
            },
            travel: {
              menu:(id,seq,seed)=>this.#peer.send(wire.menuRequest(this.#actor.id,id,seq,seed?'ticket':false)),
              stand:()=>this.#peer.send(wire.stand(this.#actor.id,++this.#sequence)),
              points:p=>this.#peer.send(wire.studioPoints(this.#actor.id,p)),
              buy:p=>this.#peer.send(wire.studioTicket(this.#actor.id,++this.#sequence,p)),
              greet:id=>{
                this.#peer.send(wire.studioChief(this.#actor.id,id));
                this.#peer.send(wire.compose(this.#actor.id,++this.#sequence,{kind:'say',text:'allayloo ta nuv'}));
              },
              move:(seq,pose,speed)=>{
                const stamp=this.#peer.stamp;
                if (!Number.isInteger(stamp)) throw Error('clock');
                this.#peer.send(wire.movement(this.#actor.id,seq,stamp,pose,speed));
              }
            },
            reserve: {
              read: () => this.#peer.send(wire.studioReserve(this.#actor.id, ++this.#sequence)),
              cancel: id => this.#peer.send(wire.pageResponse(id,1,[]))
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
    ['ordinary','terminal','reserve','travel','flight166','direct194','compare209','scout236'].includes(gameplay) ? import(new URL('lib/login.js', base)) : null,
    ['terminal','reserve','scout236'].includes(gameplay) ? import(new URL('lib/sui.js', base)) : null])
}

// A destroyed or replaced actor invalidates the ready generation even if
// other objects remain visible and the transport is still alive.
globalThis.studioActor = present => {
  if (!stopping && !game?.boarding?.() && (phase === 'ready' || (phase === 'loading' && !present))) queueMicrotask(fail)
}
globalThis.studioSent = (peer, now) => {
  if (!socket) socket = peer
  check(socket === peer)
  const tag = Math.floor(now) & 65535
  pending = challenge && !game?.clockPending?.() && !used.has(tag) ? now : undefined
  used.add(tag)
}
globalThis.studioReply = (peer, sent) => {
  if (stopping || !challenge || sent !== pending) return
  if (game?.clockPending?.()) { pending = undefined; return }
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
  scoutMode=task?.kind==='ordinary' && task.mode==='scout236'
  const flight = task?.kind==='ordinary' && task.mode==='flight166'
  const direct = task?.kind==='ordinary' && task.mode==='direct194'
  const [{exchange}, {World}, entities, reader, sui] = await loadLibrary(root, hashes,
    scoutMode ? 'scout236' : direct && task.compare===true ? 'compare209' : direct ? 'direct194' : flight ? 'flight166' : task?.kind === 'travel' ? 'travel' : task?.kind === 'ordinary' ? (task.mode==='reserve' ? 'reserve' : task.terminal ? 'terminal' : 'ordinary') : !!task)
  if (task) {
    const create = task.kind === 'action' ? actionClient : interaction
    game = globalThis.studioGame = scoutMode
      ? scoutPeer236(task,profile.characterId,entities.EntityIndex,reader,sui)
      : flight
      ? flight166(task,profile.characterId,entities.EntityIndex,reader,{held:data=>mark('flight_held',data)})
      : direct
      ? (task.compare===true?compare209:direct194)(task,profile.characterId,entities.EntityIndex,reader)
      : task.kind === 'travel'
      ? travelClient(task,profile.characterId,entities.EntityIndex,reader)
      : task.kind === 'ordinary'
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
  let announcedObjects=false
  world = new World(ticket, e => {
    if (e.type === 'state') {
      const prior = phase
      phase = e.phase
      // A login hook may move this actor before the initial ready phase.
      // Emit exactly one initial loading/ready pair to the supervisor.
      if(game?.transit && ((step===phases.length && ['loading','ready'].includes(phase)) ||
          ((direct || flight) && prior==='loading' && phase==='loading'))) {
        if(!game.transit(prior,e)) return fail()
        if(phase==='loading') {
          count=0
          if(direct || flight) pending=undefined // retain the challenge for a fresh sample
        }
        if(stopping) leave()
        return
      }
      if (phase === 'leaving' && leaving) return mark('leaving')
      const valid = phase === phases[step++] &&
        (!['loading', 'ready'].includes(phase) ||
          ((direct ? game.acceptsScene(e.scene) :
            e.scene === 'terrain/' + profile.scene + '.trn' ||
            flight && profile.scene==='tatooine' && e.scene==='terrain/rori.trn') && Array.isArray(e.position) &&
           e.position.length === 3 && e.position.every(Number.isFinite)))
      if (!valid) return fail()
      mark(phase)
      if (stopping) leave()
    } else if (e.type === 'objects' && phase === 'ready') {
      if (!Number.isSafeInteger(e.count) || e.count < 0 || (count && !e.count && !game?.boarding?.())) return fail()
      if (!count && e.count && ((direct || flight) ? !announcedObjects : !game?.crossed?.())) {
        mark('objects', {count: e.count})
        announcedObjects=true
      }
      count = e.count
    }
  }, finish)
  world.start({host: target.host, gamePort: expected})
}

const watchdog = setTimeout(()=>{if(!game?.activeFlight?.())fail()}, 30 * 60 * 1000)
input.on('line', line => {
  try {
    if (!started) {
      started = true
      start(JSON.parse(line)).catch(fail)
    } else if(game?.attachComparison&&!stopping&&!checking&&phase==='ready'&&line.startsWith('comparison ')){
      game.attachComparison(JSON.parse(line.slice(11)))
    } else if(game?.sampleComparison && checking && !stopping && line.startsWith('sample209 ')){
      const sample=JSON.parse(line.slice(10))
      check(Array.isArray(sample)&&sample.length===4)
      game.sampleComparison(...sample)
    } else if(game?.initialFoot && !stopping && !checking && !challenge && line==='flight-foot'){
      game.initialFoot().then(result=>mark('flight_posture',result)).catch(fail)
    } else if(scoutMode && !stopping && checking && scoutGate && line==='scout-yes'){
      scoutGate(true)
    } else if(game?.bindFlight && !stopping && !checking && line.startsWith('flight-bind ')){
      game.bindFlight(JSON.parse(line.slice(12))).then(result=>mark('flight_bound',result)).catch(fail)
    } else if(game?.bindFlight && checking && !stopping && line.startsWith('flight-ground ')){
      if(game.activeFlight()&&!game.confirmGround(JSON.parse(line.slice(14))))mark('flight_conflict')
    } else if(game?.bindFlight && line==='flight-return'){
      game.stop()
      flightGo?.(false)
    } else if(game?.bindFlight && flightGo && !stopping && line==='flight-go'){
      flightGo(true)
    } else if (line === 'leave') leave()
    else if (game && !stopping && phase === 'ready' && !challenge && !checking &&
             ['available', 'replacement'].includes(line)) {
      if (line === 'replacement') game.replacement()
      mark('available', {ready:game.ready(), diagnostic:game.report?.()})
    } else if (game && !stopping && (phase === 'ready' || (step===phases.length && game.clockPending?.())) &&
               !challenge && !checking && line === 'interact') {
      check(game.authorized)
      checking = true
      game.run(game.bindFlight?authorizeFlight:authorizeExamine).then(result=>{
        if(!stopping&&!ended)mark('interaction',result)
        if(pendingLeave&&!ended)leave()
      }).catch(fail)
    } else if (game?.banner636 && checking && !stopping && phase==='ready' && line.startsWith('banner636 ')) {
      game.banner636(line.slice(10)).then(result=>{if(!stopping) mark('interaction',result)}).catch(fail)
    } else if (allow && !stopping && phase === 'ready' && line === 'examine738') {
      allow()
    } else if (game?.advance && !checking && !stopping && phase==='ready' && !challenge && line.startsWith('next ')) {
      checking=true
      const data=JSON.parse(line.slice(5))
      const operation=scoutMode ? game.advance(data,authorizeScout) : game.advance(data)
      operation.then(result=>{
        checking=false
        if(!stopping) mark('step',result)
      }).catch(fail)
    } else if (game?.step && !stopping && phase === 'ready' && !challenge && line.startsWith('step ')) {
      mark('step', game.step(JSON.parse(line.slice(5))))
    } else if (game && !stopping && phase === 'ready' && line === 'verify') {
      mark('verified', {stable:game.valid()})
    } else {
      check(!stopping && ((phase === 'ready' && count > 0) ||
        (step===phases.length && game?.clockPending?.())) && !challenge && /^[a-f0-9]{32}$/.test(line))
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
