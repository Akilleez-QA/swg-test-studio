// Reuse the verified C766 roster, actor, native World, clock replies,
// foreground entry and exit. Only the P13 serializers are reachable here.
import {createHash} from 'node:crypto'
import {registerHooks} from 'node:module'
import {pathToFileURL} from 'node:url'
import {edition1077,pending1176,world1176} from './batch_adapters1176.mjs'
import {bindBatch1176} from './batch_host1176.mjs'

const worker=new URL('./swg_test_studio/parity_worker.mjs',import.meta.url)
const need=v=>{if(!v)throw Error('Changed P13 worker input')}
export function edition1176(){
  let source=edition1077()
  need(createHash('sha256').update(source).digest('hex')==='394b9da46ec1e497bddc99c93d7d0717743bcc34920dbd21d674abd82a5eb81b')
  function swap(from,to){
    need(source.split(from).length===2)
    source=source.replace(from,()=>to)
  }
  swap('const {extendAdd1049,pending1049,world1049,bindHunt1077}=globalThis.hunt1077',
    'const {pending1176,world1176,bindBatch1176}=globalThis.batch1176')
  swap("    if (path === 'lib/world-messages.js') source=extendAdd1049(source)\n",'')
  swap('source=world1049(source)','source=world1176(source)')
  swap("import(new URL('lib/sui.js',base))","import(new URL('lib/status.js',base))")
  swap('task,entry766,hunt1077','task,entry766,batch1176')
  swap('const enter=pending1049(task,entry766)','const enter=pending1176(task,entry766)')
  swap('reader,messages,sui]=await','reader,messages,{readPool}]=await')
  swap('bindHunt1077(task,profile,{EntityIndex,reader,messages,sui},hunt1077)',
       'bindBatch1176(task,profile,{EntityIndex,reader:{...reader,readPool},messages},batch1176)')
  swap("if(e.scene!=='terrain/corellia.trn')", "if(e.scene!==(task.id==='Controller-P13-219'?'terrain/corellia.trn':'terrain/tatooine.trn'))")
  swap("||phase==='ready'&&e.scene==='terrain/corellia.trn'","||phase==='ready'&&task.id==='Controller-P13-219'&&e.scene==='terrain/corellia.trn'")
  swap('  const [actor] = roster.characters',`  const [actor] = roster.characters
  const species=task.id==='Controller-P13-219'?'Sullustan':'Human'
  const base='object/creature/player/', file=species.toLowerCase()+'_male.iff'
  check(actor.type==='Normal'&&actor.species===species&&
    [reader.opcode(base+file),reader.opcode(base+'shared_'+file)].includes(actor.template))`)
  swap("check(ticket.galaxy.name === 'swg'", "check(ticket.character.type==='Normal'&&ticket.character.template===actor.template&&ticket.character.species===species&&ticket.galaxy.name === 'swg'")
  return source
}

if(process.argv[1]&&pathToFileURL(process.argv[1]).href===import.meta.url){
  const source=edition1176()
  globalThis.batch1176=Object.freeze({pending1176,world1176,bindBatch1176})
  registerHooks({load(url,context,next){
    if(url===worker.href)return {format:'module',source,shortCircuit:true}
    return next(url,context)
  }})
  await import(worker.href)
}
