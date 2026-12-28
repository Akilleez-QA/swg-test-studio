// C766AUTO SWG-89. Reuse the pinned login, receipt correlation and ordinary
// leave. Only one fresh actor and one NPC/weapon pair are accepted. There
// is no legacy entry control, skill grant, setup input or stance command.
import {createHash} from 'node:crypto'
import {readFileSync} from 'node:fs'
import {registerHooks} from 'node:module'

const need=ok=>{if(!ok)throw Error('Unverified fresh Jedi context')}
const sha=x=>createHash('sha256').update(x).digest('hex')
const key=x=>sha(JSON.stringify(x))
const url=name=>new URL('./'+name+'.mjs',import.meta.url)
const worker=url('jedi_worker442'), deferred=url('jedi_deferred501'), arrival=url('jedi_arrival707')
const valid=v=>typeof v==='string'&&/^[a-f0-9]{64}$/.test(v)&&!/^0+$/.test(v)

export function context(task,profile){
  need(task?.scope766==='C766AUTO'&&task.kind==='ordinary'&&task.plan_kind==='protocol'&&
    task.id==='Controller-P02-89'&&task.mode==='jedi89'&&task.scene==='tatooine'&&
    ['W2','W3','W7','W8'].includes(task.tester)&&/^qa(0[1-9]|10)$/.test(task.slot)&&
    /^[a-f0-9]{32}$/.test(task.attempt)&&!/^0+$/.test(task.attempt)&&
    Number.isSafeInteger(task.expires)&&task.expires*1000>Date.now()&&
    ['scope','digest','generation','setup','player_utility','build'].every(k=>valid(task[k]))&&
    !['action','weapon','npc','entry616','arrival707','command'].some(k=>Object.hasOwn(task,k)))
  const {characterId,scene,username}=profile
  need(scene===task.scene&&/^qa[0-9a-z]{13}$/.test(username)&&typeof characterId==='string'&&
    /^[1-9][0-9]{0,18}$/.test(characterId)&&BigInt(characterId)>1n&&BigInt(characterId)<2n**63n&&
    task.actor_binding===key(['object',characterId])&&task.profile===key({characterId,scene,username}))
  const scopes=['base','strike','flurry'].map(step=>key(['A766',task.digest,task.attempt,step]))
  const {kind,id,mode,tester,slot,attempt,build,generation,expires}=task
  return {kind,id,mode,tester,slot,attempt,build,generation,expires,scope:scopes[0],
    action:'fs_flurry_1',comparisonScope:scopes.slice(1)}
}

// Adapt the pinned SWG-89 peer at exact source boundaries. The original
// operator and its two-command approval remain unchanged on disk.
function edit(path,pin){
  let s=readFileSync(path,'utf8')
  need(sha(s)===pin)
  const replace=(a,b)=>{need(s.split(a).length===2);s=s.replace(a,()=>b)}
  const region=(a,b,v)=>{
    const i=s.indexOf(a),j=s.indexOf(b,i+1)
    need(i>=0&&j>i);replace(s.slice(i,j),v)
  }
  return {replace,region,value:()=>s}
}
function peerSource(){
  const {replace:r,region,value}=edit(worker,'206a177631f5e52ed5e02890d24b71511bb7ccdf12cc9cae4e3ed6af3ac62096')
  region('import {pending616}', 'import {jedi442}', "import {pending766,world766} from './fresh_input.mjs'\n")
  region("globalThis.createInput605=", "globalThis.peer442=", "globalThis.pending766=pending766\nglobalThis.world766=world766\n")
  r("ready501(),input605:globalThis.studioInput605.snapshot()","ready501()")
  r("async function start({root,hashes,profile,task,entry616,arrival707})",
    "async function start({root,hashes,profile,task,entry766})")
  region('  globalThis.studioInput605=globalThis.createInput605', "section('      const prior = phase",`
  globalThis.entry766=globalThis.pending766(task,entry766)
\`)
`)
  r("  entry?.(world)","  globalThis.entry766(world)")
  r("  globalThis.studioInput605?.close()\\n  stopping = true","  globalThis.entry766?.close()\\n  stopping = true")
  r("  globalThis.studioInput605?.close()\\n  ended = true","  globalThis.entry766?.close()\\n  ended = true")
  region("swap('      mark(phase)'","swap('((direct || flight)","")
  region("      source+=\"\\\\nexport function studioInactivity605", "      check(source.split(\"function command", "")
  region("      const sceneReady=", "       .replace(ready,ready+",`
      source=globalThis.world766(source)
      source=source.replace(receive,receive+' globalThis.studioGame.raw(packet,event);')
`)
  r("notices=loginPages({serverClose:true})","notices=loginPages({serverClose:true,expertiseReset:true})")
  r("task.mode==='jedi442'","task.mode==='jedi89'")
  r("slots.includes(task.slot)","/^qa(0[1-9]|10)$/.test(task.slot)")
  region('  if(comparisonScope!==undefined)','  const entities=',`
  need(task.id==='Controller-P02-89'&&action==='fs_flurry_1'&&
    comparisonScope.length===2&&comparisonScope.every(s=>digest(s))&&
    new Set([scope,...comparisonScope]).size===3)
  const buff=false,cone=false
  let index=0
`)
  r("need(comparisonScope&&next===comparisonScope&&scope===task.scope&&issued&&!gate&&",
    "need(index<2&&next===comparisonScope[index]&&issued&&!gate&&")
  r("return s.eligible&&mode.current.entries.get('fs_flurry_1')>0",
    "return s.eligible&&['fs_flurry_1','fs_dm_1'].every(a=>mode.current.entries.get(a)>0)")
  r("action='fs_flurry_1'","action=++index===1?'fs_dm_1':'fs_flurry_1'")
  // Both ranks must be current before any attack. No fallback to an
  // automatically queued command or higher/lower rank.
  r('mode.current.entries.get(action)>0:null',
    "['fs_flurry_1','fs_dm_1'].every(a=>mode.current.entries.get(a)>0):null")
  r('  function status(){',`
  function healthy(){
    return [[actor,24],[npc,90]].every(([id,level],i)=>{
      const e=entities.get(id),h=e?.attributes?.values,m=e?.maxAttributes?.values
      const pos=e?.position
      return !!(e?.level===level&&e.inCombat===false&&
        pos?.length===3&&pos.every(Number.isFinite)&&Math.hypot(pos[0]-site.x,pos[2]-site.z-3*i)<.25&&
        (e.speed===undefined||e.speed===0)&&Number.isInteger(h?.[0])&&h[0]===m?.[0]&&
        h[0]===(i===0?site.actorHealth:site.npcHealth)&&
        (i===1||Number.isInteger(h[2])&&h[2]>0&&h[2]===m[2]))
    })
  }
  function status(){`)
  r('return {raw,begin,send,stop,observe,status,pair501','return {raw,begin,send,stop,observe,status,healthy,pair501')
  r('actor_live&&hostile&&weapon_direct)','actor_live&&hostile&&weapon_direct&&(!gate||healthy()))')
  r("function peer442(task,profile,Index,reader,comparisonScope)", "function peer442(task,profile,Index,reader,comparisonScope,site)")
  r("if(data.op==='target501'&&game.target501&&keys.length===3&&keys.includes('npc')&&keys.includes('weapon'))",
    "if(data.op==='target501'&&game.target501&&keys.length===4&&keys.includes('npc')&&keys.includes('weapon')&&keys.includes('site'))")
  r("game.target501({npc:data.npc,weapon:data.weapon})","game.target501({npc:data.npc,weapon:data.weapon,site:data.site})")
  region('  const arrival=arrival707(task',"section('import { actionClient",`
  need(entry===undefined&&permit===undefined)
  const fresh=globalThis.freshContext766(task,profile)
  return deferred501(fresh,profile,Index,reader,peer442,arrival707(fresh,profile))
}
`)
  r("import(new URL('lib/entities.js',base)),import(new URL('lib/login.js',base))])",
    "import(new URL('lib/entities.js',base)),import(new URL('lib/login.js',base)),import(new URL('lib/status.js',base))])")
  r('const [{exchange},{World},entities,reader]=','const [{exchange},{World},entities,reader,pools]=')
  r('entities.EntityIndex,reader,entry616,arrival707','entities.EntityIndex,{...reader,readPool:pools.readPool}')
  return value()
}
function deferredSource(){
  const {replace:r,region,value}=edit(deferred,'6d9ab8492f0bc893504e7d923009aafdef49a4b606eeb29398c77b7de996aa18')
  r("import {combat6} from './comm_client289.mjs'","")
  r("present:e.present,...","present:e.present,position:e.position,...")
  r("return {type,id,parent,sequence}", "return {type,id,parent,sequence,position:e.position,speed:e.speed}")
  r("exact(receipt,['npc','weapon'])", "exact(receipt,['npc','weapon','site'])")
  r("      npc=receipt.npc",`
      const {site}=receipt
      need(exact(site,['actorHealth','npcHealth','x','z'])&&
        Object.values(site).every(Number.isSafeInteger)&&site.actorHealth>0&&site.npcHealth>0&&
        Math.abs(site.x+4883)<=16&&Math.abs(site.z+5028)<=16)
      npc=receipt.npc`)
  r('},Index,reader,comparisonScope)','},Index,reader,comparisonScope,site)')
  region("  if(type==='details'","\n}",`
  if(type==='details'){
    const fields={}
    for(const k of ['visible','attributes','maxAttributes','level','inCombat'])
      if(e.fields?.[k]!==undefined)fields[k]=e.fields[k]
    if(Object.keys(fields).length)return {type,id,fields}
  }`)
  region("  if(Object.hasOwn(input,'comparisonScope'))","  const base=reader.opcode",`
  need(exact(task,keys)&&task.kind==='ordinary'&&task.mode==='jedi89'&&
    task.id==='Controller-P02-89'&&task.action==='fs_flurry_1'&&
    ['W2','W3','W7','W8'].includes(task.tester)&&/^qa(0[1-9]|10)$/.test(task.slot)&&
    profile.scene==='tatooine'&&validId(actor)&&comparisonScope?.length===2)
  let round=0
`)
  r('    const safe=second?clear501().clear:combat!==undefined&&(!(combat||states&2n)||opponent===npc)',
    '    const safe=clear501().clear&&peer.healthy()')
  r('clear:!!(ready&&current3','clear:!!(ready&&(!peer||peer.healthy())&&current3')
  r('if(!comparisonScope||second||scope!==comparisonScope||!sent||!clear501().clear)\n        return {pair:null}',
    'if(round>=2||scope!==comparisonScope[round]||!sent||!clear501().clear)return {pair:null}')
  r('if(!comparisonScope||second||scope!==comparisonScope||!sent||!clear501().clear)return {bound:false}',
    'if(round>=2||scope!==comparisonScope[round]||!sent||!clear501().clear)return {bound:false}')
  r('      second=true','      round++;second=true')
  r('(second&&!clear501().clear)','!clear501().clear')
  // Parse actual CREO6 level and current/max Health using the existing
  // pool decoder including mixed equipment updates and named effects.
  const medic=readFileSync(url('medic725'),'utf8')
  const first=medic.indexOf('function pools6('),last=medic.indexOf('function checkTask(',first)
  need(first>0&&last>first)
  const pools=medic.slice(first,last)
  r('      if(sent)peer.raw(packet,event)',`
      const envelope=packet.readUInt32LE(2)
      if((envelope===base||envelope===delta)&&packet[18]===6&&packet.toString('latin1',14,18)==='OERC'){
        const id=String(packet.readBigInt64LE(6))
        if(!peer||id===actor||id===npc){
          try{
            need(packet.readUInt16LE()===5&&packet.readUInt32LE(19)===packet.length-23)
            event={type:'details',id,fields:pools6(reader,new reader.Reader(packet.subarray(23)),envelope===delta,base)}
          }catch{
            // An invalid unrelated candidate cannot supply health proof.
            if(id===actor||id===npc)throw Error()
            event={type:'details',id,fields:{attributes:null,maxAttributes:null,inCombat:null,level:null}}
          }
        }
      }
      if(sent)peer.raw(packet,event)`)
  r('const value=combat6(new reader.Reader(packet.subarray(23)),op===delta)','const value=event.fields.inCombat')
  return "import {skipEquipment484} from './equipment484.mjs'\n"+pools+value()
}
function arrivalSource(){
  // At most one genuine same-actor setup scene replacement before binding,
  // with new server ready and owner baselines. No keypress is invented.
  const {region,value}=edit(arrival,'06a30e8de9cb11f9d726b7eb5f68f6d6af92c4f3e809fa8958d52c160ebb8a9b')
  region('  if(permit===undefined)','  let scenes=0',`
  need(task.kind==='ordinary'&&task.mode==='jedi89'&&task.id==='Controller-P02-89'&&
    task.action==='fs_flurry_1'&&profile.scene==='tatooine')
  const limit=performance.now()+Math.min(180000,task.expires*1000-Date.now())
  const timely=()=>Date.now()<task.expires*1000&&performance.now()<limit
`)
  return value()
}

export function sources(){
  return new Map([[worker.href,peerSource()],[deferred.href,deferredSource()],[arrival.href,arrivalSource()]])
}
if(import.meta.main){
  const files=sources()
  globalThis.freshContext766=context
  registerHooks({load(id,ctx,next){
    if(files.has(id))return {format:'module',source:files.get(id),shortCircuit:true}
    return next(id,ctx)
  }})
  await import(worker.href)
}
