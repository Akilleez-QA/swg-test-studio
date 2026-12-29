// Exactly one supervised job per connection. The only sends exposed
// here are the library's menu request and owner-item attribute request.
import { createHash } from 'node:crypto'
import { radial } from './radial.mjs'
import { attributes } from './attributes.mjs'
import { containment } from './containment.mjs'

const live = row => row?.present === true && row.ready === true && row.visible !== false
const position = row => Array.isArray(row.position) && row.position.length === 3 && row.position.every(Number.isFinite)
const indexed = new Set(['object', 'baselines', 'parent', 'transform', 'motion', 'details'])

// The pinned World normally resolves templates through its asset-backed
// renderer. Maintain a separate index from the same decoded events using
// only the tester’s verified mapping. No guesses from nearby objects or labels.
export function interaction(task, actor, EntityIndex) {
  if (task.controls) return inventory(task, actor, EntityIndex)
  const objects = new EntityIndex(raw => typeof raw === 'string' ? raw : task.templates?.[raw])
  const witness = task.kind === 'witness'
  const authorized = Array.isArray(task.menu) || witness
  const permitted = () => authorized && Number.isSafeInteger(task.expires) &&
    Date.now() < task.expires * 1000
  const peer = task.kind === 'peer' || witness
  const deferred = task.kind === 'view738'
  let id = peer ? task.partnerId : task.itemId
  // Never enumerate the index. Only equality against receipt-bound IDs is used.
  const earlier = new Set()
  let watching, bag, firstLife
  const digest = value => createHash('sha256').update(value).digest('hex')
  function holder() {
    const owner = objects.get(actor), inventory = objects.get(bag)
    if (!live(owner) || !live(inventory) || retired.has(actor) || retired.has(bag) ||
        owner.parent !== '0' || inventory.parent !== actor ||
        inventory.template !== 'object/tangible/inventory/shared_character_inventory.iff' ||
        !/^object\/creature\/player\/[a-z0-9_-]+\.iff$/.test(owner.template) ||
        ![owner.life,inventory.life].every(v => Number.isSafeInteger(v) && v > 0)) return
    return [owner.life, inventory.life].join('/')
  }
  let send, start, current, stale = false, used = false, asked = false
  let menu = 'unavailable', examine = 'unavailable', lastSequence
  const retired = new Set()
  let partnerLife, replaced = false, removed = false

  function binding() {
    if (deferred && (!id || !firstLife || holder() !== firstLife)) return
    const owner = objects.get(actor), target = objects.get(id)
    if (!live(owner) || !live(target) || id === actor || retired.has(actor) || retired.has(id)) return
    const life = [owner.life, target.life]
    if (task.partnerId) {
      const other = objects.get(task.partnerId)
      if (!live(other) || retired.has(task.partnerId) || task.partnerId === actor ||
          owner.parent !== '0' || other.parent !== '0' || !position(owner) || !position(other) ||
          Math.hypot(...owner.position.map((v,i) => v - other.position[i])) > 6) return
      life.push(other.life)
    }
    if (deferred) {
      if (target.parent !== bag || target.template !== task.template ||
          !Number.isSafeInteger(target.life) || target.life <= 0) return
      return [firstLife,target.life].join('/')
    }
    if (!peer) {
      if (target.template !== task.template || containment(objects, id, actor) !== 'held') return
      for (let parent = target.parent; parent !== actor;) {
        const row = objects.get(parent)
        if (!live(row) || retired.has(parent) || life.length > 18) return
        life.push(row.life)
        parent = row.parent
      }
    }
    return life.join('/')
  }

  function stable() {
    return permitted() && !stale && start && start === binding()
  }

  function end(value) {
    if (!current) return
    clearTimeout(current.timer)
    const resolve = current.resolve
    current = undefined
    resolve(value)
  }

  function request(kind, issue, millis) {
    return new Promise(resolve => {
      current = {kind, resolve, until: performance.now() + millis,
        timer: setTimeout(() => end('unavailable'), millis)}
      try { issue() } catch { end('invalid') }
    })
  }

  function receive(event) {
    try {
      if (deferred) {
        if (event.type === 'scene' && (watching || firstLife)) stale = true
        if (event.id && ((!watching && indexed.has(event.type)) ||
            (!id && ['menu','attributes'].includes(event.type)))) earlier.add(event.id)
        if (earlier.size > 65536) stale = true
      }
      if (event.type === 'scene') {
        if (used) stale = true
        objects.clear()
      } else if (indexed.has(event.type)) {
        if (event.type === 'object' && event.id === task.partnerId && !event.present &&
            partnerLife && objects.get(event.id)?.life === partnerLife) removed = true
        if (event.type === 'object' && (!event.present || objects.get(event.id)?.present)) retired.add(event.id)
        objects.apply(event)
        if (firstLife && holder() !== firstLife) stale = true
        if (start && !stable()) stale = true
      }
      if (stale) return end('invalid')
      if (event.type === 'menu' && event.id === id && (current?.kind !== 'menu' ||
          event.sequence !== lastSequence)) {
        stale = true
        return end('invalid')
      }
      if (!peer && event.type === 'attributes' && event.id === id) {
        // AttributeListMessage has no sequence. Never accept an earlier,
        // cached, unsolicited or second response for the same object.
        if (current?.kind !== 'examine') {
          stale = true
          return end('invalid')
        }
      }
      if (!current) return
      if (performance.now() >= current.until || !stable()) return end('unavailable')
      if (event.type === 'menu' && current.kind === 'menu' && event.id === id &&
          event.sequence === lastSequence) {
        const action = radial(event.entries, task.menu[0])
        if (radial(event.entries, 7) !== 'enabled') return end('invalid')
        if (task.menu[0] === 111 && action !== 'absent' && !event.entries.some(e => e.type === 111 && e.parent === 0)) {
          return end('invalid')
        }
        end(action)
      } else if (event.type === 'attributes' && event.id === id && current.kind === 'examine') {
        end(attributes(event.rows, task.checks))
      } else if (event.type === 'result' && event.kind === 'say' && event.sequence === lastSequence &&
                 event.result !== 0 && current.kind === 'examine') {
        end('invalid')
      }
    } catch {
      stale = true
      end('invalid')
    }
  }

  return {
    receive,
    authorized,
    ...(deferred ? {
      step(message) {
        const reject = () => { stale = true; return {accepted:false} }
        if (!permitted() || used || stale || !send || message.attempt !== task.attempt ||
            message.generation !== task.generation || !/^[a-f0-9]{64}$/.test(message.watch)) return reject()
        const validId = n => typeof n === 'string' && /^[1-9][0-9]{0,18}$/.test(n) && BigInt(n) < 2n**63n
        if (message.stage === 'watch' && !watching && !id) {
          if (!validId(message.bag) || message.bag === actor) return reject()
          bag = message.bag
          firstLife = holder()
          if (!firstLife) return reject()
          watching = message.watch
          return {accepted:true}
        }
        if (message.stage !== 'bind' || !watching || message.watch !== watching || id ||
            message.bag !== bag || holder() !== firstLife || !validId(message.item) ||
            [actor,bag].includes(message.item) || earlier.has(message.item) || retired.has(message.item) ||
            digest(task.attempt + ':' + message.item) !== message.tag ||
            !/^[a-f0-9]{64}$/.test(message.before)) return reject()
        id = message.item
        return {accepted:true}
      },
    } : {}),
    bind(operations) { send = operations },
    stop() { stale = true; end('unavailable') },
    ready() {
      if (used || stale || !send || !binding()) return false
      if (peer) partnerLife = objects.get(id).life
      return true
    },
    // Only the passive witness retained across the supervisor's verified
    // alpha release can see a second lifetime. No menu authority transfers.
    replacement() {
      if (authorized || used || !peer || replaced || !removed ||
          !live(objects.get(id)) || objects.get(id).life === partnerLife) stale = true
      else retired.delete(id)
      replaced = true
    },
    async run(authorize) {
      if (!permitted() || used || stale || !send || !(start = binding())) return {menu, examine, passed:false}
      used = true
      if (witness) return {menu, examine, passed:!!stable()}
      lastSequence = task.sequence ?? 1
      menu = await request('menu', () => send.menu(id, lastSequence), 3500)
      if (!peer && stable() && ['enabled','disabled','absent'].includes(menu)) {
        if (deferred && (!(await authorize?.()) || !stable())) return {menu,examine,passed:false}
        asked = true
        examine = await request('examine', () => { lastSequence = send.examine(id) }, 5500)
      }
      return {menu, examine, passed:!!stable() && menu === task.menu[1] &&
        (peer || (asked && examine === 'match'))}
    },
    valid() { return !!stable() },
  }
}


// One holder, at most two explicitly bound items. Track both generations
// from scene start. A trade partner is a passive witness, never a substitute
// owner. Do not advance to another item if the first exchange was ambiguous.
function inventory(task, actor, EntityIndex) {
  const controls = Object.entries(task.controls).map(([name, item], i) =>
    [name, interaction({...item, kind:'inventory', templates:task.templates, partnerId:task.partnerId,
                        expires:task.expires, sequence:i + 1}, actor, EntityIndex)])
  let used = false
  const all = predicate => controls.length > 0 && controls.length <= 2 &&
    controls.every(([, game]) => predicate(game))
  return {
    authorized: all(game => game.authorized),
    receive(event) { for (const [,game] of controls) game.receive(event) },
    bind(ops) { for (const [,game] of controls) game.bind(ops) },
    stop() { for (const [,game] of controls) game.stop() },
    ready() { return !used && all(game => game.ready()) },
    valid() { return used && all(game => game.valid()) },
    async run() {
      if (!this.ready()) return {passed:false, controls:{}}
      used = true
      const results = {}
      for (const [name,game] of controls) {
        if (!all(other => other.valid() || other.ready())) break
        const result = results[name] = await game.run()
        if (!game.valid() || !['match','mismatch'].includes(result.examine)) break
      }
      return {controls:results, passed:this.valid() && controls.every(([k]) => results[k]?.passed)}
    },
  }
}
