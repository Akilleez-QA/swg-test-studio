// Receive-only own-player fields from the pinned d0cd99e package_data.txt.
// BaselinesMessage.h, AutoDeltaMap.h and AutoDeltaSet.h define package tags,
// count/revision pairs and the ADD marker. Never infer absence on a partial map.
import { bMode } from './b_mode.mjs'
import { scout151, indexScout } from './scout151.mjs'
import { pilot151 } from './pilot151.mjs'
import { createHash } from 'node:crypto'
import { packedDatapad, shipTerminal } from './ship_terminal.mjs'
import { reserve726 } from './reserve726.mjs'
import { indexShips, skills, components, shipEvidence } from './ship_observe.mjs'
import { combatEvent } from './combat_event.mjs'
import { radial } from './radial.mjs'

const need = value => { if (!value) throw Error('incomplete baseline') }
function series(r, max, fn) {
  const count = r.u32()
  need(count <= max)
  const revision=r.u32()
  for (let i=0; i<count; i++) fn()
  return revision
}

export function baseline(r, tag, commands=false) {
  if (tag === 'OERC') {
    need(r.u16() === 16)
    r.float(); r.float()
    series(r,64,()=>r.int())
    series(r,8192,()=>{ need(r.byte()===0); r.text(); r.int(); r.int() })
    r.float(); r.float(); r.id()
    for (let n=7;n<=12;n++) r.float() // fields 7..12, then the set count
    series(r,4096,()=>{r.id();r.id()}) // group mission object and member pair
    const entries=new Map()
    const revision=series(r,16384,()=>{
      need(r.byte()===0)
      const name=r.text(),value=r.int()
      need(name && !name.includes('\ufffd') && !name.includes('\0') && !entries.has(name) && value>0)
      entries.set(name,value)
    })
    r.int()
    need(r.pos===r.packet.length)
    if(commands==="map")return {entries,revision}
    if(commands) return new Set(entries.keys())
    return entries.has('place_streetlamp') ? 'present' : 'absent'
  }
  need(tag==='YALP' && r.u16()===17)
  r.u32(); r.text(); r.u32(); r.text()
  r.byte(); r.int(); r.float(); r.int(); r.int(); r.int()
  const city=r.text(), role=r.byte()
  need(role<=3 && (!!city === (role!==0)))
  for (let i=0;i<2;i++) { r.text(); r.byte(); r.byte() }
  r.id(); r.text(); r.int(); r.int(); r.text()
  need(r.pos===r.packet.length)
  return ['not_citizen','mayor','militia','citizen'][role]
}

const paths = {
  inventory:'object/tangible/inventory/shared_character_inventory.iff',
  datapad:'object/tangible/datapad/shared_character_datapad.iff',
  player:'object/player/shared_player.iff',
  jedi:'object/tangible/furniture/decorative/shared_banner_jedi.iff',
  sith:'object/tangible/furniture/decorative/shared_banner_sith.iff',
  terminal:'object/tangible/terminal/shared_terminal_character_builder.iff',
  device:'object/intangible/ship/shared_yt2400_pcd.iff',
  hull:'object/ship/player/shared_player_yt2400.iff',
  packed:'object/tangible/ship/crafted/chassis/shared_yt2400_deed.iff',
  reward:'object/tangible/ship/crafted/chassis/shared_yt2400_reward_deed.iff',
}
const live=o=>o?.present===true && o.ready===true && o.visible!==false
const validPosition=o=>Array.isArray(o?.position) && o.position.length===3 && o.position.every(Number.isFinite)
const indexed=new Set(['object','parent','baselines','transform','motion','details'])
// TangibleObject sends the viewer-specific status at login. Pvp.cpp exposes
// personal alignment to self even when it is hidden from other players.
// A missing message cannot establish neutral. Covert and leave are distinct.
export function ownFaction(actor) {
  let sample,invalid=false
  return {
    raw(packet) {
      if(!Buffer.isBuffer(packet) || packet.length<6 || packet.readUInt32LE(2)!==0x08a1c126) return
      try {
        if(packet.length!==22 || String(packet.readBigInt64LE(14))!==actor)return
        const event=combatEvent(packet,actor)
        need(event?.kind==='pvp' && event.target===actor && event.isPlayer)
        if(sample && (event.faction!==sample.faction || event.status!==sample.status)) invalid=true
        sample=event
      } catch {invalid=true}
    },
    read() {
      if(invalid || !sample) return {faction:null,pvp:null,status:null}
      // PvpData.h Declared is bit 2. Bits 6/7 indicate a pending change.
      const status=sample.status, faction=sample.faction|0
      return {faction,pvp:(status&4) && !(status&192) ? 2 : null,status}
    }
  }
}

export function ordinary(task, actor, Index, {Reader,opcode}, sui) {
  const kinds=new Map()
  for (const [name,path] of Object.entries(paths)) {
    kinds.set(path,name)
    kinds.set(opcode(path),name)
  }
  const pilot=task.mode==='pilot', packages=new Map()
  const scout=task.mode==='scout1002'?scout151(actor,{Reader,opcode}):undefined
  const flight=task.mode==='pilot701'?pilot151(actor,{Reader,opcode}):undefined
  const setup=scout??flight,tracker={}
  let ownerFault
  if(scout)indexScout(kinds,opcode)
  if(pilot||flight)indexShips(kinds,opcode)
  const entities=new Index(value=>kinds.get(value))
  const own=new Map(), retired=new Set(), oldMenus=new Set()
  const base=opcode('BaselinesMessage'), delta=opcode('DeltasMessage')
  let send, active, stopped=false, used=false, seq=0, scene=false
  const exact=id=>!retired.has(id) && live(entities.get(id))
  const bound=()=>!stopped && exact(actor) && Date.now()<task.expires*1000
  const faction=task.mode==='faction'||scout?ownFaction(actor):undefined
  const reserve=task.mode==='reserve'?reserve726(bound,sui):undefined
  const mark=id=>createHash('sha256').update(task.attempt+':'+id).digest('hex')
  let watched, prior, sampled=false
  let packed, invalidPad=false, terminal, contact, menuEntries
  const interactive = task.mode==='ship' && task.terminal===true
  function raw(packet) {
    faction?.raw(packet)
    if(faction&&!scout)return
    if(setup){
      setup.raw(packet)
      if(!Buffer.isBuffer(packet)||packet.length<14)return
      const op=packet.readUInt32LE(2)
      if((op!==base&&op!==delta)||String(packet.readBigInt64LE(6))!==actor)return
      if(packet.length<19||packet.toString('latin1',14,18)!=='OERC'){
        ownerFault='owner-frame'
        return
      }
      if(packet[18]===4){
        ownerFault??=bMode(packet,{Reader,opcode},!!tracker.current,tracker)
        return
      }
      if(!flight||packet[18]!==6)return
      if(packet.length<23){invalidPad=true;return}
    }
    if(reserve)return
    if(!Buffer.isBuffer(packet) || packet.length<23) return
    const op=packet.readUInt32LE(2)
    if(op!==base && op!==delta) return
    const id=String(packet.readBigInt64LE(6)),tag=packet.toString('ascii',14,18),pack=packet[18]
    if(pilot && ((id===actor && tag==='OERC' && (pack===1 || pack===4)) ||
        (tag==='PIHS' && (pack===3 || pack===6)))) {
      if(packages.size>1024){stopped=true;return}
      const entry=packages.get(id)??{}
      packages.set(id,entry)
      try {
        need(op===base && !(pack in entry) && packet.readUInt16LE(0)===5 && packet.readUInt32LE(19)===packet.length-23)
        const r=new Reader(packet.subarray(23))
        entry[pack]=pack===1 ? skills(r) : pack===4 ? baseline(r,tag,true) : components(r,pack)
      } catch {entry[pack]=null}
      return
    }
    if ((interactive || pilot || flight) && id===actor && tag==='OERC' && pack===6) {
      if (op===delta) {
        // Any unparsed delta can affect the packed slot.
        invalidPad=true
        return
      }
      try {
        need(!packed && packet.readUInt16LE(0)===5 && packet.readUInt32LE(19)===packet.length-23)
        packed=packedDatapad(new Reader(packet.subarray(23)),opcode(paths.datapad),base)
      } catch {invalidPad=true}
      return
    }
    if(!((id===actor && tag==='OERC' && pack===4) || (tag==='YALP' && pack===6)))return
    if (own.size>512) { stopped=true; return }
    const data=own.get(id) ?? {}
    own.set(id,data)
    if (op===delta) { data.delta=true; return }
    try {
      need(!data.initial && packet.readUInt16LE(0)===5 && packet.readUInt32LE(19)===packet.length-23)
      data.initial=baseline(new Reader(packet.subarray(23)),tag)
    } catch { data.initial='unknown' }
  }
  function receive(e) {
    if(e.type==='scene') {
      if(scene) stopped=true
      scene=true
    }
    if(indexed.has(e.type)) {
      if(e.type==='object' && (!e.present || entities.get(e.id)?.present)) retired.add(e.id)
      entities.apply(e)
      if(active && !active.allowed()) active.end()
    }
    reserve?.receive(e)
    terminal?.receive(e)
    if(e.type==='menu') {
      if(active && active.id===e.id && active.seq===e.sequence && !oldMenus.has(e.id) && active.allowed()) {
        active.end(e.entries)
      }
      oldMenus.add(e.id)
    }
  }
  function children(root) {
    return [...entities.children(root)].filter(o=>exact(o.id) && o.parent===root)
  }
  function container(name) {
    const matches=children(actor).filter(o=>o.template===name)
    return matches.length===1 ? matches[0] : null
  }
  function datapad() {
    // Individual slot records can be hidden as wearables. Resolve the owner's
    // direct slot or its packed baseline, never an unrelated visible device.
    const candidates=[...entities.children(actor)].filter(o=>o.template==='datapad')
    if (candidates.length) {
      const obj=candidates[0]
      if (candidates.length!==1 || obj.parent!==actor || !obj.present || !obj.ready || retired.has(obj.id) ||
          (!invalidPad && packed && obj.id!==packed)) return
      return obj
    }
    if (invalidPad || !packed || retired.has(packed) || entities.get(packed)) return
    return {id:packed,packed:true}
  }
  function near(o) {
    const a=entities.get(actor)
    return a && a.parent!=null && a.parent===o?.parent &&
       (a.parent==='0' || (interactive && exact(a.parent))) && validPosition(a) && validPosition(o) &&
       Math.hypot(...a.position.map((x,i)=>x-o.position[i]))<=6
  }
  async function menu(o, permitted) {
    const allowed=()=>bound() && exact(o.id) && o===entities.get(o.id) && permitted()
    if(!allowed() || oldMenus.has(o.id)) return 'unknown'
    return new Promise(resolve=>{
      const end=entries=>{
        clearTimeout(timer)
        active=undefined
        if(!allowed() || !entries || radial(entries,7)!=='enabled') return resolve('unknown')
        if(o.template==='terminal') {
          menuEntries=entries
          return resolve(entries.map(r=>[r.type,radial(entries,r.type)]).slice(0,32))
        }
        if(o.template==='device') return resolve(radial(entries,112))
        resolve(radial(entries,111))
      }
      const timer=setTimeout(end,3500)
      active={id:o.id,seq:++seq,end,allowed}
      send.menu(o.id,seq)
    })
  }
  return {
    raw,receive,authorized:true,
    bind(ops){
      send={menu:ops.menu}
      reserve?.bind(ops.reserve)
      if (interactive) terminal=shipTerminal({actor,sui,controls:ops.terminal,
        valid:()=>bound() && contact && entities.get(contact.id)===contact && exact(contact.id) && near(contact)
          && ![...entities.values()].some(o=>o.template==='terminal' && o!==contact && exact(o.id) && near(o))})
    },
    stop(){stopped=true; reserve?.stop(); terminal?.stop(); active?.end()},
    ready:bound,valid:bound,
    async banner636(id){
      need(task.fixture636 && watched && !sampled && /^\d{1,19}$/.test(id))
      sampled=true
      const allowed=()=>bound() && container('inventory')===watched && !prior.has(id) &&
         !retired.has(id) && !oldMenus.has(id)
      const until=Date.now()+7500
      while (allowed() && !exact(id) && Date.now()<until) await new Promise(done=>setTimeout(done,40))
      const target=entities.get(id)
      const held=()=>target?.template==='jedi' && target.parent===watched.id &&
                     container('inventory')===watched && !prior.has(id)
      const answer=allowed() && held() && exact(id) ? await menu(target,held) : 'unknown'
      return {menu111:answer,tag:mark(id),actor_ready:!!bound()}
    },
    async run(){
      need(!used && bound() && send)
      used=true
      if(setup){
        const ordinary=ownerFault==='owner-admin'?false:
          !ownerFault&&tracker.current?true:null
        // No unfiltered command keys, raw references, character IDs or
        // balances leave this client. No use of menu or command callbacks.
        const commandSet=ordinary?new Set(tracker.current.entries.keys()):null
        const inventories=scout?[...entities.children(actor)].filter(o=>o.template==='inventory'):[]
        const bag=inventories.length===1?container('inventory'):null
        const facts=setup.read({ordinary,commandSet,bag,children,mark,
          faction:faction?.read(),pad:flight?datapad():null})
        return {...facts,actor_ready:!!bound()}
      }
      if(faction)return {mode:'faction',...faction.read(),actor_ready:!!bound()}
      if(reserve)return reserve.run()
      if(pilot) {
        const owner=packages.get(actor)
        return {...shipEvidence({pad:datapad(),children,mark,packages,
          commandSet:owner?.[4],pilotSkills:owner?.[1]}),actor_ready:!!bound()}
      }
      const bag=container('inventory'),pad=interactive ? datapad() : container('datapad')
      if(task.fixture636) {
        if(task.mode!=='city' || !bag || children(bag.id).some(o=>o.template==='jedi'))
          return {watching:null,actor_ready:false}
        watched=bag
        prior=new Set([...entities.values()].map(o=>o.id))
        return {watching:mark(bag.id),actor_ready:true}
      }
      const visible=bag?children(bag.id):[]
      const result={mode:task.mode,inventory:bag?visible.length:'unknown'}
      if(task.mode==='city') {
        const players=children(actor).filter(o=>own.has(o.id) && o.id!==actor && o.template==='player')
        const player=players.length===1?own.get(players[0].id):null
        result.citizenship_at_baseline=player?.initial??'unknown'
        result.place_streetlamp_at_baseline=own.get(actor)?.initial??'unknown'
        result.player_delta_seen=!!player?.delta
        result.actor_delta_seen=!!own.get(actor)?.delta
        result.banner_templates=[]
        for (const o of visible.filter(t=>['jedi','sith'].includes(t.template)).slice(0,8)) {
          const row={kind:o.template,tag:mark(o.id),menu111:'unverified_unplaced'}
          if(task.banners[o.template]===o.id) row.menu111=await menu(o,()=>
            container('inventory')===bag && o.parent===bag.id)
          result.banner_templates.push(row)
        }
      } else {
        const devices=pad?children(pad.id):[]
        result.datapad=pad && (!pad.packed || devices.length) ? devices.length : 'unknown'
        if(interactive) {
          result.datapad_source=!pad?'unresolved':pad.packed?'packed_slot':'direct_slot'
          if(pad) result.datapad_tag=mark(pad.id)
          result.packed_datapad_observed=Boolean(packed)
          result.packed_slot_invalidated=invalidPad
        }
        const held=[...visible,...devices]
        for (const d of devices.filter(o=>o.template==='device')) held.push(...children(d.id))
        result.yt_templates=held.filter(o=>['device','hull','packed','reward'].includes(o.template))
          .slice(0,8).map(o=>({kind:o.template,tag:mark(o.id)}))
        const visibleTerminals=[...entities.values()].filter(o=>o.template==='terminal' && exact(o.id))
        const terminals=visibleTerminals.filter(near)
        if (interactive) {
          result.visible_terminal_count=visibleTerminals.length
          result.same_frame_count=visibleTerminals.filter(o=>o.parent===entities.get(actor)?.parent).length
          result.interior=entities.get(actor)?.parent!=='0'
          contact=terminals.length===1 ? terminals[0] : undefined
        }
        result.nearby_terminal_count=terminals.length
        result.terminal_menu=terminals.length===1 ? await menu(terminals[0],()=>near(terminals[0])) : 'unknown'
        if (interactive) {
          result.chassis=contact ? await terminal.inspect(contact.id,menuEntries) : {pages:0,yt2400:'unknown',cancel_sent:false}
          const ships=devices.filter(o=>o.template==='device')
          const deeds=visible.filter(o=>o.template==='packed')
          if(ships.length===1) {
            const obj=ships[0]
            result.pack112=await menu(obj,()=>datapad()?.id===pad.id && obj.parent===pad.id)
          }
          if(deeds.length===1) {
            const obj=deeds[0]
            result.create111=await menu(obj,()=>container('inventory')===bag && obj.parent===bag.id)
          }
        }
      }
      return {...result,actor_ready:!!bound()}
    },
  }
}
