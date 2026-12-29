// C946. The ordinary worker owns the peer, clocks and normal leave. Only
// the authenticated host may start the interval, after matching the local
// ready point against the one W4 receipt. Only the eight approved walk frames and stop precede the interval.
import {site,near,approach} from './walk1268.mjs'
import {createHash} from 'node:crypto'
import {market769,court946 as court} from './market769.mjs'
import {observe541} from './quest_world541.mjs'
import {loginPages} from './login423.mjs'
import {tradeEvent} from './swg_test_studio/trade_wire.mjs'

const scene='terrain/tatooine.trn',duration=15000,chunk=2048
const sha=s=>createHash('sha256').update(s).digest('hex')
const pin=s=>typeof s==='string'&&/^[a-f0-9]{64}$/.test(s)&&!/^0+$/.test(s)
const vector=p=>Array.isArray(p)&&p.length===3&&p.every(Number.isFinite)
const same=(p,q)=>vector(p)&&vector(q)&&p.every((v,i)=>v===q[i])
const need=x=>{if(!x)throw Error('Invalid market survey')}
const keys=('id attempt kind plan_kind tester mode slot scene expires profile actor_binding '+
  'scope766 scope setup build player_utility generation digest').split(' ').sort().join(',')

export function bindMarket(task,profile,edition){
  const {characterId:actor}=profile,{reader,messages,EntityIndex}=edition
  need(task&&Object.keys(task).sort().join(',')===keys&&task.kind==='ordinary'&&
    task.id==='Controller-P14-769'&&task.plan_kind==='protocol'&&task.mode==='market769'&&
    task.tester==='W7'&&task.scope766==='C766AUTO'&&typeof task.slot==='string'&&/^qa(?:0[1-9]|10)$/.test(task.slot)&&
    task.generation!=='27f51008ec92be9f716d6487f6f60a79158b4f3c49e61a0eba2b79afbdd60bae'&&
    task.generation!=='ef03c63719f2f4c2af06ddccf5f346a01d55e31aa9e03d3528c78894d572c4a6'&&
    task.scene==='tatooine'&&profile.scene===task.scene&&
    typeof task.attempt==='string'&&/^[a-f0-9]{32}$/.test(task.attempt)&&!/^0+$/.test(task.attempt)&&
    Number.isSafeInteger(task.expires)&&task.expires*1000>Date.now()&&
    task.build==='154056d8f5b0ffef927bf6442fc507421defa7d48d4c0e6c8e337e4815ed224e'&&
    [task.scope,task.setup,task.player_utility,task.generation,task.digest].every(pin)&&
    sha(JSON.stringify(profile,Object.keys(profile).sort()))===task.profile&&
    sha(JSON.stringify(['object',actor]))===task.actor_binding)
  const expires=task.expires*1000
  const pages=loginPages({serverClose:true,expertiseReset:true})
  const project=market769({actor,reader,EntityIndex})
  const sui=['SuiCreatePageMessage','SuiUpdatePageMessage'].map(k=>reader.opcode(k))
  let owner=observe541(actor,false,edition,true)
  let walk,landing,wirePose
  let loads=0,first,placed,center,present=false,retired=false,bound=false,phase
  let fault,closed=false,approved,started=false,wake,encoded,hash,index=0
  const current=()=>!closed&&Date.now()<expires
  const initial=()=>current()&&loads===1&&!started&&!approved&&!walk?.index&&vector(first)&&!site(first,0)
  function block(reason){
    fault??=reason
    wake?.()
  }
  function passive(){
    if(pages.blocked())return false
    if(!pages.pending())return true
    const d=pages.diagnostic()
    return d?.inert===false&&d.reason===null&&d.template==='list'&&
      d.callback==='veteran'&&['create','update'].includes(d.event)
  }
  function position(){
    if(!current()||fault||!bound||placed||retired||!present||!passive()||owner.hazard())return
    const s=owner.current()
    if(s.actor===actor&&s.epoch===1&&s.scene===scene&&s.ready&&s.ordinary===true&&
       s.exterior&&s.parent==='0'&&s.combat===false&&s.piloting===false&&
       s.posture===0&&vector(s.position)){
      if(walk?.index){
        if(approved&&!same(s.position,wirePose))return
        return approved??s.position
      }
      if(!site(s.position,0))return
      return [...s.position]

    }
  }
  function check(){
    if(!current())return block('market-expired')
    const danger=owner.hazard()
    if(danger)return block(danger)
    if(!passive())return block('dialog-blocked')
    if(approved&&!encoded&&!same(position(),approved))block('market-observer')
  }
  function receive(packet,event){
    if(closed||encoded||started&&fault)return
    try{
      const e=event??messages.parseWorld(packet,{id:actor})
      if(e?.type==='scene'){
        need(e.scene===scene&&vector(e.position))
        if(!loads){loads=1;first=[...e.position];center=court(first)}
        else{
          // Only the authorized same-actor forced load to this one exterior.
          // Preserve prior hazard and prompt history, discard prior eligibility.
          need(initial()&&site(e.position,0))
          check()
          owner.stop();owner=observe541(actor,false,edition,true)
          loads=2;placed=[...e.position];center=court(placed);bound=retired=present=false
        }
      }
      if(e?.type==='object'&&e.id===actor){
        if(e.present===false&&initial()&&present&&!retired){
          retired=true;present=false
          return
        }
        if(retired){retired=false;return block('market-lifetime')}
        need(e.present===true&&!present)
        present=true
      }
      if(tradeEvent(packet))return block('market-transfer')
      if(sui.includes(packet.readUInt32LE(2)))need(e?.type==='page'&&packet.readUInt16LE(0)===2)
      if(e?.type==='page'||e?.type==='pageClose')pages.receive(e,true)
      if(e?.type?.startsWith('npc'))return block('market-conversation')
      if(e?.id===actor&&walk?.index&&['transform','motion'].includes(e.type)){
        if(!vector(e.position)||e.parent!==undefined&&e.parent!=='0'||approved&&!same(e.position,approved))return block('market-correction')
        walk.correction(e.position)
        if(!walk.valid())return block('market-correction')
      }
      owner.receive(packet)
      project.receive(packet,e)
      check()
    }catch{block('market-packet')}
  }
  function state(e){
    if(closed)return
    phase=e.phase
    if(['loading','ready'].includes(phase)&&e.scene!==scene)block('market-scene')
    owner.state({...e,type:'state'})
    check()
  }
  function arrival(e){
    if(!current()||!placed||phase!=='loading'||e.phase!=='loading'||e.scene!==scene||
       !same(e.position,placed))return false
    placed=undefined
    return true
  }
  function bind(bus){
    need(!bound&&!placed&&phase==='ready'&&loads>0&&!walk?.index)
    bound=true
    walk=approach(bus,()=>!!position()&&!approved&&!started)
  }
  const boarding=()=>retired&&initial()
  function part(){
    const count=Math.ceil(encoded.length/chunk)
    need(index<count)
    const data=encoded.slice(index*chunk,(index+1)*chunk)
    return {index:index++,count,sha256:hash,data}
  }
  async function advance(data){
    const op=data.op
    if(!['walk','stop','stand'].includes(op))need(Object.keys(data).length===1)
    need(arguments.length===1&&current())
    if(op==='part'){need(encoded);return part()}
    need(!started)
    check()
    const p=position()
    if(op==='status'){
      if(!p)return {ready:false}
      need(!landing&&!walk.index);landing=p
      return {ready:true,position:[...p]}
    }
    if(op==='walk'||op==='stop'){
      need(landing&&p&&(walk.index||near(data.position,landing)&&near(p,landing)))
      return walk.frame(data)
    }
    if(op==='stand'){
      need(Object.keys(data).sort().join(',')==='op,position'&&!approved&&p&&walk.stopped&&
        site(data.position,8)&&court(data.position)&&walk.accepts(data.position))
      need(near(p,data.position)||near(p,landing))
      wirePose=[...p]
      approved=[...data.position]
      return {stopped:true}
    }
    need(op==='survey'&&approved&&same(p,approved))
    started=true
    if(!project.begin('court',p,landing))block('market-observer')
    const from=performance.now()
    // Never poll or issue a clock or movement command here. The socket
    // continues feeding the original packet path throughout this interval.
    while(!fault){
      check()
      const remain=duration-(performance.now()-from)
      if(fault||remain<=0)break
      await new Promise(resolve=>{
        const timer=setTimeout(()=>wake(),Math.max(1,Math.min(Math.ceil(remain),expires-Date.now())))
        wake=()=>{clearTimeout(timer);wake=undefined;resolve()}
      })
    }
    const row=project.end()
    if(!fault&&row.interval_ms<duration)block('market-interval')
    if(fault)Object.assign(row,{issue:fault,measured:false,ambient_groups_observed:null})
    const bytes=Buffer.from(JSON.stringify(row))
    need(bytes.length<=65536)
    hash=sha(bytes);encoded=bytes.toString('base64')
    return part()
  }
  function stop(){
    if(!closed){closed=true;block('market-exit');owner.stop()}
  }
  return Object.freeze({market:true,fresh766:true,raw:receive,receive,state,arrival,bind,
    boarding,clockPending:()=>!bound||boarding(),advance,stop})
}
