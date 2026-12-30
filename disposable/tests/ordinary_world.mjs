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
const result=(seq,code)=>packet('ObjControllerMessage',u(0),u(279),id,u(0),u(seq),u(0),u(code),u(2))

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
