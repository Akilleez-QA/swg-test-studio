// In-memory peer, real checked World and packet parser. No network.
import test from 'node:test'
import assert from 'node:assert/strict'
import {pathToFileURL} from 'node:url'
import {readFileSync} from 'node:fs'
import {load} from '../fresh_create.mjs'
import {ordinaryWorldSource} from '../../swg_test_studio/ordinary_world.mjs'

const library=process.env.STUDIO_TEST_LIBRARY
const {World,opcode}=await load(library,{ordinaryWorld:true})
const original=pathToFileURL(library+'/lib/world.js')
const {World:Web}=await import(original)
const u=(n,size=4)=>{const b=Buffer.alloc(size);b.writeUIntLE(n,0,size);return b}
const packet=(name,...args)=>Buffer.concat([u(args.length+1,2),u(opcode(name)),...args])
const id=Buffer.alloc(8)
id.writeBigInt64LE(42n)
const scene=Buffer.from('terrain/example.trn')
const result=(seq,code,detail=2)=>packet('ObjControllerMessage',u(0),u(279),id,u(0),u(seq),u(0),u(code),u(detail))

function session(t,Client=World){
  let hooks
  const ends=[],sent=[]
  const world=new Client({character:{id:'42'},token:Buffer.from('synthetic')},()=>{},
    (...args)=>ends.push(args))
  t.after(()=>world.close())
  world.start({},class {
    constructor(_,handlers){hooks=handlers}
    send(p){sent.push(p)}
    close(){}
  })
  function receive(p){
    try{hooks.receive(p)}catch(e){hooks.fail(e)}
  }
  function ready(){
    hooks.open()
    receive(packet('ClientPermissionsMessage',Buffer.of(1,1,0,1,0)))
    receive(packet('CmdStartScene',Buffer.of(0),id,u(scene.length,2),scene,Buffer.alloc(16)))
    receive(packet('CmdSceneReady'))
    world.tick(performance.now()+50000)
    assert.equal(world.lifecycle().phase,'loading')
    receive(packet('SceneEndBaselines',id))
    world.tick(performance.now()+51000)
    assert.equal(world.lifecycle().phase,'ready')
    world.action({kind:'leave'})
    return sent.at(-1).readUInt32LE(26)
  }
  return {world,ends,hooks,receive,ready}
}

test('delayed startup and leaving require real events, independent of web World',async t=>{
  assert.throws(()=>ordinaryWorldSource(readFileSync(original,'utf8')+' '))
  const web=session(t,Web)
  web.world.tick(performance.now()+46000)
  assert.equal(web.ends[0][0],'sceneTimeout')
  const {world,ends,ready,receive}=session(t)
  world.tick(performance.now()+46000)
  assert.equal(world.lifecycle().closed,false)
  const seq=ready()
  receive(result(seq-1,2))
  receive(result(seq,0))
  world.tick(performance.now()+1000000)
  assert.equal(ends.length,0)
  assert.equal(world.lifecycle().sitResult.result,2)
  assert.equal(world.lifecycle().logout,'pending')
  receive(packet('LogoutMessage'))
  await Promise.resolve()
  assert.equal(ends.length,1)
  assert.equal(ends[0][0],'loggedOut')
  assert.equal(ends[0][1].logout,'confirmed')
})

test('preserves rejection, denial, cancellation and transport causes',t=>{
  const refused=session(t)
  const seq=refused.ready()
  refused.receive(result(seq+1,3))
  assert.equal(refused.world.lifecycle().logout,'pending')
  refused.receive(result(seq,3))
  assert.equal(refused.world.lifecycle().logout,'refused')
  refused.world.close()
  assert.equal(refused.ends[0][0],'cancelled')
  assert.equal(refused.ends[0][1].logoutResult.result,3)
  const lost=session(t)
  lost.ready()
  lost.hooks.fail({code:'gameOffline'})
  assert.equal(lost.ends[0][0],'gameOffline')
  assert.equal(lost.ends[0][1].logout,'pending')
  const denied=session(t)
  denied.hooks.open()
  denied.receive(packet('ClientPermissionsMessage',Buffer.of(0,1,0,1,0)))
  assert.equal(denied.ends[0][0],'denied')
  const rejected=session(t)
  rejected.receive(packet('ErrorMessage'))
  assert.equal(rejected.ends[0][0],'gameRejected')
})

function notice(key,flag=0){
  const text=s=>Buffer.concat([u(s.length,2),Buffer.from(s)])
  const body=Buffer.concat([Buffer.of(1),u(0xffffffff),text('logout'),u(0),text(key),
    Buffer.alloc(3*(8+8+4)+4+4+1)])
  const padding=body.length%2
  return packet('ChatSystemMessage',Buffer.of(flag),u(0),
    Buffer.concat([u(1+Math.ceil(body.length/2)),u(padding,2),body,Buffer.alloc(padding)]))
}

test('owner posture, sit denial and a personal abort survive a successful queue reply',async t=>{
  const {world,receive,ready,hooks,ends}=session(t)
  const seq=ready()
  const posture=(actor,n)=>packet('DeltasMessage',actor,Buffer.from('OERC'),Buffer.of(3),
    u(5),u(1,2),u(13,2),Buffer.of(n))
  receive(posture(Buffer.alloc(8),14))
  assert.equal(world.lifecycle().posture,null)
  receive(posture(id,13))
  receive(result(seq-1,1,20))
  assert.deepEqual(world.lifecycle().sitRefusal,{result:1,detail:20,locomotion:'dead'})
  assert.deepEqual(world.lifecycle().posture,{code:13,name:'incapacitated'})
  receive(posture(id,14))
  receive(result(seq,0))
  receive(notice('aborted',1))
  receive(notice('aborted').subarray(0,-1))
  receive(notice('must_be_sitting'))
  assert.equal(world.lifecycle().mustBeSitting,true)
  assert.equal(world.lifecycle().logout,'pending')
  receive(notice('aborted'))
  assert.equal(world.lifecycle().logout,'refused')
  assert.equal(ends.length,0)
  const {LoginChannel,OP}=await import(pathToFileURL(library+'/lib/udp.js')+'?studio-ordinary-world')
  assert.throws(()=>new LoginChannel().process(Buffer.of(0,OP.terminate)),error=>{
    hooks.fail(error)
    return error.code==='closed'
  })
  const [reason,state]=ends[0]
  assert.equal(reason,'closed')
  assert.equal(state.transportReason,'terminate')
  assert.equal(state.posture.name,'dead')
  assert.equal(state.logoutResult.result,0)
  assert.equal(state.logoutAborted,true)
  assert.equal(state.logout,'refused')
})

test('ordinary self listbox requires an offered row and current confirmation token',async()=>{
  const {Dialogues}=await import(pathToFileURL(library+'/lib/dialogues.js'))
  const sent=[],windows=[]
  const d=new Dialogues({id:'42'},{strings:{text:t=>t}},null,
    e=>windows.push(e),p=>sent.push(p),()=>1)
  const sub=type=>({code:5,narrow:[type===4?'list.lstlist':'',String.fromCharCode(type),
    'return','list.lstlist','selectedrow',...(type===9?['bg.caption.lbltitle','Text']:[])],wide:[]})
  d.receive({type:'page',object:'42',page:1,template:'Script.listbox',commands:[
    {code:3,narrow:['bg.caption.lbltitle','Text'],wide:['Choose location']},
    sub(4),sub(9),{code:4,narrow:['list.datalist','name'],wide:['0']},
    {code:3,narrow:['list.datalist.0','Text'],wide:['Offered location']}]})
  const first=windows.at(-1)
  assert.deepEqual(first.rows,['Offered location'])
  assert.equal(sent.length,0)
  const change={kind:'pageEvent',token:first.token,event:first.change,row:0}
  assert.throws(()=>d.action({...change,row:1}))
  d.action(change)
  assert.throws(()=>d.action(change))
  const current=windows.at(-1)
  d.action({...change,token:current.token,event:current.buttons.find(b=>b.role==='ok').event})
  assert.equal(sent.length,2)
})

test('sit detail uses locomotion numbering and distinguishes absent from zero',t=>{
  for(const [detail,name] of [[null,null],[0,'standing'],[1,'sneaking'],[2,'walking'],[3,'running']]){
    const {world,ready,receive}=session(t)
    const reply=result(ready()-1,1,detail??0)
    receive(detail===null?reply.subarray(0,-4):reply)
    assert.deepEqual(world.lifecycle().sitRefusal,{result:1,detail,locomotion:name})
    assert.equal(world.lifecycle().posture,null)
  }
})
