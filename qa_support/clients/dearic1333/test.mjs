import test from 'node:test'
import assert from 'node:assert/strict'
import {survey,source,target} from './survey.mjs'
import {observer} from './observer.mjs'
import {createHash} from 'node:crypto'
test('only home, Talus, home',()=>{
  for(const bad of [false,true]){
    let scene
    const o=observer('1',{EntityIndex:class{clear(){}get(){}},reader:{opcode:()=>-1},
      messages:{parseWorld:()=>({type:'scene',scene})}})
    for(const s of ['tatooine',bad?'corellia':'talus','tatooine']){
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
  const id={actor:'1',recipe:'dearic1194',attempt:'1'.repeat(32),nonce:'2'.repeat(32),generation:'3'.repeat(64),request_sha:'4'.repeat(64)}
  const v={...id,source,home,id:'Controller-P16-1194',tester:'W3',fresh:true,actors:1,kind:'ordinary',
    authorization:'a'.repeat(64),build:'b'.repeat(64),start:9000,end:609000,scenes:['tatooine','talus']}
  function xyz(n){const [x,z]=target(n);return [x,4,z]}
  const self={current:()=>actor??{actor:'1',peer},hazard:()=>null}
  const io={current:()=>true,quiet:()=>true,verified:()=>true,corrected:()=>false,delay:n=>{ms+=n},clock:()=>ms,
    receive(index){
      const back=index===107,scene=back?'tatooine':'talus',p=back?home:xyz(index)
      const action=back?'done':index===106?'return':[34,61,78,105].includes(index)?'stop':'walk'
      actor={actor:'1',peer,connected:true,epoch:back?3:2,scene:'terrain/'+scene+'.trn',parent:'0',exterior:true,
        ready:true,position:p,ordinary:true,combat:false,piloting:false,posture:0}
      const r={...id,status:'ready',observed_ms:++ms,index,scene,parent:'0',cell:'0',posture:0,local:p,world:p,
        world_xyz:p,x:p[0],y:p[1],z:p[2],home_xyz:home,action,next_xyz:index>=106?null:xyz(index+1),
        quiet:true,cleared:true,ground:true,obstruction:false,visibility:null}
      change(r,actor,io)
      prev=JSON.stringify(r)
      return {raw:prev,used}
    },
    move(t,q,yaw,speed){assert.deepEqual(q,xyz(++moves));assert.equal(speed,[35,62,79,106].includes(moves)?0:1.35)},
    arm(i,line){
      assert.equal(i,++arms)
      assert.equal(line,['A766',id.request_sha,id.nonce,createHash('sha256').update(prev).digest('hex'),i].join('|'))
      used=line
      return true
    }}
  return {v,self,io,count:()=>[moves,arms]}
}
test('106 exact movement frames then a separate return, no visual inference',async t=>{
  const {v,self,io,count}=fixture(t)
  for(const change of [{tester:'W7'},{scenes:['tatooine']},{end:609001}])
    assert.throws(()=>survey({...v,...change},self,io))
  const client=survey(v,self,io),r=await client.run()
  assert.equal(r.held,null)
  assert.equal(r.points.map(p=>p.point).join(''),'ADCBD')
  assert.equal(r.home,true)
  assert.equal(r.meetingArea,null)
  assert.deepEqual(count(),[106,107])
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
  ['early return',35,r=>r.action='return'],['missing D',106,r=>r.action='walk'],
  ['wrong home',107,r=>r.home_xyz=[0,0,0]],['unknown shape',0,r=>r.spare=true],
  ['hold',17,r=>r.status='hold'],['movement during stop',34,r=>r.next_xyz[0]++]
])test(name,async t=>{
  const {v,self,io,count}=fixture(t,r=>{if(r.index===index)edit(r)})
  const r=await survey(v,self,io).run()
  assert.equal(r.held.index,index)
  assert.equal(r.pedestrianOnly,false)
  assert.equal(count()[1],index)
})
