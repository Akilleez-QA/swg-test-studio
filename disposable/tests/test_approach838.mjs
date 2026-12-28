// Synthetic setup/readback and an inert sink for the stock movement codec.
import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
import {pathToFileURL} from 'node:url'
import test from 'node:test'
import {action825} from '../action825.mjs'
import {approach838} from '../approach838.mjs'

if(!process.env.STUDIO_TEST_LIBRARY) test('Needs pinned library',{skip:true},()=>{})
else {
const base=pathToFileURL(process.env.STUDIO_TEST_LIBRARY+'/lib/')
const messages=await import(new URL('world-messages.js',base))
const {opcode}=await import(new URL('login.js',base))
const actor='71',sha=value=>createHash('sha256').update(value,'ascii').digest('hex')
function fixture(route='Imperial',opts={}){
  const imp=route==='Imperial',z=imp?-6940:-6930
  const world=[-282+(opts.offset||0),5,z],approach=[]
  function segment(to){
    const start=approach.at(-1)??world
    const n=Math.ceil(Math.hypot(to[0]-start[0],to[2]-start[2])/1.5)
    for(let i=1;i<=n;i++)approach.push(to.map((x,j)=>start[j]+(x-start[j])*i/n))
  }
  segment([imp?-288:-276,5.5,z])
  const split=approach.length
  segment([-301.11,5.25,-6940.35])
  const session={actor,recipe:'cache68'+route.toLowerCase(),generation:'c'.repeat(64),
    attempt:'5'.repeat(32),nonce:'a'.repeat(32),request_sha:'d'.repeat(64)}
  const setup={...session,kind:'entry',previous:null,receipt:'e'.repeat(64),observed_ms:1700000000000,
    scene:'tatooine',parent:'0',local:world,world,posture:0,clear:true,floor:true,
    approach,arrival_count:split}
  const current={actor,connected:true,scene:'terrain/tatooine.trn',epoch:1,ordinary:true,
    combat:false,piloting:false,posture:0,parent:'0',exterior:true,ready:true,position:world,peer:{}}
  const observer={current:()=>current,hazard:()=>null}
  const packets=[],calls=[]
  let ms=10,seq=30,revision=3,rank=opts.opening?0:1,runner,delay=0
  const peer={actor,get stamp(){return ms},nextCommand(){return ++seq},
    send(p){packets.push(p);return opts.enqueue?.(p,runner)}}
  const live={id:actor,life:8,present:true,ready:true,parent:'0',position:world}
  const action=action825({actor,route,index:new Map([[actor,live]]),
    journal464:()=>({read:()=>({revision}),
      quest:key=>({completed:key===(imp?0xd0151a4d:0xeeb03749),present:false})}),
    draci829({journal464}){
      journal464({actor,scope:'P09-68'})
      return {read:()=>({state:'observing'}),cache:()=>({status:'current',route,revision,
        present:true,active:true,completed:false,active_mask:1<<rank,done_mask:(1<<rank)-1,
        played_seconds:20}),receive(){},stop(){}}
    }})
  function advance(){
    rank++;revision++
    const event={type:'details',id:'92'}
    action.receive(null,event);runner.receive(event)
  }
  const targets=[...approach.slice(0,split),approach[split-1],...approach.slice(split),approach.at(-1)]
  async function self(q){
    const {index}=q
    calls.push(q)
    const point=targets[index-1]
    const r={...session,status:'ready',index,observed_ms:setup.observed_ms+ms,
      read_sha:sha(['A766',setup.request_sha,setup.nonce,setup.receipt,index].join('|')),
      scene:'tatooine',parent:'0',world:[...point],local:[...point],yaw:270,posture:0}
    if(index===split&&!opts.late)advance()
    opts.reply?.(r,runner,current)
    return r
  }
  async function sleep(n){
    ms+=n
    if(rank===0&&!opts.noStart)advance()
    if(opts.late&&calls.length===split+1&&++delay===opts.late)advance()
  }
  const input={actor,route,peer,setup,observer,messages,action,self,sleep,guard:()=>true}
  opts.edit?.(input)
  runner=approach838(input)
  return {runner,split,targets,packets,calls,action,setup,input}
}
for(const route of ['Imperial','Rebel']){
  test(route+' uses only the measured samples and waits for the journal transition',async()=>{
    const f=fixture(route,{opening:true,late:4,offset:route==='Imperial'?.15:0})
    const {runner,setup,split,targets,packets,calls}=f
    assert.equal(split,route==='Imperial'?5:4)
    assert.deepEqual(await runner.run(),{issue:null,steps:targets.length-2,
      reads:targets.length,sent:targets.length,arrival:true,complete:true})
    assert.equal(packets.length,targets.length)
    assert.deepEqual(runner.facts().world,targets.at(-1))
    assert.equal(f.action.read().stage,'draci')
    assert.deepEqual(f.action.read().sent,[])
    assert.deepEqual(f.action.read().transitions,['approach','arrived'])
    assert.equal(calls.length,targets.length)
    for(const [i,p] of packets.entries()){
      const u=n=>p.readUInt32LE(n),float=n=>p.readFloatLE(n)
      assert.equal(p.length,71)
      assert.equal(u(2),opcode('ObjControllerMessage'))
      assert.equal(u(6),0x23)
      assert.equal(u(10),113)
      assert.equal(p.readBigInt64LE(14),BigInt(actor))
      assert.equal(u(30),31+i)
      assert.deepEqual(calls[i],{index:i+1,sequence:u(30)})
      assert.deepEqual([float(50),float(54),float(58)],targets[i].map(Math.fround))
      const speed=float(62)
      if(i===split||i===targets.length-1){assert.equal(speed,0);continue}
      const from=i?targets[i-1]:setup.world
      const [x,y,z]=targets[i].map((v,k)=>v-from[k])
      assert.ok(speed>0&&speed<=1.350001)
      assert.ok(u(26)-(i?packets[i-1].readUInt32LE(26):0)>=Math.ceil(1000*Math.hypot(x,y,z)/1.35))
      assert.ok(Math.abs(2*Math.atan2(float(38),float(46))-Math.atan2(x,z))<.000001)
    }
    await assert.rejects(runner.run(),/spent/)
    assert.equal(packets.length,targets.length)
  })
}
test('never walks before live task 1 or past the checkpoint without task 2',async()=>{
  const first=fixture('Rebel',{opening:true,noStart:true})
  assert.equal((await first.runner.run()).issue,'task-1')
  assert.equal(first.packets.length,0)
  const late=fixture('Rebel',{late:200})
  assert.equal((await late.runner.run()).issue,'task-2')
  assert.equal(late.packets.length,late.split+1)
  assert.equal(late.packets.at(-1).readFloatLE(62),0)
  assert.throws(()=>late.runner.facts())
})
test('stale, mismatched or incomplete replies never establish a step',async()=>{
  for(const change of [{attempt:'2'.repeat(32)},{recipe:'cache68rebel'},{index:2},{actor:'72'},
    {nonce:'f'.repeat(32)},{generation:'a'.repeat(64)},{status:'hold'},{read_sha:'a'.repeat(64)},
    {observed_ms:1700000000000},{parent:'43'},{posture:8},{world:[-282,5,-6940]},
    {local:null},{yaw:NaN}]){
    const f=fixture('Imperial',{reply:r=>Object.assign(r,change)})
    const record=await f.runner.run()
    assert.ok(record.issue)
    assert.equal(record.steps,0)
    assert.equal(f.packets.length,1)
    assert.equal(record.complete,false)
  }
})
test('lost control, correction, retired self or changed parent stops immediately',async()=>{
  for(const e of [{type:'scene'},{type:'logout'},{type:'object',id:actor,present:false},
    {type:'transform',id:actor},{type:'parent',id:actor,parent:'14'},
    {type:'motion',id:actor,parent:'0',position:[-282,5,-6940]}]){
    const f=fixture('Rebel',{reply(r,runner){runner.receive(e)}})
    assert.ok((await f.runner.run()).issue)
    assert.equal(f.packets.length,1)
  }
  for(const v of [{combat:true},{combat:null},{ordinary:false},{piloting:true},{posture:8},
    {peer:{}},{epoch:2},{ready:false},{connected:false},{exterior:false}]){
    const f=fixture('Rebel',{reply(r,_,o){Object.assign(o,v)}})
    assert.ok((await f.runner.run()).issue)
    assert.equal(f.packets.length,1)
  }
})
test('unconfirmed sends never become arrival or a second read',async()=>{
  const f=fixture('Imperial',{enqueue:()=>false})
  assert.equal((await f.runner.run()).issue,'send')
  assert.equal(f.calls.length,0)
  const stale=fixture('Rebel',{reply:r=>{r.observed_ms=1700000000500}})
  const result=await stale.runner.run()
  assert.equal(result.issue,'feedback')
  assert.equal(result.steps,1)
  assert.equal(result.reads,1)
  assert.equal(result.sent,2)
})
test('preflight refuses unmeasured ground, altered arrival point, unsupported receipt and missing authority',async()=>{
  for(const edit of [p=>p.arrival_count++,p=>p.approach[1][1]=0,p=>p.approach[1][1]=99,
    p=>p.approach[2][0]-=1,p=>p.clear=false,p=>p.parent='12',p=>p.receipt='']){
    assert.throws(()=>fixture('Imperial',{edit:({setup})=>edit(setup)}))
  }
  const f=fixture('Rebel',{edit:o=>o.guard=()=>false})
  assert.equal((await f.runner.run()).issue,'control')
  assert.equal(f.packets.length,0)
})
}
