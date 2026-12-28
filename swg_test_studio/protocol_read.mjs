// Receive-only own-player fields from the pinned d0cd99e package_data.txt.
// BaselinesMessage.h, AutoDeltaMap.h and AutoDeltaSet.h define package tags,
// count/revision pairs and the ADD marker. Never infer absence on a partial map.
import { createHash } from 'node:crypto'
import { radial } from './radial.mjs'

const need = value => { if (!value) throw Error('incomplete baseline') }
function series(r, max, fn) {
  const count = r.u32()
  need(count <= max)
  r.u32()
  for (let i=0; i<count; i++) fn()
}

export function baseline(r, tag) {
  if (tag === 'OERC') {
    need(r.u16() === 16)
    r.float(); r.float()
    series(r,64,()=>r.int())
    series(r,8192,()=>{ need(r.byte()===0); r.text(); r.int(); r.int() })
    r.float(); r.float(); r.id()
    for (let n=0;n<7;n++) r.float()
    series(r,4096,()=>r.id())
    const seen = new Set()
    series(r,16384,()=>{
      need(r.byte()===0)
      const name=r.text()
      need(name && !name.includes('\ufffd') && !seen.has(name) && r.int()>0)
      seen.add(name)
    })
    r.int()
    need(r.pos===r.packet.length)
    return seen.has('place_streetlamp') ? 'present' : 'absent'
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
export function ordinary(task, actor, Index, {Reader,opcode}) {
  const kinds=new Map()
  for (const [name,path] of Object.entries(paths)) {
    kinds.set(path,name)
    kinds.set(opcode(path),name)
  }
  const entities=new Index(value=>kinds.get(value))
  const own=new Map(), retired=new Set(), oldMenus=new Set()
  const base=opcode('BaselinesMessage'), delta=opcode('DeltasMessage')
  let send, active, stopped=false, used=false, seq=0, scene=false
  const exact=id=>!retired.has(id) && live(entities.get(id))
  const bound=()=>!stopped && exact(actor) && Date.now()<task.expires*1000
  const mark=id=>createHash('sha256').update(task.attempt+':'+id).digest('hex')
  function raw(packet) {
    if(!Buffer.isBuffer(packet) || packet.length<23) return
    const op=packet.readUInt32LE(2)
    if(op!==base && op!==delta) return
    const id=String(packet.readBigInt64LE(6)),tag=packet.toString('ascii',14,18),pack=packet[18]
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
  function near(o) {
    const a=entities.get(actor)
    return a?.parent==='0' && o?.parent==='0' && validPosition(a) && validPosition(o) &&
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
        if(o.template==='terminal') return resolve(entries.map(r=>[r.type,radial(entries,r.type)]).slice(0,32))
        resolve(radial(entries,111))
      }
      const timer=setTimeout(end,3500)
      active={id:o.id,seq:++seq,end,allowed}
      send.menu(o.id,seq)
    })
  }
  return {
    raw,receive,authorized:true,
    bind(ops){send={menu:ops.menu}},
    stop(){stopped=true; active?.end()},
    ready:bound,valid:bound,
    async run(){
      need(!used && bound() && send)
      used=true
      const bag=container('inventory'),pad=container('datapad')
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
        result.datapad=pad?devices.length:'unknown'
        const held=[...visible,...devices]
        for (const d of devices.filter(o=>o.template==='device')) held.push(...children(d.id))
        result.yt_templates=held.filter(o=>['device','hull','packed','reward'].includes(o.template))
          .slice(0,8).map(o=>({kind:o.template,tag:mark(o.id)}))
        const terminals=[...entities.values()].filter(o=>o.template==='terminal' && exact(o.id) && near(o))
        result.nearby_terminal_count=terminals.length
        result.terminal_menu=terminals.length===1 ? await menu(terminals[0],()=>near(terminals[0])) : 'unknown'
      }
      return {...result,actor_ready:!!bound()}
    },
  }
}
