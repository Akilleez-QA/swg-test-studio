import {openSync, readFileSync, closeSync, fstatSync, realpathSync, constants} from 'node:fs'
import {createHash} from 'node:crypto'
import {fileURLToPath} from 'node:url'

function read(path, digest) {
  if (realpathSync(path) !== path) throw Error('settings-path')
  const fd = openSync(path, constants.O_RDONLY | constants.O_NOFOLLOW | constants.O_NONBLOCK)
  try {
    const st = fstatSync(fd)
    if (!st.isFile() || st.uid !== process.geteuid() || (st.mode & 0o7777) !== 0o600 ||
        st.nlink !== 1 || st.size > 16384) throw Error('settings-access')
    const raw = readFileSync(fd)
    if (createHash('sha256').update(raw).digest('hex') !== digest) throw Error('settings-changed')
    return JSON.parse(raw.toString('utf8'))
  } finally {
    closeSync(fd)
  }
}

// Staging validates the schema. Recheck both exact byte streams on every start.
export function settings() {
  const path = fileURLToPath(new URL('./pair.binding.local.json', import.meta.url))
  const ref = read(path, '@BINDING_DIGEST@')
  const cfg = read(ref.config, ref.digest)
  Object.freeze(cfg.worldPorts)
  return Object.freeze(cfg)
}

export function verifySource(source) {
  const cfg = settings()
  if (source.root !== cfg.clientRoot || source.server !== cfg.serverTable ||
      source.client !== cfg.clientTable) throw Error('installation-mismatch')
  return cfg
}

// Only an independent list already validated by the complete page parser
// may remain unanswered. This never sends a response or dismisses a page.
export function ready(pages, independent = () => false) {
  if (pages.blocked() !== false || ('settling' in pages && pages.settling() !== false)) return false
  const pending = pages.pending()
  if (pending === false) return true
  return pending === true && independent(pages.diagnostic()) === true
}

export async function settle(operation, cleanup) {
  let failed = false
  try {
    return await operation()
  } catch (error) {
    failed = true
    throw error
  } finally {
    try { await cleanup() }
    catch (error) { if (!failed) throw error }
  }
}
