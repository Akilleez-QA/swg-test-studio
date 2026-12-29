// Match raw AttributeListMessage rows before localization or caching.
// The caller must bind the fresh reply to the expected item and lifetime.
function validKey(key) {
  return typeof key === 'string' && key.length > 0 && key.trim() === key &&
    key.isWellFormed() && !/[\u0000-\u001f\u007f\ufffd]/u.test(key)
}

function validValue(value) {
  // No Trade flags are present with a zero-length value.
  return typeof value === 'string' && value.isWellFormed() && !value.includes('\0')
}

// Only own data fields can provide evidence. Never invoke caller accessors.
function field(record, name) {
  return Object.getOwnPropertyDescriptor(record, name)?.value
}

function list(value) {
  return Array.isArray(value) && value.length > 0 &&
    Reflect.ownKeys(value).length === value.length + 1 // indices and length
}

export function attributes(rows, checks) {
  // Reader.array in the pinned decoder accepts at most 1024 rows.
  if (!list(rows) || rows.length > 1024 || !list(checks)) return 'invalid'

  const actual = new Map()
  for (let i = 0; i < rows.length; i++) {
    const row = field(rows, i)
    if (!list(row) || row.length !== 2) return 'invalid'
    const key = field(row, 0)
    const value = field(row, 1)
    if (!validKey(key) || !validValue(value) || actual.has(key)) return 'invalid'
    actual.set(key, value)
  }

  const seen = new Set()
  let anchored = false
  let matches = true
  for (let i = 0; i < checks.length; i++) {
    const check = field(checks, i)
    if (check === null || typeof check !== 'object') return 'invalid'
    const proto = Object.getPrototypeOf(check)
    if ((proto !== Object.prototype && proto !== null) || Reflect.ownKeys(check).length !== 2) {
      return 'invalid'
    }
    const key = field(check, 'key')
    if (!validKey(key) || seen.has(key)) return 'invalid'
    seen.add(key)

    if (field(check, 'absent') === true) {
      if (actual.has(key)) matches = false
    } else {
      const value = field(check, 'value')
      if (!validValue(value)) return 'invalid'
      anchored = true
      if (actual.get(key) !== value) matches = false
    }
  }
  if (!anchored) return 'invalid'
  return matches ? 'match' : 'mismatch'
}
