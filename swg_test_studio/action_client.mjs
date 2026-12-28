// One authenticated World connection, one action and no general command channel.
import { tradePacket, tradeEvent } from './trade_wire.mjs'
import { tradeFlow } from './trade_flow.mjs'
import { combatPacket } from './combat_wire.mjs'
import { combatEvent, duelEligibility, pairedHit } from './combat_event.mjs'
import { custody, handState, equipBaseline, equipWitness, restored } from './custody.mjs'
import { equipPacket, equipOutcome, equipPreflight } from './equip_wire.mjs'

const indexed = new Set(['object','baselines','parent','transform','motion','details'])
const live = row => row?.present && row.ready && row.visible !== false && row.life > 0
const ground = row => live(row) && row.parent === '0' && Array.isArray(row.position) &&
  row.position.length === 3 && row.position.every(Number.isFinite)
function check(ok) { if (!ok) throw Error('invalid action binding') }

// No IDs, command data, raw bytes or error text leave this observer.
// The same receive-only decoders run in the visibility pass and every job.
function category(packet) {
  if (!Buffer.isBuffer(packet) || packet.length < 6) return 'header'
  const code = packet.readUInt32LE(2)
  if (code === 0x08a1c126) {
    if (packet.length !== 22 || packet.readUInt16LE(0) !== 4) return 'status_layout'
    if (packet.readUInt32LE(6) > 0x1ff) return 'status_bits'
    return 'status_subject'
  }
  if (code !== 0x80ce5e46 || packet.length < 14) return 'trade_or_header'
  switch (packet.readUInt32LE(10)) {
    case 204: return 'combat_display'
    case 277: return 'trade_invitation'
    case 279: return 'command_receipt'
    default: return 'controller'
  }
}

export function visibilityObserver(actor, partner) {
  const summary = {buildout:false, partnerStatus:'unseen', blocked:null}
  return {
    raw(packet) {
      try {
        const trade = tradeEvent(packet)
        const e = combatEvent(packet, actor)
        if (trade) summary.blocked ??= 'unexpected_trade'
        if (e?.kind === 'buildout') summary.buildout = true
        if (e?.kind === 'pvp' && e.target === partner) {
          summary.partnerStatus = e.status & 3 ? 'hostile' : 'neutral'
          if (e.status & 3) summary.blocked ??= 'partner_hostile'
        }
        if (e?.kind === 'combat' || e?.kind === 'unsupported') summary.blocked ??= 'combat_activity'
      } catch { summary.blocked ??= category(packet) }
    },
    report() { return {...summary} }
  }
}

export function actionClient(task, actor, EntityIndex, retire) {
  const {role, actors, action, intent, baseline, options} = task
  check(actors[role] === actor && baseline[role].actor === actor)
  const other = Object.keys(actors).find(r => r !== role)
  const partner = actors[other], {inventory, item} = baseline[role]
  const objects = new EntityIndex(code => typeof code === 'string' ? code : options.templates?.[code])
  const roots = [actor, partner, inventory].filter(Boolean)
  const sent = new Set(), sequences = new Set(), events = []
  let tradeRevision = 0, armed, reason
  function missing() {
    if (!ground(objects.get(actor))) return 'actor_ground'
    if (partner && !ground(objects.get(partner))) return 'partner_ground'
    if (inventory) {
      const bag = objects.get(inventory)
      if (!live(bag)) return 'inventory_missing'
      if (bag.parent !== actor) return 'inventory_owner'
      if (!Number.isInteger(bag.arrangement) || bag.arrangement < 0) return 'inventory_slot'
      if (bag.template !== 'object/tangible/inventory/shared_character_inventory.iff') return 'inventory_template'
    }
    return 'range_or_lifetime'
  }

  function veto() {
    if (armed) {
      try { retire(armed, false) } catch { fault = true }
      armed = undefined
    }
  }
  let typed, frozen, fault = false, revision = 1, pvp, phase = 0
  let pending, command, initial, worn, itemLife, round = 0
  const slots = new Map(Object.entries(options.slots ?? {}))

  function identity() {
    const a = objects.get(actor), b = objects.get(partner)
    if (!ground(a) || (partner && (!ground(b) ||
        Math.hypot(...a.position.map((v,i) => v-b.position[i])) > (intent === 'strike' ? 3 : 6)))) return
    if (inventory) {
      const bag = objects.get(inventory)
      if (!live(bag) || bag.parent !== actor || !Number.isInteger(bag.arrangement) ||
          bag.arrangement < 0 || bag.template !== 'object/tangible/inventory/shared_character_inventory.iff') return
    }
    return roots.map(id => objects.get(id).life).join('/')
  }

  function receive(event) {
    if (event.type === 'scene') {
      if (frozen) fault = true
      pvp = undefined
      objects.clear()
    } else if (indexed.has(event.type)) {
      if (event.type === 'object' && (event.id === actor || event.id === partner)) pvp = undefined
      // Another visible wearer can equip between this role's inventory
      // observation and the worker receipt. Track both sides of a move into or
      // out of this actor's attachments or bag, including removed rows.
      const affected = row => row && (row.id === actor || row.id === item ||
        row.id === inventory || row.parent === actor || row.parent === inventory)
      const wasOurs = affected(objects.get(event.id))
      objects.apply(event)
      if (action === 'equip' && (wasOurs || affected(objects.get(event.id))) &&
          (['object','baselines','parent'].includes(event.type) ||
           (event.type === 'details' && Object.hasOwn(event.fields,'count')))) revision++
      if (frozen && identity() !== frozen) fault = true
    }
    if (armed && (fault || (action === 'trade' && !holds(round === 1)))) veto()
  }

  function raw(packet) {
    if (fault) return
    const received_ns = String(process.hrtime.bigint())
    try {
      const trade = tradeEvent(packet)
      if (trade) {
        veto()
        check(action === 'trade' && frozen && (!trade.actor || trade.actor === actor) &&
          (!trade.partner || trade.partner === partner))
        tradeRevision++
        events.push({event:trade,received_ns})
      }
      const e = combatEvent(packet, actor)
      check(events.length <= 8)
      if (!e || e.kind === 'buildout') return
      if (e.kind !== 'pvp' || e.target === partner) veto()
      if (e.kind === 'command') {
        if (frozen || pending) {
          check(!command && pending === e.sequence && e.result === 0)
          command = e
        }
      } else if (e.kind === 'pvp') {
        if (e.target === partner) {
          pvp = e
          if (action === 'combat' && frozen) events.push({event:e,received_ns})
          else if (e.status & 3) { fault = true; reason = 'partner_hostile' }
        }
      } else {
        check(frozen && intent === 'strike' && e.kind === 'combat' &&
          e.attacker === actors.attacker && e.defender === actors.target)
        events.push({event:e,received_ns})
      }
      check(events.length <= 8)
    } catch { reason = category(packet); fault = true; veto() }
  }

  function current(hold_r) {
    return {generation:1, complete:true, revision, slots, hold_r}
  }
  function binding(id, template, arrangement) {
    return {actor, inventory, item:id, template, arrangement, generation:1,
      actorLife:objects.get(actor).life, inventoryLife:objects.get(inventory).life,
      itemLife:itemLife ?? objects.get(id)?.life}
  }
  function holds(after) {
    const owner = after ? other : role
    const id = baseline[owner].item
    if (id === null) {
      // No offer. The exact item must not still be in this actor's inventory.
      const row = objects.get(baseline.first.item)
      return !row || (row.parent !== actor && row.parent !== inventory)
    }
    const b = binding(id,options.items[owner],-1)
    if (custody(objects,b,current()) !== 'held') return false
    itemLife = b.itemLife
    return true
  }

  function send(verb, encode, token) {
    const key = round + '/' + verb
    check(!sent.has(key) && !pending && !events.length)
    sent.add(key)
    let seq, sent_ns
    typed(n => {
      const packet = encode(n)
      seq = action === 'trade' ? n : packet.readUInt32LE(26)
      check(!sequences.has(seq))
      sequences.add(seq)
      if (partner) check(retire(token,true))
      sent_ns = String(process.hrtime.bigint())
      return packet
    })
    if (action !== 'trade') pending = seq
    return {sent:verb, sequence:seq,sent_ns}
  }

  // A successful queue reply and an observed parent change are only a
  // candidate. Independently match the actual hand on that same revision.
  function equipment(op, observation) {
    const view = {actor, generation:1, revision}
    if (op === 'view') return view
    const observed = observation?.view
    check(observation?.complete === true && observed?.actor === actor &&
      observed.generation === view.generation && observed.revision === revision)
    const row = observation.wearer
    check(row?.actor === actor && row.inventory === inventory && row.item === item &&
      row.parent === (phase === 1 ? actor : inventory) && row.arrangement === (phase === 1 ? 4 : -1) &&
      Array.isArray(row.hold_r) && (observation.hold_r === null ? !row.hold_r.length :
      row.hold_r.length === 1 && row.hold_r[0] === observation.hold_r))
    const b = binding(item, task.bouquet, 4)
    const state = current(observation.hold_r)
    const held = custody(objects,b,state), hand = handState(objects,b,state)
    if (op === 'occupied') {
      check(intent === 'occupied_preflight' && phase === 0 && !pending &&
        observation.hold_r === baseline.wearer.hold_r[0] &&
        equipPreflight('equip',task.bouquet,4,held,hand) === 'occupied')
      return {occupied:true}
    }
    check(intent === 'equip')
    if (phase) {
      const equip = phase === 1
      check((equip ? op === 'restore' && hand === 'target' : op === 'settled' && hand === 'empty') &&
        pending && command && equipOutcome(equip?'equip':'restore',actor,pending,command,
          equip?'held':'equipped',held) === 'changed')
      pending = command = undefined
      if (!equip) {
        check(phase === 2 && restored(objects,b,state,worn))
        phase++
        return {settled:true}
      }
      check((worn = equipWitness(objects,b,state,initial)))
    } else {
      check(op === 'equip' && (initial = equipBaseline(objects,b,state)))
      itemLife = b.itemLife
    }
    const arrangement = op === 'equip' ? 4 : -1
    check(equipPreflight(op,task.bouquet,arrangement,held,hand) === 'compatible')
    phase++
    return send(op,n => equipPacket(op,actor,item,inventory,arrangement,n))
  }

  function step(m) {
    check(!fault && typed && Date.now() < task.expires*1000)
    const op = m.op
    if (op === 'ready') {
      const key = identity()
      if (!key) return {ready:false,reason:missing()}
      check(!frozen || frozen === key)
      frozen = key
      return {ready:true}
    }
    check(frozen && identity() === frozen)
    if (op === 'arm') {
      check(partner && !events.length && !pending && typeof m.token === 'string' &&
        /^[0-9a-f]{32}$/.test(m.token) && (action !== 'trade' || holds(round === 1)))
      armed = m.token
      return {armed:true}
    }
    if (op === 'poll') {
      let ack = null
      if (command) {
        if (action === 'equip') {
          const row = objects.get(item)
          check(live(row) && row.life === itemLife)
          const moved = phase === 1 ? row.parent === actor && row.arrangement === 4
            : row.parent === inventory && row.arrangement === -1
          return {events:[],ack:null,candidate:moved ? pending : null}
        }
        ack = pending
        pending = command = undefined
      }
      const rows = events.splice(0)
      return {events:rows.map(r=>r.event),received_ns:rows.map(r=>r.received_ns),ack,pvp,revision:tradeRevision}
    }
    if (action === 'equip') return equipment(op,m.observation)
    if (action === 'combat') {
      if (op === 'eligibility') return {status:duelEligibility(m.events,actor,partner)}
      if (op === 'hit') return {hit:pairedHit(m.events,actors.attacker,actors.target,
        options.weapon,options.action_crc)}
      if (op === 'attack') {
        check(role === 'attacker' && intent === 'strike' && sent.has('0/challenge') &&
          !sent.has('0/end') && (pvp?.status & 3) === 3)
      } else if (op === 'end') {
        check(role === 'attacker' && sent.has('0/challenge'))
      } else {
        check(!sent.size && (op === (role === 'attacker' ? 'challenge' : 'accept')) &&
          pvp?.isPlayer && !(pvp.status & 3))
      }
      return send(op,n => combatPacket(op,actor,partner,n),m.token)
    }
    check(action === 'trade')
    if (op === 'decide') return tradeFlow(m.plan,m.events,m.now)
    if (op === 'next') {
      check(!events.length)
      check(intent !== 'cancel_pre_accept' && round < 2 && sent.has(round+'/verify'))
      round++
      itemLife = undefined
      return {round}
    }
    const after = round === 1
    if (op === 'held') {
      check(events.length === 0)
      const held = holds(after)
      if (held) return {held,revision:tradeRevision}
      const target = objects.get(baseline[after ? other : role].item)
      const reason = !live(target) ? 'item_missing' : target.parent !== inventory ? 'item_owner' :
        target.arrangement !== -1 ? 'item_slot' : !target.template ? 'item_template' :
        [...objects.children(actor),...objects.children(inventory)].some(child => !child.template)
          ? 'child_template' : 'custody'
      return {held,revision:tradeRevision,reason}
    }
    const source = after ? other : role
    check(round < 2 && holds(after))
    const invite = (intent === 'gift' ? source : role) === 'first'
    if (op === 'request' || op === 'join') check((op === 'request') === invite)
    else if (op === 'abort') check(invite && !sent.has(round+'/verify'))
    else {
      check(sent.has(round+(invite?'/request':'/join')))
      if (op === 'accept' || op === 'verify') {
        check(intent !== 'cancel_pre_accept' &&
          (baseline[source].item === null || sent.has(round+'/offer')))
        if (op === 'verify') check(sent.has(round+'/accept'))
      } else check(op === 'offer' && baseline[source].item !== null)
    }
    return send(op,n => tradePacket(op,actor,partner,op === 'offer' ? baseline[source].item : null,n),m.token)
  }

  return {receive,raw,bind(api){typed = api.typed},stop(){fault = true; veto()},
    step(message) {
      // The supervisor can still request normal logout on a failed assertion.
      try { return step(message) } catch {
        reason ??= fault ? 'lost_identity' : !typed ? 'missing_sender' :
          Date.now() >= task.expires*1000 ? 'expired' : 'binding'
        fault = true
        veto()
        return {failed:true,reason}
      }
    }}
}
