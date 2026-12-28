import { readFileSync } from 'node:fs'
import { compare } from './capture.mjs'

try {
  const {family, data} = JSON.parse(readFileSync(0, 'utf8'))
  process.stdout.write(compare(family, data))
} catch {
  process.stdout.write('invalid')
}
