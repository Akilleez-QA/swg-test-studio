// Private edition of the ordinary owner stream. No global scene policy change.
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
const base = new URL('../operators1268-studio/quest_world541.mjs', import.meta.url)
const source = readFileSync(base, 'utf8')
if (createHash('sha256').update(source).digest('hex') !==
    '080e870dd15d176b095121be887ee3c91e3d97d9d0c27d32ef3d7c90e42e0bf4')
  throw Error('Changed ordinary observer')
const talus = source.replace("away='terrain/corellia.trn'", "away='terrain/talus.trn'")
  .replace(/from '(\.\/[^']+)'/g, (_, p) => 'from '+JSON.stringify(new URL(p,base).href))
const {observe541} = await import('data:text/javascript;base64,'+Buffer.from(talus).toString('base64'))
// Same peer only. Tatooine birth, Talus survey, original home if returned.
export const observer = (actor, edition) => observe541(actor,true,edition,true)
