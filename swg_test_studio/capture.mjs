// Offline, single reviewed capture. No client imports, files, sends or text export.
import { decodeComm } from './comm.mjs'
import { deliveries } from './delivery.mjs'
import { classifyOutpost } from './outpost.mjs'
import { crossing } from './motion.mjs'

function exact(row, fields) {
  return row && typeof row === 'object' && !Array.isArray(row) &&
    Object.keys(row).length === fields.length && fields.every(k => Object.hasOwn(row, k))
}

const id = value => typeof value === 'string' && /^[1-9][0-9]{0,18}$/.test(value) &&
  BigInt(value) < (1n << 63n)

export function compare(family, data) {
  if (family === 'SWG-1185') return classifyOutpost(data)
  if (family === 'SWG-965' && exact(data, ['samples', 'gate'])) return crossing(data.samples, data.gate)
  if (family !== 'SWG-726' || !exact(data, ['recipient','holocron','messages']) ||
      !id(data.recipient) || !id(data.holocron) || data.recipient === data.holocron ||
      !Array.isArray(data.messages)) return 'invalid'
  try {
    const decoded = []
    for (const hex of data.messages) {
      if (typeof hex !== 'string' || hex.length > 262144 || hex.length % 2 ||
          !/^[a-f0-9]+$/.test(hex)) return 'invalid'
      const delivery = decodeComm(Buffer.from(hex, 'hex'), data)
      if (!delivery) return 'invalid'
      decoded.push(delivery)
    }
    return deliveries(decoded)
  } catch { return 'invalid' }
}
