import {pairGroup} from './ordinary_pair_group.mjs'
import {collectionFirsts} from './ordinary_firsts.mjs'
import {itemCustomization} from './ordinary_customization.mjs'
import {collectionCoverage,playerFacts} from './ordinary_player.mjs'
import {questRewards} from './ordinary_quest_rewards.mjs'
import {bMode} from './swg_test_studio/b_mode.mjs'
import {receivedHits} from './ordinary_impacts.mjs'
import {incubator} from './ordinary_incubator.mjs'
import {mountedDraft,draftQuery} from './ordinary_drafts.mjs'
import {recipientMail} from './ordinary_mail.mjs'
import {records} from './ordinary_records.mjs'
import {ordinaryWork} from './ordinary_work.mjs'
import {ownerBuffs,companions} from './ordinary_creature.mjs'
import {createHash} from 'node:crypto'
import {sellerActions} from './ordinary_seller.mjs'
import {sampling,resourceFields} from './ordinary_sampling.mjs'
import {selections} from './ordinary_selection.mjs'
// One authorized ordinary World. No timer can turn a queued command into evidence.
import {ordinaryPages} from './ordinary_pages.mjs'
import {ownerAttributes} from './owner_attributes.mjs'
import {peerViews} from './ordinary_peers.mjs'
import {containerNotice} from './transfer_notice.mjs'
import {interactions} from './ordinary_interactions.mjs'
import {waypointList} from './waypoints.mjs'
import {actorFields} from './actor_fields.mjs'
const need=(ok,why)=>{if(!ok)throw Error(why)}
const valid=id=>typeof id==='string'&&/^[1-9]\d{0,18}$/.test(id)&&BigInt(id)<2n**63n
const xyz=p=>Array.isArray(p)&&p.length===3&&p.every(Number.isFinite)
const uint=n=>Number.isInteger(n)&&n>=0&&n<=0xffffffff

function transferPacket(actor,sequence,item,destination,arrangement,type,opcode){
  const command={weapon:'transferitemweapon',armor:'transferitemarmor',misc:'transferitemmisc'}[type]
  need(typeof command==='string','Unknown transfer category')
  const params=' '+destination+' '+arrangement+' 0.000000 0.000000 0.000000'
  return commandPacket(actor,sequence,item,params,command,opcode)
}
function commandPacket(actor,sequence,item,params,command,opcode){
  const out=Buffer.alloc(46+params.length*2)
  out.writeUInt16LE(5)
  out.writeUInt32LE(opcode('ObjControllerMessage'),2)
  out.writeUInt32LE(0x23,6)
  out.writeUInt32LE(278,10)
  out.writeBigInt64LE(BigInt(actor),14)
  out.writeUInt32LE(sequence,26)
  out.writeUInt32LE(opcode(command),30)
  out.writeBigInt64LE(BigInt(item),34)
  out.writeUInt32LE(params.length,42)
  out.write(params,46,'utf16le')
  return out
}

function expertisePacket(names,opcode){
  const head=Buffer.alloc(10)
  head.writeUInt16LE(3)
  head.writeUInt32LE(opcode('ExpertiseRequestMessage'),2)
  head.writeUInt32LE(names.length,6)
  return Buffer.concat([head,...names.map(name=>{
    need(/^expertise_[a-z0-9_]{1,120}$/.test(name),'Invalid rank')
    const bytes=Buffer.alloc(name.length+2)
    bytes.writeUInt16LE(name.length)
    bytes.write(name,2,'ascii')
    return bytes
  }),Buffer.of(0)])
}

export function allocation(catalog,owner,skills,names=[]){
  const {ranks,trees,points}=catalog
  need(Array.isArray(skills)&&skills.includes('expertise')&&Array.isArray(names)&&
    names.every(n=>typeof n==='string'&&Object.hasOwn(ranks,n))&&
    new Set(names).size===names.length,'Unknown or duplicate rank')
  const {level,roadmap,faction}=owner
  need(Number.isInteger(level)&&level>0&&uint(points[level])&&Array.isArray(trees[roadmap]),'Unknown profession')
  const known=new Set(skills),spent=new Map(),learned={}
  let balance=points[level]
  for(const name of known){
    if(!name.startsWith('expertise_'))continue
    const rule=ranks[name]
    need(rule,'Unrecognized learned rank')
    spent.set(rule.tree,(spent.get(rule.tree)??0)+1)
    learned[name]=rule.rank
    balance--
  }
  need(balance>=names.length,'Insufficient expertise points')
  const order=[...names].sort((a,b)=>ranks[a].tier-ranks[b].tier)
  for(const name of order){
    const r=ranks[name]
    need(!known.has(name)&&trees[roadmap].includes(r.tree)&&level>=r.level&&
      (!r.faction||faction===r.faction)&&r.tier>=1&&r.tier<=5&&
      (spent.get(r.tree)??0)>=(r.tier-1)*4&&r.requires.every(k=>known.has(k))&&
      !r.excludes.some(k=>known.has(k)),'Rank unavailable: '+name)
    known.add(name)
    spent.set(r.tree,(spent.get(r.tree)??0)+1)
  }
  return {learned,balance,order}
}

// Tangible subclasses share package 3 through the count field. A delta can
// omit count altogether. Stop at unknown siblings instead of guessing offsets.
function quantity(packet,client,appearance){
  need(packet.readUInt32LE(19)===packet.length-23,'Invalid item package')
  const delta=packet.readUInt32LE(2)===client.opcode('DeltasMessage')
  const r=new client.Reader(packet.subarray(23))
  const fields=r.u16()
  let count
  for(let i=0;i<fields;i++){
    const field=delta?r.u16():i
    if(field===9){
      count=r.int()
      if(!delta)return count
      continue
    }
    if(field===1){r.text();r.u32();r.text()}
    else if(field===2)r.wide()
    else if(field===6)appearance(r.take(r.u16()),!delta)
    else if(field===7){
      const size=r.u32()
      need(size<=8192,'Invalid item components')
      r.u32()
      for(let j=0;j<size;j++){
        const op=delta?r.byte():0
        need(op<=2,'Invalid item components')
        if(op!==2)r.u32()
      }
    }else if([0,3,4,5,8].includes(field))r.u32()
    else return count
  }
  return count
}

const responseObservers=new WeakMap()
export function ordinaryActions({peer,client,current,authorize,signal,catalog,itemInfo,noTradeTable,performanceTable,ground,readPose,renderer,onWaypoint,onImpact,onObservation,onCommandTimer,onMail,onPersonalText,onDelivery,onGameEvent,onPrompt,assets,peers=[],onPeer,tangibleTemplates=[],sceneTemplates=[],creatureTemplates=[],onCreature,onGrants,onDefenseSample,collectionSlots=[],collectionFirstKeys=[],groupPartner,onSkillState}){
  const actor=peer.actor,fields=actorFields(actor,client),objects=new Map()
  need(valid(actor)&&typeof authorize==='function'&&signal,'Missing ordinary session')
  const tangible=new Set(tangibleTemplates)
  need(Array.isArray(tangibleTemplates)&&tangible.size===tangibleTemplates.length&&tangible.size<=256&&
    tangibleTemplates.every(x=>typeof x==='string'&&/^object\/tangible\/[a-z0-9_/-]+\.iff$/.test(x)),
    'Invalid tangible templates')
  const selectedPaths=new Set(sceneTemplates)
  need(Array.isArray(sceneTemplates)&&selectedPaths.size===sceneTemplates.length&&selectedPaths.size<=256&&
    sceneTemplates.every(x=>typeof x==='string'&&/^object\/(weapon|ship)\/(?:[a-z0-9_-]+\/)*shared_[a-z0-9_-]+\.iff$/.test(x)),
    'Invalid weapon or ship templates')
  const watched=new Set(creatureTemplates),visible=new Map(),commands={}
  need(Array.isArray(creatureTemplates)&&watched.size===creatureTemplates.length&&watched.size<=256&&
    creatureTemplates.every(x=>typeof x==='string'&&/^object\/(mobile|creature)\/[a-z0-9_/-]+\.iff$/.test(x)&&
      !x.includes('/player/')),'Invalid creature templates')
  function readGrants(){
    guard()
    const {skills,revision}=fields.read(),map=commands.current
    return {actor,skills,skillRevision:revision??null,skillCount:skills?.length??null,
      commands:map?Object.fromEntries(map.entries):null,commandRevision:map?.revision??null,
      commandCount:map?.entries.size??null}
  }
  function grants(packet){
    if(!packet||packet.length<25||![1,4].includes(packet[18])||
      ![client.opcode('BaselinesMessage'),client.opcode('DeltasMessage')].includes(packet.readUInt32LE(2))||
      String(packet.readBigInt64LE(6))!==actor||packet.toString('ascii',14,18)!=='OERC')return
    const before=onGrants&&scene?readGrants():null
    fields.raw(packet)
    if(onDefenseSample&&scene&&packet[18]===4)sampleDefense('modifiers')
    if(packet[18]===4&&bMode(packet,client,!!commands.current,commands)!==null)commands.current=null
    if(before){
      const after=readGrants()
      if(after.commandRevision!==before.commandRevision||after.skillRevision!==before.skillRevision)
        onGrants({actor,order:pages.order(),before,after})
    }
  }
  const waypoints=waypointList(actor,client,onSkillState&&((receipt)=>{
    guard()
    onSkillState(receipt)
  }))
  const firsts=collectionFirsts({actor,client,guard,keys:collectionFirstKeys,onObservation})
  need(Array.isArray(collectionSlots)&&collectionSlots.length<=1024,'Invalid collection list')
  const slots=collectionSlots.map(({slotIdIndex,beginSlotId,endSlotId,counterTypeSlot})=>
    ({slotIdIndex,beginSlotId,endSlotId,counterTypeSlot}))
  let priorProgress,progressSource=null,rankSource=null,backpack=null
  function progress(source=waypoints.progressSource()){
    if(!source)return null
    const {gcw}=playerFacts({3:source})
    const vectors=[16,17].map(f=>{
      const {size,order,baseline}=source[f]
      return {slotIdIndex:f-16,bitLength:size,order,baseline}
    })
    return {actor,gcw,vectors,slots:slots.map(slot=>({...collectionCoverage(source,slot),...slot}))}
  }
  function observeProgress(source,order){
    if(!onObservation||progressSource===source)return
    progressSource=source
    const show=source?.showBackpack??null
    if(show!==backpack){
      const before=backpack
      backpack=show
      onObservation({kind:'showBackpack',actor,order,before,after:show})
    }
    const after=progress(source)
    if(JSON.stringify(after)!==JSON.stringify(priorProgress??null)){
      const before=priorProgress??null
      priorProgress=after
      onObservation({kind:'progress',actor,order,before:structuredClone(before),after:structuredClone(after)})
    }
  }
  function readProgress(){guard();return progress()}
  let scene,pose,pending,failure,lastSequence=0,lastStamp
  function guard(){
    const s=current()
    need(!failure&&!signal.aborted&&peer.actor===actor&&s?.actor===actor&&s.connected===true&&
      s.ordinary===true&&s.current===true&&scene&&s.scene===scene,'Inactive or changed session')
    return s
  }
  let impactPair
  function pairCurrent(p){
    return p&&guard().session===p.session&&readObject(p.attacker)?.lifetime===p.attackerLifetime&&
      readObject(p.target)?.lifetime===p.targetLifetime
  }
  function watchImpactPair(attacker,attackerLifetime,target,targetLifetime){
    const session=guard().session
    if(attacker===null){impactPair=null;return}
    const pair={attacker,attackerLifetime,target,targetLifetime,session}
    need(onImpact&&session&&valid(attacker)&&valid(target)&&attacker!==target&&
      actor!==attacker&&actor!==target&&uint(attackerLifetime)&&uint(targetLifetime)&&pairCurrent(pair),
      'Missing visible combat pair')
    impactPair=pair
  }
  function sequence(){
    const n=peer.nextCommand()
    need(uint(n)&&n>lastSequence,'Invalid command sequence')
    lastSequence=n
    return n
  }
  function close(reason=Error('Session ended')){
    failure??=reason
    const prior=pending
    pending=null
    prior?.reject(failure)
    observers.close()
    for(const [id,row] of visible)lost(id,row)
  }
  signal.addEventListener('abort',()=>close(Error('Authorization ended')),{once:true})
  function complete(value){
    const prior=pending
    pending=null
    prior.resolve(value)
  }
  function send(request,packet,observe,recheck,progress){
    need(!pending,'Another action is pending')
    guard()
    need(authorize(Object.freeze(request))===true,'Action not authorized')
    guard()
    recheck?.()
    pair.forming(request)
    return new Promise((resolve,reject)=>{
      pending={resolve,reject,observe,request,progress}
      try{
        const result=peer.send(packet)
        need(result===undefined||result===true,'Send denied')
        if(request.kind==='vendorInventory')onObservation?.({kind:'vendorSent',actor,request})
      }catch(e){close(e)}
    })
  }
  // Menu and SUI notifications have no correlated command queue reply.
  function submit(request,packet,recheck){
    guard()
    need(!pending&&authorize(Object.freeze(request))===true,'Action not authorized')
    guard()
    need(!pending,'Another action is pending')
    recheck()
    try{
      const result=peer.send(packet)
      need(result===undefined||result===true,'Send denied')
      return {submitted:true}
    }catch(error){close(error);throw error}
  }
  const mail=recipientMail(actor,client,guard,onMail)
  const incubation=incubator({actor,client,guard,owned,readObject,submit,onObservation,requestAttributes:id=>attributes.requestItemAttributes(id)})
  const work=ordinaryWork({actor,guard,objects,owned,client,onObservation,readObject})
  const companion=companions({actor,client,guard,objects,readObject,petId:()=>waypoints.facts()?.pet?.id})
  let modifierOrder=null,lastModifierRevision=null
  function sampleDefense(source){
    guard()
    const {modifiers,modifierRevision}=fields.read(),order=pages.order()
    if(source==='modifiers'){
      if(modifierRevision==null||modifierRevision===lastModifierRevision)return
      lastModifierRevision=modifierRevision
      modifierOrder=order
    }
    onDefenseSample({actor,scene,order,source,buffs:buffs.readBuffs(),
      modifiers,modifierRevision:modifierRevision??null,modifierOrder})
  }
  const buffs=ownerBuffs(actor,client,guard,onDefenseSample?event=>{
    sampleDefense('buffs')
    onObservation?.(event)
  }:onObservation)
  const pages=ordinaryPages({actor,client,guard,ownerLifetime:()=>ownerLife,readObject,tangibleLife,visibleContents,submit,onPrompt,onDelivery,onGameEvent,visiblePeer:id=>peers.includes(id)&&observers.readPeer(id)})
  const extra=interactions({actor,client,assets,itemInfo,noTradeTable,performanceTable,readGrants,readInventory,handState,staticIdentity:row=>attributes.staticIdentity(row),guard,sequence,objects,readItem,owned,send,
    submit,complete,commandPacket,valid,onObservation,onCommandTimer,readObject,readQuest,pages,vendorAttributes:(...args)=>attributes.vendor(...args)})
  const seller=sellerActions({actor,guard,authorize,idle:()=>!pending,pages,readObject,readStatus:extra.api.readStatus})
  const survey=sampling({actor,client,guard,send,sequence,commandPacket,complete,owned,readObject,onObservation})
  const selected=selections({actor,client,guard,submit,readObject,readQuest,onObservation})
  const rewards=questRewards({actor,assets,client,readQuest,guard,onObservation})
  if(onObservation)responseObservers.set(peer,(packet,response)=>{
    if(response)selected.responded(packet,response)
    else rewards.sent(packet)
  })
  const inventoryRows=new Map(),children=new Map()
  function inventoryChanges(id,oldParent){
    if(!onObservation||!id)return
    const row=objects.get(id)
    if(oldParent!==row?.parent){
      const prior=children.get(oldParent)
      prior?.delete(id)
      if(!prior?.size)children.delete(oldParent)
      if(row?.parent){
        if(!children.has(row.parent))children.set(row.parent,new Set())
        children.get(row.parent).add(id)
      }
    }
    const s=current()
    if(s?.actor!==actor||!s.connected||!s.ordinary||!s.current||s.scene!==scene||!valid(s.inventory))return
    const affected=new Set([id])
    for(const key of affected){
      for(const child of children.get(key)??[])affected.add(child)
      customization.changed(key,pages.order())
      const item=objects.get(key),before=inventoryRows.get(key)??null
      let parent=item?.parent
      const visited=new Set([key])
      while(parent&&parent!==actor&&parent!==s.inventory&&!visited.has(parent)){
        visited.add(parent)
        parent=objects.get(parent)?.parent
      }
      const after=item?.ready&&parent===s.inventory&&objects.get(parent)?.parent===actor?{...item}:null
      if(JSON.stringify(before)===JSON.stringify(after))continue
      if(after)inventoryRows.set(key,after)
      else inventoryRows.delete(key)
      onObservation({actor,kind:'inventory',order:pages.order(),id:key,before:before&&{...before},after:after&&{...after}})
    }
  }
  function readWaypoints(){
    guard()
    return waypoints.read()
  }
  function readWaypointProgress(){
    guard()
    return pending?.progress?.()??null
  }
  function waypoint(kind,id,input){
    const before=readWaypoints(),create=kind==='createWaypoint'
    need(before&&!pending,'Waypoints unavailable or busy')
    const request={kind,actor,player:before.player,revision:before.revision,scene}
    let params='',matches,sceneCrc
    if(create){
      const {position,name}=input
      const planet=/^terrain\/([a-z0-9_]+)\.trn$/.exec(scene)?.[1]
      need(planet&&xyz(position)&&position.every(v=>Math.abs(v)<=100000)&&
        typeof name==='string'&&name.trim()===name&&name.length>0&&name.length<=250&&
        name.isWellFormed()&&!/[\x00-\x1f\x7f]/.test(name),'Invalid waypoint')
      const coords=position.map(n=>n.toFixed(6))
      params=[planet,...coords,name].join(' ')
      request.position=Object.freeze(coords.map(n=>Math.fround(Number(n))))
      request.name=name
      sceneCrc=client.opcode(planet)
      matches=row=>row.name===name&&row.sceneCrc===sceneCrc&&
        row.position.every((v,i)=>v===request.position[i])
    }else{
      need(valid(id)&&id!==actor&&!objects.has(id)&&before.rows.some(w=>w.id===id),'Not an owned waypoint')
      request.id=id
    }
    const seq=request.sequence=sequence()
    const packet=commandPacket(actor,seq,id,params,create?'requestwaypointatposition':'serverdestroyobject',client.opcode)
    let reply
    const added=new Set()
    function progress(){
      const after=readWaypoints()
      const state={kind,sequence:seq,reply:reply?{...reply}:null,revision:after.revision}
      if(!create)return {...state,present:after.rows.some(row=>row.id===id)}
      return {...state,added:after.rows.filter(row=>added.has(row.id)).map(row=>({
        id:row.id,nameMatches:row.name===request.name,sceneMatches:row.sceneCrc===sceneCrc,
        positionMatches:row.position.every((v,i)=>v===request.position[i])
      }))}
    }
    return send(request,packet,(event,changes,capacity)=>{
      const after=readWaypoints()
      need(after&&after.player===before.player,'Lost waypoint ownership')
      if(capacity&&create){
        complete({status:'refused',sequence:seq,reply,notice:capacity,after})
        return
      }
      if(event?.type==='result'&&event.kind==='say'&&event.sequence===seq){
        reply={result:event.result,detail:event.detail??null}
        if(reply.result!==0){
          complete({status:'refused',sequence:seq,reply,after})
          return
        }
      }
      for(const change of changes??[])if(change.kind==='add')added.add(change.row.id)
      if(!reply)return
      if(create){
        const found=after.rows.filter(row=>added.has(row.id)&&matches(row))
        if(found.length)complete({status:found.length===1?'observed':'ambiguous',sequence:seq,
          id:found.length===1?found[0].id:null,reply,after})
      }else if(!after.rows.some(w=>w.id===id))complete({status:'observed',sequence:seq,id,reply,after})
    },()=>need(readWaypoints()?.revision===before.revision&&(create||!objects.has(id)),'Waypoint changed'),progress)
  }
  const templates=assets?new client.ItemTemplates(assets):null
  const inventoryTemplate='object/tangible/inventory/shared_character_inventory.iff'
  const pathFor=row=>typeof row.template==='string'?row.template:assets?.template?.(row.template)
  function arrangements(row){
    const choices=itemInfo?.(row.id,row.template)?.arrangements??templates?.get(pathFor(row))?.arrangements
    return Array.isArray(choices)?structuredClone(choices):null
  }
  const attributes=ownerAttributes({actor,client,guard,objects,owned,valid,pathFor,sequence,send,complete})
  const observers=peerViews({actor,peers,objects,onPeer,guard,valid,arrangements,pathFor})
  need(groupPartner===undefined||peers.includes(groupPartner),'Unselected group partner')
  const pair=pairGroup({actor,partner:groupPartner,client,guard,readStatus:extra.api.readStatus,
    readPeer:observers.readPeer,objects,sequence,send,complete,commandPacket,valid})
  function readInventory(){
    guard()
    let result=null
    for(const row of objects.values()){
      if(!row.ready||row.parent!==actor)continue
      const byTemplate=row.template===client.opcode(inventoryTemplate)||pathFor(row)===inventoryTemplate
      const slots=arrangements(row)?.[row.arrangement]??null
      if(!byTemplate&&!slots?.includes('inventory'))continue
      need(!result,'Ambiguous owner inventory')
      result={id:row.id,parent:actor,template:row.template,arrangement:row.arrangement??null,
        slots,source:byTemplate?'template':'slot'}
    }
    return result
  }
  function readEquipment(id){
    guard()
    const row=objects.get(id)
    if(!row?.ready||!row.parent)return null
    const seen=new Set()
    let child=row
    while(child.parent!==actor){
      if(seen.has(child.id))return null
      seen.add(child.id)
      child=objects.get(child.parent)
      if(!child?.ready)return null
    }
    const choices=arrangements(row)
    return {id,parent:row.parent,template:pathFor(row)??row.template,arrangement:row.arrangement??null,
      slots:choices?.[row.arrangement]??null,arrangements:choices}
  }
  let containment=null
  function readLocation(){
    guard()
    const parent=containment?.parent??null
    const cell=objects.get(parent)
    const index=cell?.ready&&cell.index>0?cell.index:null
    const building=index&&valid(cell.parent)?objects.get(cell.parent):null
    return {actor,scene,parent,source:containment?.source??null,
      cell:index?{id:parent,index,building:building?.ready?building.id:null}:null,
      pose:pose&&pose.parent===parent?structuredClone(pose):null}
  }
  const places=new WeakMap()
  const customization=itemCustomization({actor,assets,objects,places,guard,current,owned,onObservation})
  let life=0,ownerLife=null
  function lost(id,row){
    visible.delete(id)
    if(row.reported)onCreature?.({actor,scene,id,lifetime:row.lifetime,order:pages.order(),current:null})
  }
  function readCreature(id,lifetime){
    guard()
    const row=visible.get(id),target=readObject(id)
    if(!row?.reported||row.lifetime!==lifetime||target?.lifetime!==lifetime)return null
    const weapon=row.fields.weapon
    const result={target,fields:structuredClone(row.fields)}
    if(weapon){
      const object=weapon.value!=='0'&&readObject(weapon.value)
      result.weaponObject=object&&object.lifetime===row.weaponLife?
        {id:object.id,lifetime:object.lifetime,template:object.template}:null
    }
    return result
  }
  function reportCreature(id,row){
    const current=readCreature(id,row.lifetime)
    if(!current)return
    const digest=JSON.stringify([current.target.parent,current.target.pose,current.fields,current.weaponObject])
    if(row.digest===digest)return
    row.digest=digest
    onCreature?.({actor,scene,id,lifetime:row.lifetime,order:pages.order(),current})
  }
  function observeCreature(packet,e){
    if(!scene||!watched.size)return
    const id=e?.id
    if(!valid(id)||id===actor)return
    // Weapon objects may enter or leave visibility independently of CREO6.
    if(['object','baselines','details'].includes(e.type)){
      for(const [subject,owner] of visible){
        if(owner.fields.weapon?.value!==id)continue
        if(e.type==='object'&&!e.present)owner.weaponLife=null
        else if(owner.weaponLife===undefined)owner.weaponLife=places.get(objects.get(id))?.lifetime
        if(owner.reported)reportCreature(subject,owner)
      }
    }
    let row=visible.get(id)
    if(row&&(e.type==='object'||e.type==='details'&&e.fields.visible===false)){
      lost(id,row)
      row=null
    }
    const obj=objects.get(id),place=places.get(obj)
    if(!place?.visible||!watched.has(pathFor(obj)))return
    if(!row){
      row={lifetime:place.lifetime,fields:{}}
      visible.set(id,row)
    }
    if(e.type==='details'&&packet?.length>=23&&packet.toString('ascii',14,18)==='OERC'&&
        String(packet.readBigInt64LE(6))===id&&[client.opcode('BaselinesMessage'),client.opcode('DeltasMessage')].includes(packet.readUInt32LE(2))){
      row.creature=true
      if(packet[18]===6&&Object.hasOwn(e.fields,'weapon')){
        const value=e.fields.weapon
        row.fields.weapon={value,order:pages.order()}
        row.weaponLife=places.get(objects.get(value))?.lifetime
      }
      for(const key of ['level','posture','inCombat','intendedTarget','lookAt','group','states','pvpType','pvpFaction'])
        if(Object.hasOwn(e.fields,key))row.fields[key]={value:e.fields[key],order:pages.order()}
    }
    if(!obj.ready||!row.creature)return
    row.reported=true
    reportCreature(id,row)
  }
  function locate(e){
    const row=objects.get(e?.id)
    if(!row||e.id===actor)return
    if(e.type==='object')places.set(row,{lifetime:++life,pose:null,visible:true})
    const place=places.get(row)
    if(!place)return
    if(e.type==='details'&&e.fields.visible!==undefined)place.visible=!!e.fields.visible
    if(e.type==='parent'&&place.parent!==undefined&&e.parent!==place.parent)place.pose=null
    if(e.type==='parent')place.parent=e.parent
    if(!['motion','transform','object'].includes(e.type)||!e.position||!e.rotation)return
    if(e.type==='transform'&&e.sequence<0)return
    if(e.type==='motion'){
      const advance=(e.sequence-place.sequence)>>>0
      if(place.sequence!==undefined&&(!advance||advance>=0x80000000))return
      place.sequence=e.sequence
    }
    place.parent=e.parent??row.parent
    place.pose={position:[...e.position],rotation:[...e.rotation],source:e.type}
  }
  function readDraftPreview(serverCRC,sharedCRC){
    guard()
    const known=waypoints.facts()?.drafts?.rows.find(d=>d.sharedCRC===sharedCRC&&d.serverCRC===serverCRC)
    if(!known||known.references<=0)return null
    const preview=mountedDraft(assets,sharedCRC)
    return preview&&{actor,serverCRC,...preview}
  }
  function readQuest(crc){guard();return waypoints.query('journal',crc)}
  function readExperience(key){guard();return waypoints.query('xp',key)}
  function readObject(id){
    const location=readLocation(),row=objects.get(id),place=places.get(row)
    if(!row?.ready||!place?.visible)return null
    const {parent=null,pose,lifetime}=place
    const room=objects.get(parent)
    const cell=room?.ready&&room.index>0?{id:parent,index:room.index,building:room.parent??null}:null
    const same=location.parent===parent&&(parent==='0'||cell)
    const range=same&&location.pose&&pose?Math.hypot(...pose.position.map((n,i)=>n-location.pose.position[i])):null
    return structuredClone({actor,scene,id,lifetime,template:pathFor(row)??row.template,
      parent,cell,pose,range,location})
  }
  function sceneObject(row,state){
    const place=places.get(row)
    if(!place?.selectedPath)return
    onGameEvent({kind:'sceneObject',state,recipient:actor,scene:guard().scene,order:pages.order(),
      subject:row.id,lifetime:place.lifetime,template:place.selectedPath})
  }
  function observeSceneObject(packet,event,prior){
    if(!onGameEvent||!scene||!selectedPaths.size||!valid(event?.id)||event.id===actor)return
    const row=objects.get(event.id),place=places.get(row)
    if(event.type==='object'){
      if(prior)sceneObject(prior,'lost')
      if(!place||!packet||packet.length<6||
        ![client.opcode('SceneCreateObjectByName'),client.opcode('SceneCreateObjectByCrc')].includes(packet.readUInt32LE(2)))return
      const path=pathFor(row)
      if(!selectedPaths.has(path))return
      place.selectedPath=path
      sceneObject(row,'created')
    }
    if(!place?.selectedPath||!row.ready)return
    if(place.wasVisible!==place.visible){
      place.wasVisible=place.visible
      sceneObject(row,place.visible?'visible':'hidden')
    }
  }
  function tangibleLife(id){
    const row=objects.get(id)
    if(!row||!tangible.size||!tangible.has(pathFor(row)))return null
    return places.get(row)?.lifetime??null
  }
  function visibleContents(container){
    const rows=[]
    for(const row of objects.values()){
      if(row.parent!==container)continue
      const child=readObject(row.id)
      if(child?.parent===container)rows.push({id:row.id,lifetime:child.lifetime,
        template:child.template,arrangement:row.arrangement??null,quantity:row.quantity})
    }
    return rows
  }
  function readTemplate(id){
    const target=readObject(id)
    const path=target?.template
    if(typeof path!=='string'||!/^object\/[a-z0-9_./-]+\.iff$/.test(path)||path.includes('..'))return null
    const measured=assets?.measuredFile?.(path)
    const bytes=assets?.measuredFile?measured?.bytes:assets?.file?.(path)
    const sha256=Buffer.isBuffer(bytes)&&bytes.length?createHash('sha256').update(bytes).digest('hex'):null
    return {actor,id,lifetime:target.lifetime,path,sha256,source:measured?.source??null,archive:measured?.archive??null}
  }
  function readItem(id){
    guard()
    const row=objects.get(id)
    if(!row?.ready||!row.parent||!Number.isInteger(row.arrangement))return null
    return {...row,slots:arrangements(row)?.[row.arrangement]??null}
  }
  function owned(id,bag,avoid){
    const visited=new Set()
    while(id!==actor){
      need(valid(id)&&!visited.has(id)&&id!==avoid,'Invalid container ancestry')
      visited.add(id)
      const row=readItem(id)
      need(row&&(row.parent!==actor||id===bag||row.arrangement>=0),'Unverified ownership')
      id=row.parent
    }
  }
  function equipObserved(item,arrangement,{exclusive=false}={}){
    need(typeof exclusive==='boolean','Missing exclusivity')
    return transfer(item,actor,arrangement,{exclusive})
  }
  let link
  function answerLink(item,page,order,yes){
    const old=link
    function verify(){
      need(old&&old===link&&old.offer.item===item&&old.offer.page===page&&old.offer.order===order&&
        guard().session===old.session&&!old.changed(),'Stale Bio-Link offer')
      owned(item,guard().inventory)
    }
    verify()
    return pages.answerLink(old.offer,yes,()=>{verify();link=null})
  }
  function handState(){
    const hands={hold_l:[],hold_r:[],unknown:[]}
    for(const row of objects.values()){
      if(row.parent!==actor)continue
      const slots=arrangements(row)?.[row.arrangement]
      if(!row.ready||!slots){hands.unknown.push(row.id);continue}
      for(const side of ['hold_l','hold_r'])if(slots.includes(side))hands[side].push(row.id)
    }
    return hands
  }
  function transferObserved(item,destination,{exclusive=false}={}){
    need(typeof exclusive==='boolean'&&destination!==actor,'Expected a container')
    return transfer(item,destination,-1,{exclusive})
  }
  function transfer(item,destination,arrangement=-1,observation){
    need(!pending,'Another action is pending')
    const {inventory}=guard(),equip=destination===actor
    need(valid(inventory)&&valid(item)&&valid(destination)&&item!==inventory&&item!==actor&&
      destination!==item,'Invalid item or destination')
    owned(item,inventory)
    owned(destination,inventory,item)
    const row=readItem(item),meta=itemInfo(item,row.template)
    need(meta?.transferable===true&&Number.isInteger(row.quantity)&&row.quantity>=0&&
      !(row.parent===destination&&row.arrangement===arrangement),'Item unavailable or already placed')
    let kind='misc'
    if(equip){
      need(uint(arrangement)&&arrangements(row)?.[arrangement]?.length>0,'Unknown equipment slots')
      const hands=arrangements(row)[arrangement].some(s=>s==='hold_r'||s==='hold_l')
      kind=arrangement>0&&hands?'weapon':meta.category==='armor'?'armor':'misc'
    }else{
      const dest=readItem(destination)
      need(arrangement===-1&&itemInfo(destination,dest.template)?.container===true,'Invalid destination')
    }
    const linking=observation?.bioLink,session=guard().session
    let prompt
    if(linking)need(equip&&session&&observation.exclusive&&pages.api.readPrompts().length===0,'Exclusive Bio-Link action required')
    const seq=sequence()
    let accepted=false,placed=false,reply,notice,ambiguous=false,replySeen=false,displaced=false
    const snapshot=()=>({
      ...(equip?{hands:handState(),lifetime:readObject(item)?.lifetime}:{}),
      item:readItem(item),parent:row.parent===actor?actor:readItem(row.parent),
      destination:readItem(destination),
      contents:[...objects.values()].filter(o=>o.parent===destination)
        .map(({id,quantity,arrangement})=>({id,quantity,arrangement})).sort((a,b)=>a.id.localeCompare(b.id))
    })
    const notices=[]
    const before=observation?snapshot():null
    if(equip&&observation)need(before.lifetime,'Missing item lifetime')
    const changed=()=>JSON.stringify(snapshot())!==JSON.stringify(before)
    const evidence=()=>({actor,sequence:seq,reply,notice,...(equip?{notices}:{}),before,after:snapshot()})
    const mode=observation?{observeRefusal:true,exclusive:observation.exclusive,...(linking?{bioLink:true}:{})}:{}
    return send({kind:equip?'equip':'transfer',actor,item,destination,arrangement,sequence:seq,...mode},
      transferPacket(actor,seq,item,destination,arrangement,kind,client.opcode),(event,_changes,_capacity,packet)=>{
        if(linking&&(event?.type==='page'||event?.type==='pageClose')){
          if(prompt||event.type==='pageClose'||!(prompt=pages.bioLink(item)))ambiguous=true
        }
        if(observation){
          const incoming=equip?selected.equipmentNotice(packet,item):containerNotice(packet,client,actor)
          if(incoming){
            if(equip){
              if(notice||!incoming.itemMatched)ambiguous=true
              notice={...incoming,order:pages.order()}
              notices.push(notice)
            }else if(!incoming.full||notice||!['0',destination].includes(incoming.target))ambiguous=true
            if(incoming.full)notice=incoming
          }
          if(event?.type==='result'&&event.sequence!==seq)ambiguous=true
          if(!placed&&changed()&&!(equip&&event?.type==='parent'&&event.id===item))ambiguous=true
        }
        if(event?.type==='result'&&(!event.kind||event.kind==='say')&&event.sequence===seq){
          reply={result:event.result,detail:event.detail??null}
          if(equip&&observation){
            if(replySeen)ambiguous=true
            replySeen=true
            reply.order=pages.order()
            reply.wait=event.wait??null
            if(packet?.length===42&&packet.readUInt32LE(10)===279){
              reply.wait=packet.readFloatLE(30)
              reply.detail=packet.readInt32LE(38)
            }
          }
          if(observation&&event.result!==0)return complete({status:'queue-rejected',...evidence()})
          need(event.result===0,'Transfer rejected: '+event.result)
          accepted=true
        }
        if(event?.type==='parent'&&event.id===item){
          if(equip&&observation&&(event.parent!==destination||event.arrangement!==arrangement)){
            ambiguous=true
            displaced=true
          }else need(event.parent===destination&&event.arrangement===arrangement,'Unexpected placement')
          placed=true
        }
        if(linking&&accepted&&(prompt||ambiguous)){
          if(ambiguous||notice||placed||changed()||session!==guard().session||pages.bioLink(item)?.order!==prompt.order)
            return complete({status:'ambiguous',...evidence()})
          const offer={item,page:prompt.page,order:prompt.order,lifetime:before.lifetime,sequence:seq,arrangement}
          link={session,offer,changed}
          return complete({status:'offered',offer:{...offer},prompt,...evidence()})
        }
        if(equip&&observation&&accepted&&(displaced||placed&&(notice||ambiguous)||readObject(item)?.lifetime!==before.lifetime||readItem(item)?.quantity!==row.quantity))
          return complete({status:'ambiguous',...evidence()})
        if(placed&&accepted){
          owned(item,inventory)
          const result=readItem(item)
          need(result?.parent===destination&&result.arrangement===arrangement&&
            result.quantity===row.quantity,'Transfer readback changed')
          complete(observation?{status:'placed',...evidence()}:result)
        }else if(observation&&accepted&&notice){
          owned(item,inventory)
          owned(destination,inventory,item)
          const unchanged=!changed()
          const status=observation.exclusive&&unchanged&&!ambiguous?'refusal-observed':'ambiguous'
          complete({status,unchanged,...evidence()})
        }
      },observation?()=>need(!changed()&&(!linking||guard().session===session&&!pages.api.readPrompts().length),'Transfer selection changed'):undefined)
  }
  const samples=new WeakMap()
  function readCharacter(observation,options,previous){
    guard()
    const {characterId,level,roadmap}=observation.current()
    need(characterId===actor,'Wrong World actor')
    const matches=Object.entries(options.professions).filter(([,p])=>p.roadmap===roadmap)
    const profession=matches.length===1?matches[0][0]:null
    const {skills,modifiers,revision,modifierRevision}=fields.read()
    const ranks=skills?.filter(name=>name.startsWith('expertise_'))??null
    let learned=null,points=null,changes=null
    if(catalog&&level!==null&&roadmap&&skills?.includes('expertise')){
      try{
        const result=allocation(catalog,{level,roadmap},skills)
        learned=result.learned
        points=result.balance
      }catch{/* A missing catalog rule cannot establish a point balance. */}
    }
    if(previous!==undefined){
      const prior=samples.get(previous)
      need(prior&&prior.observation===observation,'Unrelated World sample')
      if(prior.modifiers&&modifiers){
        changes={}
        for(const key of new Set([...Object.keys(prior.modifiers),...Object.keys(modifiers)])){
          const before=Object.hasOwn(prior.modifiers,key)?prior.modifiers[key]:null
          const after=Object.hasOwn(modifiers,key)?modifiers[key]:null
          if(before?.base!==after?.base||before?.bonus!==after?.bonus)
            Object.defineProperty(changes,key,{enumerable:true,value:{before,after,
              base:before&&after?after.base-before.base:null,bonus:before&&after?after.bonus-before.bonus:null}})
        }
      }
    }
    const values={level,roadmap,profession,skills,ranks,learned,points,modifiers,changes}
    const sample={characterId,...values,revision:revision??null,modifierRevision:modifierRevision??null,
      missing:Object.keys(values).filter(k=>values[k]===null),
      source:{level:'CREO6',roadmap:'PLAY3',profession:'roadmap catalog',skills:'CREO1',
        ranks:'CREO1',learned:'rank catalog + CREO1',points:'derived from level table and CREO1',
        modifiers:'CREO4',changes:'CREO4 sample comparison'}}
    samples.set(sample,{observation,modifiers:structuredClone(modifiers)})
    return sample
  }
  function expertise(){
    const data=fields.read()
    return {...data,...allocation(catalog,guard(),data.skills)}
  }
  function purchase(names){
    const before=expertise()
    need(Array.isArray(names)&&names.length>0,'Choose ranks')
    const {order}=allocation(catalog,guard(),before.skills,names)
    return send({kind:'expertise',actor,ranks:Object.freeze(order)},expertisePacket(order,client.opcode),()=>{
      const now=expertise()
      if(now.revision!==before.revision&&order.every(n=>Object.hasOwn(now.learned,n))){
        need(now.balance===before.balance-order.length,'Unexpected expertise debit')
        complete(now)
      }
    })
  }
  let poseOrder=null
  function readPeerStatus(id){
    const observation=observers.status(id)
    const location=readLocation()
    return observation&&{...observation,lifetime:readObject(id)?.lifetime??null,
      owner:{location,poseOrder:location.pose?poseOrder:null,status:extra.api.readStatus()},
      order:pages.order()}
  }
  function record(parent,position,yaw,speed,source){
    need(xyz(position)&&Number.isFinite(yaw),'Invalid pose')
    poseOrder=source==='owner'?null:pages.order()
    pose={actor,scene,parent,position:[...position],yaw,speed:speed??null,source}
  }
  const replicated=records({actor,guard,client,objects,readObject,owned,waypoints,buffs,attributes})
  function raw(packet,event){
    if(failure)return
    try{
      if(scene)pages.before(packet)
      if(event===undefined&&packet)event=client.parseWorld(packet,{id:actor})
      if(event?.type==='logout')throw Error('Logged out')
      if(event?.type==='scene'){
        need(!scene,'Scene changed')
        scene=event.scene
        record(null,event.position,event.yaw,null,'scene')
      }
      const itemPacket=packet?.length>=25&&packet[18]===3&&
        [client.opcode('BaselinesMessage'),client.opcode('DeltasMessage')].includes(packet.readUInt32LE(2))
      const itemId=itemPacket?String(packet.readBigInt64LE(6)):event?.id
      const oldParent=objects.get(itemId)?.parent,priorObject=objects.get(event?.id)
      attributes.clock(packet,event)
      grants(packet)
      if(event?.id===actor){
        if(['parent','motion','transform'].includes(event.type)&&event.parent!==undefined){
          containment={parent:event.parent,source:event.type}
          // A parent change alone cannot convert world coordinates to cell coordinates.
          if(pose&&pose.parent!==event.parent){
            if(pose.parent===null&&event.parent==='0')pose.parent='0'
            else pose=null
          }
        }
        if(event.type==='object'&&event.present)ownerLife=++life
        if(event.type==='object'&&event.present===false)throw Error('Actor removed')
        if(['transform','motion','object'].includes(event.type)&&event.rotation){
          const [x,y,z,w]=event.rotation
          record(event.parent??pose?.parent,event.position,Math.atan2(2*(w*y+x*z),1-2*(x*x+y*y)),
            event.speed,event.type)
        }
      }else if(event?.id){
        const {id,type}=event
        if(type==='object'){
          if(event.present)objects.set(id,{id,template:event.template,quantity:null})
          else {
            objects.delete(id)
            if([pending?.request.item,pending?.request.destination].includes(id))throw Error('Object removed')
          }
        }
        const row=objects.get(id)
        if(row){
          if(type==='cell')row.index=event.index
          if(type==='baselines')row.ready=true
          if(type==='parent')Object.assign(row,{parent:event.parent,arrangement:event.arrangement})
          if(type==='details'&&Number.isInteger(event.fields.count))row.quantity=event.fields.count
        }
      }
      if(itemPacket&&objects.has(itemId)&&packet.toString('ascii',14,18)==='ONCR'){
        const row=objects.get(itemId)
        resourceFields(packet,client,row,(raw,baseline)=>{
          if(assets)customization.record(row,raw,pages.order(),baseline)
        })
      }else if(itemPacket&&(itemInfo||assets)){
        const id=itemId,row=objects.get(id)
        const tag=packet.toString('ascii',14,18)
        const tangible=row&&tag!=='TLCS'&&itemInfo?.(id,row.template)?.tangible===true
        if(row&&(tangible||assets&&['PAEW','ONAT'].includes(tag))){
          const count=quantity(packet,client,(raw,baseline)=>{
            if(assets&&packet.readUInt16LE()===5)customization.record(row,raw,pages.order(),baseline)
          })
          if(tangible&&Number.isInteger(count))row.quantity=count
        }
      }
      locate(event)
      observeSceneObject(packet,event,priorObject)
      if(scene&&onGameEvent&&event?.type==='object'&&event.present&&event.id!==actor&&
        packet?.length>=6&&[client.opcode('SceneCreateObjectByName'),client.opcode('SceneCreateObjectByCrc')].includes(packet.readUInt32LE(2))){
        const lifetime=tangibleLife(event.id)
        if(lifetime!==null)onGameEvent({kind:'tangibleCreated',recipient:actor,scene:guard().scene,
          order:pages.order(),subject:event.id,lifetime,template:pathFor(objects.get(event.id)),
          pose:structuredClone(places.get(objects.get(event.id)).pose)})
      }
      observeCreature(packet,event)
      observers.observe(event,scene,oldParent,pages.order())
      pages.observe(event)
      if(link&&(event?.type==='page'||event?.type==='pageClose'||event?.id===link.offer.item&&
        ['parent','object'].includes(event.type)))link=null
      survey.observe(packet,event,pages.order())
      replicated.observe(packet,event)
      firsts.observe(packet,pages.order())
      mail.observe(packet,pages.order())
      incubation.observe(packet,event,pages.order())
      work.observe(packet,pages.order())
      companion.observe(packet,event,pages.order())
      buffs.observe(packet,pages.order())
      if(scene&&onImpact){
        const pair=pairCurrent(impactPair)?impactPair:null
        for(const hit of receivedHits(packet,actor,client,pair)){
          if(hit.attacker!==actor&&hit.target!==actor&&(pair!==impactPair||!pairCurrent(pair)))continue
          guard()
          const {modifiers,modifierRevision}=fields.read()
          onImpact({actor,scene,order:pages.order(),...hit,
            attackerLifetime:readObject(hit.attacker)?.lifetime??null,
            targetLifetime:readObject(hit.target)?.lifetime??null,
            owner:{buffs:buffs.readBuffs(),modifiers,modifierRevision:modifierRevision??null}})
        }
      }
      selected.observe(packet,pages.order(),event)
      extra.observe(packet,event)
      pair.observe(packet,event,pages.order())
      // parseWorld drops delivery flags and out-of-band data. Only emit a
      // fully framed PERSONAL literal from this actor's original receiver.
      if(onPersonalText&&scene&&event?.type==='chat'&&event.kind==='system'&&
         packet?.length>=15&&packet.readUInt16LE()===4&&packet[6]===0&&
         packet.readUInt32LE(2)===client.opcode('ChatSystemMessage')&&
         15+2*packet.readUInt32LE(7)===packet.length&&packet.readUInt32LE(packet.length-4)===0){
        const text=packet.toString('utf16le',11,packet.length-4)
        const s=current()
        if(text&&text===event.text&&!text.trimStart().startsWith('@')&&text.isWellFormed()&&
           !signal.aborted&&s?.actor===actor&&peer.actor===actor&&s.connected===true&&
           s.current===true&&s.ordinary===true&&s.scene===scene)
          onPersonalText(Object.freeze({actor,scene,text}))
      }
      if(itemPacket||['details','baselines','object','parent'].includes(event?.type))
        inventoryChanges(itemId,oldParent)
      const changes=waypoints.receive(packet,event,pages.order())
      waypoints.deliverSkills()
      if(onObservation&&rankSource!==waypoints.rankSource()){
        const before=rankSource
        rankSource=waypoints.rankSource()
        onObservation({kind:'gcwRank',actor,order:pages.order(),before:structuredClone(before),after:structuredClone(rankSource)})
      }
      for(const {source,order} of waypoints.earlyProgress())observeProgress(source,order)
      observeProgress(waypoints.progressSource(),pages.order())
      const capacity=event?.type==='chat'&&event.kind==='system'&&
        event.text==='@base_player:too_many_waypoints'&&packet?.[6]===0&&
        packet.readUInt32LE(2)===client.opcode('ChatSystemMessage')?event.text:null
      if(pending){guard();pending.observe(event,changes,capacity,packet)}
      if(onWaypoint&&(changes||capacity)){
        guard()
        onWaypoint({changes,notice:capacity,actor})
      }
    }catch(e){close(e)}
  }
  function position(){
    guard()
    return structuredClone(pose)
  }
  function move(kind,point,yaw,speed){
    need(!pending,'Another action is pending')
    const s=guard()
    need(s.exterior===true&&s.posture===0&&s.mounted===false&&pose&&
      (pose.parent==='0'||pose.parent===null&&s.parent==='0')&&xyz(point)&&Number.isFinite(yaw)&&
      Number.isFinite(speed)&&speed>=0&&ground(pose.position.slice(),point.slice())===true,'Unsupported movement')
    if(kind==='walk')need(speed>0&&speed<=s.walkSpeed,'Invalid walk speed')
    const stamp=peer.stamp,seq=sequence()
    need(uint(stamp)&&(lastStamp===undefined||((stamp-lastStamp)>>>0)>0&&((stamp-lastStamp)>>>0)<0x80000000),'Movement clock')
    lastStamp=stamp
    const packet=client.movement(actor,seq,stamp,{parent:'0',position:point,yaw},speed)
    const result=send({kind,actor,position:Object.freeze([...point]),yaw,speed,sequence:seq},packet,event=>{
      if(event?.id===actor&&['parent','transform','motion'].includes(event.type)&&valid(event.parent)){
        const active=pending
        pending=null
        active.reject(Error('Exterior movement ended on observed parent change'))
        return
      }
      if(event?.id===actor&&event.type==='transform')throw Error('Server correction')
      if(!readPose&&event?.id===actor&&event.type==='motion'&&event.sequence===seq){
        need(event.parent==='0','Unexpected movement parent')
        complete(position())
      }
    })
    const waiting=pending
    if(readPose&&waiting)Promise.resolve().then(()=>{
      guard()
      return readPose({actor,scene,sequence:seq,signal})
    }).then(value=>{
      if(pending!==waiting)return
      guard()
      need(value.actor===actor&&value.scene===scene&&value.sequence===seq&&value.parent==='0'&&
        value.authoritative===true,'Unmatched pose')
      record(value.parent,value.position,value.yaw,value.speed,'owner')
      complete(position())
    }).catch(e=>{if(pending===waiting)close(e)})
    return result
  }
  async function view(){
    const original=position()
    if(!renderer||!original)return null
    const frame=await renderer(structuredClone(original),signal)
    guard()
    need(frame?.rendered===true&&frame.actor===actor&&frame.scene===scene&&frame.yaw===original.yaw&&
      xyz(frame.position)&&frame.position.every((n,i)=>n===original.position[i])&&frame.image&&
      JSON.stringify(position())===JSON.stringify(original),'No matched rendered frame')
    return frame
  }
  return Object.freeze({watchImpactPair,...extra.api,...replicated.api,...work.api,...incubation.api,selectMail:mail.selectMail,readCompanion:companion.readCompanion,readBuffs:buffs.readBuffs,readProgress,readTemplate,readQuestFlags:questId=>{guard();return waypoints.flags(questId)},...seller,...survey.api,...selected.api,...pages.api,readObject,readQuest,readQuestRewards:rewards.readQuestRewards,readExperience,
    requestBioLink:(item,arrangement,{exclusive}={})=>transfer(item,actor,arrangement,{bioLink:true,exclusive:exclusive===true}),
    acceptBioLink:(item,page,order)=>answerLink(item,page,order,true),
    declineBioLink:(item,page,order)=>answerLink(item,page,order,false),
    readDraftPreview,
    requestDraftSlots:draftQuery({actor,client,guard,sequence,send,complete,commandPacket,
      preview:readDraftPreview,order:pages.order}),
    readCustomization:customization.readCustomization,
    readSkillState(){guard();return waypoints.readSkillState()},
    readPlayer(){guard();return waypoints.facts()},
    ...pair.api,readCollectionFirsts:firsts.readCollectionFirsts,
    readCollectionCoverage(slot){guard();return collectionCoverage(waypoints.progressSource(),slot)},
    readCollection(slot){guard();need(slot,'Missing slot');return waypoints.facts(slot)},
    requestItemAttributes:attributes.requestItemAttributes,
    readServerTime:attributes.readServerTime,readPeer:observers.readPeer,readPeerStatus,raw,close,readItem,readInventory,readEquipment,readLocation,transfer:(item,dest,slot)=>transfer(item,dest,slot),transferObserved,readWaypoints,readWaypointProgress,equipObserved,
    createWaypoint:input=>waypoint('createWaypoint','0',input),
    deleteWaypoint:id=>waypoint('deleteWaypoint',id),equip:(item,slot)=>transfer(item,actor,slot),
    readGrants,readCreature,readCharacter,expertise,purchase,position,view,walk(point,speed){
      const measured=position()
      need(measured,'Missing current pose')
      const [x,,z]=measured.position
      need(xyz(point)&&Math.hypot(point[0]-x,point[2]-z)>0,'Invalid step')
      return move('walk',point,Math.atan2(point[0]-x,point[2]-z),speed)
    },face:yaw=>move('face',position()?.position,yaw,0),
    stop:()=>move('stop',position()?.position,position()?.yaw,0)})
}

// Pass Peer to World.start(target, Peer). The owner supplies the shared
// sequencer and remains responsible for ordinary admission and input exclusion.
export function worldActions({actor,nextCommand,client,...options}){
  let connection
  const peer={
    actor,nextCommand,get stamp(){return connection?.stamp},
    send(packet){need(connection,'World not connected');return connection.send(packet)}
  }
  const actions=ordinaryActions({...options,client,peer})
  class Peer extends client.GamePeer {
    constructor(target,handlers){
      need(!connection,'World already bound')
      super(target,{...handlers,
        receive(packet){
          actions.raw(packet)
          handlers.receive(packet)
        },
        fail(error){
          actions.close(error)
          handlers.fail(error)
        }})
      connection=this
    }
    send(packet,response){
      const accepted=super.send(packet)
      if(accepted===undefined||accepted===true)responseObservers.get(peer)?.(packet,response)
      return accepted
    }
    close(){
      actions.close()
      super.close()
    }
  }
  return Object.freeze({Peer,actions})
}
