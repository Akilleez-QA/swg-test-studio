// Dormant C1156BATCH, Controller-P13-219 only. The supervisor owns the one
// authenticated C766 World, pinned modules, startup, admission and logout.
// Begin the stream at the new Corellia epoch, BEFORE owner CREO1. Feed every
// packet after applying its index/retirement events. No clocks are extended.
import {createHash} from 'node:crypto'
import {isDeepStrictEqual as same} from 'node:util'
import {skillSet} from '../common1077-studio/swg_test_studio/ship_observe.mjs'
import {radial} from '../common1077-studio/swg_test_studio/radial.mjs'
import {combatEvent} from '../common1077-studio/swg_test_studio/combat_event.mjs'

const manuals='bothan hutt ithorian moncalamari rodian sullustan trandoshan twilek wookiee zabrak'
  .split(' ').map(x=>'item_language_'+x)
const holos=['cube','dode','triangle'].flatMap(x=>['inert','color'].map(y=>'item_deco_holo_'+x+'_'+y))
const pair=['social_language_hutt_comprehend','social_language_hutt_speak']
const token='item_pgc_token_02', manual='item_language_hutt', useLabel='@loot_schematic:use_skill'
const otherToken=/^item_(?:heroic_token_|battlefield_(?:imperial|rebel)_token_|pgc_token_|gcw_(?:rebel|imperial)_token|token_duty_space_|(?:imperial|rebel)_station_token_|wod_token_)/
const sha=v=>createHash('sha256').update(v).digest('hex')
const digest=v=>sha(JSON.stringify(v))
const pin=(s,n=64)=>typeof s==='string'&&s.length===n&&/^[0-9a-f]+$/.test(s)&&!/^0+$/.test(s)
const id=s=>typeof s==='string'&&/^[1-9]\d{0,18}$/.test(s)&&BigInt(s)>1n&&BigInt(s)<2n**63n
const staticId=s=>id(s)||typeof s==='string'&&s.startsWith('-')&&id(s.slice(1))
const integer=x=>Number.isSafeInteger(x)&&x>=0&&x<=0x7fffffff
const vec=a=>Array.isArray(a)&&a.length===3&&[0,1,2].every(i=>Number.isFinite(a[i]))
const distance=(a,b)=>vec(a)&&vec(b)?Math.hypot(...a.map((x,i)=>x-b[i])):NaN
class Stop extends Error {}
const need=(ok,reason)=>{if(!ok)throw new Stop(reason)}

// CREO1. Same baseline decoder and AutoDeltaSet semantics as pilot151, but
// retain both credit balances and only expose the exact owner language pair.
export function owner219(actor,{Reader,opcode}) {
  need(id(actor),'owner')
  const base=opcode('BaselinesMessage'),delta=opcode('DeltasMessage')
  let skills,bank,cash,failed=false
  function apply(p){
    need(!failed&&Buffer.isBuffer(p)&&p.length>=6,'owner-frame')
    const op=p.readUInt32LE(2)
    if(op!==base&&op!==delta)return
    need(p.length>=19,'frame')
    if(String(p.readBigInt64LE(6))!==actor||p[18]!==1)return
    need(p.readUInt16LE(0)===5&&p.toString('latin1',14,18)==='OERC'&&
      p.length>=25&&p.readUInt32LE(19)===p.length-23,'owner-frame')
    const r=new Reader(p.subarray(23))
    if(op===base){
      need(!skills,'owner-replaced')
      skills=skillSet(r)
      bank=p.readInt32LE(25);cash=p.readInt32LE(29)
      need(integer(bank)&&integer(cash),'credits')
      return
    }
    const fields=r.u16(),seen=new Set()
    need(skills&&fields>0&&fields<=4,'owner-baseline')
    for(let i=0;i<fields;i++){
      const f=r.u16()
      need(f<=3&&!seen.has(f),'owner-fields')
      seen.add(f)
      if(f<2){
        need(r.int()===(f?cash:bank),'credits-changed')
      }else if(f===2){
        const n=r.u32()
        need(n<=128,'limits')
        r.u32()
        for(let j=0;j<n;j++){
          const action=r.byte()
          need(action<=4,'limits')
          if(action===4)continue
          const index=r.u16()
          need(index<=32,'limits')
          if(action===1||action===2)r.int()
          if(action===3){j+=index;need(j<n,'limits');r.take(index*4)}
        }
      }else{
        const count=r.u32(),rev=r.u32()
        need(count>0&&count<=4096&&rev===skills.revision+count,'skill-gap')
        for(let j=0;j<count;j++){
          const action=r.byte()
          if(action===2){skills.names.clear();continue}
          const key=r.text()
          need(key&&!/[\0\ufffd]/.test(key),'skill-name')
          if(action===0)need(skills.names.delete(key),'skill-erase')
          else{
            need(action===1&&!skills.names.has(key)&&skills.names.size<4096,'skill-insert')
            skills.names.add(key)
          }
        }
        skills.revision=rev
      }
    }
    need(r.pos===r.packet.length,'owner-end')
  }
  return Object.freeze({
    receive(p){try{apply(p)}catch(e){failed=true;throw e}},
    read(){
      need(!failed&&skills,'owner-baseline')
      return {cash,bank,revision:skills.revision,skills:pair.map(k=>skills.names.has(k))}
    }
  })
}

// The public-container root is local. The standard menu helper serializes
// ITEM_USE but not ITEM_PUBLIC_CONTAINER_USE1. As in vendor1049, no Buy SUI.
function select(target,type){
  const p=Buffer.alloc(16)
  p.writeUInt16LE(3);p.writeUInt32LE(0x7ca18726,2)
  p.writeBigInt64LE(BigInt(target),6);p.writeUInt16LE(type,14)
  return p
}
const taskFields=('id attempt kind plan_kind tester mode slot scene expires profile actor_binding '+
  'scope766 scope setup build player_utility generation digest').split(' ').sort()
const setupFields=('status recipe actor attempt generation nonce request_sha observed_ms '+
  'scene parent target actor_xyz target_xyz world_xyz target_world_xyz range posture '+
  'species table creature building cell silver stacks box manual comprehend speak bag room spring other_tokens')
  .split(' ').sort()
const attempts=new Set(),peers=new WeakSet()

// accept(task,peer,row,sha) must recheck current exclusive authority and the
// authenticated setup bytes (including unique JSON keys). Prior to bind,
// row and sha are null. approve(decision) durably consumes *one* decision
// before a synchronous send(peer,bytes). No callback here can reopen a step.
export function vendor219({task,actor,peer,wire,reader,current,accept,approve,next,send}){
  const original=structuredClone(task)
  need(same(Object.keys(task).sort(),taskFields)&&task.id==='Controller-P13-219'&&task.tester==='W8'&&task.mode==='chronicles219'&&
    task.kind==='ordinary'&&task.plan_kind==='protocol'&&task.scope766==='C766AUTO'&&
    task.scene==='tatooine'&&/^qa(0[1-9]|10)$/.test(task.slot)&&pin(task.attempt,32)&&
    [task.scope,task.generation,task.digest,task.profile,task.player_utility].every(k=>pin(k))&&id(actor)&&
    task.build==='9bac201a82ac459e9bd75b59b17c46771ca9644bf458c874672ed34f15898a09'&&
    task.setup==='3a89e0ffdc99c52b545698163b4df440231eb717cccfdf248f4d777feb16385f'&&
    task.generation!=='4c00a0937d1f679938a8ebef1dfbaad4201ea0a8d9ad29dd065b92124157062a'&&
    task.generation!=='ccdafb274d9998ab0951fb7ad620534654f00fddb9398582cde083f5f1da4289'&&
    task.actor_binding===digest(['object',actor])&&Number.isSafeInteger(task.expires*1000)&&
    Number.isSafeInteger(task.expires)&&peer&&typeof peer==='object'&&
    [wire?.parseWorld,wire?.menuRequest,wire?.startConversation,wire?.attributeRequest,
      wire?.notifyMenu,current,accept,approve,next,send].every(f=>typeof f==='function'),'task')
  const owner=owner219(actor,reader)
  const match=(o,t)=>o.template===t||o.template===reader.opcode(t)
  const sequences=new Map(),attrs=new Map(),early=new Set(),spent=new Set(),sent=new Set()
  const destroyed=new Set(),created=new Set(),snapshots={}
  let phase='arriving',issue=null,closed=false,busy=false,last=0,setup=null,setupSha=null
  let roots,stock,container,seq,firstSeq,quote,menuSha,openSha,useSha,oldIds,unit,preview
  function guard(){
    const now=Date.now(),copy=structuredClone(original),row=structuredClone(setup)
    need(!closed&&!issue&&same(task,original)&&now>=last&&now<original.expires*1000&&
      accept(copy,peer,row,setupSha)===true&&same(copy,original)&&same(row,setup)&&
      same(task,original)&&!issue,'authority')
    last=now
  }
  guard()
  need(!attempts.has(task.attempt)&&!peers.has(peer),'spent')
  attempts.add(task.attempt);peers.add(peer)
  function one(fn){
    return (...args)=>{
      try{
        need(!busy,'reentry')
        busy=true
        guard()
        const value=fn(...args)
        guard()
        return value
      }catch(e){
        issue??=e instanceof Stop?e.message:'unverified'
        throw Error('Chronicles observation stopped at '+issue)
      }finally{busy=false}
    }
  }
  function transmit(packet){
    guard()
    need(Buffer.isBuffer(packet)&&send(peer,packet)===true,'delivery-unknown')
  }
  function number(){
    const n=next()
    need(Number.isInteger(n)&&n>0&&n<=0xffffffff&&!sequences.has(n),'sequence')
    sequences.set(n,false)
    return n
  }
  function live(s,key){
    const o=s.index.get(key)
    need(o?.id===key&&o.present===true&&o.ready===true&&o.visible!==false&&
      Number.isSafeInteger(o.life)&&o.life>0&&!s.retired.has(key),'lifetime')
    return o
  }
  function contact(){
    const s=current(peer)
    need(s.peer===peer&&s.actor===actor&&s.scene==='terrain/corellia.trn'&&s.clear===true&&s.ordinary===true&&
      s.ready===true&&s.connected===true&&s.piloting===false&&s.alive===true&&
      s.combat===false&&s.no_transfer===true&&s.retired instanceof Set,'current')
    const {target:vendor,building:tent,parent:cell,bag}=setup
    const refs=[actor,vendor,tent,cell,bag].map(k=>live(s,k))
    const [me,npc,building,room,inventory]=refs
    need(match(me,'object/creature/player/shared_sullustan_male.iff')&&me.inCombat===false&&
      me.posture===0&&me.parent===cell&&npc.parent===cell&&npc.inCombat===false&&
      npc.nameRef?.key==='chronicles_reward_vendor'&&
      match(npc,'object/mobile/shared_loveday_protocol_droid.iff')&&
      match(building,'object/building/player/shared_player_pgc_merchant_tent_s01.iff')&&
      room.index===1&&room.parent===tent&&building.parent==='0'&&
      distance(building.position,[-152.08,28.1363,-4810.92])<0.5&&
      distance(npc.position,[0.108892,0.267105,-1.03995])<0.5&&
      distance(me.position,npc.position)>0&&distance(me.position,npc.position)<4,'contact')
    const world=xyz=>xyz.map((x,i)=>x+building.position[i])
    need(distance(me.position,setup.actor_xyz)<=0.12&&distance(npc.position,setup.target_xyz)<=0.12&&
      Math.abs(distance(me.position,npc.position)-setup.range)<=0.12&&
      distance(world(setup.actor_xyz),setup.world_xyz)<=0.12&&
      distance(world(setup.target_xyz),setup.target_world_xyz)<=0.12,'placement')
    need(inventory.parent===actor&&integer(inventory.arrangement)&&
      match(inventory,'object/tangible/inventory/shared_character_inventory.iff'),'bag')
    if(!roots)roots={index:s.index,refs,lives:refs.map(o=>o.life)}
    need(roots.index===s.index&&refs.every((o,i)=>o===roots.refs[i]&&o.life===roots.lives[i]),'identity')
    return s
  }
  // Signed setup restricts the complete actor inventory to direct, positive
  // Silver stacks only for vendor currencies. Do not infer the contents of a
  // token box or the identity of a stack from an empty or incoherent view.
  function inventory(stage){
    const s=contact(),money=[],items=[],pre=stage==='before',used=stage==='used'
    const state=owner.read()
    need(state.skills.every(x=>x===used),'language')
    for(const parent of [actor,setup.bag]){
      for(const o of s.index.children(parent)){
        need(live(s,o.id)===o&&o.parent===parent,'child')
        const keys=[o.nameRef?.key,o.descriptionRef?.key]
        if(!keys.some(k=>k===manual||otherToken.test(k)))continue
        const k=keys[0]
        need(parent===setup.bag&&id(o.id)&&o.arrangement===-1&&o.nameRef?.table==='static_item_n'&&
          o.descriptionRef?.table==='static_item_d'&&k===keys[1]&&[token,manual].includes(k),'unexpected-wallet')
        if(k===token){
          need(integer(o.count)&&o.count>0&&match(o,'object/tangible/saga_system/shared_pgc_chronicles_token_02.iff'),'stack')
          money.push([o.id,o.count,o.life])
        }else{
          need((o.count===0||o.count===1)&&match(o,'object/tangible/loot/generic_usable/shared_scroll_generic.iff'),'manual')
          items.push([o.id,o.life,o.count])
        }
      }
    }
    money.sort()
    need(items.length===Number(stage==='bought'),'owned-item')
    if(pre){
      need(same(money.map(([k,n])=>[k,n]),setup.stacks.map(s=>[s.id,s.count]).sort()),'balance')
      if(!roots.money)roots.money=money
      need(same(money,roots.money),'stack-lifetime')
    }else{
      need(money.length===0&&roots.money.every(([k])=>destroyed.has(k)&&s.retired.has(k)&&!s.index.get(k)),'payment')
      if(used)need(unit&&destroyed.has(unit[0])&&!s.index.get(unit[0])&&s.retired.has(unit[0]),'consumption')
      else{
        const [k]=items[0]
        need(created.has(k)&&!oldIds.has(k)&&!destroyed.has(k)&&(!unit||same(unit,items[0])),'new-item')
        unit??=items[0]
      }
    }
    return {silver:money.reduce((n,[,count])=>n+count,0),cash:state.cash,bank:state.bank,
      skills:state.skills,manual:items.length}
  }
  function bind(row,raw){
    need(phase==='arriving'&&Buffer.isBuffer(raw)&&raw.length<=4096&&raw[0]===123&&raw.at(-1)===125&&
      raw.every(n=>n>=32&&n<127)&&same(Object.keys(row).sort(),setupFields)&&
      same(row,JSON.parse(raw.toString('ascii'))),'setup')
    const r=structuredClone(row)
    need(Number.isSafeInteger(r.observed_ms)&&r.observed_ms>0&&r.observed_ms<=last&&
      r.recipe===original.mode&&r.status==='ready'&&r.actor===actor&&r.attempt===original.attempt&&
      r.generation===original.generation&&pin(r.request_sha)&&pin(r.nonce,32)&&r.nonce!==r.attempt&&
      integer(r.room)&&r.room>0&&r.spring===false&&r.species==='sullustan'&&
      r.scene==='corellia'&&r.posture===0&&r.cell===1&&r.table==='chronicle_reward_items'&&
      r.creature==='chronicles_reward_vendor'&&r.box===false&&r.other_tokens===false&&r.manual===false&&
      r.comprehend===false&&r.speak===false&&r.silver===119&&id(r.bag)&&id(r.target)&&
      staticId(r.building)&&staticId(r.parent)&&Array.isArray(r.stacks)&&r.stacks.length>0&&
      r.stacks.length<=119&&r.stacks.every(a=>same(Object.keys(a).sort(),['count','id'])&&id(a.id)&&integer(a.count)&&a.count>0)&&
      r.stacks.reduce((n,a)=>n+a.count,0)===119&&
      new Set([actor,r.bag,r.target,r.building,r.parent,...r.stacks.map(a=>a.id)]).size===5+r.stacks.length&&
      Number.isFinite(r.range)&&r.range>0&&r.range<4&&
      distance(r.actor_xyz,r.target_xyz)>0&&distance(r.actor_xyz,r.target_xyz)<4&&
      distance(r.world_xyz,r.target_world_xyz)>0&&distance(r.world_xyz,r.target_world_xyz)<4&&
      Math.abs(distance(r.actor_xyz,r.target_xyz)-r.range)<0.05&&
      Math.abs(distance(r.world_xyz,r.target_world_xyz)-r.range)<=0.001,'setup-fields')
    setup=r;setupSha=sha(raw)
    guard()
    snapshots.before=inventory('before')
    phase='ready'
  }
  function requestMenu(n){
    need(Number.isInteger(n)&&n>0&&n<=255&&n!==firstSeq,'menu-sequence')
    const use=phase==='paid'
    need(use||phase==='ready','menu-order')
    inventory(use?'bought':'before')
    if(!use)firstSeq=n
    seq=n
    phase=use?'use-menu':'vendor-menu'
    transmit(wire.menuRequest(actor,use?unit[0]:setup.target,n,false))
  }
  function open(){
    need(phase==='converse','conversation')
    inventory('before')
    phase='opening'
    transmit(wire.startConversation(actor,number(),setup.target))
  }
  function catalog(){
    const s=contact(),box=live(s,container),parent=live(s,box.parent)
    need(id(parent.id)&&parent.parent===setup.target&&match(box,'object/tangible/container/vendor/shared_npc_only.iff')&&
      box.nameRef?.table==='container_name'&&box.nameRef.key==='npc_only_buy_box','sale-container')
    const children=[...s.index.children(container)]
    const rows=[...manuals,...holos].map(k=>{
      const matches=children.filter(o=>o.nameRef?.key===k||o.descriptionRef?.key===k)
      const [o]=matches
      need(matches.length===1&&id(o.id)&&live(s,o.id)===o&&o.parent===container&&
        (!manuals.includes(k)||match(o,'object/tangible/loot/generic_usable/shared_scroll_generic.iff'))&&
        o.nameRef?.table==='static_item_n'&&o.nameRef.key===k&&
        (!o.descriptionRef?.key||o.descriptionRef.key===k),'catalog')
      return [k,o.id,o.life]
    })
    need(children.every(o=>live(s,o.id)===o)&&new Set(rows.map(r=>r[1])).size===16,'stock-loading')
    const stamp=[parent.id,parent.life,container,box.life,rows]
    if(!stock){stock=stamp;preview=rows.find(([k])=>k===manual)[1]}
    need(same(stock,stamp),'stock-drift')
    return rows
  }
  function examine(){
    need(phase==='opened'||phase==='priced','examine-order')
    const rows=catalog()
    const [k,target]=rows[attrs.size]
    need(manuals.includes(k)&&!early.has(target)&&!attrs.has(k),'stale-price')
    quote={k,target}
    phase='attribute'
    transmit(wire.attributeRequest(actor,target,number()))
  }
  function receive(origin,p){
    need(origin===peer&&Buffer.isBuffer(p)&&p.length>=6,'peer')
    owner.receive(p)
    const op=p.readUInt32LE(2)
    const e=wire.parseWorld(p,{id:actor})
    if(phase==='arriving'){
      if(e?.type==='attributes')early.add(e.id)
      need(!['scene','logout'].includes(e?.type),'scene')
      return
    }
    need(!['scene','logout','page','pageClose'].includes(e?.type)&&!e?.type?.startsWith('npc'),'interference')
    if(e?.type==='parent'&&e.id===unit?.[0])
      need(e.parent===setup.bag&&e.arrangement===-1,'custody-changed')
    if(e?.type==='object'){
      if(!e.present){
        if(e.id===unit?.[0])need(phase==='using'&&!destroyed.has(e.id),'early-removal')
        if(setup.stacks.some(a=>a.id===e.id))need(phase==='buying','early-payment')
        destroyed.add(e.id)
      }else if(phase==='buying'){
        if(!destroyed.has(e.id)&&!oldIds.has(e.id))created.add(e.id)
      }
    }
    if(op===0x2e11e4ab){
      need(phase==='opening'&&p.length===20&&p.readUInt16LE()===2&&p.readInt32LE(6)===-1&&
        p.readUInt16LE(18)===0,'opened')
      container=String(p.readBigInt64LE(10))
      need(id(container)&&![actor,setup.bag,setup.target].includes(container),'container')
      openSha=sha(p);phase='opened'
    }else if(op===0x80ce5e46){
      const code=p.readUInt32LE(10)
      if(code===327){
        const use=phase==='use-menu',type=use?21:26
        need((use||phase==='vendor-menu')&&p.readUInt16LE()===5&&p.readUInt32LE(6)===11&&
          p.readUInt32LE(22)===0&&e?.type==='menu'&&e.sequence===seq&&
          e.id===(use?unit[0]:setup.target)&&radial(e.entries,type)==='enabled'&&
          e.entries.some(x=>x.type===type&&x.parent===0&&x.flags===(use?3:1)&&(!use||x.label===useLabel))&&
          (!use||e.entries.filter(x=>x.label===useLabel).length===1),'menu')
        inventory(use?'bought':'before')
        if(use){useSha=sha(p);phase='usable'}
        else{menuSha=sha(p);phase='converse'}
      }else if(code===279){
        const ack=combatEvent(p,actor)
        if(!ack)return
        need(sequences.get(ack.sequence)===false&&ack.result===0,'command')
        sequences.set(ack.sequence,true)
      }else need(code<221||code>224,'dialog')
    }else if(op===0xf3f12f2a){
      need(e?.type==='attributes'&&p.readUInt16LE(0)===5,'attributes')
      need(!stock||!stock[4].some(([k,key])=>key===e.id&&attrs.has(k)),'duplicate-price')
      if(!quote||e.id!==quote.target){early.add(e.id);return}
      const rows=e.rows.filter(([k])=>k==='@set_bonus:vendor_cost')
      const staticName=new reader.Reader(p.subarray(14)).text()
      need(phase==='attribute'&&(staticName===''||staticName===quote.k)&&rows.length===1&&
        /^[^\[\]\0\ufffd]*\[119\] Silver Chronicles Token\n$/.test(rows[0][1])&&
        !/credits?/i.test(rows[0][1]),'price')
      catalog()
      attrs.set(quote.k,sha(p))
      quote=null;phase=attrs.size===10?'catalogued':'priced'
    }
  }
  function decide(step,target,packet,check){
    need(!spent.has(step)&&packet.equals(select(target,step==='purchase'?69:21)),'selection')
    const proof=digest([step,task.attempt,task.generation,setupSha,stock,menuSha,openSha,
      [...attrs],target,sha(packet),snapshots,useSha??null])
    const request={step,attempt:task.attempt,digest:task.digest,generation:task.generation,setup_sha:setupSha,proof}
    spent.add(step)
    need(same(approve({...request}),{...request,approved:true}),'unconfirmed')
    guard()
    check()
    phase=step==='purchase'?'buying':'using'
    transmit(packet)
    sent.add(step)
  }
  function purchase(){
    need(phase==='catalogued'&&attrs.size===10,'purchase-order')
    const check=()=>{
      catalog()
      need(same(snapshots.before,inventory('before')),'balance-changed')
    }
    check()
    oldIds=new Set([...roots.index.values()].map(o=>o.id))
    decide('purchase',preview,select(preview,69),check)
  }
  function paid(){
    need(phase==='buying'&&sent.has('purchase'),'purchase')
    snapshots.bought=inventory('bought')
    phase='paid'
  }
  function use(){
    need(phase==='usable','use-order')
    const check=()=>need(same(snapshots.bought,inventory('bought')),'settlement')
    check()
    decide('use',unit[0],wire.notifyMenu(unit[0],21),check)
  }
  function settle(){
    need(phase==='using'&&sent.has('use'),'use')
    snapshots.used=inventory('used')
    phase='observed'
  }
  // Scheduler hint only, after real packet delivery. A positive hint is
  // never evidence on its own. The corresponding operation rechecks all
  // lifetimes and normal guards synchronously before recording anything.
  function progress(){
    if(closed||busy||issue)return null
    if(phase==='opened'){
      const offers=[...roots.index.children(container)]
      if(offers.every(o=>o.present&&o.ready)&&
          [...manuals,...holos].every(k=>offers.some(o=>o.nameRef?.key===k)))return 'examine'
    }
    if(phase==='buying'&&roots.money.every(([k])=>destroyed.has(k))&&
      [...roots.index.children(setup.bag)].some(o=>o.ready&&o.present&&o.nameRef?.key===manual))return 'paid'
    if(phase==='using'&&destroyed.has(unit[0])&&owner.read().skills.every(Boolean))return 'settle'
    return null
  }
  function status(){
    return {phase,issue,species:setup?'sullustan':null,manuals:[...attrs.keys()].map(k=>[k,119]),
      holocrons:stock?[...holos]:null,balances:structuredClone(snapshots),
      reserved:[...spent],sent:[...sent],complete:!issue&&phase==='observed'}
  }
  function finish(){
    need(!busy&&!closed,'closed')
    closed=true
    if(phase!=='observed')issue??='incomplete'
    return status()
  }
  return Object.freeze({bind:one(bind),receive:one(receive),requestMenu:one(requestMenu),open:one(open),
    examine:one(examine),purchase:one(purchase),paid:one(paid),use:one(use),settle:one(settle),progress,status,finish})
}
