// One authenticated P09-68 owner, from the first scene through the directed
// reply. The host feeds observe541 first, then this hook, on every frame.
// Only pass authenticated legs838.setup / landing rows. No public raw poses.
import {action825} from './action825.mjs'
import {cache825} from './cache825.mjs'
import {draci829} from './draci829.mjs'
import {journal464} from './journal464.mjs'
import {transport825} from './transport825.mjs'
import {approach838} from './approach838.mjs'
import {loginPages} from './login423.mjs'
import {tradeEvent} from './swg_test_studio/trade_wire.mjs'
import {combat6} from './comm_client289.mjs'
import {skipEquipment484} from './equipment484.mjs'
import {complete3} from './quest_world541.mjs'

const scene='terrain/tatooine.trn'
const cave='object/building/tatooine/cave_tatooine_legacy_darklighter.iff'
const pad='object/tangible/quest/legacy_darklighter_pallet1_datapad.iff'
const indexed=new Set(['object','baselines','cell','details','parent','motion','transform'])
const id=v=>typeof v==='string'&&/^[1-9][0-9]{0,18}$/.test(v)&&BigInt(v)<2n**63n
const vector=v=>Array.isArray(v)&&v.length===3&&v.every(Number.isFinite)
const distance=(a,b)=>vector(a)&&vector(b)?Math.hypot(...a.map((x,i)=>x-b[i])):Infinity
const live=o=>o?.ready===true&&o.present===true&&o.visible!==false
const used=new WeakSet()
class Block extends Error {}
function need(ok,code){if(!ok)throw new Block(code)}

export function cacheClient838({actor,route,reader,messages,EntityIndex,observer,peer,guard,self,
  verifyPosition,sleep,pages=loginPages({serverClose:true,expertiseReset:true})}){
  need(id(actor)&&peer?.actor===actor&&['Imperial','Rebel'].includes(route)&&
    [guard,self,peer.send,peer.nextCommand,observer?.current,observer?.hazard,
     messages?.menuRequest,messages?.movement,messages?.notifyMenu,messages?.startConversation,
     messages?.answerConversation,messages?.abandon825].every(f=>typeof f==='function'),'binding')
  const identity=observer.current().peer
  need(identity&&typeof identity==='object'&&!used.has(identity),'owner')
  used.add(identity)
  const templates=new Map()
  for(const name of [cave,pad]){
    const shared=name.slice(0,name.lastIndexOf('/')+1)+'shared_'+name.slice(name.lastIndexOf('/')+1)
    for(const key of [shared,reader.opcode(shared)]){
      need(!templates.has(key),'template-collision')
      templates.set(key,name)
    }
  }
  const index=new EntityIndex(v=>templates.get(v))
  const base=reader.opcode('BaselinesMessage'),delta=reader.opcode('DeltasMessage')
  const combat=new WeakMap()
  let closed=false,leaving=false,issue=null,loaded=false,walking,approached,setup,pose,landing,confirmation
  let speakerLife,ownerLife,requestStage,waiting=null,cellLives
  const action=action825({actor,route,reader,index,journal464,cache825,draci829,
    verifyPosition(kind,row,binding){
      need(row===pose&&kind===pose.kind,'wrong-proof')
      if(verifyPosition)need(verifyPosition(kind,structuredClone(row),binding)===true,'proof')
      if(kind==='entry')return {...row,revision:binding.revision}
      if(kind==='return')return row
      const t=terminal()
      return {...row,cell:t.cell,building:t.building,building_template:t.building_template,
        target_template:t.template}
    }})
  function safe(){
    return !issue&&!closed&&!leaving&&!action.read().issue&&!transport.read().issue&&
      peer.actor===actor&&guard()===true&&!pages.blocked()&&!observer.hazard()
  }
  const transport=transport825({actor,route,wire:messages,current,
    nextCommand:()=>peer.nextCommand(),send(packet){
      need(safe(),'control')
      const queued=peer.send(packet)
      return queued===true||queued===undefined
    }})
  function read(){
    const result=action.read(),wire=transport.read()
    const fault=issue??wire.issue??result.issue
    return {...result,issue:fault,waiting:fault?null:waiting,approach:walking?.report()??null,
      transport:wire,measured:!fault&&result.measured,response:fault?null:result.response}
  }
  function stop(){
    if(!closed){closed=true;walking?.stop();transport.stop();action.stop()}
    return read()
  }
  function beginLeave(){
    leaving=true
    // A late packet may only contradict an existing match. An interrupted
    // round cannot acquire a result after control has been surrendered.
    if(!read().measured)stop()
  }
  function fail(e){
    issue??=e instanceof Block?e.message:'unverified'
    return stop()
  }
  function pending(){return closed||landing?null:action.pending()}
  function check(){
    const c=observer.current(),a=index.get(actor)
    need(leaving?!observer.hazard():safe(),'control')
    // Stock voluntary leave sits before logout. Only an already measured,
    // passive owner can receive that transition. No action is available.
    const posture=c.posture===0||leaving&&action.read().measured&&c.posture===8
    need(loaded&&c.peer===identity&&c.connected===true&&c.epoch===1&&c.scene===scene&&
      c.actor===actor&&c.ordinary===true&&c.combat===false&&c.piloting===false&&
      c.ready===true&&posture&&live(a)&&a.life===ownerLife,'owner')
    need(c.parent===a.parent&&distance(c.position,a.position)<.001,'self')
    return a
  }
  // Parse a masked combat field on CREO6 even when the stock projection
  // omits it. A malformed update invalidates just this lifetime, never a
  // neighboring creature. A positive state on either stream disqualifies it.
  function creature(packet,e){
    if(!packet||packet.length<19)return
    const op=packet.readUInt32LE(2)
    if((op!==base&&op!==delta)||packet.toString('ascii',14,18)!=='OERC'||
       ![3,6].includes(packet[18]))return
    const o=index.get(String(packet.readBigInt64LE(6)))
    if(!o?.present||o.id===actor)return
    const c=combat.get(o)??{}
    combat.set(o,c)
    try{
      need(packet.length>=25&&packet.readUInt16LE(0)===5&&
        packet.readUInt32LE(19)===packet.length-23,'frame')
      const r=new reader.Reader(packet.subarray(23)),change=op===delta
      if(packet[18]===6){
        need(change===(c.fight!==undefined),'combat-order')
        const flag=combat6(r,change,(r,n)=>skipEquipment484(r,base,n))
        if(flag!==undefined)c.fight=flag
        need(e?.fields?.inCombat===undefined||e.fields.inCombat===c.fight,'combat')
      }else{
        need(change===(c.states!==undefined),'state-order')
        if(change)complete3(r)
        if(e?.fields?.states!==undefined)c.states=BigInt(e.fields.states)
        need(c.states!==undefined,'states')
      }
    }catch{c.invalid=true}
  }
  function draci(){
    const o=index.get(setup.speaker)
    if(!live(o))return null
    const c=combat.get(o)
    need(!c?.invalid&&o.parent==='0'&&vector(o.position)&&
      Math.hypot(o.position[0]+304.11,o.position[2]+6940.35)<=8.001,'speaker')
    if(c?.fight===undefined||c.states===undefined)return null
    need(!c.fight&&!(c.states&2n)&&o.inCombat!==true&&![13,14].includes(o.posture),'speaker-combat')
    const d=distance(approached.world,o.position)
    need(d>0&&d<5,'speaker-range')
    if(pose.kind==='return')need(pose.target===o.id&&Math.abs(d-pose.distance)<=.15,'return-range')
    speakerLife??=o.life
    need(speakerLife===o.life,'speaker-life')
    return {id:o.id,life:o.life,world:o.position,combat:false,in_range:true}
  }
  function terminal(){
    const item=index.get(pose.target),cell=index.get(pose.parent),building=index.get(cell?.parent)
    if(!live(item)||!live(cell)||!live(building))return null
    need(cell.index===11&&building.parent==='0'&&building.template===cave&&
      item.parent===cell.id&&item.template===pad&&
      distance(item.position,[44.5428,-81.0157,-236.401])<=.12,'terminal')
    for(const other of index.values())if(other!==item&&other.parent===cell.id&&
      other.present&&other.template===pad)throw new Block('terminal-collision')
    const d=distance(item.position,pose.local)
    need(d>0&&d<5&&Math.abs(d-pose.distance)<=.15,'terminal-range')
    const lives=[item.life,cell.life,building.life]
    cellLives??=lives
    need(lives.every((v,i)=>cellLives[i]===v),'terminal-life')
    return {id:item.id,life:item.life,parent:item.parent,local:item.position,cell:cell.index,
      template:item.template,building:building.id,building_template:building.template}
  }
  function current(){
    const a=check(),log=action.read()
    need(approached&&a.parent===pose.parent,'location')
    if(pose.kind!=='entry')need(distance(a.position,pose.local)<=.12,'location')
    const n={...log,...approached,parent:a.parent,positioning:pose}
    if(a.parent==='0'){
      n.draci=draci()
      if(confirmation)n.confirm=confirmation
    }else{
      n.world=pose.world
      n.local=a.position
      if(log.stage==='terminal'){
        n.terminal=terminal()
        n.cell=n.terminal?.cell
      }
    }
    return n
  }
  function receive(packet,e){
    if(closed)return
    try{
      if(packet){
        need(!tradeEvent(packet),'trade')
        const op=packet.readUInt32LE(2)
        if(op===reader.opcode('SuiCreatePageMessage')||op===reader.opcode('SuiUpdatePageMessage'))
          need(e?.type==='page'&&packet.readUInt16LE(0)===2,'page')
      }
      if(e?.type==='scene'){need(!loaded&&e.scene===scene,'scene');loaded=true}
      if(e?.type==='logout')return stop()
      if(e?.type==='page'||e?.type==='pageClose'){
        pages.receive(e,!walking)
        need(!pages.blocked(),'page')
      }
      if(indexed.has(e?.type)){
        if(e.id===actor&&e.type==='object')need(e.present&&!index.get(actor)?.present,'owner-life')
        if(index.apply(e)===false)need(e.type==='motion','entity')
      }
      creature(packet,e)
      action.receive(packet,e)
      walking?.receive(e)
      const log=action.read()
      if(log.issue)throw new Block(log.issue)
      const walkingIssue=walking?.report().issue
      if(walkingIssue)throw new Block(walkingIssue)
      if(approached){
        check()
        const transfer=action.pending()&&!requestStage
        if(!transfer&&e?.id===actor){
          need(e.parent==null||e.parent===pose.parent,'correction')
          if(e.position){
            const point=pose.kind==='entry'?approached.world:pose.local
            need(distance(point,e.position)<=.12||e.type==='motion'&&
              vector(e.position)&&e.position.every((v,i)=>Math.abs(v-point[i])<=.251),'correction')
          }
        }
        if(!transfer&&speakerLife&&pose.parent==='0'&&e?.id===setup.speaker)
          need(draci(),'speaker-life')
      }
      if(!transport.receive(e?.type==='page'?undefined:e))throw new Block(transport.read().issue)
    }catch(e){fail(e)}
  }
  async function approach(s){
    if(closed)return read()
    try{
      need(!walking&&id(s?.speaker)&&s.speaker!==actor&&s.actor===actor,'setup')
      setup=pose=structuredClone(s)
      ownerLife=index.get(actor)?.life
      check()
      walking=approach838({actor,route,setup,observer,peer,messages,action,self,guard:safe,sleep})
      const report=await walking.run()
      need(report.complete&&!report.issue,report.issue??'approach')
      approached=walking.facts()
    }catch(e){return fail(e)}
    return read()
  }
  function land(p){
    if(closed)return read()
    try{
      const b=pending()
      need(safe()&&b&&p?.kind===b.kind&&p.revision===b.revision&&p.previous===b.previous&&
        p.recipe===b.recipe&&p.sight===true&&p.clear===true&&p.floor===true&&p.posture===0&&
        p.scene==='tatooine'&&id(p.target)&&p.target!==actor&&vector(p.world)&&vector(p.local)&&
        p.distance>0&&p.distance<5&&Number.isFinite(p.distance)&&p.observed_ms>pose.observed_ms&&
        ['actor','attempt','generation','nonce','request_sha'].every(k=>p[k]===setup[k]),'leg')
      need(b.kind==='terminal'?id(p.parent)&&p.target!==setup.speaker:
        p.parent==='0'&&p.target===setup.speaker&&distance(p.world,approached.world)<=.12,'leg-target')
      pose=landing=structuredClone(p)
      waiting='landing'
      return read()
    }catch(e){return fail(e)}
  }
  function advance(){
    if(closed||action.read().measured)return read()
    try{
      const a=check(),log=action.read()
      need(approached,'order')
      waiting=null
      if(action.pending()){
        if(!landing){waiting='leg';return read()}
        if(a.parent!==pose.parent||distance(a.position,pose.local)>.12){
          need(!requestStage,'location')
          waiting='landing';return read()
        }
        if(pose.kind==='return')approached={...approached,world:pose.world}
      }
      const n=current()
      const kind=log.stage==='terminal'?'use':log.stage==='draci'||
        log.stage==='removal'&&log.removed?'converse':null
      if(n.parent==='0'&&!n.draci||kind==='use'&&!n.terminal){
        need(!requestStage&&!speakerLife,'target-life')
        waiting='target';return read()
      }
      if(kind&&!requestStage){
        need(transport.request(kind),transport.read().issue??'menu')
        requestStage=log.stage
      }
      const facts=transport.facts()
      need(facts,transport.read().issue??'facts')
      const after=action.advance(facts,transport.send)
      if(after.issue)throw new Block(transport.read().issue??after.issue)
      if(log.stage!==after.stage){
        requestStage=undefined
        if(after.stage==='terminal')speakerLife=undefined
        if(!action.pending())landing=undefined
      }
    }catch(e){return fail(e)}
    return read()
  }
  function confirm(input){
    if(closed)return read()
    if(confirmation||action.read().stage!=='prompt')return fail(new Block('confirmation'))
    confirmation=structuredClone(input)
    const result=advance()
    confirmation=undefined
    if(!result.issue&&result.stage!=='removal')return fail(new Block('confirmation'))
    return result
  }
  return Object.freeze({receive,approach,land,advance,confirm,pending,read,beginLeave,stop})
}
