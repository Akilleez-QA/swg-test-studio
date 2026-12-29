// A1157. The ordinary host owns admission, live packet delivery and leave.
// For every packet feed the current EntityIndex and observe541 before receive().
// current() combines that same peer's pose with verified setup, life and UI.
// No menu selection, refresh, mission acceptance or payment collection.
import {current1198} from './release1198.mjs'
import {createHash} from 'node:crypto'
import {isDeepStrictEqual as same} from 'node:util'
import {skipEquipment484} from '../common1077-studio/equipment484.mjs'

const issued=new WeakSet()
const crc={dancer:0x0f067b37,musician:0x4ad93196}
const player='object/player/shared_player.iff'
// U1192. The server verifies the original Mos Eisley birth, loaded buildout
// and specialty before one placement. Only bind the client after arrival.
const terminal='object/tangible/terminal/shared_terminal_mission_entertainer.iff'
const origin=[3473.98,5,-4787.15]
const bag=/^object\/tangible\/mission_bag\/[a-z0-9_]+\.iff$/
const pin=(s,n=64)=>typeof s==='string'&&s.length===n&&/^[0-9a-f]+$/.test(s)&&!/^0+$/.test(s)
const id=s=>typeof s==='string'&&/^[1-9][0-9]{0,18}$/.test(s)&&BigInt(s)>1n&&BigInt(s)<2n**63n
const valid=o=>o?.present===true&&o.ready===true&&o.visible!==false&&
  Number.isSafeInteger(o.life)&&o.life>0
const vector=p=>Array.isArray(p)&&p.length===3&&[0,1,2].every(i=>Number.isFinite(p[i]))
const distance=(a,b)=>vector(a)&&vector(b)?Math.hypot(...a.map((v,i)=>v-b[i])):Infinity
// Ground height and 3D landing clearance are checked on the server. The
// receipt gives the actual positions only. Never substitute terminal Y for
// the planned ground, or accept a planar distance as the interaction range.
function atTerminal(position,point){
  return vector(position)&&distance(point,origin)<=.001&&
    [[0,3],[0,4],[1,4],[-1,4],[0,5],[1,5]].some(([x,z])=>
      Math.hypot(position[0]-(point[0]+x),position[2]-(point[2]+z))<=.5)&&
    Math.abs(position[1]-point[1])<.5&&distance(position,point)<6
}
const need=x=>{if(!x)throw Error('Unverified SWG-367 frame or binding')}
const ref=r=>{r.text();r.u32();r.text()}
const wide=r=>r.take(2*r.u32())

// Same Object and Intangible prefix as PLAY3 (expertise756). No retained
// mission text, names or waypoint IDs. Location is 24 bytes, see journal464.
function shared3(r,change,play){
  const fields=play?20:17,n=r.u16(),seen=new Set(),v={}
  need(change?n>0&&n<=fields:n===fields)
  for(let i=0;i<n;i++){
    const f=change?r.u16():i
    need(f<fields&&!seen.has(f));seen.add(f)
    if(f===1)ref(r)
    else if(f===2)wide(r)
    else if(f<5)r.take(4)
    else if(play){
      if(f===5||f===6)r.take(4*r.u32())
      else if(f===7)r.text()
      else if(f===11)v.template=r.text()
      else if(f===14)r.take(8)
      else if(f===16||f===17){
        const bytes=r.u32()
        need(bytes===Math.ceil(r.u32()/8))
        r.take(bytes)
      }else if(f>=18)need(r.byte()<=1)
      else r.take(4)
    }else if(f===6||f===9)r.take(24)
    else if(f===7)wide(r)
    else if(f===8)v.reward=r.int()
    else if(f===11||f===12)ref(r)
    else if(f===13)v.status=r.int()
    else if(f===14)v.type=r.u32()
    else if(f===15)r.text()
    else if(f===16){r.take(28);wide(r);r.take(9);need(r.byte()<=1)}
    else r.take(4)
  }
  need(r.pos===r.packet.length)
  return v
}

// medic725.pools6 alignment through the group ID. The ordinary owner
// observer separately validates combat, ground and live pool evidence.
function levelGroup(r,change,reader,base){
  const n=r.u16(),seen=new Set(),v={}
  need(n>0&&n<=35&&(change||n>=23))
  for(let i=0;i<(change?n:23);i++){
    const f=change?r.u16():i
    need(f<35&&!seen.has(f));seen.add(f)
    if(f===1)ref(r)
    else if(f===2)need(r.byte()<=1)
    else if(!change&&[3,5,6,7].includes(f)){
      const count=r.u32();r.u32();need(count<=1024)
      for(let j=0;j<count;j++){
        if(f===7){need(r.byte()===0);r.text();r.text();r.text();r.take(16)}
        else r.take(f===6?4:8)
      }
    }else if(f===8)v.level=r.take(2).readInt16LE()
    else if(f===13)v.group=r.id()
    else if([0,4,9,15,19,20,29].includes(f))r.u32()
    else if([10,11,24].includes(f))r.text()
    else if([12,16,17,34].includes(f))r.take(8)
    else if(f===14){r.take(8);r.text();r.take(8)}
    else if([18,25,27,28,30,31,32].includes(f))r.byte()
    else if(f===21||f===22)reader.readPool(r,change)
    else if(change&&f===23){
      const count=r.u32()
      if(count)skipEquipment484(r,base,count)
      else r.u32()
    }else need(false)
  }
  need(!change&&n>23?r.packet.length-r.pos>=8:r.packet.length===r.pos)
  return v
}

function list(actor,terminal){
  const b=Buffer.alloc(36)
  b.writeUInt16LE(5)
  b.writeUInt32LE(0x80ce5e46,2)
  b.writeUInt32LE(0x83,6)
  b.writeUInt32LE(245,10)
  b.writeBigInt64LE(BigInt(actor),14)
  // f32 duration and u8 flags are zero. First native list sequence is two.
  b[27]=2
  b.writeBigInt64LE(BigInt(terminal),28)
  return b
}

export function mission367({task,actor,reader,index,current,guard,send}){
  const t=Object.freeze({...task}),{Reader,opcode}=reader
  need(t.id==='Controller-P13-367'&&t.mode==='entertainer367'&&current1198(t)&&
    t.scope766==='C766AUTO'&&t.kind==='ordinary'&&t.plan_kind==='protocol'&&t.scene==='tatooine'&&
    /^qa(0[1-9]|10)$/.test(t.slot)&&pin(t.attempt,32)&&pin(t.scope)&&pin(t.generation)&&
    Number.isSafeInteger(t.expires)&&t.expires*1000>Date.now()&&id(actor)&&
    createHash('sha256').update(JSON.stringify(['object',actor])).digest('hex')===t.actor_binding&&
    opcode('ObjControllerMessage')===0x80ce5e46&&Object.entries(crc).every(([k,v])=>opcode(k)===v)&&
    [Reader,current,guard,send,index.get,index.values].every(f=>typeof f==='function'))
  const base=opcode('BaselinesMessage'),delta=opcode('DeltasMessage')
  const owner=current().peer
  need(owner&&typeof owner==='object'&&!issued.has(owner))
  let me,lock,issue=null,attempted=false,sent=false,finished,scene=false
  const players=new WeakMap(),missions=new Map(),retired=new Set(),order=[]
  const stop=code=>{issue??=code}
  function live(){
    const c=current(),a=index.get(actor),target=c.terminal
    if(!same(task,t)||Date.now()>=t.expires*1000)return 'scope'
    if(!scene||!valid(a)||a.id!==actor||me?.life!==a.life||c.peer!==owner||c.actor!==actor||
       c.scene!=='terrain/'+t.scene+'.trn'||c.connected!==true||c.ready!==true||
       c.ordinary!==true||c.piloting!==false||c.combat!==false||c.posture!==0||
       c.alive!==true||c.clear!==true||c.parent!==a.parent||!vector(c.position)||
       !same(a.position,c.position))return 'self'
    if(me.level!==90||me.group!=='0')return 'level-group'
    const children=Array.from(index.values()).filter(o=>o.present&&o.parent===actor)
    const p=children.filter(o=>o.template===player||o.template===opcode(player))
    const bags=children.filter(o=>bag.test(o.template))
    if(p.length!==1||!valid(p[0])||players.get(p[0])?.template!=='entertainer_1a')return 'template'
    if(bags.length!==1||!valid(bags[0])||!id(bags[0].id))return 'bag'
    if(!target||target.scene!==t.scene||target.profession!=='entertainer_1a'||target.level!==90||
       target.solo!==true||target.posture!==0||target.specialty!=='intEntertainer'||
       target.target!=='6076118'||target.parent!=='0'||a.parent!=='0'||
       target.template!=='object/tangible/terminal/terminal_mission_entertainer.iff')return 'terminal'
    const term=index.get(target.target)
    if(!valid(term)||term.id!==target.target||term.template!==terminal||term.parent!=='0'||!vector(term.position)||
       distance(term.position,target.target_xyz)>.001||distance(term.position,target.target_world_xyz)>.001||
       distance(term.position,origin)>.001||!same(target.target_xyz,target.target_world_xyz)||
       distance(target.target_world_xyz,origin)>.001)
      return 'terminal'
    const d=distance(term.position,c.position)
    if(!(same(target.actor_xyz,target.world_xyz)&&atTerminal(target.world_xyz,target.target_world_xyz)&&
        atTerminal(c.position,term.position)&&d>0&&d<6&&Number.isFinite(target.range)&&target.range>0&&target.range<6&&
        Math.abs(d-target.range)<=.12&&distance(c.position,target.actor_xyz)<=.12&&
        distance(c.position,target.world_xyz)<=.12&&
        Math.abs(distance(target.world_xyz,target.target_world_xyz)-target.range)<=.001))return 'range'
    const rows=[a,p[0],bags[0],term]
    if(rows.some(o=>!id(o.id)||retired.has(o.id))||new Set(rows.map(o=>o.id)).size!==4)return 'lifetime'
    const witness={rows:rows.map(o=>[o.id,o.life]),bag:bags[0].id,terminal:term.id,
      epoch:c.epoch,position:[...c.position],parent:c.parent,pose:[...term.position],
      target:structuredClone(target)}
    if(lock&&!same(witness,lock))return 'changed'
    return witness
  }
  function frame(packet){
    if(!Buffer.isBuffer(packet)||packet.length<6)return
    const op=packet.readUInt32LE(2)
    if(op!==base&&op!==delta)return
    need(packet.length>=19)
    const key=String(packet.readBigInt64LE(6)),o=index.get(key),change=op===delta
    const tag=packet.toString('latin1',14,18),view=packet[18]
    const self=key===actor&&view===6,play=tag==='YALP'&&view===3
    if(missions.has(key))need(tag==='OSIM')
    if(o&&players.has(o))need(tag==='YALP')
    if(!self&&!play&&!(tag==='OSIM'&&view===3))return
    if(!self&&(!o?.present||retired.has(key)))return
    need(o?.present&&o.id===key&&packet.length>=25&&packet.readUInt16LE()===5&&
      packet.readUInt32LE(19)===packet.length-23)
    const r=new Reader(packet.subarray(23))
    if(self){
      need(tag==='OERC'&&change===!!me&&(!me||me.life===o.life))
      me={...me,life:o.life,...levelGroup(r,change,reader,base)}
    }else if(play){
      if(o.parent&&o.parent!==actor&&o.parent!=='0')return
      need(change===players.has(o))
      players.set(o,{...players.get(o),...shared3(r,change,true)})
    }else{
      const before=missions.get(key)
      need(change===!!before&&(!before||before.life===o.life))
      const fields=shared3(r,change,false)
      const after={...before,...fields,life:o.life}
      if(attempted&&change&&fields.status!==undefined&&before.status!==after.status){
        if(!valid(o)||o.parent!==lock.bag||before.fresh)after.invalid=true
        else {after.fresh=true;order.push(key)}
      }
      missions.set(key,after)
    }
  }
  function receive(packet,e){
    if(finished||issue)return
    try{
      if(e?.type==='scene'){
        if(scene||e.scene!=='terrain/'+t.scene+'.trn')return stop('scene')
        scene=true
      }
      if(e?.type==='logout')return stop('closed')
      if(e?.type==='object'&&!e.present){
        retired.add(e.id)
        missions.delete(e.id)
      }
      if(e?.type==='parent'&&missions.has(e.id)&&attempted&&e.parent!==lock.bag)
        missions.get(e.id).invalid=true
      frame(packet)
      if(lock){
        const reason=live()
        if(typeof reason==='string')stop(reason)
      }
    }catch{stop('frame')}
  }
  function status(){
    if(finished)return finished
    const witness=issue||live()
    return {ready:!attempted&&typeof witness!=='string',attempted,sent,issue,
      waiting:!attempted&&typeof witness==='string'?witness:null}
  }
  function request(){
    need(!finished&&!issue&&!attempted&&!issued.has(owner))
    const w=live()
    need(typeof w!=='string'&&guard(t)===true&&!issue&&!finished&&same(w,live())&&!issued.has(owner))
    lock=w
    attempted=true
    issued.add(owner)
    try{
      need(send(list(actor,w.terminal))===true)
      sent=true
    }catch{stop('dispatch-uncertain')}
    return status()
  }
  function finish(){
    if(finished)return finished
    const witness=issue||live()
    if(typeof witness==='string')stop(witness)
    if(!sent)stop('no-request')
    const values={dancer:null,musician:null},seen=new Set()
    if(!issue)for(const key of order){
      const row=missions.get(key),o=index.get(key)
      if(!row?.fresh||row.invalid||!valid(o)||o.id!==key||row.life!==o.life||o.parent!==lock.bag)continue
      for(const kind of Object.keys(crc)){
        if(row.type!==crc[kind]||seen.has(kind))continue
        seen.add(kind)
        if(row.reward>0)values[kind]=row.reward
      }
    }
    const measured=Object.values(values).every(Number.isInteger)
    if(!measured&&!issue)stop(seen.size===2?'payment-unknown':'missing-row')
    finished=Object.freeze({attempted,sent,measured,issue,level:lock?90:null,solo:lock?true:null,
      sequence:attempted?2:null,...values,matched:measured?Object.values(values).every(v=>v>=5550&&v<=5750):null})
    return finished
  }
  return Object.freeze({receive,status,request,finish})
}
