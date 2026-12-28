// C731POOL and its C762POOL successor. In-session component only. No login, elevation, arbitrary placement,
// quest command or credit. The ordinary approach and home belong to the
// same authenticated host. Ordinary motion covers the measured round trip
// from and to the exterior of palace 1177465.
import {createHash} from 'node:crypto'
import {observe541} from './quest_world541.mjs'
import {palacePlan457} from './palace457.mjs'
import {journal464} from './journal464.mjs'
import {loginPages} from './login423.mjs'
import {tradeEvent} from './swg_test_studio/trade_wire.mjs'
import {distance,heading,vector,walk,world} from './swg_test_studio/travel_walk.mjs'

const scene='terrain/tatooine.trn',used=new WeakSet()
const m759='1ee452346e90069e9558ec9e3ca99ef43bd491f569b0610974ff5b0aacb80749'
const player759='5dec0e7b854a444939f3f1c5601ce9ebc3f20fb16848f4181d53d614a23de0b4'
const player717='fb05efd938414e178d24d4ca31ea0b138a3169acc61362f7e0cc47fca10c198b'
const inventory='object/tangible/inventory/shared_character_inventory.iff'
const history=['jabba_credit','jabba_active','legacy','space','clone_relics_active','clone_relics_completed']
const required=['hall1','hall8','throneroom','display','garage2','garage1']
const truth=v=>typeof v==='boolean'?v:null
const isPin=v=>typeof v==='string'&&/^[0-9a-f]{64}$/.test(v)&&!/^0+$/.test(v)
const near=(a,b,r)=>vector(a)&&vector(b)&&distance(a,b)<=r
const live=o=>o?.ready===true&&o.present===true
const delay=ms=>new Promise(resolve=>setTimeout(resolve,ms))
class Stop extends Error {}
function need(ok,issue){if(!ok)throw new Stop(issue)}

export function bindPalace723(task,host,peer,edition,sleep=delay){
  task=Object.freeze({...task})
  const {actor}=peer,{EntityIndex,reader,messages}=edition
  const actorDigest=createHash('sha256').update(JSON.stringify(['object',actor])).digest('hex')
  const disposable=task.scope766!==undefined
  need(task.id==='Controller-P01-77'&&task.kind==='ordinary'&&
    task.plan_kind==='protocol'&&task.mode==='palace723'&&task.cohort==='unclassified'&&
    task.scene==='tatooine'&&
    /^[0-9a-f]{32}$/.test(task.attempt)&&Number.isSafeInteger(task.expires)&&
    [task.digest,task.generation,task.profile].every(isPin)&&
    task.build==='4b785474b73291f98bab68e6987b63dd3abb91c006884e4ed31e8062b12f7755'&&
    task.setup==='3a89e0ffdc99c52b545698163b4df440231eb717cccfdf248f4d777feb16385f'&&
    (disposable?task.scope766==='C766AUTO'&&task.scope762===undefined&&task.scope756===undefined&&
      task.command===undefined&&isPin(task.scope)&&task.actor_binding===actorDigest&&
      ['W2','W3','W7','W8'].includes(task.tester)&&typeof task.slot==='string'&&/^qa(?:0[1-9]|10)$/.test(task.slot)&&
      task.generation!==m759&&isPin(task.player_utility)&&![player759,player717].includes(task.player_utility):
      task.scope==='P01-77'&&task.tester==='W8'&&task.slot==='kappa'&&
      (task.scope762==='C762POOL'?
      task.generation===m759&&task.player_utility===player759&&task.actor_binding===actorDigest:
      task.scope762===undefined&&task.generation!==m759&&task.player_utility===player717&&
        (task.actor_binding===null||task.actor_binding===actorDigest)))&&peer.profile===task.profile&&
    !used.has(peer)&&typeof host.step==='function'&&typeof host.isCurrent==='function'&&
    typeof messages.movement==='function','scope')
  const guard=()=>need(host.isCurrent(task,actor)===true&&peer.actor===actor&&
    peer.profile===task.profile&&peer.generation===task.generation&&peer.local===true&&
    peer.exclusive===true&&Date.now()<task.expires*1000,'scope')
  guard()
  const {building:b,cells,legs}=palacePlan457(),start=legs[0].samples[0]
  const roomById=new Map(Object.entries(cells).map(([name,c])=>[c.id,name]))
  const byCell=new Map(Object.values(cells).map(c=>[c.index,c.id]))
  const pages=loginPages({serverClose:true,expertiseReset:disposable})
  let observer=observe541(actor,false,edition,true),log=journal464({actor,reader,scope:'P01-77'})
  let loads=0,placed=false,firstPosition,retired=false
  const deadline=Math.min(task.expires*1000,Date.now()+180000)
  const initial=()=>disposable&&!closed&&loads===1&&Date.now()<deadline&&
    vector(firstPosition)&&!near(firstPosition,start.position,.12)&&
    progress.stage==='approach'&&!busy&&!awaiting&&!bag&&!serial&&!progress.issue
  const crc=reader.opcode(inventory)
  const entities=()=>new EntityIndex(t=>t===crc||t===inventory?'inventory':t)
  let index=entities()
  const progress={stage:'approach',cohort:'unclassified',before:null,after:null,exited:null,
    issue:null,exterior_return:false,restored:false,phase:null,rooms:[],warnings:[],last:null,entered:[]}
  let serial=0,seq=0,leg=0,busy=false,closed=false,expected,target,bag,origin,anchor,transforms=0
  used.add(peer)
  let awaiting=false,interrupted
  let dialog
  function unsafe(){
    const hazard=observer.hazard()
    if(hazard)return hazard
    if(pages.blocked()){
      // Capture the actual blocking page, even if it closes while waiting.
      // Only the producer's fixed categories ever leave this peer.
      if(disposable&&!dialog){
        const d=typeof pages.summary==='function'?pages.summary():pages.diagnostic()
        if(d)dialog={reason:d.reason,template:d.template,callback:d.callback,event:d.event}
      }
      return 'dialog-blocked'
    }
    if(!pages.pending())return null
    // A verified, unanswered veteran reminder has no bearing on walking.
    // Keep it open and tracked. Never relax another role or a changed page.
    const d=pages.diagnostic()
    return disposable&&d?.inert===false&&d.reason===null&&d.template==='list'&&
      d.callback==='veteran'&&(d.event==='create'||d.event==='update')?null:'dialog-pending'
  }
  function check(anyPosture=false,opening=false){
    guard()
    need(!retired&&!placed,'origin')
    const hazard=interrupted??unsafe()
    need(!hazard,hazard)
    const now=observer.current()
    need(!closed&&!progress.issue&&now.actor===actor,'self-ended')
    need(now.epoch===1&&now.scene===scene,'self-scene')
    if(opening&&now.parent!=null)need(now.parent==='0','origin')
    const bags=[...index.values()].filter(o=>live(o)&&o.template==='inventory'&&o.parent===actor)
    need(bags.length<=1&&(!bag||bags[0]===bag),'inventory')
    const missing=!now.connected?'self-loading':
      now.ordinary==null?'role-loading':
      now.posture==null||now.piloting==null?'posture-loading':
      now.combat==null?'combat-loading':
      !now.ready?'self-loading':
      opening&&(now.parent==null||!now.position)?'origin-loading':
      !bags.length?'inventory-loading':null
    if(opening&&missing)return missing
    need(!missing&&now.ready&&now.ordinary===true,missing??'ordinary')
    need(now.posture===0||!disposable&&anyPosture&&now.posture===8,'posture-unsafe')
    if(disposable&&progress.stage==='walk'){
      need(!progress.warnings.length,'warning')
      const current=journal()
      if(!questKeys.every(k=>current[k]===false)){
        progress.after={...current,legacy:null,space:null,holiday:null,offers:null,old_warning:null}
        throw new Stop('history-changed')
      }
    }
    need(bags.length===1&&(!bag||bags[0]===bag),'inventory')
    bag=bags[0]
  }
  function stop(reason){
    if(reason)progress.issue??=reason
    closed=true
    observer.stop()
    log.stop()
  }
  function receive(packet){
    if(closed)return
    try{
      const e=messages.parseWorld(packet,{id:actor})
      // World can retire the original presentation during a forced load.
      // Zero population by itself, a replacement or another retirement never
      // authorizes an arrival. The next same-actor scene is independently bound.
      if(initial()&&e?.id===actor&&e.type==='object'&&e.present===false){
        guard()
        need(!retired&&index.get(actor)?.present===true,'changed-lifetime')
        retired=true
        return
      }
      if(retired&&e?.id===actor&&e.type==='object')throw new Stop('changed-lifetime')
      if(disposable&&e?.type==='scene'){
        // Native World permits another loading during the login callback.
        // Only the one server placement at the signed exterior can begin a
        // second projection. Nothing sampled before arrival proves eligibility.
        if(!loads){loads=1;firstPosition=e.position}
        else{
          guard()
          need(initial()&&e.scene===scene&&near(e.position,start.position,.12),'origin')
          // The transport must finish loading even when gameplay is barred.
          // A pre-existing danger or positive history stays terminal. Login
          // pages stay live across the transition until their real close.
          const prior=log.read()
          interrupted??=observer.hazard()
          if(progress.warnings.length)interrupted??='warning'
          if(!['current','loading'].includes(prior.status)||questKeys.some(k=>prior[k]===true))
            interrupted??='history'
          retired=false
          loads=2
          observer.stop()
          log.stop()
          observer=observe541(actor,false,edition,true)
          log=journal464({actor,reader,scope:'P01-77'})
          index=entities()
          transforms=0
          placed=true
        }
      }
      observer.receive(packet)
      if(awaiting)interrupted??=observer.hazard()
      log.receive(packet,e)
      need(!tradeEvent(packet),'transfer')
      const op=packet.readUInt32LE(2)
      if(op===reader.opcode('SuiUpdatePageMessage')||op===reader.opcode('SuiCreatePageMessage'))
        need(e?.type==='page'&&packet.readUInt16LE(0)===2,'dialog')
      if(!e)return
      if(e.type==='page'||e.type==='pageClose'){
        pages.receive(e,progress.stage==='approach')
        if(awaiting)interrupted??=unsafe()
      }
      if(e.type==='chat'&&e.kind==='system'){
        const match=/^@theme_park_jabba\/warning:(ree_yees|jabba|barada|porcellus)$/.exec(e.text)
        if(match&&!progress.warnings.some(r=>r.key===match[1]&&r.stage===progress.stage))progress.warnings.push({key:match[1],stage:progress.stage,leg,serial})
      }
      if(e.type==='logout')return stop()
      if(!['object','cell','baselines','motion','parent','transform','details'].includes(e.type))return
      if(e.type==='object'&&(e.id===actor||e.id===b.id||roomById.has(e.id)||e.id===bag?.id))
        need(e.present&&!index.get(e.id)?.present,'changed-lifetime')
      if(index.apply(e)===false)return
      if(e.id===actor&&e.type==='transform')transforms++
      if(expected&&e.id===actor){
        if(e.parent!=null)need(e.parent===expected,'parent-correction')
        need(e.type!=='transform'&&(!e.position||near(e.position,target,.5)),'movement-correction')
      }
    }catch(e){stop(e instanceof Stop?e.message:'packet')}
  }
  function structure(n){
    const actual=index.get(b.id)
    need(live(actual)&&actual.parent==='0'&&near(actual.position,b.position,.5)&&
      actual.rotation?.length===4&&Math.abs(Math.cos(heading(actual.rotation)-heading(b.rotation))-1)<.00001,'palace')
    if(!n)return
    const c=index.get(byCell.get(n))
    need(live(c)&&c.parent===b.id&&c.index===n,'cell')
  }
  const questKeys=history.filter(k=>!['legacy','space'].includes(k))
  const journal=()=>{
    const current=log.read()
    return {revision:current.status==='current'?current.revision:null,
      ...Object.fromEntries(questKeys.map(k=>[k,truth(current[k])]))}
  }
  const variable=token=>token==='absent'?false:
    token==='present-unknown'||typeof token==='string'&&/^int:-?[0-9]+$/.test(token)?true:null
  const facts=d=>({...journal(),legacy:variable(d.legacy),space:variable(d.space),
    holiday:null,offers:null,old_warning:progress.warnings.length?true:null})
  const fresh=f=>Number.isSafeInteger(f.revision)&&history.every(k=>f[k]===false)
  const home=d=>d.parent==='0'&&near(d.local,origin.local,.12)&&near(d.world,origin.world,.12)
  const headingOK=d=>Math.abs(((d.yaw-origin.yaw+900)%360)-180)<=1
  const seatOK=d=>d.posture===origin.posture&&headingOK(d)
  const indexById=id=>cells[roomById.get(id)]?.index
  let lastReceipt
  async function request(action,phase,initial){
    check(true)
    if(disposable)need(action==='self'&&phase==='SITE','sequence')
    let flags
    if(['height','near'].includes(action)){
      const current=facts(initial)
      need(fresh(current),'history')
      flags=Object.fromEntries(questKeys.map(k=>[k,current[k]]))
    }
    const begin=Date.now(),d=await host.step(action,flags)
    check(true)
    need(d?.scene===scene&&d.phase===phase&&isPin(d.receipt)&&lastReceipt!==d.receipt&&
      Date.now()>=begin&&Date.now()-begin<=6500,'unconfirmed-'+action)
    lastReceipt=d.receipt
    progress.phase=d.phase
    // Each reply proves the ordinary role and unmounted, noncombat posture
    // independently. A move reply itself contains the old pose.
    need(d.posture===observer.current().posture&&Number.isFinite(d.yaw)&&Math.abs(d.yaw)<=360&&
      vector(d.local)&&vector(d.world),'self')
    const room=roomById.get(d.parent)
    progress.last={serial:++serial,room:room??null,cell:indexById(d.parent)??null}
    need(room&&near(d.world,world({position:d.local,cell:indexById(d.parent)},b),.15),'unexpected-cell')
    return d
  }
  async function read(q){
    check()
    const d=await request('self','SITE')
    need(d.parent===byCell.get(q.cell)&&near(d.local,q.position,.12),'walk-blocked')
    if(disposable&&progress.stage==='walk'&&!fresh(facts(d))){
      progress.after=facts(d)
      throw new Stop('history-changed')
    }
    return d
  }
  function next(){
    const n=peer.nextCommand()
    need(Number.isInteger(n)&&n>seq&&n<=0xffffffff,'sequence')
    return seq=n
  }
  async function waitFor(test,issue){
    for(let i=0;i<100;i++){
      check(true)
      if(test(observer.current()))return
      await sleep(100)
    }
    throw new Stop(issue)
  }
  async function posture(to){
    check(true)
    need(observer.current().posture!==to,'posture')
    peer.send((to===0?messages.stand:messages.sit)(actor,next()))
    await waitFor(s=>s.posture===to,'posture')
  }
  async function finish(){
    const d=await request('finish','DONE')
    need(home(d)&&seatOK(d),'return')
    progress.restored=true
    progress.stage='done'
  }
  async function unchanged(issue){
    if(origin.posture===8&&observer.current().posture===0)await posture(8)
    await finish()
    progress.issue=issue
  }
  async function arrival(prior,point,phase){
    await waitFor(s=>transforms>prior&&s.exterior&&near(s.position,point,.12),'arrival')
    const d=await request('self',phase)
    need(d.parent==='0'&&d.posture===0&&near(d.local,point,.12)&&
      near(d.local,observer.current().position,.15),'arrival')
    return d
  }
  async function approach(){
    // Ready and clock replies can precede the last self or inventory frame.
    // Wait on this peer before the very first request only, never after a fault.
    awaiting=true
    try{
      for(let i=0;;i++){
        const missing=check(true,true)
        if(!missing)break
        need(i<65,missing)
        await sleep(100)
      }
    }finally{awaiting=false}
    need(observer.current().exterior,'origin')
    if(disposable){
      // Require the current post-setup exterior, even on a single-scene warp.
      need(near(observer.current().position,start.position,.12),'origin')
      for(let i=0;i<65&&log.read().status==='loading';i++){check();await sleep(100)}
      const initial=await read(start)
      progress.before=facts(initial)
      need(fresh(progress.before),'history')
      need(!progress.warnings.length,'warning')
      progress.cohort='fresh'
      progress.stage='walk'
      return
    }
    origin=await request('open','HOME')
    need(origin.parent==='0'&&near(observer.current().position,origin.local,.15),'origin')
    const initial=await request('self','HOME')
    need(home(initial)&&seatOK(initial),'origin')
    for(let i=0;i<65&&log.read().status==='loading';i++){check(true);await sleep(100)}
    progress.before=facts(initial)
    if(!fresh(progress.before)||!fresh(facts(origin)))return unchanged('history')
    progress.cohort='fresh'
    const height=await request('height','HEIGHT',initial)
    need(home(height)&&seatOK(height),'origin')
    if(!fresh(facts(height)))return unchanged('history')
    if(!Number.isFinite(height.height)||height.height===0||height.height>start.position[1]+.12||
      Math.abs(height.height)>=8000)return unchanged('terrain')
    if(origin.posture===8){
      await posture(0)
      const stood=await request('self','HEIGHT')
      need(home(stood)&&stood.posture===0,'stand')
      if(!fresh(facts(stood)))return unchanged('history')
    }
    check()
    const prior=transforms
    const beforeMove=await request('near','NEAR',height)
    need(home(beforeMove)&&beforeMove.posture===0&&beforeMove.height===height.height,'near')
    anchor=await arrival(prior,start.position,'SITE')
    if(!fresh(facts(anchor))){
      progress.stage='restore'
      progress.ineligible_at_site=true
    }else progress.stage='walk'
  }
  async function restore(){
    expected=target=null
    const point=await read(start)
    const prior=transforms
    const moved=await request('home','RESTORE')
    need(moved.parent==='0'&&near(moved.local,point.local,.12),'exterior')
    await arrival(prior,origin.local,'RETURNED')
    need(home(await request('yaw','YAW')),'return')
    if(origin.posture===8)await posture(8)
    await finish()
  }
  async function cross(reverse){
    if(reverse&&leg===10)leg=6
    const path=legs[reverse?leg-1:leg],samples=reverse?[...path.samples].reverse():path.samples
    let verified=await read(samples[0])
    structure(samples[0].cell)
    if(!reverse&&!leg)need(fresh(facts(verified)),'history')
    const commands=samples.slice(1).map((q,n)=>{
      const a=world(samples[n],b),z=world(q,b)
      return {...q,delta:distance(a,z),yaw:Math.atan2(z[0]-a[0],z[2]-a[2])-(q.cell?heading(b.rotation):0)}
    })
    let since=0
    const last=reverse&&leg===1
    expected=byCell.get(samples[0].cell)
    await walk(commands,check,async(q,speed)=>{
      structure(q.cell)
      const parent=byCell.get(q.cell),changed=parent!==expected
      const stamp=peer.stamp,n=next()
      need(Number.isInteger(stamp)&&stamp>=0&&stamp<=0xffffffff,'clock')
      expected=parent
      target=q.position
      peer.send(messages.movement(actor,n,stamp,{parent,position:q.position,yaw:q.yaw},speed))
      since+=q.delta
      if(changed||!speed||since>=1.25){
        if(changed)await sleep(175)
        verified=await read(q)
        since=0
      }
    },sleep,last?anchor.yaw*Math.PI/180:undefined)
    leg+=reverse?-1:1
    const room=roomById.get(verified.parent)
    progress.rooms.push({room,cell:cells[room].index,serial,returning:reverse})
    if(disposable)progress.rooms.at(-1).parent=verified.parent
    if(!reverse&&required.includes(room))progress.entered.push(room)
    if(!reverse&&leg===legs.length){
      progress.after=facts(verified)
      progress.stage=disposable?'done':'return'
    }else if(last){
      progress.exited=facts(verified)
      need(near(verified.local,start.position,.12),'return')
      progress.exterior_return=true
      progress.stage='restore'
    }
  }
  const report=()=>{
    const result=structuredClone(progress)
    if(disposable){
      if(dialog&&result.issue==='dialog-blocked')result.dialog={...dialog}
      delete result.exited
      delete result.exterior_return
      delete result.restored
    }
    return result
  }
  async function advance(action){
    need(!busy&&!closed&&!progress.issue&&progress.stage!=='done'&&
      (action===progress.stage||!disposable&&action==='return'&&progress.stage==='walk'&&leg>0),'sequence')
    busy=true
    try{
      if(action==='approach')await approach()
      else if(action==='restore')await restore()
      else{
        progress.stage=action
        await cross(action==='return')
      }
    }catch(e){progress.issue??=e instanceof Stop?e.message:'unavailable'}
    finally{busy=false}
    return report()
  }
  function arrivalState(e){
    if(closed||!placed||!disposable||e.phase!=='loading'||e.scene!==scene||
       !near(e.position,start.position,.12))return false
    placed=false
    return true
  }
  const boarding=()=>retired&&initial()
  return Object.freeze({receive,state:e=>observer.state({...e,type:'state'}),arrivalState,boarding,
    advance,report,stop:()=>stop()})
}
