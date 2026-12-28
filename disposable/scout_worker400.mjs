import {scoutSite589} from './site589.mjs'
// Private single-peer bridge. W7's current helper receipt and the live actor
// feed independent checks. A passive status is never an authorization.
import {createHash} from 'node:crypto'
import {armor236,supportsScout236,regularSlots236} from './swg_test_studio/armor236.mjs'
import {bMode} from './swg_test_studio/b_mode.mjs'
import {indexScout} from './swg_test_studio/scout151.mjs'
import {tradeEvent} from './swg_test_studio/trade_wire.mjs'
import {combat6} from './comm_client289.mjs'

const visible=e=>e?.present===true&&e.ready===true&&e.visible!==false
const indexed=new Set(['object','baselines','details','motion','transform','parent'])
const inventory='object/tangible/inventory/shared_character_inventory.iff'
const steps=new Map([['cancel','cancel'],['worn','equip'],['stored','unequip'],['inspect','inspect']])
const mark=(attempt,id)=>createHash('sha256').update(attempt+':'+id).digest('hex')

export function scoutPeer236(task,actor,Index,reader,sui) {
  if(task?.kind!=='ordinary'||task.mode!=='scout236'||!supportsScout236(task.piece))
    throw Error('Unsupported armor task')
  const identity=Object.freeze({...task,actor})
  const {opcode}=reader
  const base=opcode('BaselinesMessage'),delta=opcode('DeltasMessage')
  const kinds=new Map([[inventory,'inventory'],[opcode(inventory),'inventory']])
  indexScout(kinds,opcode)
  const entities=new Index(x=>kinds.get(x)),site=scoutSite589(actor)
  const tracker={},retired=new Set(),open=new Set(),priorPages=new Set()
  let bound,seenScene=false,stopped=false,transfer=false,modeError,armed,busy=false
  let audited,retiring=false,itemAbsent=null
  let combatOwner,combatValue
  const protectedEntity=e=>visible(e)&&!retired.has(e.id)
  const stop=()=>{stopped=true;client.stop()}
  const lostCombat=()=>{combatOwner=combatValue=undefined;stop()}
  const combat=e=>e===combatOwner&&protectedEntity(e)&&typeof combatValue==='boolean'?combatValue:null
  const role=()=>modeError==='owner-admin'?false:!modeError&&tracker.current?true:null
  function inventoryOfOwner(){
    const bags=[...entities.children(actor)].filter(o=>o.template==='inventory')
    if (bags.length===1&&protectedEntity(bags[0])&&bags[0].parent===actor)return bags[0]
  }
  function status(){
    const me=entities.get(actor),direct=!!inventoryOfOwner(),ordinary=role()
    const in_combat=combat(me)
    const eligible=!!(bound&&seenScene&&!stopped&&client.healthy()&&ordinary===true&&
       protectedEntity(me)&&me.parent==='0'&&in_combat===false&&[0,8].includes(me.posture)&&
       !transfer&&direct)
    return {ordinary,no_transfer:!transfer&&!busy,no_open_prompts:!open.size&&client.promptFree(),
      direct,in_combat,combat_known:in_combat!==null,eligible:eligible&&!open.size&&client.promptFree()&&!busy,
      ...(retiring?{retirement_armed:true,item_absent:itemAbsent}:{})}
  }
  function current(commitment) {
    const state=status()
    const actorLife=entities.get(actor),container=inventoryOfOwner()
    if (!armed||!container||!protectedEntity(actorLife)||!bound||!seenScene||stopped||
        actorLife.parent!=='0'||combat(actorLife)!==false||![0,8].includes(actorLife.posture)||
        state.ordinary!==true||transfer||armed.item!==commitment)return
    const candidates=[...entities.values()].filter(e=>e.present&&mark(identity.attempt,e.id)===commitment)
    if(candidates.length!==1||!protectedEntity(candidates[0]))return
    const target=candidates[0]
    const held=target.parent===container.id&&target.arrangement===-1
    const worn=target.parent===actor&&regularSlots236(identity.piece,target.arrangement)
    if(!held&&!worn)return
    // A direct, unique ID cannot itself occupy the appearance inventory.
    // The complete prior slot and no-child checks belong to W7's signed
    // snapshot. Refuse any visible contradictory custody or descendants.
    const no_children=![...entities.children(target.id)].length
    return {...identity,actorLife,container,target,ordinary:true,no_transfer:true,
      eligible:no_children,appearance_empty:true,no_children,regular_slots:held?[]:worn}
  }
  let grant
  const ops={
    equip:(...a)=>bound.equip(...a),store:(...a)=>bound.store(...a),
    attributes:(...a)=>bound.attributes(...a),answer:(...a)=>bound.answer(...a),
    get name(){return bound?.name}
  }
  const client=armor236({identity,current,sui,ops,authorize:request=>grant(request)})
  function raw(packet,event) {
    if(stopped)return
    try {
      if(tradeEvent(packet)){transfer=true;stop();return}
      const op=packet.readUInt32LE(2)
      if((op===base||op===delta)&&packet.length<14)return lostCombat()
      if((op===base||op===delta)&&packet.length>=14&&String(packet.readBigInt64LE(6))===actor){
        if(packet.length<19||packet.toString('latin1',14,18)!=='OERC'){
          modeError='owner-frame'
          return lostCombat()
        }
        else if(packet[18]===4)modeError??=bMode(packet,reader,!!tracker.current,tracker)
        else if(packet[18]===6){
          // Field 2 may be omitted by the details projection on a named
          // effect or mixed pool update. Bind the raw bit to this self only.
          const me=entities.get(actor)
          if(!seenScene||!me?.present||retired.has(actor)||packet.readUInt16LE()!==5||
             packet.length<25||packet.readUInt32LE(19)!==packet.length-23||
             event&&(event.type!=='details'||event.id!==actor))return lostCombat()
          const value=combat6(new reader.Reader(packet.subarray(23)),op===delta)
          if(op===base){
            if(combatOwner||typeof value!=='boolean')return lostCombat()
            combatOwner=me
          }else if(combatOwner!==me)return lostCombat()
          const projected=event?.fields?.inCombat
          if(projected!==undefined&&projected!==value)return lostCombat()
          if(value!==undefined)combatValue=value
        }
        if(modeError)stop()
      }
      client.raw(packet)
    }catch{lostCombat()}
  }
  function receive(e) {
    if(stopped)return
    if(e.type==='scene'){
      if(seenScene||e.scene!=='terrain/tatooine.trn')return lostCombat()
      site.scene(e)
      seenScene=true
    }
    if(e.type==='logout')return lostCombat()
    if(indexed.has(e.type)){
      if(e.type==='object'&&(!e.present||entities.get(e.id)?.present))retired.add(e.id)
      const accepted=entities.apply(e)
      site.observe(e,entities.get(actor),accepted)
      if(e.id===actor&&(!seenScene||retired.has(actor)||combatOwner&&entities.get(actor)!==combatOwner||
         e.type==='details'&&e.fields?.inCombat!==undefined&&e.fields.inCombat!==combatValue))return lostCombat()
    }
    if(retiring&&e.id===audited.id){
      if(e.type==='object'){
        if(e.present===false&&!itemAbsent&&!entities.get(e.id))itemAbsent=true
        else stop()
        return
      }
      if(itemAbsent)return stop()
      if(e.type==='parent'&&e.parent==='0')return
    }
    if(!armed){
      if(e.type==='page'){open.add(e.page);priorPages.add(e.page)}
      if(e.type==='pageClose')open.delete(e.page)
    }
    if(armed&&e.type==='page'&&priorPages.has(e.page))return stop()
    if(armed||!['page','pageClose'].includes(e.type))client.receive(e)
  }
  async function loaded(ready){
    const until=Date.now()+4000
    while(!stopped&&!transfer&&client.healthy()&&!ready()&&Date.now()<until)
      await new Promise(resolve=>setTimeout(resolve,30))
  }
  async function advance({op,stage},authorize) {
    if(op==='status'){
      if(!armed&&!busy)await loaded(()=>status().eligible)
      return status()
    }
    if(retiring)return {issue:'unavailable'}
    if(op==='retire'){
      const match=current(armed?.item)
      if(!status().eligible||!audited||stage?.action!=='audit'||stage.receipt!==audited.receipt||
          stage.piece!==identity.piece||stage.item!==armed.item||match?.target!==audited.target||
          match.target.parent!==match.container.id||!match.no_children)return {issue:'unavailable'}
      retiring=true
      return status()
    }
    if(!status().eligible||!steps.has(op)||(op!=='inspect'&&typeof authorize!=='function'))
      return {issue:'unavailable'}
    busy=true
    try {
      armed=Object.freeze({...stage})
      grant=authorize
      if(op==='cancel'||op==='inspect')await loaded(()=>current(armed.item))
      const result=await client[steps.get(op)](armed)
      if(op==='inspect'&&result.reexamined&&result.no_trade&&result.wearer_matches&&
         result.no_open_prompts&&result.no_transfer&&result.direct&&result.no_children){
        const target=current(armed.item)?.target
        if(target)audited={target,id:target.id,receipt:armed.receipt}
      }
      return result
    } finally {grant=null;busy=false}
  }
  function bind({armor}) {
    if(bound||!armor||!['equip','store','answer','attributes'].every(key=>typeof armor[key]==='function'))
      return stop()
    bound=armor
  }
  function site589(){
    const me=entities.get(actor)
    return site.report(me,bound&&seenScene&&!stopped&&!transfer&&role()===true&&
      protectedEntity(me)&&combat(me)===false&&client.healthy())
  }
  return Object.freeze({raw,receive,bind,stop,advance,site589})
}
