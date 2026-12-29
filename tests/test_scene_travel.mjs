import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
import {createHash} from 'node:crypto'
import {installSceneTravel} from '../swg_test_studio/scene_travel.mjs'
import {install1596} from '../swg_test_studio/sync1596.mjs'
const root=pathToFileURL(resolve(process.argv[2])+'/')
const pins=JSON.parse(readFileSync(new URL('../disposable/swg_test_studio/parity_modules.json',import.meta.url)))
for(const name of ['world.js','world-messages.js','login.js']){
  assert.equal(createHash('sha256').update(readFileSync(new URL(name,root))).digest('hex'),pins['lib/'+name])
}
const {opcode}=await import(new URL('login.js',root))
const raw=readFileSync(new URL('world.js',root),'utf8')
const code=installSceneTravel(install1596(raw)).replaceAll("from './","from '"+root.href)
const {World}=await import('data:text/javascript;base64,'+Buffer.from(code).toString('base64'))
const num=(v,size=4)=>{const b=Buffer.alloc(size);b.writeUIntLE(v,0,size);return b}
const cat=(...v)=>Buffer.concat(v)
const msg=(name,...data)=>cat(num(data.length+1,2),num(opcode(name)),...data)
const id=n=>cat(num(n),num(0))
const first='terrain/first.trn',second='terrain/second.trn'
const start=(name,n=23)=>msg('CmdStartScene',num(0,1),id(n),num(name.length,2),Buffer.from(name),Buffer.alloc(16))
function fixture(){
  let peer,wire
  const world=new World({character:{id:'23'},token:Buffer.alloc(8)},()=>{},()=>{})
  const owner=new AbortController()
  const api=world.bindSceneTravel({initial:first,session:'session',galaxy:'cluster',signal:owner.signal,
    current:(w,p,id,s,g)=>w===world&&p===peer&&id==='23'&&s==='session'&&g==='cluster',
    authorize:()=>true,verified:(leg,r)=>leg.use===r})
  world.start({},class {constructor(_,callbacks){peer=this;wire=callbacks}send(){}close(){}})
  wire.open()
  wire.receive(msg('ClientPermissionsMessage',num(1,1)))
  const ready=()=>{wire.receive(msg('SceneEndBaselines',id(23)));wire.receive(msg('CmdSceneReady'));world.tick(performance.now()+1500)}
  wire.receive(start(first))
  ready()
  return {api,world,wire,ready,owner}
}
const leg={from:first,to:second,purpose:'outbound',use:'a'.repeat(64)}
const f=fixture()
try{
  const after=f.api.expect(leg)
  f.wire.receive(start(second))
  f.ready()
  assert.equal((await after(leg.use)).scene,second)
  const back=f.api.expect({from:second,to:first,purpose:'return',use:'b'.repeat(64)})
  const arrived=back('b'.repeat(64))
  let done=false
  arrived.then(()=>{done=true})
  f.wire.receive(start(first))
  f.wire.receive(msg('SceneEndBaselines',id(24)))
  f.wire.receive(msg('CmdSceneReady'))
  f.world.tick(performance.now()+100000)
  await Promise.resolve()
  assert.equal(done,false)
  f.ready()
  assert.equal((await arrived).scene,first)
  assert.throws(()=>f.wire.receive(start(second)))
}finally{f.world.close()}
for(const bad of [start(first),start(second,24)]){
  const x=fixture()
  try{x.api.expect(leg);assert.throws(()=>x.wire.receive(bad))}finally{x.world.close()}
}
const lost=fixture()
try{
  const pending=lost.api.expect(leg)(leg.use)
  lost.owner.abort()
  await assert.rejects(pending)
}finally{lost.world.close()}
console.log('World transition checks passed')
