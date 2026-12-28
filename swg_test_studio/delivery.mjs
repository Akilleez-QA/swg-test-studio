// SWG-726, GU-19.5-058. Only normalized, addressed Comm events from
// one already-correlated recipient and activation, in actual arrival order.
const expected = [
  { appearance: 0x20b8d2b1, text: 'Amber one' },
  { appearance: 0x7fb78a0c, text: 'Blue two' }
]

function field(record, key) {
  return Object.getOwnPropertyDescriptor(record, key)?.value
}

export function deliveries(events) {
  if (!Array.isArray(events)) return 'invalid'
  // An extra delivery disproves this exact sequence. Do not truncate or dedupe.
  if (events.length > expected.length) return 'mismatch'
  if (Reflect.ownKeys(events).length !== events.length + 1) return 'invalid'

  let matches = true
  for (let i = 0; i < events.length; i++) {
    const event = field(events, i)
    if (!event || typeof event !== 'object' || Array.isArray(event)) return 'invalid'
    const proto = Object.getPrototypeOf(event)
    if (proto !== Object.prototype && proto !== null) return 'invalid'
    if (Reflect.ownKeys(event).length !== 3) return 'invalid'

    const chronicles = field(event, 'chronicles')
    const appearance = field(event, 'appearance')
    const text = field(event, 'text')
    if (typeof chronicles !== 'boolean' ||
        !Number.isInteger(appearance) || appearance < 0 || appearance > 0xffffffff ||
        typeof text !== 'string' || !text.isWellFormed() || text.includes('\0')) return 'invalid'
    if (!chronicles || appearance !== expected[i].appearance || text !== expected[i].text) {
      matches = false
    }
  }
  if (!matches) return 'mismatch'
  return events.length === expected.length ? 'match' : 'incomplete'
}
