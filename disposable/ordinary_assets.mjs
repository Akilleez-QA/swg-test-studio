// Instrument only the hash-matched local loader in this module instance.
// Keep the normal source precedence, path restrictions and decompression.
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
import {pathToFileURL} from 'node:url'
import {registerHooks} from 'node:module'
const digest=b=>createHash('sha256').update(b).digest('hex')
export async function observedAssets(library,dataRoot,clientRoot){
  const url=pathToFileURL(library+'/lib/assets.js')
  const bytes=readFileSync(url)
  if(digest(bytes)!=='3e73296009533dc0095495e767a66fed37c2e834cd2ed38373b95680d69c8821')
    throw Error('Unsupported local asset loader')
  const source=bytes.toString('utf8').replace('  file(name) {',`
  file(name) { return this.measuredFile(name)?.bytes }
  measuredFile(name) {`).replaceAll('return loose;', "return loose && {bytes:loose,source:'data'};")
    .replace('return read(join(this.#client, name)) || fromArchive(this.#client, this.#entries.get(name)) || loose;',`
      const local=read(join(this.#client,name))
      if(local)return {bytes:local,source:'client'}
      const entry=this.#entries.get(name),bytes=fromArchive(this.#client,entry)
      return bytes?{bytes,source:'archive',archive:entry.archive}:loose&&{bytes:loose,source:'data'}`)
  url.search='studio-observed-assets'
  const hooks=registerHooks({load(id,ctx,next){
    if(id===url.href)return {format:'module',source,shortCircuit:true}
    return next(id,ctx)
  }})
  try{
    const {Assets}=await import(url.href)
    return new Assets(dataRoot,clientRoot)
  }finally{hooks.deregister()}
}
