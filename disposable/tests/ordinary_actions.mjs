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
  const current=()=>({actor,scene:opts.testScene??scene,connected:true,ordinary:true,current:true,inventory:'201',
    exterior:true,parent:'0',mounted:false,posture:0,walkSpeed:2,roadmap:'example',level:2,session:'ordinary'})
  const api=ordinaryActions({client,peer,current,catalog,signal:controller.signal,authorize:()=>true,
    itemInfo:id=>({tangible:true,transferable:true,container:['201','202'].includes(id),
      category:id==='203'?'armor':'misc',arrangements:[['chest'],['hold_r']]}),ground:()=>true,...opts})
  const event=e=>api.raw(null,e)
  event({type:'scene',scene:opts.testScene??scene,position:[0,2,0],yaw:0})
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

function seen(event,id,parent){
  event({type:'object',id,present:true,template:1})
  if(parent)event({type:'parent',id,parent,arrangement:parent===actor?1:-1})
  event({type:'baselines',id})
}
const net=id=>cat(u(+id),u(0))
const wide=x=>cat(u(x.length),Buffer.from(x,'utf16le'))
const header=(type,count)=>cat(u(count,2),u(opcode(type)))
test('stack actions require the live enabled notification and the offered quantity page',async()=>{
  const changes=[]
  const {api,event,sent}=session({onObservation:x=>changes.push(x)})
  seen(event,'201',actor)
  seen(event,'202','201')
  const menu=async(type,flags,label)=>{
    const response=api.stackMenu('202')
    const seq=sent.at(-1).at(-1)
    api.raw(cat(header('ObjControllerMessage',5),u(0),u(327),net(actor),u(0),
      net(202),net(actor),u(1),Buffer.of(1,0),u(type,2),Buffer.of(flags),wide(label),Buffer.of(seq)))
    return response
  }
  for(const [type,flags,label] of [[159,1,'@autostack:unstack'],[160,3,'@other:menu'],[159,7,'@autostack:unstack']]){
    const m=await menu(type,flags,label)
    assert.deepEqual(m.options,[])
    assert.throws(()=>api.unstack('202',m.sequence))
  }
  for(const [type,action,label] of [[160,'stack','@autostack:stack'],[120,'unstack','@sui:unstack'],
      [111,'unstack','@autostack:unstack'],[159,'unstack','@autostack:unstack']]){
    const m=await menu(type,3,label)
    assert.equal(api[action]('202',m.sequence).submitted,true)
    assert.equal(sent.at(-1).readUInt16LE(14),type)
    assert.throws(()=>api[action]('202',m.sequence))
    if(type===111)api.dismissStack()
  }
  const page={type:'page',page:11,template:'Script.inputBox',object:'202',commands:[
    {code:3,wide:['@autostack:stacksize'],narrow:['Prompt.lblPrompt','Text']},
    {code:5,wide:[],narrow:['',String.fromCharCode(9),'callback','txtInput','LocalText','cmbInput','SelectedText']}]}
  event({...page,object:'404'})
  assert.equal(api.quantityOffer(),null)
  event(page)
  assert.equal(api.quantityOffer().item,'202')
  assert.throws(()=>api.splitQuantity('202',11,0))
  event({type:'details',id:'202',fields:{count:5}})
  api.splitQuantity('202',11,2)
  assert.deepEqual(sent.at(-1),client.pageResponse(11,0,['2','']))
  assert.throws(()=>api.splitQuantity('202',11,2))
  event({type:'details',id:'202',fields:{count:3}})
  const splitIndex=changes.length
  seen(event,'204','201')
  api.raw(pack(3,cat(u(1,2),u(9,2),u(2)),true,'204','ONAT'))
  assert.equal(api.readItem('202').quantity,3)
  assert.equal(api.readItem('204').quantity,2)
  api.raw(pack(3,cat(u(1,2),u(9,2),u(5)),true,'202','ONAT'))
  event({type:'object',id:'204',present:false})
  assert.deepEqual(changes.slice(splitIndex-1).map(e=>[e.id,e.before?.quantity,e.after?.quantity]),[
    ['202',5,3],['204',undefined,null],['204',null,2],['202',3,5],['204',2,undefined]])
  assert.equal(api.readItem('204'),null)
  api.raw(cat(header('ChatSystemMessage',4),Buffer.of(0),wide('@autostack:full_container'),wide('')))
  assert.equal(changes.at(-2).before.quantity,2)
  assert.equal(changes.at(-1).key,'@autostack:full_container')
  event({type:'object',id:'202',present:false})
  assert.equal(changes.at(-1).after,null)
})
test('owner status, invitation and performance remain separate from queue responses',async()=>{
  const {api,event,sent}=session()
  seen(event,'202')
  assert.throws(()=>api.join('202'))
  const invited=api.invite('202')
  assert.equal(sent.at(-1).readUInt32LE(30),opcode('invite'))
  event({type:'result',kind:'say',sequence:1,result:0})
  assert.equal((await invited).result,0)
  api.raw(pack(6,cat(u(3,2),u(13,2),net(0),u(14,2),net(202),str('Example'),net(0),u(20,2),u(7)),true))
  assert.equal(api.readStatus().inviter,'202')
  assert.equal(api.readStatus().performanceType,7)
  const joined=api.join('202')
  event({type:'result',kind:'say',sequence:2,result:1,detail:20})
  assert.equal((await joined).detail,20)
  assert.equal(api.readStatus().group,'0')
  assert.throws(()=>api.perform('say','arbitrary'))
  const dancing=api.perform('startDance','basic')
  event({type:'result',kind:'say',sequence:3,result:0})
  assert.equal((await dancing).result,0)
  api.raw(pack(1,cat(u(2,2),u(0,2),u(22),u(1,2),u(0)),true))
  assert.equal(api.readStatus().cash,0)
  assert.equal(api.readStatus().bank,22)
})
test('direct vendor list is scoped to one loaded vendor and correlated page',async()=>{
  const {api,event,sent}=session()
  assert.throws(()=>api.vendorInventory('202'))
  seen(event,'202')
  assert.throws(()=>api.vendorInventory('202',{min:20,max:5}))
  const query=api.vendorInventory('202',{all:'food',min:1,max:22,offset:3})
  const p=sent.at(-1)
  assert.equal(p.readUInt16LE(),17)
  assert.equal(p.readInt32LE(6),3)
  assert.equal(p.readInt32LE(14),7)
  assert.equal(p.readBigInt64LE(p.length-11),202n)
  const response=n=>cat(header('AuctionQueryHeadersResponseMessage',8),u(n),u(7),u(1),str(''),
    u(1),wide('Food'),u(1),net(25),Buffer.of(0),u(1),u(2),u(3),u(0,2),net(23),u(0,2),net(0),
    u(0,2),Buffer.alloc(24),u(3,2),Buffer.of(1))
  api.raw(response(99))
  api.raw(response(p.readUInt32LE(10)))
  const result=await query
  assert.equal(result.rows[0].name,'Food')
  assert.equal(result.rows[0].buyNow,3)
  assert.equal(result.more,true)
})

test('personal full-container prose and queue acknowledgement settle only the observed transfer',async()=>{
  const {api,event}=session()
  seen(event,'201',actor)
  seen(event,'202',actor)
  seen(event,'203','201')
  event({type:'details',id:'203',fields:{count:7}})
  const part=id=>cat(net(id),str(''),u(0),str(''),wide(''))
  function notice(owner){
    const body=cat(Buffer.of(1),u(0xffffffff),str('container_error_message'),u(0),str('container03'),
      part(owner),part(0),part(0),Buffer.alloc(9))
    const pad=body.length%2
    return cat(header('ChatSystemMessage',4),Buffer.of(0),wide(''),u(1+(body.length+pad)/2),
      u(pad,2),body,Buffer.alloc(pad))
  }
  const result=n=>event({type:'result',kind:'say',sequence:n,result:0})
  const observing=api.transferObserved('203','202',{exclusive:true})
  result(1)
  api.raw(notice(999))
  api.raw(notice(actor).subarray(0,-1))
  api.raw(cat(header('ChatSystemMessage',4),Buffer.of(0),wide('@container_error_message:container03'),wide('')))
  assert.throws(()=>api.transfer('203','202'))
  api.raw(notice(actor))
  const refusal=await observing
  assert.equal(refusal.status,'refusal-observed')
  assert.equal(refusal.notice.key,'container_error_message:container03')
  assert.deepEqual(refusal.before,refusal.after)
  const second=api.transferObserved('203','202')
  api.raw(notice(actor))
  result(2)
  assert.equal((await second).status,'ambiguous')
  const moved=api.transfer('203','202')
  event({type:'parent',id:'203',parent:'202',arrangement:-1})
  result(3)
  assert.equal((await moved).quantity,7)
})

test('owner inventory, arrangement and cell changes use observed links and distinct coordinate frames',async()=>{
  const {api,event}=session()
  const bag='object/tangible/inventory/shared_character_inventory.iff'
  event({type:'object',present:true,id:'201',template:opcode(bag)})
  event({type:'parent',id:'201',parent:actor,arrangement:0})
  assert.equal(api.readInventory(),null)
  event({type:'baselines',id:'201'})
  assert.equal(api.readInventory().id,'201')
  seen(event,'203','201')
  assert.equal(api.readEquipment('203').slots,null)
  event({type:'parent',id:'203',parent:actor,arrangement:1})
  assert.deepEqual(api.readEquipment('203').slots,['hold_r'])
  seen(event,'301','0')
  seen(event,'302','301')
  api.raw(pack(3,cat(u(6,2),u(2)),false,'302','TLCS'))
  event({type:'parent',id:actor,parent:'0'})
  const step=api.walk([0,2,1],1)
  api.raw(cat(header('UpdateContainmentMessage',4),net(actor),net(302),u(0xffffffff)))
  await assert.rejects(step,/parent change/)
  assert.deepEqual(api.readLocation().cell,{id:'302',index:2,building:'301'})
  assert.equal(api.readLocation().pose,null)
  event({type:'transform',id:actor,parent:'302',position:[1,2,3],rotation:[0,0,0,1]})
  assert.deepEqual(api.readLocation().pose.position,[1,2,3])
  event({type:'parent',id:actor,parent:'0'})
  assert.equal(api.readLocation().cell,null)
  assert.equal(api.readLocation().pose,null)
})

test('observed peer fields are lifetime scoped and disappear on loss',()=>{
  const updates=[]
  const {api,event,controller}=session({peers:['202'],onPeer:x=>updates.push(x)})
  assert.throws(()=>api.readPeer('203'))
  seen(event,'202','0')
  api.raw(pack(6,cat(u(3,2),u(13,2),net(31),u(19,2),u(76),u(20,2),u(42)),true,'202'))
  api.raw(pack(6,cat(u(3,2),u(2,2),u(0,1),u(8,2),u(44,2),u(17,2),net(101)),true,'202'))
  assert.equal(api.readPeer('202').group,'31')
  assert.equal(api.readPeer('202').performanceType,42)
  seen(event,'303','0')
  seen(event,'302','303')
  api.raw(pack(3,cat(u(6,2),u(2)),false,'302','TLCS'))
  const move={id:'202',parent:'302',type:'motion',sequence:3,position:[2,4,6],rotation:[0,0,0,1],speed:1}
  event(move)
  event({...move,sequence:2,parent:'0'})
  const status=api.readPeerStatus('202')
  assert.equal(status.fields.inCombat.value,false)
  assert.equal(status.fields.level.value,44)
  assert.equal(status.fields.intendedTarget.value,actor)
  assert.ok(status.poseOrder>status.fields.level.order)
  assert.equal(api.readPeer('202').cell.building,'303')
  assert.deepEqual(api.readPeer('202').pose.position,[2,4,6])
  seen(event,'204','202')
  event({type:'parent',id:'204',parent:'202',arrangement:1})
  assert.deepEqual(api.readPeer('202').equipment[0].slots,['hold_r'])
  event({type:'object',id:'204',present:false})
  assert.deepEqual(api.readPeer('202').equipment,[])
  event({type:'parent',id:'202',parent:'0'})
  assert.equal(api.readPeer('202').pose,null)
  event({type:'object',id:'202',present:false})
  assert.equal(updates.at(-1).observation,null)
  seen(event,'202','0')
  assert.deepEqual(api.readPeerStatus('202').fields,{})
  assert.equal(api.readPeer('202').performanceType,null)
  controller.abort()
  assert.equal(updates.at(-1).observation,null)
})

test('authorized participant observations carry only scoped fields and invalidate on gaps or loss',async()=>{
  const {participantObservations}=await import('../participant_observations.mjs')
  const {api,event}=session()
  seen(event,'204',actor)
  const self={actor,attempt:'a',session:'first',items:['204']}
  const peer={actor:'202',attempt:'b',session:'next',items:[]}
  let frame,ok=true
  const opts={assignment:'group',current:()=>ok,send:f=>{frame=f;return true}}
  const sender=participantObservations({...opts,self,peer,actions:api})
  const receiver=()=>participantObservations({...opts,self:peer,peer:self,
    actions:{readLocation:()=>({actor:'202'})}})
  sender.publish()
  assert.equal(frame.data.cash,undefined)
  const r=receiver()
  assert.equal(r.receive(frame).observation.equipment[0].id,'204')
  assert.throws(()=>r.receive(frame))
  assert.equal(r.read(),null)
  for(const bad of [{sequence:3},{assignment:'other'},{from:{...frame.from,session:'lost'}},
      {data:{...frame.data,extra:'unsupported'}}]){
    const channel=receiver()
    assert.throws(()=>channel.receive({...frame,...bad}))
    assert.equal(channel.read(),null)
  }
  const ended=receiver()
  ended.receive(frame)
  ended.lost()
  assert.equal(ended.read(),null)
  ok=false
  assert.throws(()=>sender.publish())
})

test('vendor selling queries retain typed native conditions in sent metadata',async()=>{
  const events=[]
  const {api,event,sent}=session({onObservation:e=>events.push(e)})
  seen(event,'202')
  const base={attributeCrc:123,required:true}
  const conditions=[{...base,comparison:'int',min:-4,max:12},
    {...base,comparison:'float',min:0.125,max:1.25},
    ...['equal','notEqual','contains','notContains'].map(comparison=>({...base,comparison,value:'abc'}))]
  assert.throws(()=>api.vendorInventory('202',{conditions,list:'offers'}))
  assert.throws(()=>api.vendorInventory('202',{conditions:[{...conditions[0],max:-5}]}))
  const result=api.vendorInventory('202',{conditions,match:'notAny'})
  conditions[0].min=42
  const p=sent.at(-1),n=p.readUInt32LE(10)
  const range=Buffer.alloc(16)
  range.writeDoubleLE(0.125)
  range.writeDoubleLE(1.25,8)
  assert.deepEqual(p.subarray(44,-11),cat(u(6),u(123),Buffer.of(1,0),u(0xfffffffc),u(12),
    u(123),Buffer.of(1,1),range,...[2,3,4,5].map(k=>cat(u(123),Buffer.of(1,k),str('abc'))),Buffer.of(3)))
  const meta=events.find(e=>e.kind==='vendorSent').request
  assert.equal(meta.filters.conditions[0].min,-4)
  assert.equal(meta.requestId,n)
  api.raw(cat(header('AuctionQueryHeadersResponseMessage',8),u(n),u(7),Buffer.alloc(15)))
  assert.deepEqual((await result).filters,meta.filters)
})

test('only offered Register under enabled vendor control may select a current category',async()=>{
  const {api,event,sent}=session()
  seen(event,'202')
  async function menu(label,parent=1,flags=3){
    const result=api.vendorMenu('202'),n=sent.at(-1).at(-1)
    api.raw(cat(header('ObjControllerMessage',5),u(0),u(327),net(actor),u(0),net(202),net(actor),
      u(2),Buffer.of(1,0),u(111,2),Buffer.of(1),wide('@player_structure:vendor_control'),
      Buffer.of(2,parent),u(113,2),Buffer.of(flags),wide('@player_structure:'+label),Buffer.of(n)))
    return result
  }
  for(const m of [await menu('unregister_vendor'),await menu('register_vendor',0),await menu('register_vendor',1,7)]){
    assert.equal(m.register,false)
    assert.throws(()=>api.registerVendor('202',m.sequence))
  }
  const offer=await menu('register_vendor')
  api.registerVendor('202',offer.sequence)
  assert.equal(sent.at(-1).readUInt16LE(14),113)
  assert.throws(()=>api.registerVendor('202',offer.sequence))
  const label='@player_structure:subcat_example'
  event({type:'page',page:20,template:'Script.ListBox',object:'202',commands:[
    {code:3,wide:['@player_structure:vendor_mapcat_t'],narrow:['bg.caption.lblTitle','Text']},
    {code:3,wide:['@player_structure:vendor_mapcat_d'],narrow:['Prompt.lblPrompt','Text']},
    {code:4,wide:['0'],narrow:['List.dataList','Name']},
    {code:3,wide:[label],narrow:['List.dataList.0','Text']},
    {code:5,wide:[],narrow:['',String.fromCharCode(9),'callback','List.lstList','SelectedRow']}]})
  assert.deepEqual(api.vendorCategories().rows,[label])
  assert.throws(()=>api.selectVendorCategory('202',20,0,'other'))
  api.selectVendorCategory('202',20,0,label)
  assert.deepEqual(sent.at(-1),client.pageResponse(20,0,['0']))
  assert.equal(api.vendorCategories(),null)
})

test('current planet map requests full vectors and reads actual dynamic category IDs',async()=>{
  const {api,sent}=session()
  const map=api.planetMap()
  assert.deepEqual(sent[0],cat(header('GetMapLocationsMessage',5),str('example'),Buffer.alloc(12)))
  const reply=planet=>cat(header('GetMapLocationsResponseMessage',8),str(planet),u(0),u(1),
    net(202),wide('shop'),u(0x3f800000),u(0),Buffer.of(8,4,0),u(0),u(1),u(2),u(3))
  api.raw(reply('another'))
  api.raw(reply('example'))
  assert.deepEqual((await map).dynamic,[{id:'202',name:'shop',x:1,z:0,category:8,subcategory:4,flags:0}])
})

test('personal text is literal, owner scoped and excludes chat, broadcasts and prose',()=>{
  const rows=[]
  const {api,controller}=session({onPersonalText:e=>rows.push(e)})
  const system=(flags,text,extra='')=>cat(header('ChatSystemMessage',4),Buffer.of(flags),wide(text),wide(extra))
  for(const flags of [1,2,4])api.raw(system(flags,'Other'))
  api.raw(system(0,'@other:key'))
  api.raw(system(0,'Mixed','extra'))
  api.raw(null,{type:'chat',kind:'room',text:'Other'})
  api.raw(system(0,'Personal text'))
  controller.abort()
  api.raw(system(0,'Ended'))
  assert.deepEqual(rows,[{actor,scene,text:'Personal text'}])
})

test('explicit no-target packup preserves owner timers and exact queue fields independently',async()=>{
  const events=[],requests=[]
  const {api,sent}=session({onObservation:e=>events.push(e),authorize:r=>{requests.push(r);return true}})
  const denied=session({authorize:()=>false})
  assert.throws(()=>denied.api.remoteCityHousePackup())
  assert.equal(denied.sent.length,0)
  assert.throws(()=>api.remoteCityHousePackup('202'))
  const reply=api.remoteCityHousePackup()
  const crc=opcode('remotecityhousepackup'),group=opcode('city_house_packup')
  const {sequence}=requests[0]
  assert.deepEqual(sent,[cat(header('ObjControllerMessage',5),u(35),u(278),net(actor),
    u(0),u(sequence),u(crc),net(0),u(0))])
  const frame=(who,code,...data)=>cat(header('ObjControllerMessage',5),u(11),u(code),net(who),u(0),...data)
  const update=(who,n,c,g)=>frame(who,1096,Buffer.of(4),u(n),u(c),u(g),u(0),u(0))
  api.raw(update('202',sequence,crc,group))
  api.raw(update(actor,sequence,crc+1,group))
  api.raw(update(actor,0,0,group+1))
  api.raw(frame('202',279,u(sequence),u(0),u(0),u(0)))
  api.raw(frame(actor,279,u(sequence+1),u(0),u(0),u(0)))
  assert.equal(events.length,0)
  api.raw(update(actor,sequence,crc,group))
  api.raw(frame(actor,279,u(sequence),u(0),u(1),u(20)))
  assert.deepEqual(await reply,{kind:'remoteCityHousePackup',actor,sequence,crc,wait:0,result:1,detail:20})
  api.raw(update(actor,0,0,group))
  const values={cooldown:{groupCRC:group,name:'city_house_packup',current:0,maximum:0}}
  assert.deepEqual(events,[{actor,kind:'commandTimer',sequence,crc,flags:4,values,matched:true},
    {actor,kind:'commandTimer',sequence:0,crc:0,flags:4,values,matched:false}])
  assert.equal(sent.length,1)
})

test('owner attributes require a current item lifetime, owner reply and raw revision',async()=>{
  let sessionId='first'
  const current=()=>({actor,scene,session:sessionId,current:true,ordinary:true,connected:true,inventory:'201'})
  const {api,sent,event}=session({current})
  seen(event,'201',actor)
  seen(event,'202','201')
  seen(event,'203','204')
  assert.throws(()=>api.requestItemAttributes('203'))
  assert.equal(api.readServerTime(),null)
  api.raw(cat(header('ServerTimeMessage',2),net(1234)))
  const ack=(seq,who=actor,result=0)=>api.raw(cat(header('ObjControllerMessage',5),
    u(11),u(279),net(who),u(0),u(seq),u(0),u(result),u(0)))
  const answer=(rev,id=202)=>api.raw(cat(header('AttributeListMessage',5),net(id),str(''),
    u(1),str('storyteller_time_remaining'),wide('5 min'),u(rev)))
  const first=api.requestItemAttributes('202')
  assert.deepEqual(sent[0],client.attributeRequest(actor,'202',1))
  answer(10,203)
  ack(1,203)
  answer(7)
  ack(1)
  const r=await first
  assert.equal(r.item.parent,'201')
  assert.deepEqual(r.sample,{staticName:null,rows:[['storyteller_time_remaining','5 min']],
    revision:7,serverTime:{seconds:'1234',epoch:null,source:'ServerTimeMessage'}})
  const stale=api.requestItemAttributes('202')
  ack(2)
  answer(6)
  assert.equal((await stale).status,'older-revision')
  const changed=api.requestItemAttributes('202')
  answer(8)
  event({type:'details',id:'202',fields:{count:2}})
  ack(3)
  assert.equal((await changed).status,'changed')
  const gone=api.requestItemAttributes('202')
  event({type:'object',present:false,id:'202'})
  seen(event,'202','201')
  ack(4)
  assert.equal((await gone).status,'disappeared')
  const next=api.requestItemAttributes('202')
  ack(5,actor,1)
  const refusal=await next
  assert.equal(refusal.status,'rejected')
  assert.notEqual(refusal.item.lifetime,r.item.lifetime)
  sessionId='other'
  assert.throws(()=>api.requestItemAttributes('202'))
})

test('ordered broadcasts and comm payloads stay distinct from personal and room chat',()=>{
  const log=[]
  const {api,event}=session({onDelivery:e=>log.push(e)})
  for(const flags of [0,3])api.raw(cat(header('ChatSystemMessage',4),Buffer.of(flags),wide('Hello'),wide('')))
  event({type:'chat',kind:'room',text:'other'})
  api.raw(cat(header('CommPlayerMessage',2),Buffer.of(1),net(222),wide('foo'),u(444),str('sound'),u(0)))
  assert.equal(log.length,2)
  assert.equal(log[0].flags,3)
  assert.equal(log[0].text,'Hello')
  assert.ok(log[1].order>log[0].order)
  assert.deepEqual(log[1],{order:4,recipient:actor,scene,kind:'comm',chronicles:true,taunter:'222',
    prose:Buffer.from('foo','utf16le'),appearanceCRC:444,sound:'sound',duration:0})
})

test('unknown page inspection and explicit Download on the current page only',async()=>{
  const prompts=[]
  const {api,event,sent}=session({onPrompt:p=>prompts.push(p)})
  event({type:'page',page:44,object:actor,template:'Script.Unknown',commands:[]})
  assert.equal(api.readPrompts()[0].template,'Script.Unknown')
  assert.equal(api.readPrompts()[0].view,null)
  assert.throws(()=>api.downloadWaypoint(44,1,0))
  event({type:'pageClose',page:44})
  const property=(name,value)=>({code:3,wide:[value],narrow:[name,'Text']})
  for(const [i,kind] of ['guild','city'].entries()){
    const cmd=kind+'Waypoints',p=api[cmd]()
    assert.equal(sent.at(-1).readUInt32LE(30),opcode(cmd.toLowerCase()))
    assert.equal(sent.at(-1).readBigInt64LE(34),0n)
    assert.equal(sent.at(-1).readUInt32LE(42),0)
    event({type:'result',kind:'say',sequence:i+1,result:0})
    await p
    const title=i?'City Waypoints':'Guild Waypoints'
    const page={type:'page',object:actor,template:'Script.ListBox',page:31,commands:[
      property('bg.caption.lblTitle',title),property('Prompt.lblPrompt','Group (1/25)   Travel points 0/0'),
      property('btnOk','Options'),{code:4,wide:['0'],narrow:['List.dataList','Name']},
      property('List.dataList.0','Place'),
      {code:5,wide:[],narrow:['',String.fromCharCode(9),'callback','List.lstList','SelectedRow','bg.caption.lblTitle','Text']}]}
    event(page)
    const old=prompts.at(-1)
    assert.equal(old.registry.group,'Group')
    assert.throws(()=>api.downloadWaypoint(31,old.order,0))
    event({...page,update:true,commands:[property('btnOk','Download')]})
    assert.throws(()=>api.downloadWaypoint(31,old.order,0))
    api.downloadWaypoint(31,prompts.at(-1).order,0)
    assert.deepEqual(sent.at(-1),client.pageResponse(31,0,['0',title]))
    assert.deepEqual(api.readPrompts(),[])
  }
})

test('explicit use binds the full menu chain, coordinates and original object',async()=>{
  const changes=[]
  const {api,event,sent}=session({onObservation:e=>changes.push(e)})
  event({type:'parent',id:actor,parent:'0'})
  const place=x=>event({type:'motion',id:'302',sequence:x,parent:'0',position:[x,2,0],rotation:[0,0,0,1]})
  seen(event,'302','0')
  place(2)
  async function menu(id,type,label,flags=3){
    const p=api.objectMenu(id),sequence=sent.at(-1).at(-1)
    const root=type===121
    event({type:'menu',id,sequence,entries:[
      ...root?[]:[{item:1,type:111,flags:1,label:'Group',parent:0}],
      {item:2,type,flags,label,parent:root?0:1}]})
    return p
  }
  const first=await menu('302',21,'')
  assert.equal(first.target.range,2)
  assert.equal(first.entries[1].chain[0].type,111)
  place(3)
  assert.throws(()=>api.useObject('302',first.sequence,2))
  for(const flags of [1,7]){
    const m=await menu('302',21,'',flags)
    assert.throws(()=>api.useObject('302',m.sequence,2))
  }
  const use=await menu('302',21,'@travel:purchase_ticket')
  api.useObject('302',use.sequence,2)
  assert.equal(sent.at(-1).readUInt16LE(14),21)
  assert.throws(()=>api.useObject('302',use.sequence,2))
  api.raw(cat(header('EnterTicketPurchaseModeMessage',4),str('planet'),str('point'),Buffer.of(0)))
  assert.equal(changes.at(-1).kind,'ticketPurchaseMode')
  seen(event,'201',actor)
  seen(event,'303','201')
  const learn=await menu('303',21,'@loot_schematic:use_schematic')
  assert.throws(()=>api.useObject('303',learn.sequence,2))
  api.learnSchematic('303',learn.sequence,2)
  const add=await menu('303',121,'@saga_system:relic_consume')
  api.addRelic('303',add.sequence,2)
  assert.equal(sent.at(-1).readUInt16LE(14),121)
})

test('actor PLAY experience and selected packed quest follow the original waypoint receiver',()=>{
  const {api,event}=session()
  seen(event,'111',actor)
  event({type:'object',present:true,id:'111',template:'object/player/shared_player.iff'})
  event({type:'parent',id:'111',parent:actor})
  event({type:'baselines',id:'111'})
  event({type:'baselines',id:actor})
  api.raw(pack(8,cat(u(9,2),u(1),u(1),Buffer.of(0),str('example'),u(27),Buffer.alloc(8+12+16),
    u(1),u(2),Buffer.of(0),u(55),net(0),u(1,2),u(0,2),Buffer.of(0),u(3),Buffer.of(0),str('')),false,'111','YALP'))
  assert.equal(api.readExperience('example').value,27)
  assert.equal(api.readQuest(55).value.active,1)
  api.raw(pack(8,cat(u(1,2),u(7,2),u(0),u(3)),true,'111','YALP'))
  assert.equal(api.readQuest(55).value,null)
  assert.deepEqual(api.readWaypoints().rows,[])
})

test('direct fixed-credit sale and retrieval require the exact current row and receipt',async()=>{
  const {api,event,sent}=session()
  seen(event,'202')
  const search=api.vendorInventory('202')
  api.raw(cat(header('AuctionQueryHeadersResponseMessage',8),u(1),u(7),u(1),str(''),
    u(1),wide('Object'),u(1),net(25),Buffer.of(0),u(11),u(30),u(10),u(0,2),net(23),u(0,2),net(0),
    u(0,2),Buffer.alloc(16),u(2048),u(0),u(0,2),Buffer.of(0)))
  const page=await search
  page.rows[0].highBid=7
  for(const args of [[1,'25',7,'credits'],[1,'25',10,'credits'],[1,'25',11,'tokens'],[2,'25',11,'credits']])
    assert.throws(()=>api.purchaseListing('202',...args))
  const buy=api.purchaseListing('202',1,'25',11,'credits')
  assert.deepEqual(sent.at(-1),cat(header('BidAuctionMessage',4),net(25),u(11),u(11)))
  api.raw(cat(header('BidAuctionResponseMessage',3),net(26),u(0)))
  api.raw(cat(header('BidAuctionResponseMessage',3),net(25),u(0)))
  const receipt=await buy
  assert.equal(receipt.price,11)
  assert.throws(()=>api.retrieveListing({...receipt}))
  const retrieve=api.retrieveListing(receipt)
  assert.deepEqual(sent.at(-1),cat(header('RetrieveAuctionItemMessage',3),net(25),net(202)))
  api.raw(cat(header('RetrieveAuctionItemResponseMessage',3),net(25),u(4)))
  assert.equal((await retrieve).result,4)
  assert.throws(()=>api.retrieveListing(receipt))
})

test('matched category enumeration and attribute inheritance use canonical CRCs',async()=>{
  const {vendorAttributes}=await import('../ordinary_vendor.mjs')
  const header='GOT_none = 0,\n GOT_base = 0x100,\n GOT_child,'
  const table='Game Object Type\tSearch Attribute Name\tSearch Attribute Data Type\t\ntypes\n'+
    'base\tname alias\tstring\n\tother\tint\nchild\texclude other\t\n\tOwn\tfloat'
  const result=vendorAttributes(client,header,table)
  assert.equal(result[1].category,257)
  assert.deepEqual(result[1].attributes.map(x=>x.attributeCrc),[opcode('Own'),opcode('name')])
})

test('owner player views retain actual counters, draft references, pet bar and separate owner timers',()=>{
  const changes=[],timers=[],{api,event}=session({onCommandTimer:t=>timers.push(t),
    collectionSlots:[{counterTypeSlot:true,slotIdIndex:0,beginSlotId:7,endSlotId:10}],
    onObservation:e=>{if(e.kind==='progress')changes.push(e)}})
  const frame=(view,data,d=false)=>api.raw(pack(view,data,d,'111','YALP'))
  event({type:'object',present:true,id:'111',template:'object/player/shared_player.iff'})
  event({type:'parent',id:'111',parent:actor})
  frame(3,cat(u(20,2),u(0),str(''),u(0),str(''),Buffer.alloc(20),str(''),Buffer.alloc(12),str('example'),
    u(12),u(2),net(99),u(7),u(2),u(10),Buffer.of(128,2),Buffer.alloc(10)))
  frame(6,cat(u(17,2),u(0),str(''),u(0),str(''),Buffer.of(0),u(4),Buffer.alloc(12),u(44),
    str(''),Buffer.of(0),Buffer.alloc(8+8),str(''),Buffer.alloc(8),str('')))
  const draft=cat(u(14),u(15),u(2))
  frame(9,cat(u(29,2),Buffer.alloc(16),u(1),u(5),Buffer.of(0),draft,Buffer.alloc(16+16+28+16+8),
    net(78),u(1),u(1),str('first'),Buffer.alloc(8+16+1+20)))
  assert.equal(api.readPlayer(),null)
  event({type:'baselines',id:'111'})
  event({type:'baselines',id:actor})
  const slot={counterTypeSlot:true,slotIdIndex:0,beginSlotId:7,endSlotId:10}
  assert.equal(api.readCollection(slot),5)
  const before=api.readPlayer()
  assert.equal(before.gcw.lifetimePoints,'99')
  assert.equal(before.rank.actualCalcTime,44)
  assert.equal(before.drafts.rows[0].references,2)
  assert.equal(before.pet.id,'78')
  seen(event,'78','0')
  {
    const pair=Buffer.alloc(8),w=n=>u(n,2),entry=cat(u(55),u(41),u(0),u(5),net(23),u(2))
      api.raw(pack(6,cat(w(27),u(0),pair,Buffer.of(0),pair,u(0),pair,pair,pair,w(1),u(0),w(0),w(0),pair,pair,
    pair,w(0),pair,u(0),pair,pair,Buffer.of(0),u(0),u(0),u(3),u(7),u(60),u(0),u(30),
    u(3),u(4),u(80),u(0),u(75),pair,str(''),Buffer.of(1),u(1),u(5),Buffer.of(0),entry),false,'78'))
    event({type:'details',id:'78',fields:{posture:14}})
    const pet=api.readCompanion()
    assert.equal(pet.id,'78')
    assert.equal(pet.level,1)
    assert.equal(pet.firstHealth.value,60)
    assert.equal(pet.health,60)
    assert.equal(pet.dead,true)
    assert.equal(pet.buffs.rows[0].crc,55)
    assert.equal(pet.serverClock,null)
    assert.equal(api.readBuffs(),null)
    event({type:'object',id:'78',present:false})
    assert.equal(api.readCompanion(),null)
  }
  frame(9,cat(u(2,2),u(3,2),u(1),u(6),Buffer.of(1),draft,u(21,2),u(3),u(4),
    Buffer.of(3),u(2,2),str('second'),str('third')),true)
  assert.deepEqual(api.readPlayer().pet.commands.rows,['second','third'])
  assert.deepEqual(api.readPlayer().drafts.rows,[])
  frame(9,cat(u(1,2),u(21,2),u(1),u(6),Buffer.of(4)),true)
  assert.equal(api.readPlayer().pet,null)
  assert.equal(api.readCollection(slot),5)
  for(const id of ['202',actor])api.raw(cat(header('ObjControllerMessage',5),u(11),u(1096),net(id),
    u(0),Buffer.of(4),u(0),u(0),u(11),u(0),u(0)))
  assert.equal(timers.length,1)
  assert.equal(timers[0].values.cooldown.groupCRC,11)
  frame(3,cat(u(2,2),u(12,2),u(80),u(16,2),u(2),u(10),Buffer.of(0,3)),true)
  assert.equal(changes.at(-1).before.slots[0].value,5)
  assert.equal(changes.at(-1).after.slots[0].value,6)
  assert.equal(api.readProgress().gcw.points,80)
})

test('owner guild reply and observed weapon and target fields remain independent',()=>{
  const rows=[]
  const {api}=session({onObservation:e=>rows.push(e)})
  api.raw(pack(6,cat(u(4,2),u(12,2),net(201),u(15,2),u(9),u(16,2),net(202),u(17,2),net(203)),true))
  assert.equal(api.readStatus().guildId,9)
  assert.equal(api.readStatus().intendedTarget,'203')
  for(const who of ['202',actor])api.raw(cat(header('GuildResponseMessage',4),net(who),str('example'),str('member')))
  assert.deepEqual(rows.filter(x=>x.kind==='guildResponse'),[{actor,kind:'guildResponse',guildName:'example',memberTitle:'member'}])
})

test('system fields, selected performer and loot vectors keep receiver order without action attribution',()=>{
  const rows=[]
  const {api,event}=session({onGameEvent:e=>rows.push(e),peers:['202']})
  const flourish=who=>api.raw(cat(header('ObjControllerMessage',5),u(27),u(358),net(who),u(0),u(4)))
  flourish('202')
  seen(event,'202','0')
  flourish('202')
  flourish('203')
  flourish(actor)
  api.raw(cat(header('ChatSystemMessage',4),Buffer.of(2),wide('@example:value'),wide('extra')))
  for(const who of [actor,'203'])api.raw(cat(header('ObjControllerMessage',5),u(11),u(1212),net(who),u(0),u(2),net(99),net(50)))
  api.raw(cat(header('ObjControllerMessage',5),u(11),u(1211),net(actor),u(0),u(1),wide('data')))
  assert.deepEqual(rows.map(e=>e.kind),['musicFlourish','musicFlourish','system','showLootBox','staticLootItemData'])
  assert.equal(rows[0].subject,'202')
  assert.equal(rows[2].flags,2)
  assert.deepEqual(rows[2].prose,Buffer.from('extra','utf16le'))
  assert.deepEqual(rows[3].rows,['99','50'])
  assert.deepEqual(rows[4].rows,['data'])
  assert.ok(rows.every((e,i)=>!i||rows[i-1].order<e.order))
})

test('target controllers require current object lifetime and independent target updates',()=>{
  const {api,event,sent}=session()
  seen(event,'202','0')
  const {lifetime}=api.readObject('202')
  for(const [method,code] of [['selectLookAt',294],['selectIntended',1221]]){
    api[method]('202',lifetime)
    assert.deepEqual(sent.at(-1),cat(header('ObjControllerMessage',5),u(35),u(code),net(actor),u(0),net(202)))
  }
  assert.equal(api.readStatus().lookAt,null)
  api.raw(pack(6,cat(u(1,2),u(16,2),net(202)),true))
  assert.equal(api.readTargets().lookAt.object.lifetime,lifetime)
  event({type:'object',id:'202',present:false})
  seen(event,'202','0')
  assert.equal(api.readTargets().lookAt.object,null)
  assert.throws(()=>api.selectIntended('202',lifetime))
  assert.equal(sent.length,2)
})

test('task counters distinguish absent row from observed same-source differences',()=>{
  const rows=[]
  const {api,event}=session({onObservation:x=>rows.push(x)})
  const sample=(id,n,key='source')=>api.raw(cat(header('ObjControllerMessage',5),u(11),u(1089),net(id),
    u(0),str('example'),u(3),wide(key),u(n),u(8)))
  sample('202',5)
  sample(actor,1)
  event({type:'object',present:true,id:'111',template:'object/player/shared_player.iff'})
  event({type:'parent',id:'111',parent:actor})
  event({type:'baselines',id:'111'})
  event({type:'baselines',id:actor})
  api.raw(pack(8,cat(u(9,2),Buffer.alloc(16+12+16),u(1),u(2),Buffer.of(0),u(opcode('example')),net(0),
    u(8,2),u(0,2),Buffer.of(0),u(3),Buffer.of(0),str('')),false,'111','YALP'))
  sample(actor,2)
  sample(actor,4)
  sample(actor,5,'other')
  assert.deepEqual(rows.map(x=>x.difference),[null,null,2,null])
  assert.equal(rows[2].journal.value.active,8)
})

for(const type of ['weapon','armor'])test(type+' conversion requires its own offer and decision',async()=>{
  const action=type==='weapon'?'convertWeapon':'convertArmor'
  const actions=[]
  const {api,event,sent}=session({authorize:r=>{actions.push(r.kind);return true}})
  seen(event,'201',actor)
  seen(event,'202','201')
  const result=api.objectMenu('202')
  event({type:'menu',id:'202',sequence:1,entries:[{item:1,type:115,flags:3,label:'@spam:'+type+'_to_schem',parent:0}]})
  await result
  assert.throws(()=>api[type==='weapon'?'convertArmor':'convertWeapon']('202',1,1))
  api[action]('202',1,1)
  assert.equal(api.conversionOffer(),null)
  const prop=(key,value)=>({code:3,wide:[value],narrow:[key,'Text']})
  event({type:'page',page:11,template:'Script.inputBox',object:'202',commands:[
    prop('Prompt.lblPrompt','@spam:'+type+'_to_schem_prompt'),prop('bg.caption.lblTitle','@spam:'+type+'_to_schem_title'),
    {code:5,wide:[],narrow:['',String.fromCharCode(9),'callback','txtInput','LocalText','cmbInput','SelectedText']}]})
  assert.equal(sent.length,2)
  const {order,source}=api.conversionOffer()
  assert.equal(source,action)
  assert.throws(()=>api.confirmConversion('202',11,order-1))
  api.confirmConversion('202',11,order)
  assert.deepEqual(sent.at(-1),client.pageResponse(11,0,['deconstruct','']))
  assert.deepEqual(actions,['objectMenu',action,'confirmConversion'])
  assert.throws(()=>api.confirmConversion('202',11,order))
})

test('only offered resource rows on the same owned tool can request samples, stand and cancellation stay independent',async()=>{
  const rows=[]
  const {api,event,sent}=session({onObservation:x=>rows.push(x)})
  seen(event,'201',actor)
  seen(event,'202','201')
  const list=()=>api.raw(cat(header('ResourceListForSurveyMessage',4),u(1),str('Resource'),net(404),str('class'),str('type'),net(202)))
  list()
  const old=api.readSurvey()
  list()
  assert.throws(()=>api.requestCoreSample('202',old.order,'404'))
  const {order}=api.readSurvey()
  assert.throws(()=>api.requestCoreSample('202',order,'405'))
  const result=api.requestCoreSample('202',order,'404')
  assert.equal(sent[0].readUInt32LE(30),opcode('requestcoresample'))
  assert.equal(sent[0].readBigInt64LE(34),202n)
  assert.equal(sent[0].subarray(46).toString('utf16le'),'Resource')
  event({type:'result',kind:'say',sequence:1,result:0})
  await result
  assert.throws(()=>api.stopSampling())
  api.raw(pack(3,cat(u(1,2),u(13,2),Buffer.of(1)),true))
  const stop=api.stopSampling()
  assert.equal(sent[1].readUInt32LE(30),opcode('stand'))
  event({type:'result',kind:'say',sequence:2,result:0})
  await stop
  assert.equal(api.readSampling().sample.cancel,null)
  api.raw(pack(3,cat(u(1,2),u(13,2),Buffer.of(0)),true))
  for(const flags of [1,0])api.raw(cat(header('ChatSystemMessage',4),Buffer.of(flags),wide('@survey:sample_cancel'),wide('')))
  assert.equal(rows.filter(x=>x.kind==='samplingCancelled').length,1)
  assert.ok(api.readSampling().sample.stop.leftCrouch<api.readSampling().sample.cancel.order)
  assert.throws(()=>api.stopSampling())
  api.raw(pack(6,cat(u(1,2),u(21,2),u(7),u(7),Buffer.of(3),u(6,2),u(100),u(0),u(90),u(0),u(80),u(0)),true))
  assert.deepEqual(api.readPools(),{revision:7,action:90,mind:80})
  seen(event,'205','201')
  api.raw(pack(3,cat(u(3,2),u(9,2),u(1),u(13,2),u(75),u(14,2),net(404)),true,'205','ONCR'))
  assert.equal(api.readItem('205').resourceQuantity,75)
  assert.equal(api.readItem('205').quantity,1)
  assert.equal(rows.at(-1).after.resourceType,'404')
})

test('seller list and quantity use original stock Dialogues tokens and separately authorized prices',async()=>{
  const {Dialogues}=await import(process.env.STUDIO_TEST_LIBRARY+'/lib/dialogues.js')
  const windows=[],sent=[],allowed=[]
  const {api,event}=session({authorize:r=>{allowed.push(r);return true}})
  const world=new Dialogues({id:actor},{strings:{text:t=>t==='@static_item_n:example'?'Example':t},
    contact:()=>({id:'202',life:3,range:2})},null,e=>windows.push(e),p=>sent.push(p),()=>1)
  seen(event,'202','0')
  const prop=(key,value)=>({code:3,wide:[value],narrow:[key,'Text']})
  const sub=(...props)=>({code:5,wide:[],narrow:['',String.fromCharCode(9),'callback',...props]})
  const show=e=>{event(e);world.receive(e);return api.readPrompts().at(-1)}
  const list=show({type:'page',object:'202',page:9,template:'Script.listbox',commands:[
    {code:4,wide:['0'],narrow:['List.dataList','Name']},prop('List.dataList.0','@static_item_n:example (Cost: 12 per prop)'),
    sub('List.lstList','SelectedRow','bg.caption.lblTitle','Text')]})
  const selection={seller:'202',lifetime:api.readObject('202').lifetime,page:9,order:list.order,row:0,
    reference:'example',unitPrice:12,maxCharges:5,title:'Example',promptPrefix:'Amount '}
  assert.throws(()=>api.chooseSellerRow(world,windows.at(-1),{...selection,unitPrice:1}))
  const listing=api.chooseSellerRow(world,windows.at(-1),selection)
  const prompt=show({type:'page',object:'202',page:10,template:'Script.inputBox',commands:[
    prop('Prompt.lblPrompt','Amount 5'),prop('bg.caption.lblTitle','@static_item_n:example'),
    sub('txtInput','LocalText','cmbInput','SelectedText')]})
  const submit=n=>api.sellerQuantity(listing,windows.at(-1),10,prompt.order,n)
  assert.throws(()=>submit(6))
  assert.equal(sent.length,1)
  assert.equal(submit(2).request.total,24)
  assert.deepEqual(sent.at(-1),client.pageResponse(10,0,['2','']))
  assert.equal(allowed.length,2)
  assert.throws(()=>submit(2))
})

test('personal prose preserves explicit recipient and delivered object fields only on complete frames',()=>{
  const rows=[]
  const {api}=session({onObservation:x=>rows.push(x)})
  const ref=(table='',key='')=>cat(str(table),u(0),str(key))
  const role=id=>cat(net(id),ref(),wide(''))
  const data=cat(Buffer.of(1),u(0xffffffff),ref('storyteller','token_purchase_complete'),
    role(actor),role(222),role(0),u(0),u(0),Buffer.of(0))
  const bytes=cat(u(data.length%2,2),data,Buffer.alloc(data.length%2))
  for(const extra of [0,1])api.raw(cat(header('ChatSystemMessage',4),Buffer.of(0),wide(''),
    u(bytes.length/2+extra),bytes,Buffer.alloc(extra*2)))
  assert.equal(rows.length,1)
  assert.equal(rows[0].roles.actor.id,actor)
  assert.equal(rows[0].roles.target.id,'222')
})

test('owner native buff baseline and removal, faction and legacy quest bits remain separate',()=>{
  const samples=[]
  const {api,event}=session({onDefenseSample:x=>samples.push(x)})
  api.raw(pack(4,cat(u(16,2),Buffer.alloc(16),u(1),u(1),u(0,1),str('example'),u(3),u(1))))
  const pair=Buffer.alloc(8),w=n=>u(n,2),entry=cat(u(55),u(41),u(0),u(5),net(23),u(2))
  api.raw(pack(6,cat(w(27),u(0),pair,Buffer.of(0),pair,u(0),pair,pair,pair,w(1),u(0),w(0),w(0),pair,pair,
    pair,w(0),pair,u(0),pair,pair,Buffer.of(0),u(0),u(0),u(3),u(7),u(60),u(0),u(30),
    u(3),u(4),u(80),u(0),u(75),pair,str(''),Buffer.of(1),u(1),u(5),Buffer.of(0),entry)))
  assert.equal(api.readBuffs().rows[0].caster,'23')
  assert.equal(api.readBuffTime(55,true).secondsAtSample,null)
  api.raw(cat(header('ServerTimeMessage',2),net(19)))
  assert.equal(api.readBuffTime(55,true).secondsAtSample,22)
  api.raw(pack(4,cat(w(1),w(3),u(1),u(2),Buffer.of(2),str('example'),u(4),u(1)),true))
  api.raw(pack(6,cat(w(1),w(26),u(1),u(6),Buffer.of(2),entry),true))
  api.raw(pack(6,cat(w(1),w(26),u(1),u(7),Buffer.of(1),entry),true))
  assert.deepEqual(api.readBuffs(),{revision:7,rows:[]})
  assert.deepEqual(samples.map(s=>[s.source,s.modifiers.example.base,s.buffs?.revision]),[
    ['modifiers',3,undefined],['buffs',3,5],['modifiers',4,5],['buffs',4,6],['buffs',4,7]])
  assert.equal(samples[4].modifierOrder,samples[2].order)
  assert.equal(samples[4].buffs.rows.length,0)
  assert.equal(samples[1].buffs.rows.length,1)
  api.raw(pack(3,cat(w(2),w(4),u(55),w(5),u(2)),true))
  assert.equal(api.readStatus().pvpFaction,55)
  event({type:'object',present:true,id:'111',template:'object/player/shared_player.iff'})
  event({type:'parent',id:'111',parent:actor})
  event({type:'baselines',id:'111'})
  event({type:'baselines',id:actor})
  api.raw(pack(8,cat(w(9),Buffer.alloc(24),u(1),u(8),Buffer.of(2),pair,u(42),pair,str('')),false,'111','YALP'))
  assert.equal(api.readQuestFlags(1).completed,true)
  assert.equal(api.readQuestFlags(1).active,false)
  assert.equal(api.readQuestFlags(1).currentQuest,42)
  assert.equal(api.readQuest(42).value,null)
})

test('template measurement uses actual loader precedence and object lifetime',async()=>{
  const {observedAssets}=await import('../ordinary_assets.mjs')
  const {mkdirSync,mkdtempSync,writeFileSync,rmSync}=await import('node:fs')
  const {tmpdir}=await import('node:os')
  const {createHash}=await import('node:crypto')
  const root=mkdtempSync(tmpdir()+'/ordinary-assets-')
  try{
    for(const folder of ['data','client']){
      mkdirSync(root+'/'+folder+'/object',{recursive:true})
      writeFileSync(root+'/'+folder+'/object/example.iff',folder)
    }
    const assets=await observedAssets(process.env.STUDIO_TEST_LIBRARY,root+'/data',root+'/client')
    const {api,event}=session({assets})
    event({type:'object',present:true,id:'222',template:'object/example.iff'})
    event({type:'baselines',id:'222'})
    const result=api.readTemplate('222')
    assert.equal(result.source,'data')
    assert.equal(result.sha256,createHash('sha256').update('data').digest('hex'))
    assert.equal(assets.file(result.path).toString(),'data')
    event({type:'object',present:false,id:'222'})
    assert.equal(api.readTemplate('222'),null)
  }finally{rmSync(root,{recursive:true})}
})

test('mission ownership follows containment and crafting records retain native request sequence',()=>{
  const rows=[]
  const {api,event,sent}=session({onObservation:e=>rows.push(e)})
  seen(event,'201',actor)
  seen(event,'202','201')
  api.raw(pack(3,cat(u(17,2),Buffer.alloc(24),u(4),Buffer.alloc(24),wide(''),u(100),Buffer.alloc(24+4+16),
    u(3),u(41),str('example'),Buffer.alloc(42)),false,'202','OSIM'))
  assert.equal(api.readMission('202').status,3)
  api.raw(pack(3,cat(u(1,2),u(13,2),u(4)),true,'202','OSIM'))
  assert.equal(api.readMission('202').status,4)
  api.raw(pack(3,cat(u(1,2),u(12,2),str('mission'),u(0),str('accepted')),true,'202','OSIM'))
  assert.equal(rows.at(-1).after.title.key,'accepted')
  const requestPacket=cat(header('ObjControllerMessage',5),u(35),u(249),net(actor),u(0),net(202),net(302),Buffer.of(9))
  assert.equal(api.readMissionSubmission(requestPacket).terminal,'302')
  api.raw(cat(header('ObjControllerMessage',5),u(11),u(250),net(actor),u(0),net(202),Buffer.of(1,9)))
  assert.equal(rows.at(-1).kind,'missionAcceptResponse')
  assert.equal(rows.at(-1).sequence,9)
  event({type:'parent',id:'202',parent:'0',arrangement:-1})
  assert.equal(api.readMission('202'),null)
  const msg=(flags,code,...data)=>cat(header('ObjControllerMessage',5),u(flags),u(code),net(actor),u(0),...data)
  const request=api.readCraftSubmission(msg(35,263,net(404),u(3),u(1),Buffer.of(22)))
  assert.equal(request.ingredient,'404')
  assert.equal(request.slot,3)
  api.raw(msg(11,268,u(263),u(9),Buffer.of(22)))
  assert.equal(rows.at(-1).request,request.request)
  assert.equal(rows.at(-1).sequence,request.sequence)
  assert.equal(rows.at(-1).result,9)
  assert.equal(sent.length,0)
})

test('vendor personal prose reads only scoped UTF-16 target text in exact frames',()=>{
  const rows=[]
  const {api}=session({onObservation:e=>rows.push(e)})
  const ref=(table='',key='')=>cat(str(table),u(0),str(key))
  const role=(id,s)=>cat(net(id),ref(),wide(s))
  function frame(s,id=0,key='vendor_item_purchased'){
    const data=cat(Buffer.of(1),u(0xffffffff),ref('set_bonus',key),
      role(actor,'omit'),role(id,s),role(0,'omit'),u(0),u(0),Buffer.of(0))
    const bytes=cat(u(data.length%2,2),data,Buffer.alloc(data.length%2))
    return cat(header('ChatSystemMessage',4),Buffer.of(0),u(0),u(bytes.length/2),bytes)
  }
  for(const s of ['Example','薬品 🌿',''])api.raw(frame(s))
  api.raw(frame('',99))
  api.raw(frame('private',0,'different'))
  const short=frame('Example').subarray(0,-2)
  short.writeUInt32LE((short.length-15)/2,11)
  api.raw(short)
  assert.deepEqual(rows.map(x=>x.roles.target.text),['Example','薬品 🌿',null,null,undefined])
  assert.equal(rows[3].roles.target.id,'99')
  assert.equal(rows[0].roles.actor.text,undefined)
})

test('bare cost selection is the sole purchase with no quantity or repeat',async()=>{
  const {Dialogues}=await import(process.env.STUDIO_TEST_LIBRARY+'/lib/dialogues.js')
  const windows=[],sent=[],allowed=[]
  const {api,event}=session({authorize:r=>{allowed.push(r);return true}})
  const world=new Dialogues({id:actor},{strings:{text:t=>t},contact:()=>({id:'202',life:3,range:2})},
    null,e=>windows.push(e),p=>sent.push(p),()=>1)
  seen(event,'202','0')
  const page={type:'page',object:'202',page:8,template:'Script.listbox',commands:[
    {code:4,wide:['0'],narrow:['List.dataList','Name']},
    {code:3,wide:['@static_item_n:example (Cost: 7)'],narrow:['List.dataList.0','Text']},
    {code:5,wide:[],narrow:['',String.fromCharCode(9),'callback','List.lstList','SelectedRow','bg.caption.lblTitle','Text']}]}
  event(page)
  world.receive(page)
  const choice={seller:'202',lifetime:api.readObject('202').lifetime,page:8,order:api.readPrompts()[0].order,
    row:0,reference:'example',unitPrice:7,maxCharges:1}
  const purchase=opts=>api.purchaseSellerRow(world,windows[0],{...choice,...opts})
  assert.throws(()=>purchase({unitPrice:8}))
  assert.throws(()=>purchase({maxCharges:2}))
  const receipt=purchase()
  assert.equal(receipt.request.total,7)
  assert.equal(allowed[0].kind,'purchaseSellerRow')
  assert.throws(()=>purchase())
  assert.throws(()=>api.sellerQuantity(receipt.request.listing,windows[0],8,choice.order,1))
  assert.equal(sent.length,1)
})

test('collection and weapon cancellation require matching owner page, order and distinct subscriptions',async()=>{
  const log=[]
  const {api,event,sent}=session({authorize:r=>{log.push(r.kind);return true}})
  seen(event,'201',actor)
  seen(event,'202','201')
  const prop=(key,value)=>({code:3,wide:[value],narrow:[key,'Text']})
  const sub=(type,...props)=>({code:5,wide:[],narrow:['',String.fromCharCode(type),'callback',...props]})
  for(const weapon of [true,false]){
    const p=api.objectMenu('202'),n=sent.at(-1).at(-1)
    event({type:'menu',id:'202',sequence:n,entries:[{item:1,flags:3,parent:0,type:weapon?115:113,
      label:weapon?'@spam:weapon_to_schem':'@collection:consume_item'}]})
    await p
    if(!weapon)assert.throws(()=>api.addRelic('202',n,1))
    api[weapon?'convertWeapon':'consumeCollection']('202',n,1)
    const page=weapon?41:42
    event({type:'page',object:'202',page,template:weapon?'Script.inputBox':'Script.messageBox',
      commands:[prop('Prompt.lblPrompt',weapon?'@spam:weapon_to_schem_prompt':'@collection:consume_item_prompt'),
        prop('bg.caption.lblTitle',weapon?'@spam:weapon_to_schem_title':'@collection:consume_item_title'),
        prop('btnOk',weapon?'@ok':'@yes'),weapon?sub(9,'txtInput','LocalText'):sub(9),sub(10)]})
    const {order}=weapon?api.conversionOffer():api.collectionOffer()
    const action=weapon?api.cancelConversion:api.confirmCollection
    assert.throws(()=>action('202',page,order-1))
    assert.throws(()=>action('203',page,order))
    action('202',page,order)
    assert.deepEqual(sent.at(-1),client.pageResponse(page,weapon?1:0,[]))
    assert.throws(()=>action('202',page,order))
  }
  assert.deepEqual(log,['objectMenu','convertWeapon','cancelConversion','objectMenu','consumeCollection','confirmCollection'])
})

test('observed equip distinguishes refusal, unmatched message and actual placement',async()=>{
  const {api,event}=session()
  seen(event,'201',actor)
  seen(event,'204','201')
  event({type:'details',id:'204',fields:{count:1}})
  const part=id=>cat(net(id),str(''),u(0),str(''),wide(''))
  const notice=id=>{
    const data=cat(Buffer.of(1),u(0xffffffff),str('spam'),u(0),str('weapon_no_cert'),
      part(0),part(id),part(0),Buffer.alloc(9))
    const pad=data.length%2
    api.raw(cat(header('ChatSystemMessage',4),Buffer.of(0),wide(''),u(1+(data.length+pad)/2),
      u(pad,2),data,Buffer.alloc(pad)))
  }
  const ack=n=>api.raw(cat(header('ObjControllerMessage',5),u(11),u(279),net(actor),u(0),u(n),u(0),u(0),u(0)))
  const first=api.equipObserved('204',1,{exclusive:true})
  ack(1)
  notice(204)
  const result=await first
  assert.equal(result.status,'refusal-observed')
  assert.equal(result.reply.detail,0)
  assert.equal(result.notice.key,'spam:weapon_no_cert')
  assert.deepEqual(result.before,result.after)
  const next=api.equipObserved('204',1,{exclusive:true})
  notice(205)
  ack(2)
  assert.equal((await next).status,'ambiguous')
  const last=api.equipObserved('204',1)
  ack(3)
  event({type:'parent',id:'204',parent:actor,arrangement:1})
  const placement=await last
  assert.equal(placement.status,'placed')
  assert.ok(placement.after.hands.hold_r.includes('204'))
})

test('authored quest counters, group scores and timestamp history are separate replicated records',()=>{
  const {api,event}=session()
  seen(event,'201',actor)
  seen(event,'202','201')
  const vec=(...elements)=>cat(u(elements.length),u(1),...elements)
  api.raw(pack(6,cat(u(16,2),Buffer.alloc(12+1+8+4+24),vec(wide('first'),wide('second')),
    vec(cat(u(2),u(5)),cat(u(1),u(3))),vec(u(4),u(5)),vec(),str(''),str(''),Buffer.of(0,0)),false,'202','SOQP'))
  assert.deepEqual(api.readPlayerQuest('202').tasks[1],{index:1,task:'second',current:1,maximum:3,status:5})
  api.raw(pack(6,cat(u(1,2),u(9,2),u(1),u(2),Buffer.of(2),u(1,2),u(3),u(3)),true,'202','SOQP'))
  assert.equal(api.readPlayerQuest('202').tasks[1].current,3)
  const score=cat(Buffer.of(0),str('group'),u(45))
  api.raw(pack(6,cat(u(8,2),Buffer.alloc(12),vec(cat(Buffer.of(0),str('group'),u(0))),vec(score),vec(),
    vec(cat(Buffer.of(0),str('group'),u(101),u(45))),vec(),vec()),false,'303','DLIG'))
  assert.equal(api.readGcwCategory('missing'),null)
  assert.deepEqual(api.readGcwCategory('group'),{id:'303',category:'group',revision:1,imperialPercent:0})
  api.raw(pack(6,cat(u(1,2),u(2,2),u(1),u(2),Buffer.of(2),str('group'),u(100)),true,'303','DLIG'))
  assert.equal(api.readGcwCategory('group').imperialPercent,100)
  assert.equal(api.readGcwShare('group').historyTime,101)
  api.raw(pack(6,cat(u(1,2),u(3,2),u(1),u(2),Buffer.of(2),str('group'),u(52)),true,'303','DLIG'))
  assert.equal(api.readGcwShare('group').imperialPercent,52)
  assert.equal(api.readGcwShare('group').historyTime,null)
  event({type:'object',id:'202',present:false})
  assert.equal(api.readPlayerQuest('202'),null)
})

test('NPC digit observations retain revised offers and choice index within one speaker lifetime',()=>{
  const rows=[]
  const {api,event}=session({onObservation:e=>rows.push(e)})
  event({type:'object',present:true,id:'203',template:'example'})
  event({type:'parent',id:'203',parent:'0',arrangement:-1})
  event({type:'baselines',id:'203'})
  const send=(code,data)=>api.raw(cat(header('ObjControllerMessage',5),u(11),u(code),net(actor),u(0),data))
  const role=cat(net(0),str(''),u(0),str(''),wide(''))
  const line=n=>{
    const bytes=cat(Buffer.of(1),u(0xffffffff),str('npc'),u(0),str('price'),role,role,role,u(n),u(0),Buffer.of(0))
    return '\0'+cat(u(bytes.length%2,2),bytes,Buffer.alloc(bytes.length%2)).toString('utf16le')
  }
  send(221,cat(net(203),Buffer.of(1),str(''),u(0)))
  send(223,wide(line(40)))
  send(223,wide(line(35)))
  send(224,cat(Buffer.of(2),wide('other'),wide(line(0))))
  send(223,wide(line(90).slice(0,-1)))
  send(222,cat(net(203),str(''),u(0),str(''),wide(''),wide('')))
  send(223,wide(line(99)))
  assert.deepEqual(rows.filter(e=>e.kind==='npcProse').map(e=>[e.id,e.rows[0].digitInteger,e.rows[0].choice]),
    [['203',40,null],['203',35,null],['203',0,1]])
})

test('guild pages stay independent and notified terminal choices retain management parent',async()=>{
  const {api,event,sent}=session()
  const prop=(key,value)=>({code:3,wide:[value],narrow:[key,'Text']})
  const sub=(...props)=>({code:5,wide:[],narrow:['','\t','callback',...props]})
  for(const page of [12,13]){
    const title='Guild ['+page+']'
    event({type:'page',object:'0',page,template:'Script.messageBox',commands:[
      prop('bg.caption.lblTitle',title),prop('Prompt.lblPrompt',title+'\nFaction: Neutral\nMembers: 2'),
      prop('btnOk','Request Membership'),sub()]})
  }
  const [first,second]=api.readPrompts()
  assert.throws(()=>api.requestMembership(12,second.order,first.view.title))
  assert.throws(()=>api.requestMembership(12,first.order,second.view.title))
  api.requestMembership(12,first.order,first.view.title)
  assert.deepEqual(sent.at(-1),client.pageResponse(12,0,[]))
  assert.deepEqual(api.readPrompts(),[second])
  event({type:'pageClose',page:13})
  assert.throws(()=>api.requestMembership(13,second.order,second.view.title))
  api.raw(pack(6,cat(u(1,2),u(15,2),u(9)),true))
  seen(event,'205','0')
  for(const [type,key,action] of [[128,'permission_list',api.permissionList],[135,'member_motd',api.editGuildMessage]]){
    const p=api.objectMenu('205'),sequence=sent.at(-1).at(-1)
    event({type:'menu',id:'205',sequence,entries:[
      {item:1,parent:0,type:276,flags:1,label:'@guild:menu_guild_management'},
      {item:2,parent:1,type,flags:3,label:'@guild:menu_'+key}]})
    await p
    assert.throws(()=>action('205',sequence,1))
    action('205',sequence,2)
    assert.equal(sent.at(-1).readUInt16LE(14),type)
  }
  event({type:'page',object:actor,page:15,template:'Script.inputBox',commands:[
    prop('bg.caption.lblTitle','@guild:menu_member_motd'),prop('Prompt.lblPrompt','@guild:prompt_member_motd_message'),
    prop('btnOk','@ok'),sub('txtInput','LocalText')]})
  const [{order}]=api.readPrompts()
  api.saveGuildMessage(15,order,'Hello')
  assert.deepEqual(sent.at(-1),client.pageResponse(15,0,['Hello']))
  assert.throws(()=>api.saveGuildMessage(15,order,'Hello'))
})

test('token quote binds the vendor chain, observed denomination text, credits and subsequent menu',async()=>{
  const key='npc_only_buy_box_use1',label='Acheter'
  const stf=cat(u(0xabcd),Buffer.of(1),u(1),u(1),u(5),u(0),wide(label),u(5),u(key.length),Buffer.from(key))
  const {api,event,sent}=session({assets:{file:path=>path==='string/en/container_name.stf'?stf:null}})
  assert.throws(()=>api.requestTokenMenu('303'))
  seen(event,'301','0')
  event({type:'object',id:'302',present:true,template:'object/tangible/container/vendor/shared_npc_only.iff'})
  event({type:'parent',id:'302',parent:'301',arrangement:-1})
  event({type:'baselines',id:'302'})
  seen(event,'303','302')
  await assert.rejects(api.requestTokenQuote('303','401'))
  let cost='Cost\n[2] Coin\n3 credits'
  const justify=Buffer.from('5c5e3030310a','hex').toString()
  const prefixes=['Cost:\n',justify,justify+justify,'\\^002\n','\\^001\r\n',justify+'+',justify+'-',justify+'1','\\^\n']
  for(let n=1;n<=2+prefixes.length;n++){
    if(n>=3)cost=prefixes[n-3]+'12 credits.'
    const answer=cat(header('AttributeListMessage',5),net(303),str('example'),
      u(1),str('@set_bonus:vendor_cost'),wide(cost),u(n))
    const q=api.requestTokenQuote('303','301')
    api.raw(answer)
    api.raw(cat(header('ObjControllerMessage',5),u(11),u(279),net(actor),u(0),u(n),u(0),u(0),u(0)))
    assert.equal((await q).cost,cost)
    const menu=n===1?api.objectMenu('303'):api.requestTokenMenu('303')
    if(n===2)assert.deepEqual(sent.at(-1).subarray(42),cat(u(2),Buffer.of(1,0,69,0,3),wide(label),
      Buffer.of(2,0,7,0,1),wide(''),Buffer.of(n)))
    event({type:'menu',id:'303',sequence:n,entries:[{item:1,parent:0,flags:3,type:69,label}]})
    await menu
    if(n>=3){
      const price={prefix:prefixes[n-3],tokens:[],credits:12,creditSuffix:' credits.'}
      const confirm=patch=>api.confirmTokenPurchase('303',n,1,{...price,...patch})
      if(n>4){
        const count=sent.length
        assert.throws(()=>confirm({}))
        assert.equal(sent.length,count)
        api.discardTokenQuote()
        continue
      }
      for(const patch of [{prefix:'Cost\n'},{credits:0},{credits:11},{creditSuffix:' credits'},
          {prefix:'Cost:\n1',credits:2},{creditSuffix:'2 credits.',credits:1}])
        assert.throws(()=>confirm(patch))
      confirm({})
      assert.equal(sent.at(-1).readUInt16LE(14),69)
      assert.throws(()=>confirm({}))
      continue
    }
    const price={prefix:'Cost\n',tokens:[{key:'coin',label:'Coin',count:2}],credits:3,creditSuffix:' credits'}
    assert.throws(()=>api.confirmTokenPurchase('303',n,1,{...price,credits:0}))
    if(n===1)api.raw(answer)
    else{
      api.confirmTokenPurchase('303',n,1,price)
      assert.equal(sent.at(-1).readUInt16LE(14),69)
    }
    assert.throws(()=>api.confirmTokenPurchase('303',n,1,price))
  }
})

test('observed loose and boxed denominations keep zero separate from missing',async()=>{
  const {api,event}=session()
  seen(event,'201',actor)
  for(const [n,name] of [[1,'coin'],[2,'item_heroic_token_box_01_01']]){
    const id=String(201+n)
    seen(event,id,'201')
    const p=api.requestItemAttributes(id)
    api.raw(cat(header('AttributeListMessage',5),net(id),str(name),u(2),
      str('@static_item_n:coin'),wide('0'),str('@static_item_n:other'),wide('5'),u(1)))
    api.raw(cat(header('ObjControllerMessage',5),u(11),u(279),net(actor),u(0),u(n),u(0),u(0),u(0)))
    const result=await p
    assert.equal(result.crafting.powerBitPower,null)
    if(n===1)assert.deepEqual(result.stack,{key:'coin',count:null})
    else assert.deepEqual(result.boxCounts,[{key:'coin',count:0},{key:'other',count:5}])
  }
})

test('only selected original recipient mail exposes ordered prose with an empty body',()=>{
  const rows=[],notices=[]
  const {api,sent}=session({onMail:m=>rows.push(m),onObservation:m=>notices.push(m)})
  const role=text=>cat(net(0),str(''),u(0),str(''),wide(text))
  const part=n=>{
    const b=cat(Buffer.of(1),u(0xffffffff),str('spam'),u(0),str('guild_member_login'),
      role(''),role('Name'),role(''),u(n),Buffer.alloc(5))
    return cat(u(b.length%2,2),b,Buffer.alloc(b.length%2))
  }
  const send=(h,from='system',data=Buffer.alloc(0))=>api.raw(cat(header('ChatPersistentMessageToClient',2),
    str(from),str('game'),str('server'),u(44),Buffer.of(h),wide(''),wide('subject'),
    u(data.length/2),data,Buffer.of(78),u(100)))
  send(1)
  send(0)
  assert.equal(rows.length,1)
  assert.throws(()=>api.selectMail({...rows[0]}))
  api.selectMail(rows[0])
  send(0,'different')
  assert.equal(rows.length,1)
  send(1)
  api.selectMail(rows[1])
  send(0,'system',cat(part(3),part(1)))
  assert.equal(rows[2].original,rows[1])
  assert.equal(rows[2].body,'')
  assert.deepEqual(rows[2].rows.map(r=>r.integer),[3,1])
  assert.equal(sent.length,0)
  api.raw(cat(header('ChatSystemMessage',4),Buffer.of(0),wide(''),u(part(1).length/2),part(1)))
  assert.equal(notices.at(-1).roles.target.text,'Name')
})

test('unlinked prop notices stay ambiguous in original order',async()=>{
  const {api,event}=session()
  seen(event,'201',actor)
  seen(event,'204','201')
  event({type:'details',id:'204',fields:{count:1}})
  const result=api.equipObserved('204',1,{exclusive:true})
  const keys=['prop_no_dual_skill','prop_not_in_combat','prop_no_prop_skill'].map(x=>'error_message:'+x)
  for(const key of keys)api.raw(cat(header('ChatSystemMessage',4),Buffer.of(0),wide('@'+key),u(0)))
  event({type:'result',sequence:1,result:0})
  const row=await result
  assert.equal(row.status,'ambiguous')
  assert.deepEqual(row.notices.map(x=>x.key),keys)
  assert.deepEqual(row.before,row.after)
})

test('exclusive Bio-Link equip binds a single fresh native prompt and separately authorized answer',async()=>{
  for(const yes of [true,false]){
    const {api,event,sent}=session()
    seen(event,'201',actor)
    seen(event,'204','201')
    event({type:'details',id:'204',fields:{count:1}})
    assert.throws(()=>api.requestBioLink('204',1))
    const result=api.requestBioLink('204',1,{exclusive:true})
    const prop=(name,k,v)=>({code:3,narrow:[name,k],wide:[v]})
    event({type:'page',page:21,object:yes?'204':'0',range:yes?16:0,template:'Script.messageBox',update:false,
      commands:[...[9,10].map(t=>({code:5,narrow:['',String.fromCharCode(t),'handleEquipBioLinkSui'],wide:[]})),
      prop('Prompt.lblPrompt','Text','@sui:bio_link_item_prompt'),
      prop('bg.caption.lblTitle','Text','@sui:bio_link_item_title'),
      prop('btnRevert','Enabled','False'),prop('btnRevert','Visible','False'),
      prop('btnCancel','Text','@no'),prop('btnOk','Text','@yes')]})
    event({type:'result',sequence:1,result:0})
    const {status,offer}=await result
    assert.equal(status,'offered')
    assert.equal(sent.length,1)
    assert.throws(()=>api.acceptBioLink('205',21,offer.order))
    assert.throws(()=>api.acceptBioLink('204',21,offer.order-1))
    const action=yes?api.acceptBioLink:api.declineBioLink
    action('204',21,offer.order)
    assert.deepEqual(sent.at(-1),client.pageResponse(21,yes?0:1,[]))
    assert.throws(()=>action('204',21,offer.order))
  }
})

test('companion device uses opposite notified labels on the same number and verifies ownership',async()=>{
  const {api,event,sent}=session()
  seen(event,'201',actor)
  seen(event,'202','201')
  for(const store of [false,true]){
    const p=api.objectMenu('202'),seq=sent.at(-1).at(-1)
    event({type:'menu',id:'202',sequence:seq,entries:[{item:1,parent:0,type:45,flags:3,
      label:'@pet/pet_menu:menu_'+(store?'store':'call')}]})
    await p
    const args=['202',seq,1]
    assert.throws(()=>(store?api.recallCompanion:api.storeCompanion)(...args))
    if(store)event({type:'parent',id:'202',parent:'0',arrangement:-1})
    if(!store)api.recallCompanion(...args)
    assert.throws(()=>api.storeCompanion(...args))
  }
  assert.equal(api.readCompanion(),null)
})

test('mounted schematic bounds come from complete SDSC attributes and preserve order',async()=>{
  const {mountedDraft}=await import('../ordinary_drafts.mjs')
  const z=s=>Buffer.from(s+'\0')
  function chunk(key,...parts){
    const bytes=cat(...parts),len=Buffer.alloc(4)
    len.writeUInt32BE(bytes.length)
    return cat(Buffer.from(key),len,bytes)
  }
  const form=(k,...p)=>chunk('FORM',Buffer.from(k),...p),field=(k,...p)=>chunk('XXXX',z(k),...p)
  const count=chunk('PCNT',u(3)),marker=cat(Buffer.of(1),Buffer.from('ASSD'))
  const row=(name,value)=>form('DSSA',count,field('name',Buffer.of(1,1),z('obj_attr_n'),Buffer.of(1),z(name)),
    field('experiment',Buffer.of(0)),field('value',value))
  const data=form('SDSC',form('0003',count,field('slots',Buffer.of(0),u(1),Buffer.of(1),Buffer.from('SSIS')),
    form('SISS',chunk('PCNT',u(2)),field('name',Buffer.of(1,1),z('craft'),Buffer.of(1),z('frame')),
      field('hardpoint',Buffer.of(1),z('hp'))),chunk('XXXX'),field('attributes',Buffer.of(0),u(2),marker),
    row('one',cat(Buffer.of(3,32),u(3),u(99))),chunk('XXXX',marker),
    row('two',cat(Buffer.of(1,32),u(8))),chunk('XXXX'),field('craftedSharedTemplate',Buffer.of(0))))
  const assets={template:()=> 'object/draft_schematic/example/shared_example.iff',file:()=>data}
  assert.deepEqual(mountedDraft(assets,8).slots,[{index:0,name:{table:'craft',key:'frame'},hardpoint:'hp'}])
  assert.deepEqual(mountedDraft(assets,8).rows.map(r=>[r.name.key,r.min,r.max]),[['one',3,99],['two',8,8]])
  assert.equal(mountedDraft({...assets,file:()=>data.subarray(0,-1)},8),null)
  const {api,event,sent}=session({assets})
  assert.throws(()=>api.requestDraftSlots(14,8))
  event({type:'object',present:true,id:'111',template:'object/player/shared_player.iff'})
  event({type:'parent',id:'111',parent:actor})
  event({type:'baselines',id:'111'})
  event({type:'baselines',id:actor})
  api.raw(pack(9,cat(u(29,2),Buffer.alloc(16),u(1),u(5),Buffer.of(0),u(14),u(8),u(2),
    Buffer.alloc(16+16+28+16+8),net(0),u(1),u(1),str('first'),Buffer.alloc(8+16+1+20)),false,'111','YALP'))
  const query=api.requestDraftSlots(14,8)
  assert.equal(sent[0].toString('utf16le',46),'14 8')
  const ctrl=(code,...args)=>cat(header('ObjControllerMessage',5),u(11),u(code),net(actor),u(0),...args)
  const label=k=>cat(str('craft'),u(0),str(k))
  api.raw(ctrl(447,u(14),u(9)))
  api.raw(ctrl(447,u(14),u(8),u(4),u(8),Buffer.of(1),u(2),
    label('frame'),Buffer.of(0),u(1),label('a'),wide('part'),Buffer.of(2),u(1),str('hp'),
    label('metal'),Buffer.of(1),u(1),label('b'),wide('iron'),Buffer.of(4),u(20)))
  api.raw(ctrl(279,u(1),u(0),u(0),u(0)))
  const {response,queue}=await query
  assert.ok(response.order<queue.order)
  assert.deepEqual(response.slots.map(r=>[r.name.key,r.optional,r.hardpoint,r.options[0].amountNeeded]),
    [['frame',false,'hp',1],['metal',true,null,20]])
})

test('stock incubator binds four local selections, owner purity, session and one decision',async()=>{
  const {api,event,sent}=session()
  seen(event,'201',actor)
  seen(event,'500','0')
  const start=cat(header('ObjControllerMessage',5),u(11),u(605),net(actor),u(0),u(1),net(actor),net(500),
    u(90),Buffer.alloc(24),u(5),u(5),u(1),str('example'))
  api.raw(start)
  const old=api.readIncubator()
  api.cancelIncubator(old.order)
  assert.equal(sent[0].length,127)
  assert.equal(sent[0].readUInt32LE(10),607)
  assert.equal(sent[0][26],0)
  api.raw(start)
  assert.throws(()=>api.cancelIncubator(old.order))
  const {order}=api.readIncubator()
  for(const [i,k] of [1,2,1,3].entries()){
    const id=String(300+i)
    event({type:'object',present:true,id,template:'object/tangible/loot/beast/shared_enzyme_'+k+'.iff'})
    event({type:'parent',id,parent:'201',arrangement:-1})
    event({type:'baselines',id})
    api.selectEnzyme(order,i+1,id)
  }
  api.selectEnzyme(order,3,null)
  assert.throws(()=>api.selectEnzyme(order,3,'300'))
  api.selectEnzyme(order,3,'302')
  assert.equal(sent.length,1)
  const options={temperature:5,nutrient:5,totals:[1,0,1,0,1,0],palette:{template:'example',min:0,max:40}}
  assert.throws(()=>api.commitIncubator(order,options))
  const measurement=api.measurePurity(order)
  api.raw(cat(header('AttributeListMessage',5),net(303),str(''),u(1),str('enzyme_purity'),wide(' 3.4'),u(4)))
  api.raw(cat(header('ObjControllerMessage',5),u(11),u(279),net(actor),u(0),u(1),u(0),u(0),u(0)))
  assert.equal((await measurement).purity,3)
  assert.throws(()=>api.commitIncubator(order,{...options,source:Buffer.alloc(1)}))
  if(process.env.STUDIO_INCUBATOR_SOURCE){
    options.source=readFileSync(process.env.STUDIO_INCUBATOR_SOURCE)
    assert.throws(()=>api.commitIncubator(order,{...options,totals:[2,0,1,0,1,0]}))
    api.commitIncubator(order,options)
    const msg=sent.at(-1)
    assert.equal(msg.readUInt32LE(10),606)
    assert.equal(msg[26],1)
    assert.deepEqual([27,35,43,51,59].map(p=>Number(msg.readBigInt64LE(p))),[500,300,301,302,303])
    assert.equal(msg.readInt32LE(123),30)
    assert.throws(()=>api.cancelIncubator(order))
  }
})

test('Bio-Link ownership refusal requires the actual native target for attribution',async()=>{
  for(const target of [0,204,205]){
    const {api,event}=session()
    seen(event,'201',actor)
    seen(event,'204','201')
    event({type:'details',id:'204',fields:{count:1}})
    const p=api.equipObserved('204',1,{exclusive:true})
    const role=id=>cat(net(id),str(''),u(0),str(''),wide(''))
    const b=cat(Buffer.of(1),u(0xffffffff),str('container_error_message'),u(0),
      str(target?'container31_prose':'container31'),role(actor),role(target),role(0),Buffer.alloc(9))
    const bytes=cat(u(b.length%2,2),b,Buffer.alloc(b.length%2))
    api.raw(cat(header('ChatSystemMessage',4),Buffer.of(0),wide(''),u(bytes.length/2),bytes))
    event({type:'result',sequence:1,result:0})
    const result=await p
    assert.equal(result.status,target===204?'refusal-observed':'ambiguous')
    assert.equal(result.notice.target,String(target))
  }
})

test('guild summary uses Other, member Add and held self removal require fresh separate rows',async()=>{
  let edit=true
  const current=()=>({actor,scene,session:'example',current:true,ordinary:true,connected:true,inventory:'201',
    guildMemberName:'Member',canEditRanks:edit})
  const {api,event,sent}=session({current})
  api.raw(pack(6,cat(u(1,2),u(15,2),u(9)),true))
  seen(event,'205','0')
  const field=(w,k,v)=>({code:3,narrow:[w,k],wide:[v]})
  const sub=(handler,...props)=>({code:5,narrow:['','\t',handler,...props],wide:[]})
  async function open(summary){
    const p=api.objectMenu('205'),sequence=sent.at(-1).at(-1)
    event({type:'menu',id:'205',sequence,entries:[
      {item:1,parent:0,type:276,flags:1,label:'@guild:menu_guild_management'},
      {item:2,parent:1,type:summary?127:126,flags:3,label:summary?'@guild:menu_rank_summary':'@guild:menu_rank_list'}]})
    await p
    api[summary?'rankSummary':'rankList']('205',sequence,2)
  }
  function table(page,handler,title,prompt,labels,rows,other=false){
    const root='comp.TablePage.dataTable',t='comp.TablePage.table'
    const commands=[sub(handler,...(other?['this','otherPressed']:[]),t,'LogicalRowIndex',t,'SelectedRow'),
      field('btnOk','Text','@ok'),field('bg.caption.lblTitle','Text',title),
      field('comp.Prompt.lblPrompt','Text',prompt),{code:1,narrow:[root],wide:[]}]
    if(other)commands.push(field('btnOther','Visible','true'),field('btnOther','Text','Add/Remove Members'))
    labels.forEach((name,i)=>commands.push({code:8,narrow:[root,'Name'],wide:[String(i)]},field(root+'.'+i,'Label',name)))
    labels.forEach((_,i)=>rows.forEach((row,j)=>commands.push({code:4,narrow:[root+'.'+i,'Name'],wide:['data'+j]},
      field(root+'.'+i+'.data'+j,'Value',row[i]))))
    event({type:'page',page,object:'0',template:'Script.tablePage',commands})
    return api.readRanks()
  }
  await open(true)
  const summary=table(10,'onGuildRankSummaryResponse','Guild Rank Summary','@guild:guild_rank_summary_prompt_with_add_remove',
    ['Rank','Count','Show'],[['First','1','X'],['Second','0','']],true)
  api.rankMembers(10,summary.order,1,'Second')
  assert.deepEqual(sent.at(-1),client.pageResponse(10,0,['true','1','1']))
  const members=table(11,'onRankMembersResponse','Second','Select a member to add or remove.',
    ['Name','Action'],[['Other','Remove'],['Member','Add']])
  assert.throws(()=>api.addRankMember(11,members.order,0,'Other'))
  api.addRankMember(11,members.order,1,'Member')
  assert.deepEqual(sent.at(-1),client.pageResponse(11,0,['1','1']))
  edit=false
  await open(false)
  const matrix=table(12,'onGuildRankListResponse','Guild Ranks','',['Name','Second'],[['Other',''],['Member','X']])
  assert.equal(matrix.rows[1][1],'X')
  assert.throws(()=>api.ownRanks(12,matrix.order,0,'Other'))
  api.ownRanks(12,matrix.order,1,'Member')
  event({type:'page',object:'0',page:13,template:'Script.listBox',commands:[
    sub('onRemoveOwnRank','List.lstList','SelectedRow'),field('btnOk','Text','@ok'),
    field('bg.caption.lblTitle','Text','@guild:member_rank_title'),
    field('Prompt.lblPrompt','Text','Select a rank to remove from yourself.'),
    {code:4,narrow:['List.dataList','Name'],wide:['0']},field('List.dataList.0','Text','Second')]})
  const own=api.readRanks()
  assert.throws(()=>api.removeOwnRank(13,own.order,0,'First'))
  api.removeOwnRank(13,own.order,0,'Second')
  assert.deepEqual(sent.at(-1),client.pageResponse(13,0,['0']))
  assert.equal(api.readRanks(),null)
})

test('passive owner combat keeps incoming, outgoing and spam independent',()=>{
  const rows=[]
  const {api,sent}=session({onImpact:x=>rows.push(x)})
  const frame=(id,code,...body)=>cat(header('ObjControllerMessage',5),u(27),u(code),net(id),u(0),...body)
  const action=(id,target)=>frame(id,204,u(34),net(id),net(0),Buffer.alloc(3),u(22),u(0,1),u(2,2),
    net(target),Buffer.from([0,3,2,1]),u(13,2),net(303),Buffer.alloc(6))
  api.raw(action(202,303))
  api.raw(action(202,actor))
  api.raw(action(actor,202))
  api.raw(frame(202,308,u(2,1),net(202),Buffer.alloc(12),net(actor),Buffer.alloc(12),
    u(0),Buffer.from([1,0,0]),u(1)))
  assert.deepEqual(rows.map(x=>[x.kind,x.attacker,x.target]),[
    ['impact','202',actor],['impact',actor,'202'],['impact',actor,'303'],['combat','202',actor]])
  assert.equal(rows[0].defense,3)
  assert.equal(rows[0].hitLocation,1)
  assert.equal(rows[0].damageAmount,13)
  assert.equal(rows[0].owner.buffs,null)
  assert.equal(rows[3].critical,true)
  api.raw(frame(actor,308,u(0,1),net(actor),Buffer.from(new Float32Array([1,2,3]).buffer),
    net(202),Buffer.alloc(12),net(42),str('attack'),u(0),str('name'),Buffer.from([0,0,1,0,0,0]),u(0)))
  assert.deepEqual(rows[4].attackerPosition,[1,2,3])
  assert.deepEqual(rows[4].defense,{dodge:false,parry:true})
  assert.equal(rows[3].actionId,undefined)
  assert.ok(rows[0].order<rows[1].order&&rows[1].order===rows[2].order&&rows[2].order<rows[3].order)
  assert.equal(sent.length,0)
})

test('Place and Report require different fresh notifications inside the selected cell',async()=>{
  const calls=[]
  const {api,event,sent}=session({authorize:r=>{calls.push(r);return true}})
  seen(event,'303','0')
  seen(event,'302','303')
  api.raw(pack(3,cat(u(6,2),u(2)),false,'302','TLCS'))
  event({type:'parent',id:actor,parent:'302'})
  for(const [id,method,key] of [['401','placeController','place_example'],['402','reportCombatData','report_combat_data']]){
    seen(event,id,'302')
    const result=api.objectMenu(id),n=sent.at(-1).at(-1)
    event({type:'menu',id,sequence:n,entries:[{item:1,type:111,flags:3,label:'@target_dummy:menu_'+key,parent:0}]})
    await result
    assert.throws(()=>api[method==='placeController'?'reportCombatData':'placeController'](id,n,1,'302'))
    assert.throws(()=>api[method](id,n,1,'303'))
    assert.equal(api[method](id,n,1,'302').submitted,true)
    assert.equal(calls.at(-1).target.lifetime,api.readObject(id).lifetime)
    assert.throws(()=>api[method](id,n,1,'302'))
  }
})

test('location effects preserve receive order without inventing a caster',()=>{
  const log=[]
  const {api}=session({onGameEvent:x=>log.push(x)})
  const effect=cat(header('PlayClientEffectLocMessage',9),str('example.cef'),str('example'),
    Buffer.from(new Float32Array([2,-4,6]).buffer),net(301),u(0),str('fx'))
  api.raw(effect)
  api.raw(cat(effect,Buffer.of(0)))
  api.raw(effect)
  assert.equal(log.length,2)
  assert.deepEqual(log[0].position,[2,-4,6])
  assert.equal(log[0].cell,'301')
  assert.ok(log[1].order>log[0].order)
  assert.equal(log[1].caster,undefined)
})

test('registry choices require the original row and fresh independent decision',()=>{
  const property=(name,value,prop='Text')=>({code:3,wide:[value],narrow:[name,prop]})
  for(const kind of ['City','Guild'])for(const action of ['activateWaypoint','travelWaypoint','deactivateWaypoint']){
    const log=[],{api,event,sent}=session({authorize:r=>{log.push(r);return true}})
    const active=action!=='activateWaypoint',manage=action!=='travelWaypoint'
    const label=(active?'[Travel] ':'')+'Example (area, 1, 2)'
    function page(id,title,prompt,button,rows,other=false){
      event({type:'page',object:actor,page:id,template:'Script.ListBox',commands:[
        property('bg.caption.lblTitle',title),property('Prompt.lblPrompt',prompt),property('btnOk',button),
        ...other?[property('btnOther','true','Visible'),property('btnOther','Remove')]:[],
        ...rows.flatMap((r,i)=>[{code:4,wide:[String(i)],narrow:['List.dataList','Name']},property('List.dataList.'+i,r)]),
        {code:5,wide:[],narrow:['',String.fromCharCode(9),'callback','List.lstList','SelectedRow',...other?['this','otherPressed']:[]]}]})
      return api.readPrompts().find(x=>x.page===id)
    }
    const root=page(21,kind+' Waypoints','Group (1/25)   Travel points 1/2','Options',[label],manage)
    assert.throws(()=>api.waypointOptions(21,root.order,0,'stale'))
    api.waypointOptions(21,root.order,0,label)
    assert.equal(sent.length,1)
    const options=['Download',active?'Travel for free':'Activate travel point']
    if(active&&manage)options.push('Deactivate travel point')
    const result=page(22,kind+' Waypoint',label,'@ok',options)
    assert.equal(result.origin.label,label)
    assert.throws(()=>api[action](22,result.order,0))
    api[action](22,result.order,options.length-1)
    assert.deepEqual(log.map(r=>r.kind),['waypointOptions',action])
    assert.throws(()=>api[action](22,result.order,options.length-1))
  }
})

test('dynamic creature samples follow template, CREO evidence and lifetime',()=>{
  const template='object/mobile/shared_example.iff',rows=[]
  const {api,event}=session({creatureTemplates:[template],onCreature:x=>rows.push(x)})
  const spawn=()=>{
    event({type:'object',present:true,id:'222',template})
    event({type:'parent',id:'222',parent:'0'})
    api.raw(pack(6,cat(u(2,2),u(8,2),u(20,2),u(17,2),net(101)),true,'222'))
    event({type:'baselines',id:'222'})
  }
  spawn()
  assert.equal(rows.length,1)
  const life=rows[0].lifetime
  assert.equal(api.readCreature('222',life).fields.level.value,20)
  api.raw(pack(3,cat(u(1,2),u(13,2),Buffer.of(0)),true,'222'))
  assert.equal(rows.at(-1).current.fields.posture.value,0)
  event({type:'object',present:false,id:'222'})
  assert.equal(rows.at(-1).current,null)
  spawn()
  assert.notEqual(rows.at(-1).lifetime,life)
  assert.equal(api.readCreature('222',life),null)
})

test('skill and command grants preserve count revisions separately',async()=>{
  const {fullOwner}=await import('./owner103.mjs')
  const changes=[],{api}=session({onGrants:x=>changes.push(x)})
  api.raw(pack(1,cat(u(4,2),Buffer.alloc(16),u(1),u(1),str('expertise'))))
  api.raw(pack(4,fullOwner()))
  assert.equal(api.readGrants().commandCount,2)
  api.raw(pack(4,cat(u(1,2),u(14,2),u(1),u(3),Buffer.of(2),str('stand'),u(3)),true))
  assert.equal(changes.at(-1).before.commands.stand,2)
  assert.equal(changes.at(-1).after.commands.stand,3)
  assert.equal(api.readGrants().skillCount,1)
})

test('projectile, hit and damage observations preserve separate identifiers',()=>{
  const log=[]
  const {api}=session({onGameEvent:x=>log.push(x)})
  const floats=(...values)=>Buffer.from(new Float32Array(values).buffer)
  api.raw(cat(header('CreateProjectileMessage',8),u(7,2),Buffer.of(3,1,255),u(32767,2),Buffer.alloc(10),u(50)))
  api.raw(cat(header('ObjControllerMessage',5),u(27),u(1075),net(31),u(0),floats(0,1,0,1,2,3),u(2),floats(.25,.5)))
  api.raw(cat(header('ObjControllerMessage',5),u(11),u(1013),net(31),u(0),net(0),floats(2,3,4,12)))
  assert.deepEqual(log.map(x=>x.kind),['projectile','shipHit','shipDamage'])
  assert.equal(log[0].shortShipId,7)
  assert.equal(log[0].targetedComponent,-1)
  assert.deepEqual(log[0].start,[8000,0,0])
  assert.equal(log[1].integrity,.25)
  assert.equal(log[2].attacker,'0')
  assert.equal(log[2].damage,12)
})

test('no-trade removal requires an exact current decorative inventory instance',async()=>{
  let decorative=false
  const {api,event,sent}=session({itemInfo:()=>({decorative,tangible:true})})
  seen(event,'201',actor)
  seen(event,'202','201')
  const label='@ui_radial:no_trade_removable'
  async function open(text,flags){
    const p=api.objectMenu('202'),n=sent.at(-1).at(-1)
    event({type:'menu',id:'202',sequence:n,entries:[{item:2,type:157,flags,label:text,parent:0}]})
    return (await p).sequence
  }
  const life=api.readObject('202').lifetime
  let n=await open(label,3)
  assert.throws(()=>api.removeNoTrade('202',n,2,life))
  decorative=true
  for(const [text,flags] of [['other',3],[label,1],[label,2],[label,7]]){
    n=await open(text,flags)
    assert.throws(()=>api.removeNoTrade('202',n,2,life))
  }
  n=await open(label,3)
  assert.throws(()=>api.removeNoTrade('202',n-1,2,life))
  assert.throws(()=>api.removeNoTrade('202',n,2,life+1))
  assert.equal(api.removeNoTrade('202',n,2,life).submitted,true)
  assert.equal(sent.at(-1).readUInt16LE(14),157)
  assert.throws(()=>api.removeNoTrade('202',n,2,life))
})

test('peer flags and labeled effect messages keep independent lifetimes and order',()=>{
  const log=[]
  const {api,event}=session({onGameEvent:e=>log.push(e),peers:['202']})
  seen(event,'202','0')
  const flags=id=>cat(header('UpdatePvpStatusMessage',4),u(17),u(42),net(id))
  api.raw(flags(203))
  api.raw(flags(202))
  api.raw(cat(header('PlayClientEffectObjectMessage',5),str('fx'),str('hp'),net(202),str('name')))
  api.raw(cat(header('PlayClientEffectObjectTransformMessage',5),str('other'),Buffer.alloc(28),net(202),str('name')))
  event({type:'object',id:'202',present:false})
  api.raw(flags(202))
  api.raw(cat(header('StopClientEffectObjectByLabelMessage',4),net(202),str('name'),Buffer.of(1)))
  assert.deepEqual(log.map(x=>x.kind),['pvp','objectEffect','objectEffect','stopObjectEffect'])
  assert.equal(log[0].faction,42)
  assert.equal(log[0].youCanAttack,true)
  assert.equal(log[0].canAttackYou,false)
  assert.equal(log[1].lifetime,log[0].lifetime)
  assert.deepEqual(log[2].position,[0,0,0])
  assert.equal(log[3].softTerminate,true)
  assert.equal(log[3].lifetime,null)
})

test('an opened container snapshots only replicated direct children',()=>{
  const log=[]
  const {api,event}=session({onGameEvent:x=>log.push(x)})
  seen(event,'208','0')
  seen(event,'209','208')
  seen(event,'210','209')
  api.raw(cat(header('OpenedContainerMessage',2),u(23),net(208),str('inventory')))
  event({type:'parent',id:'209',parent:actor,arrangement:1})
  assert.equal(log[0].container,'208')
  assert.equal(log[0].sequence,23)
  assert.deepEqual(log[0].visible.map(r=>r.id),['209'])
  assert.equal(log[0].visible[0].lifetime,api.readObject('209').lifetime)
  assert.equal(log[0].complete,undefined)
})

test('missiles, collision corrections, destruction and loss remain separate observations',()=>{
  const log=[]
  const {api,event}=session({onGameEvent:e=>log.push(e)})
  const floats=(...values)=>Buffer.from(new Float32Array(values).buffer)
  seen(event,'211','0')
  seen(event,'212','0')
  const life=api.readObject('212').lifetime
  const create=cat(header('CreateMissileMessage',10),u(13),net(211),net(212),floats(1,2,3,4,5,6),u(3),u(9),u(0),u(4))
  api.raw(create.subarray(0,-1))
  api.raw(create)
  for(let type=0;type<4;type++)api.raw(cat(header('UpdateMissileMessage',5),u(13+type),net(0),u(0),u(type)))
  api.raw(cat(header('ShipUpdateTransformCollisionMessage',5),net(212),floats(0,0,0,1,1,2,3,4,5,6),u(99)))
  api.raw(cat(header('DestroyShipComponentMessage',4),net(212),u(3),floats(.5)))
  api.raw(cat(header('DestroyShipMessage',3),net(212),floats(1)))
  assert.equal(api.readObject('212').lifetime,life)
  api.raw(cat(header('SceneDestroyObject',3),net(212),Buffer.of(0)))
  assert.equal(api.readObject('212'),null)
  assert.equal(log[0].targetLifetime,life)
  assert.equal(log[0].weaponIndex,0)
  assert.deepEqual(log.slice(1,5).map(e=>e.outcome),['miss','hit','countermeasured','countermeasureFailed'])
  assert.equal(log[2].ship,'0')
  assert.deepEqual(log.slice(5).map(e=>e.kind),['shipCollisionUpdate','shipComponentDestruction','shipDestruction','sceneRemoval'])
  assert.deepEqual(log[5].velocity,[4,5,6])
  assert.equal(log[6].chassisSlot,3)
  assert.equal(log[7].severity,1)
  assert.equal(log[8].lifetime,life)
})

test('one-charge priced seller selection preserves exact localized wording, title and token',async()=>{
  const {Dialogues}=await import(process.env.STUDIO_TEST_LIBRARY+'/lib/dialogues.js')
  for(const [category,unit] of [['prop','prop'],['combat_npc','npc'],['flavor_npc','npc'],['costume','holoshroud']]){
    const windows=[],sent=[],allowed=[]
    const {api,event}=session({authorize:r=>{allowed.push(r);return true}})
    const reference=unit==='holoshroud'?'item_costume_kit':'example'
    const prefix='@static_item_n:'+reference,rawTitle='@storyteller:token_type_'+category
    const suffix=' (Cost: 23 per '+unit+')'
    const world=new Dialogues({id:actor},{strings:{text:t=>t.replace(rawTitle,'Stock').replace(prefix,'Example')},
      contact:()=>({id:'202',life:3,range:2})},null,e=>windows.push(e),p=>sent.push(p),()=>1)
    seen(event,'202','0')
    const page={type:'page',object:'202',page:8,template:'Script.listbox',commands:[
      {code:3,wide:[rawTitle],narrow:['bg.caption.lblTitle','Text']},
      {code:4,wide:['0'],narrow:['List.dataList','Name']},
      {code:3,wide:[prefix+suffix],narrow:['List.dataList.0','Text']},
      {code:5,wide:[],narrow:['',String.fromCharCode(9),'callback','List.lstList','SelectedRow','bg.caption.lblTitle','Text']}]}
    event(page)
    world.receive(page)
    const choice={seller:'202',lifetime:api.readObject('202').lifetime,page:8,order:api.readPrompts()[0].order,
      row:0,reference,unitPrice:23,maxCharges:1,unit,title:'Stock',rowText:'Example'+suffix,
      token:windows[0].token,currency:'credits'}
    const buy=opts=>api.purchaseSellerRow(world,windows[0],{...choice,...opts})
    for(const bad of [{unit:undefined},{unit:'piece'},{maxCharges:100,purchaseOnSelection:true},
      {rowText:'Example'},{title:'Other'},{currency:'tokens'},{order:0},{token:0},{unitPrice:24},{lifetime:0}])
      assert.throws(()=>buy(bad))
    assert.equal(allowed.length,0)
    assert.equal(buy().request.listing.raw,prefix+suffix)
    assert.equal(allowed[0].listing.rowText,choice.rowText)
    assert.equal(sent.length,1)
    assert.throws(()=>buy())
    assert.throws(()=>api.sellerQuantity(allowed[0].listing,windows[0],8,choice.order,1))
  }
})

test('selected tangible scene objects keep distinct lifetimes independent of missile messages',()=>{
  const path='object/tangible/shared_example.iff',log=[]
  const {api}=session({onGameEvent:e=>log.push(e),tangibleTemplates:[path]})
  const create=(id,name)=>api.raw(cat(header('SceneCreateObjectByName',5),net(id),Buffer.alloc(28),str(name),Buffer.of(0)))
  create(211,path)
  create(212,path)
  create(213,'object/tangible/shared_other.iff')
  api.raw(cat(header('SceneDestroyObject',3),net(211),Buffer.of(0)))
  create(211,path)
  assert.deepEqual(log.map(x=>x.kind),['tangibleCreated','tangibleCreated','sceneRemoval','tangibleCreated'])
  assert.equal(log[2].lifetime,log[0].lifetime)
  assert.notEqual(log[2].lifetime,log[1].lifetime)
  assert.notEqual(log[2].lifetime,log[3].lifetime)
  assert.equal(log[0].missileId,undefined)
})

test('no-trade table requires a current exact static key or matched template and fresh offer',async()=>{
  const table='Object Template\tlegacyOnly\tComment\ns\ti[0]\tc\nexample\t1\nobject/intangible/vehicle/example.iff\t0'
  const shared='object/intangible/vehicle/shared_example.iff'
  const log=[]
  const {api,event}=session({noTradeTable:table,authorize:x=>{log.push(x);return true},
    itemInfo:id=>id==='304'?{serverTemplate:'object/intangible/vehicle/example.iff',sharedTemplate:shared}:{tangible:true}})
  seen(event,'201',actor)
  seen(event,'202','201')
  const life=api.readObject('202').lifetime
  assert.throws(()=>api.noTradeEligibility('202',life))
  const query=api.requestItemAttributes('202')
  api.raw(cat(header('AttributeListMessage',5),net(202),str('example'),u(0),u(6)))
  api.raw(cat(header('ObjControllerMessage',5),u(11),u(279),net(actor),u(0),u(1),u(0),u(0),u(0)))
  await query
  assert.equal(api.noTradeEligibility('202',life).legacyOnly,true)
  assert.throws(()=>api.removeNoTrade('202',1,1,life))
  function create(id,parent,template){
    event({type:'object',id,template,present:true})
    event({type:'parent',id,parent,arrangement:parent===actor?1:-1})
    event({type:'baselines',id})
  }
  create('303',actor,'object/tangible/datapad/shared_character_datapad.iff')
  create('304','303',shared)
  for(const [i,item] of ['202','304'].entries()){
    const pending=api.objectMenu(item)
    event({type:'menu',id:item,sequence:i+1,entries:[{item:1,type:157,flags:3,label:'@ui_radial:no_trade_removable',parent:0}]})
    const offer=await pending
    api.removeNoTrade(item,offer.sequence,1,offer.target.lifetime)
    assert.equal(log.at(-1).eligibility.containment,i?'datapad':'inventory')
  }
  seen(event,'202','201')
  assert.throws(()=>api.noTradeEligibility('202',api.readObject('202').lifetime))
  event({type:'parent',id:'304',parent:'201',arrangement:-1})
  assert.throws(()=>api.noTradeEligibility('304',api.readObject('304').lifetime))
})

test('LifeDaySnow retains ordered flags on the exact current surface only',()=>{
  for(const surface of ['tatooine','talus','corellia']){
    const log=[],{api}=session({testScene:'terrain/'+surface+'.trn',onGameEvent:e=>log.push(e)})
    const snow=(name,value)=>cat(header('LifeDaySnow',2),str(name),u(value))
    api.raw(snow(surface,0))
    api.raw(snow(surface==='talus'?'corellia':'talus',1))
    api.raw(snow(surface,2))
    api.raw(snow(surface,1))
    assert.deepEqual(log.map(x=>x.value),[0,1])
    assert.ok(log[1].order>log[0].order)
  }
})

test('visible bystander pair adds only selected CM204 lifetimes to owner observations',()=>{
  const rows=[],{api,event,sent}=session({onImpact:r=>rows.push(r)})
  seen(event,'202','0')
  seen(event,'303','0')
  const a=api.readObject('202').lifetime,b=api.readObject('303').lifetime
  const impact=()=>api.raw(cat(header('ObjControllerMessage',5),u(27),u(204),net(202),u(0),
    u(34),net(202),net(98),Buffer.alloc(3),u(22),u(0,1),u(2,2),net(303),Buffer.alloc(6),net(404),Buffer.alloc(6)))
  impact()
  assert.throws(()=>api.watchImpactPair('202',a,'303',b+1))
  api.watchImpactPair('202',a,'303',b)
  impact()
  event({type:'object',present:false,id:'303'})
  seen(event,'303','0')
  impact()
  assert.deepEqual(rows.map(x=>[x.actionId,x.actionNameCrc,x.weapon,x.attacker,x.target,x.attackerLifetime,x.targetLifetime]),
    [[34,22,'98','202','303',a,b]])
  assert.equal(sent.length,0)
})

test('no-target GCW commands require individual approval and exact owner reply',async()=>{
  for(const kind of ['gcwscore','gcwSkirmishCityHelp']){
    const {api,sent}=session({authorize:r=>r.kind===kind})
    assert.throws(()=>api[kind]('202'))
    assert.throws(()=>api[kind==='gcwscore'?'gcwSkirmishCityHelp':'gcwscore']())
    const before=api.readStatus(),reply=api[kind](),n=sent[0].readUInt32LE(26)
    assert.deepEqual(sent,[cat(header('ObjControllerMessage',5),u(35),u(278),net(actor),u(0),
      u(n),u(opcode(kind.toLowerCase())),net(0),u(0))])
    for(const who of ['202',actor])api.raw(cat(header('ObjControllerMessage',5),u(11),u(279),net(who),
      u(0),u(n),u(0),u(who===actor?1:0),u(20)))
    assert.equal((await reply).result,1)
    assert.deepEqual(api.readStatus(),before)
  }
})

test('owner lock children and fresh subscribed pages are separately authorized',async()=>{
  const prop=(key,value)=>({code:3,wide:[value],narrow:[key,'Text']})
  for(const [type,key,action] of [[113,'add_player','lockAddPlayer'],[114,'remove_player','lockRemovePlayer'],
      [117,'view_access_list','lockAccessors']]){
    let owner=actor,lifetime
    const {api,sent,event}=session({itemInfo:()=>({container:true,privateContainer:true,lockOwner:owner,lifetime}),
      authorize:r=>r.kind==='acknowledgeLockAccessors'?r.row===1:r.kind!=='submitLockName'||r.name==='Example'})
    seen(event,'202','0')
    lifetime=api.readObject('202').lifetime
    const menu=api.objectMenu('202'),n=sent.at(-1).at(-1)
    event({type:'menu',id:'202',sequence:n,entries:[
      {item:1,parent:0,type:111,flags:1,label:'@spam:sid_lock_menu'},
      {item:2,parent:1,type,flags:3,label:'@spam:sid_menu_lock_'+key}]})
    await menu
    owner='303'
    assert.throws(()=>api[action]('202',n,2,lifetime))
    owner=actor
    assert.throws(()=>api[action]('202',n+1,2,lifetime))
    api[action]('202',n,2,lifetime)
    assert.equal(sent.at(-1).readUInt16LE(14),type)
    const list=type===117,base='@spam:sid_sui_'+(list?'lock_accessors':key)
    const rows=['Guild: Full Name','First Last']
    const sendPage=cb=>event({type:'page',page:22,object:list?'0':'202',template:list?'Script.listBox':'Script.inputBox',
      commands:[prop('bg.caption.lblTitle',base+'_title'),prop('Prompt.lblPrompt',base+'_prompt'),prop('btnOk','@ok'),
        ...list?rows.flatMap((v,i)=>[{code:4,wide:[String(i)],narrow:['List.dataList','Name']},prop('List.dataList.'+i,v)]):[],
        {code:5,wide:[],narrow:['',String.fromCharCode(9),cb,...list?['List.lstList','SelectedRow','bg.caption.lblTitle','Text']:['txtInput','LocalText','cmbInput','SelectedText']]}]})
    sendPage('unexpected')
    assert.equal(api.readLockPage(),null)
    event({type:'pageClose',page:22})
    sendPage(list?'onLockAccessList':action)
    const offer=api.readLockPage()
    if(list){
      assert.deepEqual(offer.rows,rows)
      const ack=api.acknowledgeLockAccessors
      for(const patch of [{sequence:n+1},{page:21},{order:offer.order-1},{lifetime:lifetime+1},{item:'203'}])
        assert.throws(()=>ack({...offer,...patch},1))
      owner='303'
      assert.throws(()=>ack(offer,1))
      owner=actor
      assert.throws(()=>ack(offer,0))
      assert.throws(()=>ack(offer,2))
      assert.deepEqual(api.readLockPage(),offer)
      ack(offer,1)
      assert.deepEqual(sent.at(-1),client.pageResponse(22,0,['1',base+'_title']))
      assert.equal(api.readLockPage(),null)
      assert.throws(()=>ack(offer,1))
      const again=api.objectMenu('202'),sequence=sent.at(-1).at(-1)
      event({type:'menu',id:'202',sequence,entries:[
        {item:1,parent:0,type:111,flags:1,label:'@spam:sid_lock_menu'},
        {item:2,parent:1,type,flags:3,label:'@spam:sid_menu_lock_'+key}]})
      await again
      api.lockAccessors('202',sequence,2,lifetime)
      sendPage('onLockAccessList')
      assert.throws(()=>ack(offer,1))
      const fresh=api.readLockPage()
      event({type:'pageClose',page:22})
      assert.throws(()=>ack(fresh,1))
      assert.equal(api.readLockPage(),null)
    }
    else{
      assert.throws(()=>api.submitLockName(22,offer.order,'Example Last'))
      assert.throws(()=>api.submitLockName(22,offer.order,'Another'))
      assert.throws(()=>api.submitLockName(22,offer.order-1,'Example'))
      api.submitLockName(22,offer.order,'Example')
      assert.deepEqual(sent.at(-1),client.pageResponse(22,0,['Example','']))
      assert.throws(()=>api.submitLockName(22,offer.order,'Example'))
    }
  }
})

test('visitor Open separates a personal permission error from an actual opened container',()=>{
  let lifetime
  const events=[],{api,sent,event}=session({onGameEvent:e=>events.push(e),
    itemInfo:()=>({container:true,privateContainer:true,lifetime,lockOwner:'303'})})
  seen(event,'202','0')
  lifetime=api.readObject('202').lifetime
  const {sequence}=api.openPrivateContainer('202',lifetime)
  assert.equal(sent[0].readUInt32LE(30),opcode('opencontainer'))
  assert.equal(sent[0].subarray(46).toString('utf16le'),sequence+' ')
  const part=id=>cat(net(id),str(''),u(0),str(''),wide(''))
  const body=cat(Buffer.of(1),u(0xffffffff),str('container_error_message'),u(0),str('container08'),
    part(actor),part(202),part(0),Buffer.alloc(9))
  const pad=body.length%2
  api.raw(cat(header('ChatSystemMessage',4),Buffer.of(0),wide(''),u(1+(body.length+pad)/2),
    u(pad,2),body,Buffer.alloc(pad)))
  api.raw(cat(header('OpenedContainerMessage',2),u(sequence),net(202),str('')))
  assert.equal(events[0].key,'container_error_message:container08')
  assert.equal(events[0].sequence,undefined)
  assert.equal(events.at(-1).kind,'openedContainer')
  assert.equal(events.at(-1).sequence,sequence)
})

test('allowlisted CREO6 weapon field is distinct from weapon object visibility and ID reuse',()=>{
  const template='object/mobile/shared_example.iff',rows=[]
  const {api,event,sent}=session({creatureTemplates:[template],onCreature:x=>rows.push(x)})
  event({type:'object',present:true,id:'222',template})
  api.raw(pack(6,cat(u(1,2),u(8,2),u(10,2)),true,'222'))
  event({type:'baselines',id:'222'})
  const life=rows[0].lifetime
  assert.equal(Object.hasOwn(rows[0].current.fields,'weapon'),false)
  const update=id=>api.raw(pack(6,cat(u(1,2),u(12,2),net(id)),true,'222'))
  update(303)
  const field=rows.at(-1).current.fields.weapon
  assert.equal(field.value,'303')
  assert.equal(rows.at(-1).current.weaponObject,null)
  const show=()=>{
    event({type:'object',id:'303',present:true,template:'object/weapon/shared_example.iff'})
    event({type:'baselines',id:'303'})
  }
  show()
  const weapon=api.readObject('303')
  assert.deepEqual(rows.at(-1).current.weaponObject,{id:'303',template:weapon.template,lifetime:weapon.lifetime})
  assert.ok(rows.at(-1).order>field.order)
  event({type:'object',id:'303',present:false})
  assert.equal(rows.at(-1).current.weaponObject,null)
  show()
  assert.equal(api.readCreature('222',life).weaponObject,null)
  update(303)
  assert.notEqual(rows.at(-1).current.weaponObject.lifetime,weapon.lifetime)
  update(0)
  assert.equal(rows.at(-1).current.fields.weapon.value,'0')
  assert.equal(rows.at(-1).current.weaponObject,null)
  assert.equal(sent.length,0)
})

test('NPC dialogue retains received text, choice order and exact message references per speaker session',()=>{
  let identity='first'
  const rows=[]
  const {api,event,sent}=session({current:()=>({actor,scene,connected:true,current:true,ordinary:true,session:identity}),
    onObservation:r=>{if(r.kind==='npcDialogue')rows.push(r)}})
  seen(event,'303','0')
  const send=(code,data)=>api.raw(cat(header('ObjControllerMessage',5),u(11),u(code),net(actor),u(0),data))
  const start=()=>send(221,cat(net(303),Buffer.of(1),str(''),u(0)))
  const record=(type,data)=>{
    const body=cat(Buffer.of(type),u(0xffffffff),data),pad=body.length%2
    return cat(u(pad,2),body,Buffer.alloc(pad)).toString('utf16le')
  }
  const key=cat(str('npc'),u(17),str('reply'))
  start()
  send(223,wide('  Hello!'))
  send(224,cat(Buffer.of(3),wide('@npc:choice'),wide('\0'+record(5,key)),wide('Other')))
  send(222,cat(net(303),key,wide(''),wide(record(6,str('End')))))
  send(223,wide('discard'))
  assert.deepEqual(rows.map(x=>x.source),['npcText','npcChoices','npcStop'])
  assert.equal(rows[0].lines[0].text,'  Hello!')
  assert.deepEqual(rows[1].lines.map(x=>[x.choice,x.text]),[[0,'@npc:choice'],[1,''],[2,'Other']])
  assert.deepEqual(rows[1].lines[1].parts[0].message,{table:'npc',index:17,key:'reply'})
  assert.deepEqual(rows[2].final,rows[1].lines[1].parts[0].message)
  assert.equal(rows[2].lines[1].parts[0].text,'End')
  assert.ok(rows.every(x=>x.sessionId===rows[0].sessionId&&x.id==='303'&&x.lifetime===api.readObject('303').lifetime))
  assert.ok(rows[0].startOrder<rows[0].order&&rows[0].order<rows[1].order&&rows[1].order<rows[2].order)
  start()
  identity='next'
  send(223,wide('stale'))
  start()
  event({type:'object',id:'303',present:false})
  seen(event,'303','0')
  send(223,wide('reused'))
  assert.equal(rows.length,3)
  assert.equal(sent.length,0)
})

test('exact weapon and ship templates preserve full IDs, visibility and loss independently',()=>{
  const weapon='object/weapon/ranged/shared_example.iff',ship='object/ship/shared_example.iff'
  const log=[],{api,sent}=session({sceneTemplates:[weapon,ship],assets:{template:n=>n===opcode(ship)?ship:null},
    onGameEvent:e=>{if(e.kind==='sceneObject')log.push(e)}})
  const id=cat(u(213),u(7))
  const create=()=>api.raw(cat(header('SceneCreateObjectByName',5),id,Buffer.alloc(28),str(weapon),Buffer.of(0)))
  create()
  api.raw(cat(header('SceneEndBaselines',2),id))
  for(const v of [0,1]){
    const delta=pack(3,cat(u(1,2),u(12,2),Buffer.of(v)),true,'213','ONAT')
    id.copy(delta,6)
    api.raw(delta)
  }
  api.raw(cat(header('SceneDestroyObject',3),id,Buffer.of(0)))
  create()
  api.raw(cat(header('SceneCreateObjectByCrc',5),net(215),Buffer.alloc(28),u(opcode(ship)),Buffer.of(0)))
  api.raw(cat(header('SceneCreateObjectByName',5),net(216),Buffer.alloc(28),str('object/ship/shared_other.iff'),Buffer.of(0)))
  assert.deepEqual(log.map(e=>e.state),['created','visible','hidden','visible','lost','created','created'])
  assert.ok(log.slice(0,5).every(e=>e.lifetime===log[0].lifetime&&e.template===weapon&&e.subject===String(id.readBigInt64LE())))
  assert.notEqual(log[5].lifetime,log[0].lifetime)
  assert.equal(log[6].template,ship)
  assert.equal(sent.length,0)
})

test('owner PLAY6 rank observations are independent of PLAY3 and retain explicit zero',()=>{
  const log=[],{api,event}=session({onObservation:e=>{if(e.kind==='gcwRank')log.push(e)}})
  event({type:'object',present:true,id:'111',template:'object/player/shared_player.iff'})
  event({type:'parent',id:'111',parent:actor})
  event({type:'baselines',id:'111'})
  event({type:'baselines',id:actor})
  assert.equal(api.readPlayer().rank,null)
  api.raw(pack(6,cat(u(17,2),u(0),str(''),u(0),str(''),Buffer.of(0),u(4),Buffer.alloc(12),u(44),
    str(''),Buffer.of(0),Buffer.alloc(8+8),str(''),Buffer.alloc(8),str('')),false,'111','YALP'))
  for(const id of ['112','111'])api.raw(pack(6,cat(u(1,2),u(3,2),u(0)),true,id,'YALP'))
  assert.deepEqual(log.map(x=>[x.before?.rank,x.after.rank,x.after.observedRevision]),[[undefined,4,1],[4,0,2]])
  assert.ok(log[1].order>log[0].order)
  assert.equal(api.readProgress(),null)
  assert.equal(api.readPlayer().rank.rank,0)
})

test('owned reward roots require exact item and independent choice mapping',async()=>{
  const rewardChoices={111:'first',112:'second',113:'third'}
  let lifetime
  const {api,event,sent}=session({itemInfo:()=>({lifetime,rewardChoices})})
  event({type:'object',id:'201',template:'object/tangible/inventory/shared_character_inventory.iff',present:true})
  event({type:'parent',id:'201',parent:actor,arrangement:0})
  event({type:'baselines',id:'201'})
  seen(event,'202','201')
  lifetime=api.readObject('202').lifetime
  for(const type of [111,112,113]){
    const request=api.objectMenu('202'),sequence=sent.at(-1).at(-1)
    const key=rewardChoices[type]
    event({type:'menu',id:'202',sequence,entries:[{type,item:1,parent:0,flags:3,label:'@static_item_n:'+key}]})
    await request
    const choose=(name,life=lifetime)=>api.chooseReward('202',sequence,1,life,name)
    assert.throws(()=>choose('other'))
    assert.throws(()=>choose(key,lifetime+1))
    choose(key)
    assert.equal(sent.at(-1).readUInt16LE(14),type)
    assert.throws(()=>choose(key))
  }
})

test('idle held pole selection binds synthetic bait wear and invalidates a detached offer',async()=>{
  let lifetime,condition,active=false
  const {api,event,sent}=session({
    current:()=>({actor,scene,session:'one',ordinary:true,connected:true,current:true,fishingIdle:!active}),
    itemInfo:()=>({arrangements:[['hold_r']],lifetime,baitCondition:condition,
      serverTemplate:'object/tangible/fishing/bait/bait_synthetic.iff'})})
  for(const [id,parent,name] of [['201',actor,'shared_fishing_pole'],['202','201','bait/shared_bait_synthetic']]){
    event({type:'object',id,present:true,template:'object/tangible/fishing/'+name+'.iff'})
    event({type:'parent',id,parent,arrangement:0})
    event({type:'baselines',id})
  }
  lifetime=api.readObject('202').lifetime
  event({type:'details',id:'202',fields:{count:3}})
  for(const wear of [2,3,2]){
    condition=wear
    const request=api.requestBaitMenu('201','202',wear),sequence=sent.at(-1).at(-1)
    const type=wear===2?114:115,label='@fishing:mnu_discard_'+(wear===2?'worn':'shredded')+'_synthetic_bait'
    event({type:'menu',id:'201',sequence,entries:[
      {item:1,type:112,flags:3,parent:0,label:'@fishing:mnu_start_fishing'},
      {item:2,type,flags:3,parent:1,label}]})
    await request
    const choose=()=>api.discardSyntheticBait('201',sequence,2,'202',wear)
    active=true
    assert.throws(choose)
    active=false
    condition=1
    assert.throws(choose)
    condition=wear
    if(sequence===3){
      for(const parent of [actor,'201'])event({type:'parent',id:'202',parent,arrangement:0})
    }else{
      choose()
      assert.equal(sent.at(-1).readUInt16LE(14),type)
    }
    assert.throws(choose)
  }
})

test('owner and selected dancer animation strings are distinct from music and dance commands',async()=>{
  const {emptyOwner}=await import('./owner103.mjs')
  const log=[]
  const performanceTable='performanceName\tinstrumentAudioId\trequiredSong\trequiredInstrument\trequiredDance\tdanceVisualId\tactionPointsPerLoop\tloopDuration\ttype\ns\ti\ts\ts\ts\ti\ti\tf\th\nexample\t0\t\t\tstartDance+example\t1\t1\t1\tdance'
  const {api,event,sent}=session({onGameEvent:e=>log.push(e),peers:['202'],performanceTable})
  const action=who=>api.raw(cat(header('ObjControllerMessage',5),u(27),u(242),net(who),u(0),str('Mistake_01')))
  event({type:'object',id:actor,present:true,template:1})
  action(actor)
  action('202')
  seen(event,'202','0')
  action('202')
  action('203')
  event({type:'object',id:'202',present:false})
  action('202')
  assert.deepEqual(log.map(r=>[r.kind,r.subject,r.action]),[
    ['animationAction',actor,'Mistake_01'],['animationAction','202','Mistake_01']])
  assert.ok(log[0].lifetime&&log[1].lifetime&&log[0].order<log[1].order)
  api.raw(pack(4,emptyOwner()))
  assert.throws(()=>api.bandDanceFlourish(1,'example'))
  api.raw(pack(4,cat(u(1,2),u(14,2),u(1),u(1),Buffer.of(0),str('bandflourish+1'),u(1)),true))
  assert.throws(()=>api.bandDanceFlourish(1,'unknown'))
  assert.throws(()=>api.bandDanceFlourish(2,'example'))
  const result=api.bandDanceFlourish(1,'example')
  assert.equal(sent.length,1)
  assert.equal(sent[0].subarray(46).toString('utf16le'),'1 example')
  event({type:'result',kind:'say',sequence:1,result:0})
  assert.equal((await result).result,0)
})

test('owner display restrictions preserve pending, unknown and supplied names without private IDs',async()=>{
  const {api,event}=session()
  seen(event,'201',actor)
  seen(event,'202','201')
  const samples=[['@obj_attr_n:bio_link_pending',{state:'pending'}],['@obj_attr_n:bio_link_unknown',{state:'unknown'}],
    ['First Last',{state:'named',name:'First Last'}],[null,null]]
  for(const [i,[value,expected]] of samples.entries()){
    const p=api.requestItemAttributes('202')
    api.raw(cat(header('AttributeListMessage',5),net(202),str('example'),u(value?2:0),
      value?cat(str('bio_link'),wide(value),str('no_trade'),wide('')):Buffer.alloc(0),u(i+1)))
    api.raw(cat(header('ObjControllerMessage',5),u(11),u(279),net(actor),u(0),u(i+1),u(0),u(0),u(0)))
    assert.deepEqual((await p).restrictions,{noTradeLabel:value?true:null,removableLabel:null,sharedLabel:null,bioLink:expected})
  }
})

test('owner backpack display flag follows PLAY3 independently from progress and equipment',()=>{
  const log=[],{api,event}=session({onObservation:e=>{if(e.kind==='showBackpack')log.push(e)}})
  event({type:'object',present:true,id:'111',template:'object/player/shared_player.iff'})
  event({type:'parent',id:'111',parent:actor})
  event({type:'baselines',id:'111'})
  event({type:'baselines',id:actor})
  assert.equal(api.readPlayer().showBackpack,null)
  api.raw(pack(3,cat(u(20,2),u(0),str(''),u(0),str(''),Buffer.alloc(20),str(''),Buffer.alloc(12),str('example'),
    u(12),u(2),net(99),u(7),u(2),u(10),Buffer.of(128,2),Buffer.alloc(10)),false,'111','YALP'))
  const delta=(field,value,id='111')=>api.raw(pack(3,cat(u(1,2),u(field,2),Buffer.of(value)),true,id,'YALP'))
  delta(19,1)
  delta(18,1,'112')
  assert.equal(api.readPlayer().showBackpack,false)
  delta(18,1)
  assert.equal(api.readPlayer().showBackpack,true)
  delta(18,1)
  delta(18,3)
  assert.deepEqual(log.map(e=>[e.before,e.after]),[[null,false],[false,true],[true,null]])
  assert.ok(log[0].order<log[1].order&&log[1].order<log[2].order)
})

test('addressed spatial string IDs exclude other recipients and personal chat bodies',()=>{
  const rows=[],{api,event}=session({onGameEvent:r=>rows.push(r)})
  seen(event,'303','0')
  const role=id=>cat(net(id),str(''),u(0),str(''),wide(''))
  const data=cat(Buffer.of(1),u(0xffffffff),str('example'),u(17),str('key'),role(303),role(actor),role(0),Buffer.alloc(9))
  const pad=data.length%2,prose=cat(u(pad,2),data,Buffer.alloc(pad))
  const send=(to,target,kind)=>api.raw(cat(header('ObjControllerMessage',5),u(11),u(244),net(to),u(0),
    net(303),net(target),wide('ignored'),u(8),u(7,2),u(kind,2),u(0,2),Buffer.of(0),u(prose.length/2),prose,wide('ignored')))
  send(202,actor,79)
  send(actor,202,86)
  send(actor,actor,86)
  send(actor,actor,79)
  assert.deepEqual(rows.map(e=>e.chatType),[86,79])
  assert.ok(rows[0].order<rows[1].order)
  assert.equal(rows[0].kind,'addressedSpatial')
  assert.equal(rows[0].lifetime,api.readObject('303').lifetime)
  assert.deepEqual(rows[0].messages,[{position:-1,table:'example',index:17,key:'key'}])
  assert.ok(!JSON.stringify(rows).includes('ignored'))
})

test('ordinary stock response reports the selected pre-rotation token only after actual send',async()=>{
  const ordinary=await load(process.env.STUDIO_TEST_LIBRARY,{ordinaryWorld:true})
  const {Dialogues}=await import(process.env.STUDIO_TEST_LIBRARY+'/lib/dialogues.js?studio-ordinary-world')
  const {worldActions}=await import('../ordinary_actions.mjs')
  const rows=[],windows=[],sent=[]
  class OfflinePeer{
    send(packet){sent.push(packet)}
    close(){}
  }
  const {Peer,actions}=worldActions({client:{...ordinary,GamePeer:OfflinePeer},actor,
    current:()=>({actor,scene,connected:true,ordinary:true,current:true,session:'local'}),
    signal:new AbortController().signal,authorize:()=>true,onObservation:e=>rows.push(e)})
  const connection=new Peer(null,{})
  const world=new Dialogues({id:actor},{strings:{text:t=>t},contact:()=>({id:'303',life:3,range:2})},
    null,e=>windows.push(e),(packet,meta)=>connection.send(packet,meta),()=>17)
  const event=e=>actions.raw(null,e)
  event({type:'scene',scene,position:[0,2,0],yaw:0})
  seen(event,'303','0')
  const input=e=>{event(e);world.receive(e)}
  input({type:'npcStart',id:'303'})
  input({type:'npcChoices',choices:['@example:first','@example:second']})
  const offer=rows.at(-1),token=windows.at(-1).token
  assert.throws(()=>world.action({kind:'respond',token:token-1,index:1}))
  assert.equal(sent.length,0)
  assert.equal(rows.filter(x=>x.kind==='npcResponseSent').length,0)
  world.action({kind:'respond',token,index:1})
  assert.equal(sent.length,1)
  const r=rows.at(-1)
  assert.equal(r.kind,'npcResponseSent')
  assert.deepEqual([r.id,r.stockLifetime,r.token,r.index,r.sequence,r.line.text],['303',3,token,1,17,'@example:second'])
  assert.deepEqual([r.lifetime,r.startOrder,r.choiceOrder],[offer.lifetime,offer.startOrder,offer.order])
  assert.notEqual(r.token,windows.at(-1).token)
  connection.close()
})

test('owner quest definitions, completion frames and journal award are independent',async()=>{
  const {worldActions}=await import('../ordinary_actions.mjs')
  const name='quest/example',crc=opcode(name),rows=[],sent=[]
  const z=s=>Buffer.from(s+'\0')
  function chunk(tag,...items){
    const bytes=cat(...items),length=Buffer.alloc(4)
    length.writeUInt32BE(bytes.length)
    return cat(Buffer.from(tag),length,bytes)
  }
  const prefix='QUEST_REWARD_EXCLUSIVE_LOOT_'
  const table=chunk('FORM',Buffer.from('DTII'),chunk('FORM',Buffer.from('0001'),
    chunk('COLS',u(5),z('JOURNAL_ENTRY_TITLE'),z(prefix+'NAME_10'),z(prefix+'COUNT_10'),z(prefix+'NAME'),z(prefix+'COUNT')),
    chunk('TYPE',z('s'),z('s'),z('i'),z('s'),z('i')),
    chunk('ROWS',u(1),z('example'),z('last'),u(3),z('first'),u(2))))
  let bytes=table
  class OfflinePeer{send(p){sent.push(p)}close(){}}
  const {Peer,actions:api}=worldActions({actor,client:{...client,GamePeer:OfflinePeer},
    assets:{file:path=>path==='datatables/questlist/'+name+'.iff'?bytes:null},
    current:()=>({actor,scene,connected:true,ordinary:true,current:true,session:'local'}),
    signal:new AbortController().signal,authorize:()=>false,onObservation:e=>rows.push(e),onGameEvent:e=>rows.push(e)})
  const connection=new Peer(null,{})
  const event=e=>api.raw(null,e)
  event({type:'scene',scene,position:[0,2,0],yaw:0})
  assert.equal(api.readQuestRewards(name),null)
  event({type:'object',present:true,id:'111',template:'object/player/shared_player.iff'})
  event({type:'parent',id:'111',parent:actor})
  event({type:'baselines',id:'111'})
  event({type:'baselines',id:actor})
  const journal=paid=>cat(u(1),u(2+paid),Buffer.of(0),u(crc),net(0),u(0,2),u(1,2),Buffer.of(1),u(3),Buffer.of(paid))
  api.raw(pack(8,cat(u(9,2),Buffer.alloc(44),journal(0),str('')),false,'111','YALP'))
  const request=who=>api.raw(cat(header('ObjControllerMessage',5),u(11),u(1208),net(who),u(0),u(crc)))
  request(303)
  request(actor)
  assert.deepEqual(rows.map(e=>[e.kind,e.crc]),[['questCompletionRequest',crc]])
  const facts=api.readQuestRewards(name)
  assert.deepEqual(facts.definition.exclusive,[{slot:1,name:'first',count:2},{slot:10,name:'last',count:3}])
  assert.equal(facts.journal.value.reward,false)
  assert.equal(sent.length,0)
  bytes=table.subarray(0,-1)
  assert.equal(api.readQuestRewards(name).definition,null)
  const submit=(id,selection)=>connection.send(cat(header('ObjControllerMessage',5),u(35),u(278),net(id),u(0),
    u(4),u(opcode('completequest')),net(0),wide(String(crc|0)+' '+selection)))
  submit(303,'other')
  submit(actor,'first')
  submit(actor,'')
  assert.deepEqual(rows.slice(1).map(e=>[e.actor,e.crc,e.selection,e.journal.value.reward]),
    [[actor,crc,'first',false],[actor,crc,'',false]])
  api.raw(pack(8,cat(u(1,2),u(7,2),journal(1)),true,'111','YALP'))
  assert.equal(api.readQuest(crc).value.reward,true)
  assert.equal(facts.journal.value.reward,false)
  connection.close()
})

test('owner collection coverage preserves supplied zeros, early receipts and independent vector lengths',()=>{
  const rows=[],slot={slotIdIndex:0,counterTypeSlot:true,beginSlotId:7,endSlotId:10}
  const bit={slotIdIndex:1,counterTypeSlot:false,beginSlotId:0}
  const {api,event}=session({collectionSlots:[slot,bit],onObservation:e=>{if(e.kind==='progress')rows.push(e)}})
  const frame=(v,data,d=true)=>api.raw(pack(v,data,d,'111','YALP'))
  const vector=(f,n)=>frame(3,cat(u(1,2),u(f,2),u(Math.ceil(n/8)),u(n),Buffer.alloc(Math.ceil(n/8))))
  event({type:'object',present:true,id:'111',template:'object/player/shared_player.iff'})
  event({type:'parent',id:'111',parent:actor})
  frame(3,cat(u(20,2),u(0),str(''),u(0),str(''),Buffer.alloc(20),str(''),Buffer.alloc(12),str(''),
    Buffer.alloc(20),u(1),u(8),Buffer.of(0),Buffer.alloc(10)),false)
  vector(16,11)
  assert.equal(api.readCollectionCoverage(slot).coverage,'missing')
  assert.equal(rows.length,0)
  event({type:'baselines',id:'111'})
  event({type:'baselines',id:actor})
  assert.deepEqual(rows.map(({order,after})=>{
    const s=after.slots[0]
    assert.equal(order,s.order)
    return [s.baseline,s.bitLength,s.coverage,s.coveredBits,s.zeroFilledBits,s.value]
  }),[[true,8,'partial',1,3,0],[false,11,'full',4,0,0]])
  assert.ok(rows[0].order<rows[1].order)
  assert.equal(api.readCollection(bit),0)
  assert.equal(api.readCollectionCoverage(bit).coverage,'outside')
  assert.deepEqual(api.readProgress().vectors.map(x=>x.bitLength),[11,0])
  frame(8,u(0,2))
  assert.equal(api.readQuest(1),null)
  vector(17,1)
  assert.equal(api.readCollectionCoverage(bit).coverage,'full')
  assert.equal(rows[2].before.slots[1].zeroFilledBits,1)
  assert.equal(rows[2].after.slots[0].order,rows[1].order)
  vector(16,7)
  assert.equal(api.readCollectionCoverage(slot).zeroFilledBits,4)
  frame(3,cat(u(1,2),u(16,2),u(0),u(8)))
  assert.equal(rows.at(-1).after,null)
  assert.equal(api.readCollection(slot),null)
  assert.equal(api.readCollectionCoverage(slot).value,null)
})

test('owned tangible customization follows binary receipts, ownership and lifetime',()=>{
  const color='private/index_color_blade',shader='private/alternate_shader_blade'
  function chunk(tag,...data){
    const size=Buffer.alloc(4),body=cat(...data)
    size.writeUInt32BE(body.length)
    return cat(Buffer.from(tag),size,body)
  }
  const file=chunk('FORM',Buffer.from('CIDM'),chunk('FORM',Buffer.from('0001'),
    chunk('DATA',u(1,2),Buffer.from('/'+color+'\0'),u(2,2),Buffer.from(shader+'\0'))))
  const rows=[],{api,event}=session({assets:{file:path=>path==='customization/customization_id_manager.iff'?file:null},
    onObservation:e=>{if(e.kind==='itemCustomization')rows.push(e)}})
  seen(event,'201',actor)
  seen(event,'203','201')
  const send=(raw,d=true)=>api.raw(pack(3,cat(d?cat(u(1,2),u(6,2)):cat(u(7,2),Buffer.alloc(28)),
    u(raw.length,2),raw),d,'203','PAEW'))
  send(Buffer.of(1,2,1,255,1,130,254,255,2,255,3),false)
  const a=api.readCustomization('203')
  assert.deepEqual(a.values,{[color]:0,[shader]:-2})
  assert.equal(a.baseline,true)
  event({type:'parent',id:'203',parent:actor,arrangement:1})
  send(Buffer.from(Buffer.of(2,1,2,255,2,255,3).toString('latin1'),'utf8'))
  const b=api.readCustomization('203')
  assert.deepEqual(b.values,{[shader]:255})
  assert.equal(b.lifetime,a.lifetime)
  assert.ok(b.order>a.order)
  assert.equal(rows.at(-1).before.values[color],0)
  send(Buffer.of(1,2,1))
  assert.equal(api.readCustomization('203').values,null)
  event({type:'parent',id:'203',parent:'404',arrangement:-1})
  send(Buffer.of(1,1,1,5))
  assert.equal(api.readCustomization('203'),null)
  assert.equal(rows.at(-1).after,null)
  event({type:'object',id:'203',present:false})
  seen(event,'203','201')
  assert.equal(api.readCustomization('203'),null)
  send(Buffer.alloc(0))
  assert.notEqual(api.readCustomization('203').lifetime,a.lifetime)
  assert.deepEqual(api.readCustomization('203').values,{})
  const mixed=cat(u(2,2),u(9,2),u(4),u(6,2),u(4,2),Buffer.of(1,1,1,7))
  for(const [id,tag] of [['203','PAEW'],['204','ONCR']]){
    if(id==='204')seen(event,id,'201')
    api.raw(pack(3,mixed,true,id,tag))
    assert.equal(api.readCustomization(id).values[color],7)
    assert.equal(api.readItem(id).quantity,4)
  }
})

test('selected collection firsts require complete versioned receipts and withhold claimant identities',()=>{
  const rows=[],{api,sent}=session({collectionFirstKeys:['alpha','beta'],
    onObservation:e=>{if(e.kind==='collectionFirsts')rows.push(e)}})
  const frame=(version,...entries)=>cat(header('CollectionServerFirstListResponse',2),str(version),u(entries.length),...entries)
  const entry=(key,id,time=123)=>cat(u(time),str(key),net(id),wide('Private Name'))
  const one=entry('alpha',986541)
  assert.equal(api.readCollectionFirsts().status,'missing')
  const base=frame('example.1',one,entry('unrelated',765499))
  api.raw(base)
  assert.deepEqual(rows[0].rows,[{key:'alpha',discovered:true,claimTime:123,sameClaimant:null},
    {key:'beta',discovered:false,claimTime:null,sameClaimant:null}])
  api.raw(base)
  assert.equal(rows[1].status,'unchanged')
  assert.equal(rows[1].rows[0].sameClaimant,true)
  api.raw(base.subarray(0,-1))
  assert.equal(api.readCollectionFirsts().status,'partial')
  assert.equal(rows[2].rows,null)
  api.raw(frame('example.2',entry('alpha',654987,125)))
  assert.equal(rows[3].previousOrder,rows[1].order)
  assert.equal(rows[3].rows[0].sameClaimant,false)
  api.raw(frame('example.3',one,one))
  assert.equal(rows[4].status,'partial')
  api.raw(frame('other.1',one))
  assert.equal(rows[5].rows[0].sameClaimant,null)
  api.raw(frame('other.2'))
  assert.equal(api.readCollectionFirsts().rows[0].discovered,false)
  assert.ok(rows.every((row,i)=>!i||row.order>rows[i-1].order))
  assert.doesNotMatch(JSON.stringify(rows),/Private Name|986541|765499|654987|unrelated|marker/)
  assert.equal(sent.length,0)
})

test('groupdance is an explicit self toggle independent of performance, notices and queue results',async()=>{
  const requests=[],rows=[]
  const denied=session({authorize:()=>false})
  assert.throws(()=>denied.api.perform('groupdance'))
  assert.equal(denied.sent.length,0)
  const {api,event,sent}=session({authorize:r=>{requests.push(r);return true},
    onObservation:e=>{if(e.kind==='system')rows.push(e)}})
  api.raw(pack(6,cat(u(1,2),u(20,2),u(7)),true))
  assert.equal(api.readStatus().performanceType,7)
  assert.throws(()=>api.perform('groupdance',''))
  assert.throws(()=>api.perform('groupdance',undefined,'other'))
  const reply=api.perform('groupdance')
  assert.deepEqual(requests,[{kind:'groupdance',actor,target:'0',params:'',sequence:1}])
  assert.equal(sent[0].readUInt32LE(30),opcode('groupdance'))
  assert.equal(sent[0].readBigInt64LE(34),0n)
  assert.equal(sent[0].readUInt32LE(42),0)
  assert.equal(sent[0].length,46)
  const notice=(flags,suffix)=>api.raw(cat(header('ChatSystemMessage',4),Buffer.of(flags),
    wide('@performance:dance_group_'+suffix),wide('')))
  notice(1,'on')
  notice(0,'off')
  event({type:'result',kind:'say',sequence:2,result:0})
  event({type:'result',kind:'say',sequence:1,result:1,detail:20})
  assert.deepEqual(await reply,{kind:'groupdance',sequence:1,result:1,detail:20,wait:null})
  notice(0,'on')
  assert.deepEqual(rows.map(r=>r.key),['@performance:dance_group_off','@performance:dance_group_on'])
  assert.equal(sent.length,1)
  assert.equal(api.readStatus().performanceType,7)
})

test('ordinary exclusive pair cleanup needs fresh solo formation, exact GRUP roster and current role',async()=>{
  const group='333',partner='202',member=id=>cat(net(id),str(''))
  const baseline=members=>pack(6,cat(u(11,2),Buffer.alloc(12),u(members.length),u(7),...members.map(member),
    Buffer.alloc(8+2+2+4+8+4+8+2+12)),false,group,'PURG')
  const append=(id,index)=>pack(6,cat(u(1,2),u(2,2),u(1),u(8),Buffer.of(1),u(index,2),member(id)),true,group,'PURG')
  async function setup(leader,members,authorize=()=>true){
    const {api,event,sent}=session({peers:[partner],groupPartner:partner,authorize})
    const set=(id,g)=>api.raw(pack(6,cat(u(1,2),u(13,2),net(g)),true,id))
    seen(event,partner,'0')
    set(actor,0)
    set(partner,0)
    if(!leader)api.raw(pack(6,cat(u(1,2),u(14,2),net(partner),str(''),net(0)),true))
    const forming=leader?api.invite(partner):api.join(partner)
    event({type:'result',kind:'say',sequence:1,result:0})
    await forming
    seen(event,group)
    set(actor,group)
    set(partner,group)
    assert.equal(api.readPairGroup(),null)
    api.raw(baseline(members))
    return {api,event,sent,set}
  }
  for(const leader of [true,false]){
    const requests=[]
    const {api,event,sent,set}=await setup(leader,leader?[actor]:[partner,actor],r=>{requests.push(r);return true})
    if(leader)api.raw(append(partner,1))
    const scope=api.readPairGroup()
    assert.equal(scope.leader,leader?actor:partner)
    const end=leader?api.disband:api.leaveGroup
    assert.throws(()=>(leader?api.leaveGroup:api.disband)(scope))
    assert.throws(()=>end({...scope}))
    const reply=end(scope)
    assert.throws(()=>end(scope))
    assert.equal(requests[1].exclusive,true)
    assert.equal(sent[1].readUInt32LE(30),opcode(leader?'disband':'leavegroup'))
    assert.equal(sent[1].readBigInt64LE(34),0n)
    assert.equal(sent[1].length,46)
    const ack=id=>api.raw(cat(header('ObjControllerMessage',5),u(11),u(279),net(id),u(0),u(2),u(0),u(0),u(0)))
    ack(partner)
    ack(actor)
    assert.equal((await reply).result,0)
    assert.equal(api.readStatus().group,group)
    set(actor,0)
    assert.equal(api.readStatus().group,'0')
    assert.equal(api.readPeer(partner).group,group)
    assert.throws(()=>end(scope))
    assert.equal(sent.length,2)
  }
  const over=await setup(true,[actor,partner,'404'])
  assert.equal(over.api.readPairGroup(),null)
  const denied=await setup(true,[actor,partner],r=>r.kind==='invite')
  assert.throws(()=>denied.api.disband(denied.api.readPairGroup()))
  assert.equal(denied.sent.length,1)
  const race=await setup(true,[actor,partner],r=>{
    if(r.kind==='disband')race.api.raw(append('404',2))
    return true
  })
  const original=race.api.readPairGroup()
  assert.ok(original)
  assert.throws(()=>race.api.disband(original))
  assert.equal(race.sent.length,1)
})

test('owner working skill and skill template retain independent baseline and field receipt order',()=>{
  const rows=[],{api,event}=session({onSkillState:e=>rows.push(e)})
  const frame=(v,data,d=true,id='111')=>api.raw(pack(v,data,d,id,'YALP'))
  for(const id of ['111','112'])event({type:'object',present:true,id,template:'object/player/shared_player.iff'})
  const journal=value=>cat(u(9,2),Buffer.alloc(52),str(value))
  frame(8,journal('other'),false,'112')
  frame(8,journal('current'),false)
  frame(3,cat(u(20,2),u(0),str(''),u(0),str(''),Buffer.alloc(20),str(''),Buffer.alloc(12),str('path'),
    Buffer.alloc(38)),false)
  frame(8,cat(u(1,2),u(8,2),str('next')))
  assert.equal(api.readSkillState(),null)
  assert.equal(rows.length,0)
  event({type:'parent',id:'111',parent:actor})
  event({type:'baselines',id:'111'})
  event({type:'baselines',id:actor})
  const before=api.readSkillState()
  assert.equal(before.workingSkill.value,'next')
  assert.equal(before.skillTemplate.value,'path')
  frame(3,cat(u(1,2),u(9,2),u(80)))
  frame(8,cat(u(1,2),u(2,2),u(9)))
  assert.deepEqual(api.readSkillState(),before)
  frame(3,cat(u(1,2),u(11,2),str('path')))
  frame(8,cat(u(1,2),u(8,2),str('')))
  assert.deepEqual(rows.map(e=>[e.source,e.field,e.value,e.revision,e.baseline]),[
    ['PLAY8',8,'current',1,true],['PLAY3',11,'path',1,true],['PLAY8',8,'next',2,false],
    ['PLAY3',11,'path',2,false],['PLAY8',8,'',3,false]])
  assert.ok(rows.every((r,i)=>r.actor===actor&&r.player==='111'&&(!i||r.order>rows[i-1].order)))
  assert.equal(api.readSkillState().workingSkill.value,'')
  frame(8,cat(u(1,2),u(8,2),str('partial'),u(1)))
  assert.equal(api.readSkillState().workingSkill,null)
  assert.equal(api.readSkillState().skillTemplate.value,'path')
  assert.equal(rows.length,5)
})
