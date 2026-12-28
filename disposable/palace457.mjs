// One W1-authorized W2 peer only, already attached by the signed supervisor.
// No login, command selection, quest action, event switch or interior placement.
import {createHash} from 'node:crypto'
import {readFileSync} from 'node:fs'
import {bMode} from './swg_test_studio/b_mode.mjs'
import {distance,heading,portalCross,vector,walk,world} from './swg_test_studio/travel_walk.mjs'
import {loginPages} from './login423.mjs'

const scene='terrain/tatooine.trn',building='1177465'
const routeRooms='exterior foyer hall1 stairs1 office hall2 hall4 hall9 hall8 hall9 hall4 throneroom display stairs5 stairs6 garage2 garage1'.split(' ')
const order=[0,1,2,3,4,5,9,23,16,23,9,22,36,17,18,19,34]
const approachPoint=[-5870.891087,90.101901,-6204.990675]
const bag='object/tangible/inventory/shared_character_inventory.iff'
const awards=['ddbe572faa8e03','cb24b5501d8134']
const required=Object.freeze({hall1:2,hall8:16,throneroom:22,display:36,garage2:19,garage1:34})
import {questBuild541} from './quest_build541.mjs'
const used=new WeakSet()
const near=(p,q,r)=>vector(p)&&vector(q)&&distance(p,q)<=r
const live=o=>o?.present===true&&o.ready===true
const delay=ms=>new Promise(resolve=>setTimeout(resolve,ms))
const fields=['jabba_credit','jabba_active','legacy','space','clone_relics_active','clone_relics_completed']
const flag=x=>typeof x==='boolean'?x:null
class Stop extends Error {}
function need(ok,why){if(!ok)throw new Stop(why)}
function frame(p,b){return world({position:p,cell:1},b)}

// W8 A460. Static, pinned by digest; no walk, clearance or actor evidence.
// The hall8 spur goes out and back once, then home via -garage and -entry.
export function palacePlan457(bytes=readFileSync(new URL('./palace457.json',import.meta.url))){
  need(createHash('sha256').update(bytes).digest('hex')==='8c437e6bfa45784e91c02501f51db7f0234ca72445afac33de70dd03ab847625','route')
  const raw=JSON.parse(bytes)
  const b={...raw.building,id:String(raw.building.id)},cells={},legs=[]
  need(b.id===building&&raw.scene==='tatooine','route')
  for(const [key,c] of Object.entries(raw.cells))
    cells[key==='0'?'exterior':c.name]={index:Number(key),id:String(c.parent)}
  for(const track of raw.forward){
    const reverse=track.startsWith('-')
    const t=raw.tracks[reverse?track.slice(1):track]
    need(t.metres<=220&&t.segmentSupport.length===t.samples.length-1,'track')
    const points=reverse?[...t.samples].reverse():t.samples
    let start=0
    const changes=[]
    for(let j=1;j<points.length;j++)if(points[j].cell!==points[j-1].cell)changes.push(j)
    for(const i of changes){
      const from=points[i-1].cell,to=points[i].cell,n=legs.length
      const end=i===changes.at(-1)?points.length-1:i
      const link=raw.links.filter(l=>l.passable&&l.from===from&&l.to===to)
      need(link.length===1&&raw.links.some(l=>l.id===link[0].id&&l.passable&&l.from===to&&l.to===from),'door')
      legs.push({from:routeRooms[n],to:routeRooms[n+1],samples:points.slice(start,end+1),
        polygon:link[0].polygon,portal:link[0].id,door:link[0].door})
      start=end
    }
  }
  need(vector(b.position)&&b.rotation?.length===4&&b.rotation.every(Number.isFinite)&&
    Math.abs(Math.hypot(...b.rotation)-1)<.001&&Math.abs(b.rotation[0])+Math.abs(b.rotation[2])<.001&&
    cells.exterior?.id==='0'&&cells.exterior.index===0&&Array.isArray(legs)&&legs.length===routeRooms.length-1,'building')
  const rooms=[...new Set(routeRooms)]
  const ids=new Set(),indices=new Set()
  for(const name of rooms){
    const cell=cells[name]
    need(Number.isInteger(cell?.index)&&cell.index>=0&&cell.index<39&&typeof cell.id==='string'&&/^[0-9]+$/.test(cell.id)&&
      !ids.has(cell.id)&&!indices.has(cell.index)&&cell.id!==building,'cell-map')
    need(cell.index===order[routeRooms.indexOf(name)]&&(!cell.index||cell.id===String(Number(building)+cell.index)),'destination')
    ids.add(cell.id);indices.add(cell.index)
  }
  need(near(frame([0,.20000008,149],b),approachPoint,.005)&&
    near(frame([0,.20000008,146],b),[-5873.184072,90.101901,-6206.925157],.005),'exterior')
  let last
  for(const [n,leg] of legs.entries()){
    const from=routeRooms[n],to=routeRooms[n+1]
    const {polygon,samples}=leg
    need(leg.from===from&&leg.to===to&&Array.isArray(polygon)&&polygon.length>=3&&polygon.every(vector)&&
      Array.isArray(samples)&&samples.length>=2&&samples.length<=1800,'leg')
    need(samples[0].cell===cells[from].index&&samples.at(-1).cell===cells[to].index&&
      (!last||near(last.position,samples[0].position,.001)),'start')
    if(!n)need(leg.portal===0&&near(samples[0].position,approachPoint,.005),'exterior')
    if(n===10)need(leg.portal===13,'impassable')
    let changes=0
    for(let i=0;i<samples.length;i++){
      const q=samples[i]
      need(vector(q.position)&&[cells[from].index,cells[to].index].includes(q.cell),'sample')
      if(!i)continue
      const a=world(samples[i-1],b),z=world(q,b),delta=distance(a,z)
      need(delta>.001&&delta<=.45&&Math.abs(z[1]-a[1])<=delta*.55,'unsupported-span')
      if(q.cell!==samples[i-1].cell){
        if(!n)need(near(a,frame([0,.20000008,146.18],b),.005)&&near(q.position,[0,.19999928,145.82],.005),'sill')
        const shape=polygon.map(p=>frame(p,b))
        const up=([x,y,z])=>[x,y+.1,z]
        need(++changes===1&&portalCross(up(a),up(z),shape)&&portalCross(up(z),up(a),shape),'door')
      }
    }
    last=samples.at(-1)
  }
  return {building:b,cells,legs}
}

export function bindPalace457(task,host,peer,wire,Index,reader,sleep=delay){
  const actor=peer.actor
  task=Object.freeze({...task})
  const guard=()=>need(host.isCurrent(task)===true&&host.isOriginalB(actor)===true&&peer.actor===actor&&
    peer.local===true&&peer.exclusive===true&&peer.generation===task.generation&&Date.now()<task.expires*1000,'scope')
  need(!used.has(peer)&&typeof task.id==='string'&&task.id.length>0&&task.scope==='P01-77'&&task.tester==='W2'&&task.slot==='legacy-b'&&
    ['fresh','qualified','unclassified'].includes(task.cohort)&&task.scene==='tatooine'&&
    questBuild541(task)&&/^[0-9a-f]{32}$/.test(task.attempt)&&
    /^[0-9a-f]{64}$/.test(task.generation)&&Number.isSafeInteger(task.expires),'scope')
  guard()
  const {building:b,cells,legs}=palacePlan457(),start=legs[0].samples[0]
  const byIndex=new Map(routeRooms.map(name=>[cells[name].index,cells[name].id]))
  const byId=new Map(routeRooms.map(name=>[cells[name].id,name]))
  const bagCrc=reader.opcode(bag)
  const index=new Index(t=>t===bagCrc||t===bag?'inventory':t),mode={},pages=loginPages({serverClose:true})
  const cards=new Map()
  let retained
  const me=()=>index.get(actor),rooms=[],observations=[],warnings=[]
  const progress={cohort:'unclassified',before:null,after:null,placed:false,restored:false,finished:false}
  let identity,expected,target,arrived=false,ready=false,stopped=false,busy=false,stage='approach'
  let serial=0,cursor=-1,seq=0,leg=0,origin,verified,issue
  used.add(peer)
  function intact(){
    const bags=[...index.values()].filter(o=>live(o)&&o.template==='inventory'&&o.parent===actor)
    need(bags.length===1,'inventory')
    const direct=awards.map(key=>[...cards.values()].filter(row=>row.key===key&&row.complete&&
      live(row.obj)&&row.obj.parent===bags[0].id&&index.get(row.obj.id)===row.obj))
    need(direct.every(rows=>rows.length===1),'awards')
    const now=[bags[0],...direct.map(rows=>rows[0].obj)]
    if(!retained)retained=now
    need(now.every((o,i)=>retained[i]===o),'awards')
  }
  function check(){
    guard()
    need(ready&&arrived&&!stopped&&live(me())&&me()===identity&&mode.current&&
      !mode.current.entries.has('admin')&&!pages.blocked(),'ordinary')
    if(retained)intact()
  }
  function receive(packet,e){
    if(stopped)return
    try{
      const op=packet?.length>=6?packet.readUInt32LE(2):null
      if(op===reader.opcode('SuiUpdatePageMessage')||op===reader.opcode('SuiCreatePageMessage'))
        need(e?.type==='page'&&packet.readUInt16LE(0)===2,'page')
      if((op===reader.opcode('BaselinesMessage')||op===reader.opcode('DeltasMessage'))&&[3,6].includes(packet[18])){
        const row=cards.get(String(packet.readBigInt64LE(6)))
        if(row){
          need(op===reader.opcode('BaselinesMessage')&&packet.toString('ascii',14,18)==='ONAT'&&
            row.next===packet[18]&&packet.length>=25&&packet.readUInt16LE(0)===5&&
            packet.readUInt32LE(19)===packet.length-23&&packet.readUInt16LE(23)>0,'award-package')
          row.next=row.next===3?6:7
        }
      }
      if((op===reader.opcode('BaselinesMessage')||op===reader.opcode('DeltasMessage'))&&
          String(packet.readBigInt64LE(6))===actor&&packet[18]===4){
        need(arrived&&me()?.present&&packet.toString('ascii',14,18)==='OERC'&&
          !bMode(packet,reader,!!mode.current,mode),'mode')
        identity=me()
      }
      if(!e)return
      if(e.type==='scene'){
        need(!arrived&&e.scene===scene,'scene')
        arrived=true
      }else if(e.type==='page'||e.type==='pageClose')pages.receive(e,stage==='approach')
      else if(e.type==='chat'&&e.kind==='system'&&(stage==='walk'||stage==='return')){
        const match=/^@theme_park_jabba\/warning:(ree_yees|jabba|barada|porcellus)$/.exec(e.text)
        if(match)warnings.push({key:match[1],serial,step:leg,direction:stage})
      }
      else if(e.type==='logout')stopped=true
      else if(['object','cell','baselines','motion','parent','transform','details'].includes(e.type)){
        if(e.type==='object'&&(e.id===actor||byId.has(e.id)||e.id===building)&&(!e.present||index.get(e.id)?.present)){
          if(e.id!==actor&&stage==='restore')return
          throw new Stop('changed-lifetime')
        }
        const accepted=index.apply(e)
        if(accepted===false)return
        const obj=index.get(e.id),row=cards.get(e.id)
        if(row){
          need(e.type!=='object'&&(e.type!=='parent'||e.parent===row.bag),'award-lifetime')
          if(e.type==='baselines'){
            need(!row.complete&&row.next===7,'award-incomplete')
            row.complete=true
          }
        }else if(e.type==='parent'&&obj?.present&&!obj.ready){
          const parent=index.get(e.parent)
          if(parent?.present&&parent.template==='inventory'&&parent.parent===actor){
            const key=host.cardAlias(e.id)
            if(awards.includes(key))cards.set(e.id,{obj,key,bag:parent.id,next:3})
          }
        }
        if(expected&&e.id===actor){
          if(e.parent!=null&&e.parent!==expected)throw new Stop('parent-correction')
          if(e.type==='transform'||e.position&&target&&!near(e.position,target,.5))throw new Stop('movement-correction')
        }
      }
    }catch(error){stopped=true;issue=error instanceof Stop?error.message:'packet'}
  }
  function next(){
    check()
    const n=peer.nextCommand()
    need(Number.isSafeInteger(n)&&n>seq&&n<=0xffffffff,'sequence')
    return seq=n
  }
  async function read(){
    check()
    const req=Object.freeze({scene,epoch:1,serial:++serial,token:task.attempt})
    const start=Date.now(),d=await host.readSelf(req)
    check()
    need(d?.actor===actor&&d.scene===scene&&d.serial===serial&&d.token===req.token&&d.epoch===1&&
      d.complete===true&&d.exclusive===true&&d.connected===true&&Number.isSafeInteger(d.before)&&
      d.before>=cursor&&Number.isSafeInteger(d.after)&&d.after>d.before&&Date.now()>=start&&
      Date.now()-start<=6500,'stale-self')
    cursor=d.after
    need(d.ordinary===true&&d.mounted===false&&d.piloting===false&&d.chair===false&&d.combat===false&&
      [0,8].includes(d.posture)&&d.posture===me().posture&&Number.isFinite(d.yaw)&&Math.abs(d.yaw)<=360&&
      vector(d.position)&&vector(d.world),'self')
    const room=byId.get(d.parent)
    observations.push({serial,room:room??null,cell:room?cells[room].index:null})
    need(room&&near(d.world,world({position:d.position,cell:cells[room].index},b),.15),'unexpected-cell')
    return structuredClone(d)
  }
  function same(actual,sample){
    need(actual.parent===byIndex.get(sample.cell)&&near(actual.position,sample.position,.12)&&
      actual.posture===0,'walk-blocked')
  }
  async function history(when){
    check()
    const result=await host.history(task,when)
    check()
    if(result==null)return null
    need(result.actor===actor&&result.attempt===task.attempt&&result.generation===task.generation,'history')
    const out={...Object.fromEntries(fields.map(k=>[k,flag(result[k])])),holiday:flag(result.holiday),
      pointer_jabba:flag(result.quests?.pointer_jabba?.present),
      offers:flag(result.offers),old_warning:flag(result.old_warning),new_credit:flag(result.new_credit)}
    if(result.status==='current'&&Number.isSafeInteger(result.revision)){
      out.revision=result.revision
      // journal464 projects only the named P01 keys and boolean facts.
      out.quests=structuredClone(result.quests)
      out.changes=structuredClone(result.changes)
    }
    return out
  }
  async function placedAt(expected){
    // A request may return before the owning World receives its transform.
    for(let i=0;i<300;i++){
      check()
      if(me().parent==='0'&&vector(me().position)&&Math.hypot(me().position[0]-expected[0],
        me().position[2]-expected[2])<=.25){
        const d=await read()
        need(d.parent==='0'&&d.posture===0&&near(d.position,me().position,.15),'placement')
        return d
      }
      await sleep(100)
    }
    throw new Stop('placement')
  }
  async function posture(upright,pose){
    peer.send((upright?wire.stand:wire.sit)(actor,next()))
    const until=Date.now()+6000
    while(me().posture!==(upright?0:8)){
      check()
      need(Date.now()<until,'posture')
      await sleep(100)
    }
    const d=await read()
    need(d.parent==='0'&&near(d.position,pose.position,.12),'changed-origin')
    return d
  }
  async function approach(){
    // World ready can precede the final two inventory children.
    for(let i=0;i<120&&[...cards.values()].filter(c=>c.complete).length<2;i++){
      check()
      await sleep(100)
    }
    intact()
    progress.before=await history('before')
    const prior=progress.before
    if(task.cohort!=='unclassified'){
      need(prior&&(task.cohort==='fresh'?fields.every(k=>prior[k]===false):
        [prior.jabba_credit,prior.legacy,prior.space].includes(true)),'history')
      progress.cohort=task.cohort
    }
    origin=await read()
    need(origin.parent==='0'&&me().parent==='0'&&near(me().position,origin.position,.25),'origin')
    const [x,,z]=start.position
    const req=Object.freeze({scene,epoch:1,serial:++serial,token:task.attempt,points:[[x,z]]})
    const clock=Date.now(),d=await host.height(req)
    check()
    need(d?.scene===scene&&d.actor===actor&&d.epoch===1&&d.serial===serial&&d.token===req.token&&
      d.complete===true&&d.exclusive===true&&Number.isSafeInteger(d.before)&&d.before>=cursor&&
      Number.isSafeInteger(d.after)&&d.after>d.before&&Date.now()>=clock&&Date.now()-clock<=6500&&
      d.samples?.length===1&&vector(d.samples[0])&&Math.abs(d.samples[0][0]-x)<.001&&
      Math.abs(d.samples[0][2]-z)<.001&&d.samples[0][1]!==0&&Math.abs(d.samples[0][1])<8000&&
      d.samples[0][1]<=start.position[1]+.12,'terrain')
    cursor=d.after
    need(await host.keepOrigin(task,structuredClone(origin))===true,'return-scope')
    check()
    if(origin.posture===8)await posture(true,origin)
    check()
    await host.near('palace-foyer',x,z)
    verified=await placedAt(start.position)
    progress.placed=true
    stage='walk'
    same(verified,start)
  }
  function structure(indexNumber){
    const actual=index.get(building)
    need(live(actual)&&actual.parent==='0'&&near(actual.position,b.position,.5)&&
      actual.rotation?.length===4&&Math.abs(Math.cos(heading(actual.rotation)-heading(b.rotation))-1)<.00001,'palace')
    if(indexNumber===0)return
    const cell=index.get(byIndex.get(indexNumber))
    need(live(cell)&&cell.index===indexNumber&&cell.parent===building,'current-cell')
  }
  async function cross(reverse){
    if(reverse&&leg===10)leg=6
    const path=legs[reverse?leg-1:leg],samples=reverse?[...path.samples].reverse():path.samples
    same(await read(),samples[0])
    structure(samples[0].cell)
    const commands=samples.slice(1).map((q,n)=>{
      const a=world(samples[n],b),z=world(q,b)
      return {...q,delta:distance(a,z),yaw:Math.atan2(z[0]-a[0],z[2]-a[2])-(q.cell?heading(b.rotation):0)}
    })
    let since=0
    expected=byIndex.get(samples[0].cell)
    await walk(commands,check,async(q,speed)=>{
      structure(q.cell)
      const parent=byIndex.get(q.cell),change=parent!==expected
      const stamp=peer.stamp
      need(Number.isInteger(stamp)&&stamp>=0&&stamp<=0xffffffff,'clock')
      expected=parent
      target=q.position
      peer.send(wire.movement(actor,next(),stamp,{parent,position:q.position,yaw:q.yaw},speed))
      since+=q.delta
      if(change||!speed||since>=1.25){
        if(change)await sleep(175)
        verified=await read()
        same(verified,q)
        since=0
      }
    },sleep)
    expected=target=null
    leg+=reverse?-1:1
    rooms.push({room:routeRooms[leg],cell:samples.at(-1).cell,serial,returning:reverse})
    if(!reverse&&leg===legs.length){
      stage='return'
      // Missing independent credit observations must never obstruct egress.
      try{progress.after=await history('after')}catch{progress.after=null}
    }else if(reverse&&!leg){
      stage='restore'
      try{progress.exited=await history('exited')}catch{progress.exited=null}
    }
  }
  function exterior(d){
    if(d?.parent!=='0'||d.posture!==0||!vector(d.position))return false
    return legs[0].samples.some(q=>q.cell===0&&
      Math.hypot(q.position[0]-d.position[0],q.position[2]-d.position[2])<=.12)
  }
  async function restore(){
    const point=await read()
    if(issue)need(exterior(verified)&&exterior(point)&&near(verified.position,point.position,.12),'exterior')
    else same(point,start)
    check()
    await host.restorePosition(origin.position.slice())
    const back=await placedAt(origin.position)
    need(back.parent==='0'&&near(back.position,origin.position,.12),'return-position')
    check()
    await host.restoreYaw(origin.yaw)
    if(origin.posture===8)await posture(false,origin)
    const actual=await read()
    need(actual.parent==='0'&&near(actual.position,origin.position,.12)&&actual.posture===origin.posture&&
      Math.abs(((actual.yaw-origin.yaw+540)%360)-180)<=1,'return')
    progress.restored=true
    progress.awards_retained=true
    progress.finished=true
    stage='done'
  }
  function report(){
    return structuredClone({...progress,stage,issue:issue??null,rooms,observations,warnings,
      exterior_return:!!(issue&&!stopped&&stage==='walk'&&leg===0&&exterior(verified)),
      entered:Object.keys(required).filter(name=>rooms.some(e=>!e.returning&&e.room===name))})
  }
  async function advance(op){
    const back=op==='restore'&&report().exterior_return
    need(!busy&&(back||!issue&&stage!=='done'&&(op===stage||op==='return'&&stage==='walk')),'sequence')
    busy=true
    try{
      check()
      if(op==='approach')await approach()
      else if(op==='restore'){stage='restore';expected=null;await restore()}
      else if(op==='return'&&!leg){stage='restore';await restore()}
      else{
        stage=op
        await cross(op==='return')
      }
    }catch(error){issue??=error instanceof Stop?error.message:'unavailable'}
    finally{busy=false}
    return report()
  }
  return {receive,advance,report,stop(){stopped=true},state(e){
    if(e.phase==='ready'&&e.scene===scene&&!ready)ready=true
    else if(ready)stopped=true
  }}
}
