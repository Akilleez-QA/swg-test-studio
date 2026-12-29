// One private ordinary peer. Its caller authenticates the assignment and
// the independent target, weapon, cone and stance observations. No selection.
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
import {registerHooks} from 'node:module'
import {isDeepStrictEqual} from 'node:util'
import {pending616} from './jedi_entry616.mjs'
import {activity605} from './jedi_input605.mjs'
import {jedi442} from './jedi442.mjs'
import {deferred501} from './jedi_deferred501.mjs'
import {arrival707} from './jedi_arrival707.mjs'
import {loginPages} from './login423.mjs'
import {bMode} from './swg_test_studio/b_mode.mjs'
import {combatEvent} from './swg_test_studio/combat_event.mjs'
import {tradeEvent} from './swg_test_studio/trade_wire.mjs'

const need=ok=>{if(!ok)throw Error('Invalid Jedi operation')}
const digest=(v,n=64)=>typeof v==='string'&&v.length===n&&/^[a-f0-9]+$/.test(v)&&!/^0+$/.test(v)
const exact=(v,keys)=>v&&typeof v==='object'&&Object.keys(v).length===keys.length&&keys.every(k=>Object.hasOwn(v,k))
const keys='kind mode id tester slot attempt scope build generation expires npc weapon action'.split(' ')
const indexed=new Set(['object','baselines','details','parent','motion','transform'])
const optional=b=>b===null||typeof b==='boolean'
const slots='alpha beta gamma delta epsilon zeta eta theta iota kappa'.split(' ')

function peer442(task,profile,Index,reader,comparisonScope){
  need(exact(task,keys)&&task.kind==='ordinary'&&task.mode==='jedi442'&&
    ['W2','W3','W7','W8'].includes(task.tester)&&slots.includes(task.slot)&&
    profile.scene==='tatooine'&&digest(task.attempt,32)&&digest(task.generation)&&
    digest(task.scope)&&digest(task.build)&&Number.isSafeInteger(task.expires)&&Date.now()<task.expires*1000)
  const {npc,weapon,generation}=task,actor=profile.characterId
  let {action,scope}=task
  if(comparisonScope!==undefined)need(task.id==='P02-89-saber-flurry'&&action==='fs_dm_1'&&
    task.tester==='W3'&&task.slot==='beta'&&digest(comparisonScope)&&comparisonScope!==scope)
  const buff=action==='fs_saber_reflect_buff',cone=/^fs_dm_cc_crit_[1-5]$/.test(action)
  need(task.id==='P02-89-saber-flurry'&&/^fs_(flurry|dm)_[1-7]$/.test(action)||
       task.id==='P03-90-jedi-threat'&&(cone||buff||/^fs_dm_[1-7]$/.test(action)))
  const entities=new Index(),ids=[actor,npc,weapon],mode={},notices=loginPages({serverClose:true})
  const retired=new Set()
  const {opcode}=reader,baseline=opcode('BaselinesMessage'),delta=opcode('DeltasMessage')
  let scene,bus,stopped=false,modeError,ownerLife,pvpLife,attackable=false,issued=false,gate,approval,snapshot
  const stop=()=>{stopped=true}
  const live=o=>o?.present===true&&o.ready===true&&o.visible!==false&&Number.isSafeInteger(o.life)&&o.life>0&&!retired.has(o.id)
  const stamp=()=>ids.map(id=>entities.get(id)?.life)
  const command=()=>({scope,actor,npc,weapon,action,actionCrc:opcode(action)})
  let pin=command(),pvp,priorSequence=0
  function status(){
    const [self,target,item]=ids.map(id=>entities.get(id))
    const ordinary=modeError==='owner-admin'?false:!modeError&&mode.current&&ownerLife===self?.life?true:null
    const learned=ordinary===true?mode.current.entries.get(action)>0:null
    const actor_live=live(self)&&self.parent==='0',npc_live=live(target)&&target.parent==='0'
    const weapon_direct=live(item)&&item.parent===actor
    const hostile=npc_live&&attackable&&target.life===pvpLife
    const unexpired=Date.now()<task.expires*1000
    const eligible=!!(scene&&bus&&!stopped&&!notices.blocked()&&unexpired&&ordinary&&learned&&
      actor_live&&hostile&&weapon_direct)
    return {eligible,ordinary,learned,scene:!!scene,bound:!!bus,actor_live,npc_live,weapon_direct,
      attackable:hostile,unexpired,stopped}
  }
  const current=()=>({...status(),scene,generation,actor:entities.get(actor),npc:entities.get(npc),
    weapon:entities.get(weapon),learned:mode.current?.entries,pvp,inRange:approval?.inRange,
    lineOfSight:approval?.lineOfSight,isolatedCone:approval?.isolatedCone,inStance:approval?.inStance})
  const createAdapter=()=>jedi442({...pin,opcode,current,
    typed:make=>bus.send(make,gate),
    authorize:row=>!!approval&&isDeepStrictEqual(gate,row)&&isDeepStrictEqual(snapshot,stamp())&&status().eligible})
  let adapter=createAdapter()
  function raw(packet,event){
    if(stopped)return
    try{
      if(tradeEvent(packet))return stop()
      const op=packet.readUInt32LE(2)
      if((op===baseline||op===delta)&&String(packet.readBigInt64LE(6))===actor){
        need(packet.length>=19&&packet.toString('latin1',14,18)==='OERC')
        if(packet[18]===4){
          const self=entities.get(actor)
          need(scene&&self?.present&&(!ownerLife||self.life===ownerLife))
          ownerLife=self.life
          modeError=bMode(packet,reader,!!mode.current,mode)
          if(modeError)return stop()
        }
      }
      if(op===0x08a1c126){
        const row=combatEvent(packet,actor)
        if(row?.target===npc){
          pvpLife=entities.get(npc)?.present?entities.get(npc).life:null
          pvp={packet:Buffer.from(packet),life:pvpLife}
          attackable=row.youCanAttack&&!row.isPlayer
          if(row.isPlayer)return stop()
        }
      }
      adapter.raw(packet)
      if(event?.type==='scene'){
        need(!scene&&event.scene==='terrain/tatooine.trn')
        scene=event.scene
      }else if(event?.type==='logout')stop()
      else if(event?.type==='page'||event?.type==='pageClose'){
        notices.receive(event,!issued)
      }else if(indexed.has(event?.type)&&ids.includes(event.id)){
        const old=entities.get(event.id)
        if(event.type==='object'&&(!event.present||old?.present)){
          retired.add(event.id)
          return stop()
        }
        entities.apply(event)
      }
      if(gate&&(!status().eligible||!isDeepStrictEqual(snapshot,stamp())))stop()
    }catch{stop()}
  }
  function begin(){
    need(!issued)
    issued=true
    if(!status().eligible||adapter.observation().fault)return null
    const index=bus.next()
    need(Number.isInteger(index)&&index>priorSequence&&index<0x40000000)
    snapshot=stamp()
    gate=Object.freeze({...pin,sequence:index|0x40000000})
    return gate
  }
  function send(reply){
    const flags=['legalNpc','weaponReady','inRange','lineOfSight','isolatedCone','inStance']
    if(!gate||!exact(reply,[...Object.keys(gate),...flags])||
       !Object.keys(gate).every(k=>reply[k]===gate[k])||!flags.every(k=>optional(reply[k]))||
       !reply.legalNpc||!reply.weaponReady||reply.inRange===false||reply.lineOfSight===false||
       (cone&&reply.isolatedCone!==true)||(buff&&reply.inStance!==true)||!status().eligible||
       !isDeepStrictEqual(snapshot,stamp())||bus.next()!==(gate.sequence&0x3fffffff)){
      stop()
      return {sent:false,sequence:null}
    }
    approval=reply
    try{return {sent:true,sequence:adapter.send()}}
    catch{stop();return {sent:false,sequence:adapter.observation().sequence}}
    finally{approval=undefined;gate=undefined}
  }
  let frame,cursor=0
  function observe(offset){
    if(offset===undefined){
      frame=adapter.observation()
      if(stopped&&!frame.fault)frame.fault='identity'
      cursor=0
    }else need(offset===cursor&&cursor>0&&cursor<frame.displays.length)
    const displays=frame.displays.slice(cursor,cursor+8)
    cursor+=displays.length
    return {...frame,displays,...(cursor<frame.displays.length?{more:true}:{})}
  }
  function pair501(next){
    // Reuse the same index, mode, lifetime-bound PvP frame and command queue.
    // Only the per-command receipt accumulator changes. A late conflicting
    // frame between the host's last observation and the switch stops it.
    need(comparisonScope&&next===comparisonScope&&scope===task.scope&&issued&&!gate&&
      frame?.sent&&frame.ack?.result===0&&!frame.fault&&cursor===frame.displays.length&&
      isDeepStrictEqual(frame,adapter.observation())&&isDeepStrictEqual(snapshot,stamp()))
    const s=status()
    need(!s.stopped&&s.ordinary===true&&s.unexpired&&s.actor_live&&s.npc_live&&
      s.weapon_direct&&s.attackable&&s.scene&&s.bound&&!notices.blocked())
    return s.eligible&&mode.current.entries.get('fs_flurry_1')>0
  }
  function compare501(next){
    need(pair501(next))
    priorSequence=frame.sequence&0x3fffffff
    scope=next
    action='fs_flurry_1'
    pin=command()
    adapter=createAdapter()
    issued=false
    frame=undefined
    cursor=0
  }
  return {raw,begin,send,stop,observe,status,pair501,compare501,bind:ops=>{need(!bus);bus=ops}}
}

// Preserve the pinned loopback exchange, ordinary leave and both clock samples.
const worker=new URL('./swg_test_studio/parity_worker.mjs',import.meta.url)
function pinned(url,sha){
  const bytes=readFileSync(url)
  need(createHash('sha256').update(bytes).digest('hex')===sha)
  return bytes.toString('utf8')
}
const pins=pinned(new URL('parity_modules.json',worker),
  '605d958b71f98981e9041ed1d6410bdb0ad7da2a7c372ab874103ae322d66f6e')
let source=pinned(worker,'8dc04e4a64352d720af3620a7067ddc9618a07bcc68f07f57a39abf304b61a57')
function swap(before,after){
  need(source.split(before).length===2)
  source=source.replace(before,()=>after)
}
function section(start,end,replacement){
  const i=source.indexOf(start),j=source.indexOf(end,i+1)
  need(i>=0&&j>i)
  swap(source.slice(i,j),replacement)
}
globalThis.createInput605=activity605
globalThis.pending616=pending616
globalThis.peer442=(task,profile,Index,reader,entry,permit)=>{
  const arrival=arrival707(task,profile,entry,permit)
  return task.tester==='W3'&&task.slot==='beta'&&!Object.hasOwn(task,'npc')&&!Object.hasOwn(task,'weapon')
    ?deferred501(task,profile,Index,reader,peer442,arrival)
    :peer442(task,profile,Index,reader)
}
section('import { actionClient','import { createHash',`
import {isDeepStrictEqual} from 'node:util'
const pins=${pins}
let samples=0
`)
section('let scoutGate','function leave() {',`
let authorize
async function advance(data){
  check(samples===2)
  const keys=Object.keys(data)
  if(data.op==='ready501'&&game.ready501&&keys.length===1)
    return {...game.ready501(),input605:globalThis.studioInput605.snapshot()}
  if(data.op==='clear501'&&game.clear501&&keys.length===1)return game.clear501()
  if(data.op==='pair501'&&game.pair501&&keys.length===2&&keys.includes('scope'))
    return game.pair501(data.scope)
  if(data.op==='compare501'&&game.compare501&&keys.length===2&&keys.includes('scope'))
    return game.compare501(data.scope)
  if(data.op==='target501'&&game.target501&&keys.length===3&&keys.includes('npc')&&keys.includes('weapon'))
    return game.target501({npc:data.npc,weapon:data.weapon})
  if(data.op==='status'&&keys.length===1)return game.status()
  if(data.op==='observe'&&(keys.length===1||keys.length===2&&keys.includes('offset')))
    return game.observe(data.offset)
  check(data.op==='attack'&&keys.length===1)
  const request=game.begin()
  if(!request)return {sent:false,sequence:null}
  const response=await new Promise(resolve=>{
    const timer=setTimeout(()=>authorize?.(null),9000)
    authorize=value=>{clearTimeout(timer);authorize=undefined;resolve(value)}
    mark('jedi_gate',request)
  })
  if(stopping||ended)return
  return game.send(response)
}
`)
section('  scoutGate?.(false)','  stopping = true','  authorize?.(null)\n')
swap('  stopping = true','  globalThis.studioInput605?.close()\n  stopping = true')
swap('  ended = true','  globalThis.studioInput605?.close()\n  ended = true')
section("    if (gameplay === 'scout236'", "    if (path === 'lib/game-peer.js')",`
    if(path==='lib/world-messages.js'){
      check(source.split("function message(name, ...fields)").length===2)
      source+="\\nexport function studioInactivity605(inactive){if(typeof inactive!=='boolean')throw Error('Unknown inactivity');return message('28afefcc187a11dc888b001',Buffer.of(inactive?1:0))}\\n"
      check(source.split("function command(character, sequence, name, params = '', target = 0)").length===2)
      source+="\\nexport const studio442 = (a,s,c,t)=>command(a,s,c,'c',t);\\n"
    }
`)
section("      if (gameplay === 'compare209')",'    files.set(url.href',`
      const sceneReady='this.#peer.send(wire.sceneReady());'
      check(source.split(sceneReady).length===2)
      source=source.replace(receive,receive+' globalThis.studioGame.raw(packet,event);')
       .replace(sceneReady,'if(!globalThis.studioGame.arrival?.second())globalThis.studioInput605.connect(this,inactive=>{this.#peer.send(wire.studioInactivity605(inactive));return true}); '+sceneReady)
       .replace(ready,ready+\`
        globalThis.studioGame.bind({
          next:()=>this.#sequence+1,
          send:(make,gate)=>{
            const index=++this.#sequence
            const typed=make(index)
            const target=gate.action==='fs_saber_reflect_buff'?0:gate.npc
            const packet=wire.studio442(this.#actor.id,gate.sequence,gate.action,target)
            if(!typed.equals(packet))throw Error('Different command framing')
            this.#peer.send(packet)
            return index
          }
        });\`)
    }
`)
section("    gameplay ? import(new URL('lib/entities.js'",'// A destroyed',`
    import(new URL('lib/entities.js',base)),import(new URL('lib/login.js',base))])
}
`)
swap("  mark('reply', {challenge, port: peer.address().port})",
  "  samples++; mark('reply', {challenge, port: peer.address().port})")
section('// A private random marker','  const target = {host:',`
async function start({root,hashes,profile,task,entry616,arrival707}){
  check(isDeepStrictEqual(hashes,pins)&&typeof root==='string'&&root.startsWith('/'))
  const [{exchange},{World},entities,reader]=await loadLibrary(root,pins,true)
  game=globalThis.studioGame=globalThis.peer442(task,profile,entities.EntityIndex,reader,entry616,arrival707)
  globalThis.studioInput605=globalThis.createInput605(task,profile)
  const entry=globalThis.pending616(task,entry616)
`)
section('      const prior = phase',"      if (phase === 'leaving'",`
      const prior=phase
      phase=e.phase
      const arrival=globalThis.studioGame?.arrival
      if(arrival&&(phase==='loading'||phase==='ready')){
        if(stopping){leave();return}
        if(!arrival.phase(prior,e))return fail()
        if(arrival.second()){
          // Discard an in-flight sample, not its challenge. A real fresh
          // clock on this socket must match after stock World is ready.
          if(phase==='loading'){pending=undefined;count=0;return}
          if(step===phases.length)return
        }
      }
`)
section('          ((direct ? game.acceptsScene', '           e.position.length',
  "          (e.scene === 'terrain/' + profile.scene + '.trn' && Array.isArray(e.position) &&\n")
swap("  world.start({host: target.host, gamePort: expected})",
  "  entry?.(world)\n  world.start({host: target.host, gamePort: expected})")
// The validated loading event is synchronous before World sends sceneReady.
swap('      mark(phase)', `      mark(phase)
      if(!stopping&&!ended&&phase==='loading')globalThis.studioInput605.scene(world,e.scene)`)
swap('((direct || flight) ? !announcedObjects : !game?.crossed?.())','!announcedObjects')
section('    } else if(game?.attachComparison', '  } catch { fail() }',`
    } else if(line==='leave')leave()
    else if(!stopping&&checking&&authorize&&line.startsWith('jedi-yes '))authorize(JSON.parse(line.slice(9)))
    else if(!checking&&!stopping&&!challenge&&line.startsWith('next ')&&
      (phase==='ready'||(game.arrival?.second()&&phase==='loading'&&JSON.parse(line.slice(5)).op==='ready501'))){
      checking=true
      advance(JSON.parse(line.slice(5))).then(result=>{
        checking=false
        if(!stopping&&!ended)mark('step',result)
      }).catch(fail)
    } else {
      check(!stopping&&!checking&&samples<2&&!challenge&&/^[a-f0-9]{32}$/.test(line)&&
        ((phase==='ready'&&count>0)||(game.arrival&&step===phases.length&&game.clockPending())))
      challenge=line
    }
`)
registerHooks({load(url,context,next){
  if(url===worker.href)return {format:'module',source,shortCircuit:true}
  return next(url,context)
}})
await import(worker.href)
