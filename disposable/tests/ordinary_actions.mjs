import test from 'node:test'
import assert from 'node:assert/strict'
import {load} from '../fresh_create.mjs'
import {ordinaryActions,allocation} from '../ordinary_actions.mjs'
import {readFileSync} from 'node:fs'
const client=await load(process.env.STUDIO_TEST_LIBRARY)
const {opcode}=client
const u=(n,len=4)=>{const b=Buffer.alloc(len);b.writeUIntLE(n,0,len);return b}
const cat=(...args)=>Buffer.concat(args)
const str=s=>cat(u(s.length,2),Buffer.from(s))
const actor='101',scene='terrain/example.trn'
function pack(index,data,delta=false,id=actor,tag='OERC'){
  return cat(u(5,2),u(opcode(delta?'DeltasMessage':'BaselinesMessage')),u(+id),u(0),Buffer.from(tag),
    u(index,1),u(data.length),data)
}
const rank='expertise_example_1'
const catalog={trees:{example:[1]},points:[0,0,1],ranks:{[rank]:{tree:1,tier:1,level:1,rank:1,requires:[],excludes:[]}}}
function session(opts={}){
  const controller=new AbortController(),sent=[]
  let n=0
  const peer={actor,get stamp(){return n+20},nextCommand:()=>++n,send:p=>{sent.push(p)}}
  const current=()=>({actor,scene,connected:true,ordinary:true,current:true,inventory:'201',
    exterior:true,parent:'0',mounted:false,posture:0,walkSpeed:2,roadmap:'example',level:2})
  const api=ordinaryActions({client,peer,current,catalog,signal:controller.signal,authorize:()=>true,
    itemInfo:id=>({tangible:true,transferable:true,container:['201','202'].includes(id),
      category:id==='203'?'armor':'misc',arrangements:[['chest'],['hold_r']]}),ground:()=>true,...opts})
  const event=e=>api.raw(null,e)
  event({type:'scene',scene,position:[0,2,0],yaw:0})
  return {api,sent,controller,event}
}
test('equipment selects ordinary command by arrangement and waits for both receipts',async()=>{
  for(const [id,arrangement,command] of [['202',0,'transferitemmisc'],['203',0,'transferitemarmor'],['204',1,'transferitemweapon']]){
    const {api,event,sent}=session()
    for(const key of ['201','202','203','204']){
      event({type:'object',present:true,id:key,template:'example'})
      event({type:'parent',id:key,parent:key==='201'?actor:'201',arrangement:key==='201'?1:-1})
      api.raw(pack(3,cat(u(1,2),u(9,2),u(7)),true,key,'PAEW'))
      event({type:'baselines',id:key})
    }
    const ready=api.equip(id,arrangement)
    assert.equal(sent[0].readUInt32LE(30),opcode(command))
    event({type:'parent',id,parent:actor,arrangement})
    event({type:'result',sequence:1,result:0})
    assert.equal((await ready).parent,actor)
    if(id==='202'){
      const stored=api.transfer('204','202')
      event({type:'result',sequence:2,result:0})
      event({type:'parent',id:'204',parent:'202',arrangement:-1})
      const item=await stored
      assert.deepEqual([item.parent,item.arrangement,item.quantity],['202',-1,7])
      assert.throws(()=>api.transfer('202','202'))
    }
  }
})
test('owner skill and modifier frames establish expertise with no reset',async()=>{
  const {api,sent}=session()
  api.raw(pack(1,cat(u(4,2),Buffer.alloc(16),u(1),u(1),str('expertise'))))
  api.raw(pack(4,cat(u(16,2),Buffer.alloc(16),u(1),u(1),u(0,1),str('example'),u(3),u(1))))
  const observation={current:()=>({characterId:actor,roadmap:'example',level:2})}
  const options={professions:{primary:{roadmap:'example'}}}
  const before=api.readCharacter(observation,options)
  assert.equal(before.profession,'primary')
  assert.equal(before.points,1)
  assert.equal(before.changes,null)
  const ready=api.purchase([rank])
  assert.equal(sent[0].readUInt32LE(2),opcode('ExpertiseRequestMessage'))
  assert.equal(sent[0].at(-1),0)
  api.raw(pack(4,cat(u(1,2),u(3,2),u(1),u(2),u(2,1),str('example'),u(4),u(1)),true))
  api.raw(pack(1,cat(u(1,2),u(3,2),u(1),u(2),u(1,1),str(rank)),true))
  const data=await ready
  assert.deepEqual(data.modifiers.example,{base:4,bonus:1})
  const after=api.readCharacter(observation,options,before)
  assert.deepEqual(after.ranks,[rank])
  assert.equal(after.learned[rank],1)
  assert.equal(after.changes.example.base,1)
  assert.equal(after.points,0)
  assert.throws(()=>api.readCharacter({...observation},options,before))
  assert.equal(data.balance,0)
  assert.equal(data.learned[rank],1)
  assert.throws(()=>api.purchase([rank]))
})
test('walk, face and stop read observed pose only and respect explicit cancellation',async()=>{
  const {api,sent}=session({readPose:async request=>({...request,parent:'0',authoritative:true,
    position:[0,2,0.75],yaw:request.sequence===1?0:1,speed:request.sequence===1?1:0})})
  assert.deepEqual((await api.walk([0,2,1],1)).position,[0,2,.75])
  assert.equal((await api.face(1)).yaw,1)
  assert.equal((await api.stop()).speed,0)
  assert.equal(sent.length,3)
  assert.equal(await api.view(),null)
  const other=session()
  const pending=other.api.stop()
  other.controller.abort()
  await assert.rejects(pending,/Authorization/)
})
if(process.env.STUDIO_EXPERTISE_CATALOG)test('matching data covers every primary path and valid rank',()=>{
  const data=JSON.parse(readFileSync(process.env.STUDIO_EXPERTISE_CATALOG))
  const seen=new Set()
  for(const [roadmap,trees] of Object.entries(data.trees)){
    for(const [key,row] of Object.entries(data.ranks)){
      if(!trees.includes(row.tree))continue
      const owner={roadmap,level:90}
      const learned=['expertise',...row.requires]
      for(const [name,other] of Object.entries(data.ranks)){
        if(other.tier<row.tier&&other.tree===row.tree&&!row.excludes.includes(name)&&!learned.includes(name))learned.push(name)
        if(learned.length>=25)break
      }
      assert.deepEqual(allocation(data,owner,learned,[key]).order,[key])
      seen.add(key)
    }
  }
  assert.equal(seen.size,Object.keys(data.ranks).length)
})

test('World receives unmodified frames and owns disconnect',async()=>{
  const {worldActions}=await import('../ordinary_actions.mjs')
  const signal=new AbortController().signal
  let received,closed=false
  class OfflinePeer {
    constructor(target,handlers){this.handlers=handlers}
    close(){closed=true}
  }
  const {Peer,actions}=worldActions({client:{...client,GamePeer:OfflinePeer},actor,
    nextCommand:()=>1,authorize:()=>true,signal,
    current:()=>({actor,scene,connected:true,ordinary:true,current:true})})
  const connection=new Peer(null,{receive(packet){received=packet}})
  const packet=cat(u(5,2),u(opcode('CmdStartScene')),u(0,1),u(+actor),u(0),str(scene),Buffer.alloc(16))
  connection.handlers.receive(packet)
  assert.equal(received,packet)
  assert.equal(actions.position().scene,scene)
  connection.close()
  assert.equal(closed,true)
  assert.throws(()=>actions.position())
  assert.throws(()=>new Peer(null,{}))
})

test('ordinary waypoint actions require complete owner state and independent results',async()=>{
  const events=[],requests=[]
  const {api,sent,controller}=session({onWaypoint:e=>events.push(e),authorize:r=>!!requests.push(r)})
  const id=n=>cat(u(n),u(0))
  const msg=(op,...parts)=>cat(u(parts.length+1,2),u(opcode(op)),...parts)
  const wide=name=>cat(u(name.length),Buffer.from(name,'utf16le'))
  const result=(seq,n)=>api.raw(msg('ObjControllerMessage',u(0),u(279),id(101),u(0),u(seq),u(0),u(n),u(0)))
  const coords=Buffer.alloc(12)
  const position=[1.25,2,-4]
  position.forEach((n,i)=>coords.writeFloatLE(n,i*4))
  const entry=(op,key,name)=>cat(u(op,1),id(key),u(0),coords,id(0),u(opcode('example')),wide(name),id(key),Buffer.of(1,0))
  const delta=(rev,...entries)=>api.raw(pack(8,cat(u(1,2),u(1,2),u(entries.length),u(rev),...entries),true,'111','YALP'))
  const input={position,name:'Point'}
  assert.equal(api.readWaypoints(),null)
  assert.throws(()=>api.createWaypoint(input))
  for(const player of [110,111]){
    api.raw(msg('SceneCreateObjectByCrc',id(player),Buffer.alloc(28),u(opcode('object/player/shared_player.iff'))))
    api.raw(msg('UpdateContainmentMessage',id(player),id(player===111?101:102),u(0)))
    api.raw(pack(8,cat(u(9,2),Buffer.alloc(8),u(1),u(2),entry(0,player+100,'Point'),
      Buffer.alloc(12+16+8),str('')),false,String(player),'YALP'))
    api.raw(msg('SceneEndBaselines',id(player)))
  }
  api.raw(msg('SceneEndBaselines',id(101)))
  const list=api.readWaypoints()
  assert.deepEqual(list.rows.map(r=>r.id),['211'])
  list.rows[0].id='210'
  assert.throws(()=>api.deleteWaypoint('210'))
  assert.equal(sent.length,0)
  const create=api.createWaypoint(input)
  assert.equal(sent[0].readUInt32LE(30),opcode('requestwaypointatposition'))
  assert.equal(sent[0].toString('utf16le',46),'example 1.250000 2.000000 -4.000000 Point')
  result(1,0)
  delta(4,entry(0,211,'Point'),entry(0,212,''),entry(2,212,'Point'))
  assert.equal((await create).id,'212')
  assert.deepEqual(events[0].changes.map(e=>e.kind),['add','set'])
  const erase=api.deleteWaypoint('212')
  assert.equal(sent[1].readUInt32LE(30),opcode('serverdestroyobject'))
  assert.equal(sent[1].readBigInt64LE(34),212n)
  delta(5,entry(1,212,'Point'))
  result(2,0)
  assert.deepEqual((await erase).after.rows.map(r=>r.id),['211'])
  assert.throws(()=>api.deleteWaypoint('212'))
  const reject=api.deleteWaypoint('211')
  result(3,1)
  assert.equal((await reject).status,'refused')
  const full=api.createWaypoint(input)
  result(4,0)
  const note='@base_player:too_many_waypoints'
  api.raw(msg('ChatSystemMessage',Buffer.of(0),wide(note),u(0)))
  assert.equal((await full).notice,note)
  assert.equal(events.at(-1).notice,note)
  assert.equal(requests[1].kind,'deleteWaypoint')
  // WaypointDataBase::setName stores at most 250 UTF-16 units.
  const name='a'.repeat(248)+'🌏'
  assert.throws(()=>api.createWaypoint({position,name:name+'x'}))
  assert.equal(sent.length,4)
  const long=api.createWaypoint({position,name})
  assert.equal(sent[4].toString('utf16le',46).endsWith(name),true)
  result(99,0)
  // The native ADD and SET can share the final Waypoint data.
  delta(7,entry(0,213,name),entry(2,213,name))
  assert.deepEqual(api.readWaypointProgress(),{kind:'createWaypoint',sequence:5,reply:null,revision:7,
    added:[{id:'213',nameMatches:true,sceneMatches:true,positionMatches:true}]})
  result(5,0)
  assert.equal((await long).id,'213')
  assert.equal(api.readWaypointProgress(),null)
  const next=api.createWaypoint(input)
  result(6,0)
  delta(8,entry(0,214,'Other'))
  const state=api.readWaypointProgress()
  assert.equal(state.reply.result,0)
  assert.equal(state.added[0].nameMatches,false)
  state.reply.result=3
  delta(9,entry(2,214,'Point'))
  assert.equal((await next).reply.result,0)
  delta(11,entry(1,211,'Point'))
  assert.throws(()=>api.deleteWaypoint('211'))
  assert.equal(sent.length,6)
  controller.abort()
  assert.throws(()=>api.readWaypoints())
})
