// Signed ordinary supervisor only. The original roster, single actor ticket,
// clock challenges, game socket and stock leave stay in the pinned worker.
// Do not enter World for a scope that has no complete observation adapter.
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
import {registerHooks} from 'node:module'
import {medic725} from './medic725.mjs'
import {bindPalace723} from './palace_peer723.mjs'

const need=x=>{if(!x)throw Error('unsupported ordinary binding')}
const sha=data=>createHash('sha256').update(data).digest('hex')
const digest=x=>typeof x==='string'&&/^[0-9a-f]{64}$/.test(x)&&!/^0+$/.test(x)
function bind(task,profile,Index,reader,messages,step){
  const fresh=task?.scope766!==undefined
  if(fresh)need(task.scope766==='C766AUTO'&&
    task.scope756===undefined&&task.scope762===undefined&&digest(task.actor_binding)&&
    ['W2','W3','W7','W8'].includes(task.tester)&&typeof task.slot==='string'&&
    /^qa(?:0[1-9]|10)$/.test(task.slot)&&digest(task.scope)&&
    (task.mode==='medic725'?task.command==='me_reckless_stimulation_1':
      task.mode==='palace723'&&task.command===undefined))
  need(task?.kind==='ordinary'&&task.plan_kind==='protocol'&&
    (task.mode==='palace723'&&task.id==='Controller-P01-77'&&(fresh||
      task.slot==='kappa'&&task.tester==='W8'&&task.scope==='P01-77')||
    task.mode==='medic725'&&
    task.id==='Controller-P03-727'&&(fresh||(task.tester==='W2'&&['epsilon','delta'].includes(task.slot)&&task.command==='me_reckless_stimulation_1')||
      (task.tester==='W3'&&task.slot==='iota'&&task.command==='me_reckless_stimulation')))&&
    task.scene==='tatooine'&&profile.scene===task.scene&&Number.isSafeInteger(task.expires)&&
    task.expires*1000>Date.now()&&[task.profile,task.generation,task.digest].every(digest))
  const raw=JSON.stringify(profile,Object.keys(profile).sort())
  need(sha(raw)===task.profile&&(task.actor_binding===null||
    task.actor_binding===sha(JSON.stringify(['object',profile.characterId]))))
  if(task.mode==='palace723'){
    need(typeof step==='function')
    let bus,active=true
    const actor=profile.characterId
    const peer={actor,generation:task.generation,profile:task.profile,local:true,exclusive:true,
      get stamp(){return bus.clock()},nextCommand:()=>bus.next(),send:bytes=>bus.send(bytes)}
    const host={isCurrent:(t,a)=>active&&a===actor&&t.digest===task.digest,
      step:(op,fields)=>step(op,fields)}
    const visit=bindPalace723(task,host,peer,{EntityIndex:Index,reader,messages})
    return Object.freeze({palace:true,fresh766:fresh,raw:visit.receive,state:visit.state,
      arrival:e=>{
        if(!active||!fresh||!visit.arrivalState(e))return false
        bus=undefined
        return true
      },
      boarding:visit.boarding,
      clockPending:()=>fresh&&(!bus||visit.boarding()),
      // A rejected second load can still reach World.ready to begin ordinary
      // leave. Do not bind or resurrect its stopped presentation.
      bind:b=>{if(!active)return;need(!bus);bus=b},advance:visit.advance,stop(){active=false;visit.stop()}})
  }
  need(digest(task.scope))
  return medic725(Object.freeze(task),profile,Index,reader)
}

const worker=new URL('./swg_test_studio/parity_worker.mjs',import.meta.url)
function pinned(url,hash){
  const b=readFileSync(url)
  need(sha(b)===hash)
  return b.toString('utf8')
}
const pins=pinned(new URL('parity_modules.json',worker),'605d958b71f98981e9041ed1d6410bdb0ad7da2a7c372ab874103ae322d66f6e')
let source=pinned(worker,'377ec12ce697bffbe443ba28b8097456a496900441416a2c16b560da07368b0d')
function swap(a,b){
  need(source.split(a).length===2)
  source=source.replace(a,()=>b)
}
function splice(a,b,s){
  const i=source.indexOf(a),j=source.indexOf(b,i+1)
  need(i>=0&&j>i)
  swap(source.slice(i,j),s)
}
splice('import { actionClient','import { createHash',`
import {isDeepStrictEqual} from 'node:util'
import {pending766,world766} from '../fresh_input.mjs'
const pins=${pins}
let samples=0,approved,issued=false,pendingQuest,serial=0
`)
splice('let scoutGate','function leave() {',`
function step723(action,fields){
  check(!pendingQuest&&checking&&!ended&&!stopping&&phase==='ready'&&game.palace===true)
  const token=++serial
  return new Promise(resolve=>{
    const timer=setTimeout(()=>pendingQuest?.(null),6500)
    pendingQuest=value=>{
      clearTimeout(timer)
      pendingQuest=undefined
      resolve(value?.serial===token?value.pose:null)
    }
    mark('quest_step',{serial:token,action,fields})
  })
}
async function advance(data){
  check(samples===2&&data&&Object.keys(data).length===1)
  if(game.palace){
    check((game.fresh766?['approach','walk']:['approach','walk','return','restore']).includes(data.op))
    return game.advance(data.op)
  }
  if(data.op==='status')return game.status()
  if(data.op==='setup')return game.preparation()
  if(data.op==='arm'){
    check(!issued&&typeof game.arm==='function')
    return game.arm()
  }
  if(data.op==='stand'||data.op==='expertise'){
    check(!issued)
    const gate=game.readySetup(data.op)
    const reply=await new Promise(resolve=>{
      const timer=setTimeout(()=>approved?.(null),9000)
      approved=value=>{clearTimeout(timer);approved=undefined;resolve(value)}
      mark('setup_gate',gate)
    })
    check(!stopping&&!ended&&isDeepStrictEqual(gate,reply))
    return game.doSetup(reply)
  }
  if(data.op==='finish')return {observation:game.finish()}
  check(data.op==='cast'&&!issued)
  issued=true
  const gate=game.begin()
  if(!gate)return {attempted:false,sent:false}
  const answer=await new Promise(resolve=>{
    const timer=setTimeout(()=>approved?.(null),9000)
    approved=reply=>{clearTimeout(timer);approved=undefined;resolve(reply)}
    mark('medic_gate',gate)
  })
  if(stopping||ended||!answer)return {attempted:false,sent:false}
  return game.send(answer)
}
`)
splice('  scoutGate?.(false)','  stopping = true','  approved?.(null)\n  pendingQuest?.(null)\n')
splice("    if (gameplay === 'scout236'", "    if (path === 'lib/game-peer.js')",`
    if(path==='lib/world-messages.js'){
      check(source.split("function command(character, sequence, name, params = '', target = 0)").length===2)
      source+="\\nexport const self725=(actor,n,name)=>{if(!/^me_reckless_stimulation_[1-6]$/.test(name))throw Error('Unexpected rank');return command(actor,n,name,'c',0)};\\n"
    }
`)
splice("      if (gameplay === 'compare209')",'    files.set(url.href',`
      if(gameplay==='fresh766')source=world766(source)
      source=source.replace(receive,receive+' globalThis.studioGame.raw(packet,event);')
        .replace(ready,ready+\`
        if(globalThis.studioGame.palace){
          globalThis.studioGame.bind({clock:()=>this.#peer.stamp,next:()=>++this.#sequence,
            send:packet=>{if(this.#closed||this.#phase!=='ready')throw Error('Not ready');this.#peer.send(packet)}});
        }else{
        let submitted=false,trained=false,stood=false;
        const fresh=globalThis.studioGame.fresh766===true;
        globalThis.studioGame.bind({
          next:()=>this.#sequence+1,
          stand:seq=>{
            if(fresh||stood||trained||submitted||this.#closed||this.#phase!=='ready'||seq!==this.#sequence+1)
              throw Error('Invalid ordinary posture request');
            stood=true;
            this.#peer.send(wire.stand(this.#actor.id,++this.#sequence));
            return true;
          },
          train:packet=>{
            if(fresh||trained||submitted||this.#closed||this.#phase!=='ready'||!Buffer.isBuffer(packet)||
               packet.readUInt16LE(0)!==3||packet.readUInt32LE(2)!==0xc19085d5||
               packet.readUInt32LE(6)!==13||packet.at(-1)!==0)throw Error('Invalid A729');
            trained=true;
            this.#peer.send(packet);
            return true;
          },
          send:(sequence,command,target)=>{
            if(submitted||typeof command!=='string'||!/^me_reckless_stimulation_[1-6]$/.test(command)||target!==0||
                fresh&&command!=='me_reckless_stimulation_1'||
                !Number.isSafeInteger(sequence)||sequence<=0x40000000||sequence>=0x80000000||
                sequence!==((this.#sequence+1)|0x40000000))throw Error('Invalid self action');
            submitted=true;
            this.#peer.send(wire.self725(this.#actor.id,(++this.#sequence)|0x40000000,command));
            return true;
          }
        });}\`)
    }
`)
splice("    gameplay ? import(new URL('lib/entities.js'",'// A destroyed',`
    import(new URL('lib/entities.js',base)),import(new URL('lib/login.js',base)),import(new URL('lib/status.js',base)),import(new URL('lib/world-messages.js',base))])
}
`)
swap("  mark('reply', {challenge, port: peer.address().port})",
     "  samples++; mark('reply', {challenge, port: peer.address().port})")
splice('// A private random marker','  const target = {host:',`
async function start({root,hashes,profile,task,entry766}){
  const fresh=task?.scope766==='C766AUTO'
  check(fresh||entry766===undefined)
  const entry=fresh?pending766(task,entry766):undefined
  check(isDeepStrictEqual(hashes,pins)&&typeof root==='string'&&root.startsWith('/'))
  const [{exchange},{World},entities,reader,{readPool},messages]=await loadLibrary(root,pins,fresh?"fresh766":true)
  game=globalThis.studioGame=globalThis.bind727(task,profile,entities.EntityIndex,{...reader,readPool},messages,step723)
`)
splice('      const prior = phase',"      if (phase === 'leaving'",`
      const prior=phase
      phase=e.phase
      game.state?.(e)
      if(game.palace&&game.fresh766&&!stopping&&!checking&&
         phase==='loading'&&['loading','ready'].includes(prior)){
        if(!game.arrival(e))return fail('placement')
        count=0
        pending=undefined
        return
      }
      if(game.palace&&game.fresh766&&prior==='loading'&&phase==='ready'&&step===phases.length){
        if(e.scene!=='terrain/'+profile.scene+'.trn'||!Array.isArray(e.position)||
           e.position.length!==3||!e.position.every(Number.isFinite))return fail()
        if(stopping)leave()
        return
      }
`)
splice('          ((direct ? game.acceptsScene', '           e.position.length',
       "          (e.scene === 'terrain/' + profile.scene + '.trn' && Array.isArray(e.position) &&\n")
swap('((direct || flight) ? !announcedObjects : !game?.crossed?.())','!announcedObjects')
splice('    } else if(game?.attachComparison','  } catch { fail() }',`
    } else if(line==='leave')leave()
    else if(!stopping&&checking&&pendingQuest&&line.startsWith('quest-reply '))pendingQuest(JSON.parse(line.slice(12)))
    else if(!stopping&&checking&&approved&&line.startsWith('setup-yes '))approved(JSON.parse(line.slice(10)))
    else if(!stopping&&checking&&approved&&line.startsWith('medic-yes '))approved(JSON.parse(line.slice(10)))
    else if(!checking&&!stopping&&!challenge&&phase==='ready'&&line.startsWith('next ')){
      checking=true
      advance(JSON.parse(line.slice(5))).then(result=>{
        checking=false
        if(!stopping&&!ended)mark('step',result)
      }).catch(fail)
    } else {
      check(!stopping&&!checking&&samples<2&&!challenge&&/^[a-f0-9]{32}$/.test(line)&&
        (phase==='ready'&&count>0||game.palace&&game.fresh766&&step===phases.length&&(phase==='loading'||phase==='ready'&&game.boarding())))
      challenge=line
    }
`)
swap("  if (!failed) mark('failed')", "  if (!failed) mark('failed',{reason:['phase','population','actor','placement','control'].includes(arguments[0])?arguments[0]:'other'})")
swap('queueMicrotask(fail)',"queueMicrotask(()=>fail('actor'))")
swap('if (!valid) return fail()', "if (!valid) return fail('phase')")
swap('!game?.boarding?.())) return fail()', "!game?.boarding?.())) return fail('population')")
swap('  } catch { fail() }', "  } catch { fail('control') }")
swap('  world.start({host: target.host, gamePort: expected})','  entry?.(world)\n  world.start({host: target.host, gamePort: expected})')
swap('  stopping = true','  globalThis.studioInput766?.close()\n  stopping = true')
swap('  ended = true','  globalThis.studioInput766?.close()\n  ended = true')
globalThis.bind727=bind
registerHooks({load(url,context,next){
  if(url===worker.href)return {format:'module',source,shortCircuit:true}
  return next(url,context)
}})
await import(worker.href)
