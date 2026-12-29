import test from 'node:test'
import assert from 'node:assert/strict'
import {survey,source,target} from './survey1438.mjs'
import {observer} from './observer1438.mjs'
import {createHash} from 'node:crypto'
test('only home, Endor, home',()=>{
  for(const bad of [false,true]){
    let scene
    const o=observer('1',{EntityIndex:class{clear(){}get(){}},reader:{opcode:()=>-1},
      messages:{parseWorld:()=>({type:'scene',scene})}})
    for(const s of ['tatooine',bad?'corellia':'endor','tatooine']){
      scene='terrain/'+s+'.trn'
      o.receive(Buffer.alloc(6))
    }
    assert.equal(o.hazard(),bad?'self-scene':null)
    if(!bad)assert.equal(o.current().epoch,3)
  }
})
function fixture(t,change=()=>{}){
  let ms=10000,used,actor,prev,moves=0,arms=0
  t.mock.method(performance,'now',()=>ms)
  t.mock.method(Date,'now',()=>ms)
  const peer={},home=[100,6,200]
  const id={actor:'1',recipe:'endor1202',attempt:'1'.repeat(32),nonce:'2'.repeat(32),generation:'3'.repeat(64),request_sha:'4'.repeat(64)}
  const v={...id,source,home,id:'Controller-P16-1202',tester:'W8',fresh:true,actors:1,kind:'ordinary',
    authorization:'a'.repeat(64),build:'b'.repeat(64),start:9000,end:609000,scenes:['tatooine','endor']}
  function xyz(n){const [x,z]=target(n);return [x,4,z]}
  const self={current:()=>actor??{actor:'1',peer},hazard:()=>null}
  const io={current:()=>true,quiet:()=>true,verified:()=>true,corrected:()=>false,delay:n=>{ms+=n},clock:()=>ms,
    receive(index){
      const back=index===50,scene=back?'tatooine':'endor',p=back?home:xyz(index)
      const action=back?'done':index===49?'return':[36,48].includes(index)?'stop':'walk'
      actor={actor:'1',peer,connected:true,epoch:back?3:2,scene:'terrain/'+scene+'.trn',parent:'0',exterior:true,
        ready:true,position:p,ordinary:true,combat:false,piloting:false,posture:0}
      const r={...id,status:'ready',observed_ms:++ms,index,scene,parent:'0',cell:'0',posture:0,local:p,world:p,
        world_xyz:p,x:p[0],y:p[1],z:p[2],home_xyz:home,action,next_xyz:index>=49?null:xyz(index+1),
        quiet:true,cleared:true,ground:true,obstruction:false,visibility:null}
      if(!back)r.city=true
      if(index===37)Object.assign(r,{body:.6,back_sight:true})
      if(index===49)Object.assign(r,{
        controller:{source:-940748906,xyz:[-977,73,1554],circle:true,exterior:true,city:true},
        port:{source:6705352,xyz:[-977.59,73,1554.06],circle:true,exterior:true,city:true}})
      change(r,actor,io)
      prev=JSON.stringify(r)
      return {raw:prev,used}
    },
    move(t,q,yaw,speed){
      if(moves===36)assert.equal(yaw,-Math.PI/2)
      if(moves===48)assert.ok(yaw>Math.PI/2&&yaw<Math.PI)
      assert.deepEqual(q,xyz(++moves));assert.equal(speed,[37,49].includes(moves)?0:1.35)},
    arm(i,line){
      assert.equal(i,++arms)
      assert.equal(line,['A766',id.request_sha,id.nonce,createHash('sha256').update(prev).digest('hex'),i].join('|'))
      used=line
      return true
    }}
  return {v,self,io,count:()=>[moves,arms]}
}
test('49 exact movement frames then a separate return, no visual inference',async t=>{
  const {v,self,io,count}=fixture(t)
  for(const change of [{tester:'W7'},{scenes:['tatooine']},{end:609001}])
    assert.throws(()=>survey({...v,...change},self,io))
  const client=survey(v,self,io),r=await client.run()
  assert.equal(r.held,null)
  assert.equal(r.points.map(p=>p.point).join(''),'ADO')
  assert.deepEqual(r.points.map(({xyz:[x,y,z]})=>[x,z]),[[-1108,1624],[-1060,1624],[-1052,1612]])
  assert.equal(r.home,true)
  assert.equal(r.room,null)
  assert.deepEqual(count(),[49,50])
  await assert.rejects(client.run(),/spent/)
})
for(const [label,change] of Object.entries({
  quiet:r=>r.quiet=false,ground:r=>r.next_xyz[1]=null,actor:r=>r.actor='2',order:r=>r.index++,
  blocked:r=>r.obstruction=true,skip:r=>r.next_xyz[0]++,peer:(r,a)=>a.peer={},drift:r=>r.x++,
  stale:r=>r.observed_ms=10000,interrupted:(r,a,io)=>io.move=()=>{throw Error('private')},
  wrongScene:r=>r.scene='tatooine',unsafe:(r,a)=>a.combat=true,correction:(r,a,io)=>io.corrected=()=>true
}))test(label,async t=>{
  const {v,self,io,count}=fixture(t,(...args)=>{if(args[0].index===8)change(...args)})
  const r=await survey(v,self,io).run()
  assert.equal(r.held.index,8)
  assert.equal(r.home,false)
  assert.equal(count()[1],8)
  assert.ok(!JSON.stringify(r).includes('private'))
})
for(const [name,index,edit] of [
  ['anchor mismatch',49,r=>r.controller.source=6705352],['unverified city',17,r=>r.city=false],
  ['bad body',37,r=>r.body=0],['unmeasured sight',37,r=>r.back_sight=null],
  ['early return',35,r=>r.action='return'],['missing O',49,r=>r.action='walk'],
  ['wrong home',50,r=>r.home_xyz=[0,0,0]],['unknown shape',0,r=>r.spare=true],
  ['hold',17,r=>r.status='hold'],['movement during stop',36,r=>r.next_xyz[0]++]
])test(name,async t=>{
  const {v,self,io,count}=fixture(t,r=>{if(r.index===index)edit(r)})
  const r=await survey(v,self,io).run()
  assert.equal(r.held.index,index)
  assert.equal(r.pedestrianOnly,false)
  assert.equal(count()[1],index)
})

test('missing landmark retained as null, ordinary return still required',async t=>{
  const {v,self,io,count}=fixture(t,r=>{if(r.index===49)r.controller=null})
  const r=await survey(v,self,io).run()
  assert.equal(r.controller,null)
  assert.equal(r.placementApproved,false)
  assert.equal(r.home,true)
  assert.deepEqual(count(),[49,50])
})
import {pending766} from './fresh_input.mjs'
import release from './release1198.mjs'
import {readFileSync} from 'node:fs'
test('fresh W8 only, one peer and initial signal, no other scene',()=>{
  const source=readFileSync(new URL('./fresh_input.mjs',import.meta.url),'utf8')
  const id={id:'Controller-P16-1202',tester:'W8',slot:'qa04',attempt:'1'.repeat(32),
    scope:'a'.repeat(64),generation:'b'.repeat(64),digest:'c'.repeat(64),actor_binding:'d'.repeat(64)}
  const t={...id,mode:'endor1202',scope766:'C766AUTO',kind:'ordinary',plan_kind:'protocol',
    scene:'tatooine',expires:Math.floor(Date.now()/1000)+90,profile:'e'.repeat(64),
    setup:source.match(/task.setup==='([0-9a-f]{64})'/)[1],
    build:source.match(/task.build==='([0-9a-f]{64})'/)[1],player_utility:release.player_utility}
  const event={...id,control:'enter-world',source:'tester',processed:Date.now(),event:'keypress'}
  assert.throws(()=>pending766({...t,tester:'W3'},{...event,tester:'W3'}))
  const enter=pending766(t,event),world={},peer={},sent=[]
  try{
    enter(world)
    const scene=(name,p=peer)=>enter.connect(world,'terrain/'+name+'.trn',v=>sent.push(v),p)
    scene('tatooine')
    assert.throws(()=>scene('talus'))
    assert.throws(()=>scene('endor',{}))
    scene('endor')
    scene('tatooine')
    assert.throws(()=>scene('endor'))
    assert.equal(sent.length,1)
    assert.throws(()=>pending766(t,event))
  }finally{enter.close()}
})
test('matching ordinary starter only',()=>{
  const code=readFileSync(new URL('./fresh_create.mjs',import.meta.url),'utf8')
  const ordinary=[]
  const starter=Function('need','ordinary',code.slice(code.indexOf('function starter(ticket)'),code.indexOf('// ClientCentralMessages'))+';return starter')(assert.ok,ordinary)
  const t={id:'Controller-P16-1202',tester:'W8',recipe:'endor1202',profession:null,expires:1}
  assert.equal(starter(t),ordinary)
  for(const edit of [{tester:'W3'},{recipe:'dearic1194'},{profession:'medic_1a'},{role:'actor'}])
    assert.throws(()=>starter({...t,...edit}))
})
