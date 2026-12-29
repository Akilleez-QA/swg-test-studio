// W8 only. Retain the pinned ordinary worker's roster, ticket, single UDP
// peer, two real clock replies, stock exit and framing. No command dispatcher.
import {createHash} from 'node:crypto'
import {readFileSync} from 'node:fs'
import {registerHooks} from 'node:module'
import {pathToFileURL} from 'node:url'
import {extendAdd1049} from '../draft1049/add1049.mjs'
import {pending1049,world1049} from '../draft1049/birth1049.mjs'
import {bindHunt1077} from './hunt_host1077.mjs'

const worker=new URL('./swg_test_studio/parity_worker.mjs',import.meta.url)
const need=ok=>{if(!ok)throw Error('Invalid W8 World binding')}
function pinned(url,key){
  const raw=readFileSync(url)
  need(createHash('sha256').update(raw).digest('hex')===key)
  return raw.toString('utf8')
}

export function edition1077(){
  let source=pinned(worker,'7f2b2f688b6356298908e72b79bbcc7c2f8f62e337fca1ed92a3012d0affbb68')
  const pins=pinned(new URL('parity_modules.json',worker),'605d958b71f98981e9041ed1d6410bdb0ad7da2a7c372ab874103ae322d66f6e')
  function swap(from,to){
    need(source.split(from).length===2)
    source=source.replace(from,()=>to)
  }
  function splice(from,to,text){
    const i=source.indexOf(from),j=source.indexOf(to,i+1)
    need(i>=0&&j>i)
    swap(source.slice(i,j),text)
  }
  splice('import { actionClient','import { createHash',`
import {isDeepStrictEqual} from 'node:util'
const pins=${pins}
let samples=0
const {extendAdd1049,pending1049,world1049,bindHunt1077}=globalThis.hunt1077
`)
  splice('let scoutGate','function leave() {','')
  splice('  scoutGate?.(false)','  stopping = true','  globalThis.studioInput766?.close()\n')
  swap('  ended = true','  globalThis.studioInput766?.close()\n  ended = true')
  splice("    if (gameplay === 'scout236'", "    if (path === 'lib/game-peer.js')",
    "    if (path === 'lib/world-messages.js') source=extendAdd1049(source)\n")
  splice("      if (gameplay === 'compare209')",'    files.set(url.href',`
      source=world1049(source)
        .replace(receive,receive+' globalThis.studioGame.raw(packet,event,this.#peer);')
        .replace(ready,ready+\`
          const origin=this.#peer
          globalThis.studioGame.bind({peer:origin,next:()=>++this.#sequence,send:packet=>{
            if(this.#closed||this.#phase!=='ready'||this.#peer!==origin||!Buffer.isBuffer(packet))
              throw Error('Not the current peer')
            origin.send(packet)
            return true
          }})\`)
    }
`)
  splice("    gameplay ? import(new URL('lib/entities.js'",'// A destroyed',`
    import(new URL('lib/entities.js',base)), import(new URL('lib/login.js',base)),
    import(new URL('lib/world-messages.js',base)), import(new URL('lib/sui.js',base))])
}
`)
  swap("  mark('reply', {challenge, port: peer.address().port})",
       "  samples++; mark('reply', {challenge, port: peer.address().port})")
  splice('// A private random marker','  const target = {host:',`
async function start({root,hashes,profile,task,entry766,hunt1077}){
  check(isDeepStrictEqual(hashes,pins)&&typeof root==='string'&&root.startsWith('/'))
  const enter=pending1049(task,entry766)
  const [{exchange},{World},{EntityIndex},reader,messages,sui]=await loadLibrary(root,pins,true)
  game=globalThis.studioGame=bindHunt1077(task,profile,{EntityIndex,reader,messages,sui},hunt1077)
`)
  splice('      const prior = phase',"      if (phase === 'leaving'",`
      const prior=phase
      phase=e.phase
      game.state(e)
      if(['loading','ready'].includes(phase)){
        if(!Array.isArray(e.position)||e.position.length!==3||!e.position.every(Number.isFinite))
          return fail('placement')
        if(phase==='loading'&&['loading','ready'].includes(prior)){
          if(!game.arrival(e))return fail('placement')
          pending=undefined
          count=0
          return
        }
        if(phase==='ready'&&prior==='loading'&&step===phases.length){
          if(e.scene!=='terrain/corellia.trn')return fail('placement')
          if(stopping)leave()
          return
        }
      }
`)
  splice('          ((direct ? game.acceptsScene', '           e.position.length',
    "          ((e.scene==='terrain/tatooine.trn'||phase==='ready'&&e.scene==='terrain/corellia.trn')&&Array.isArray(e.position)&&\n")
  swap('((direct || flight) ? !announcedObjects : !game?.crossed?.())','!announcedObjects')
  swap('  world.start({host: target.host, gamePort: expected})','  enter(world)\n  world.start({host: target.host, gamePort: expected})')
  splice('    } else if(game?.attachComparison','  } catch { fail() }',`
    } else if(line==='leave')leave()
    else if(!stopping&&!checking&&samples===2&&!challenge&&line.startsWith('next ')){
      check(phase==='ready'||phase==='loading'&&step===phases.length&&game.boarding())
      checking=true
      game.advance(JSON.parse(line.slice(5))).then(value=>{
        checking=false
        if(!stopping&&!ended)mark('step',value)
      }).catch(fail)
    }else{
      check(!stopping&&!checking&&samples<2&&!challenge&&/^[a-f0-9]{32}$/.test(line)&&
            (phase==='ready'&&count>0||step===phases.length&&game.boarding()))
      challenge=line
    }
`)
  swap("  if (!failed) mark('failed')","  if(!failed)mark('failed',{reason:['phase','population','actor','placement','control'].includes(arguments[0])?arguments[0]:'other'})")
  swap('queueMicrotask(fail)',"queueMicrotask(()=>fail('actor'))")
  swap('if (!valid) return fail()', "if (!valid) return fail('phase')")
  swap('!game?.boarding?.())) return fail()', "!game?.boarding?.())) return fail('population')")
  swap('  } catch { fail() }', "  } catch { fail('control') }")
  return source
}

// Importing the generator for an isolated test cannot enter the worker.
if(process.argv[1]&&pathToFileURL(process.argv[1]).href===import.meta.url){
  const source=edition1077()
  globalThis.hunt1077=Object.freeze({extendAdd1049,pending1049,world1049,bindHunt1077})
  registerHooks({load(url,context,next){
    if(url===worker.href)return {format:'module',source,shortCircuit:true}
    return next(url,context)
  }})
  await import(worker.href)
}
