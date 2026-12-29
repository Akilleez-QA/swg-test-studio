import {test} from 'node:test'
import assert from 'node:assert/strict'
import {starter1221,guild1221,gcw1222} from './host1222.mjs'
import {fixture as pairFixture} from '../dispatch1221-studio/pairFixture.mjs'
import {fixture,frame,binding} from '../host1220-studio/fixtures.mjs'
import {pair292} from '../W8/a1220/guild292.mjs'
import {extend292} from '../W8/a1221/guild1221.mjs'
import {award247} from '../W3/a1221/cursor.mjs'
import {spawnSync} from 'node:child_process'
test('scoped ordinary starters only',()=>{
  for(const [id,recipe,tester,role] of [['Controller-P11-292','guild292','W2','actor'],['Controller-P11-292','guild292','W2','partner'],['Controller-P11-247','gcw247pad248','W7','actor']]){
    const t={id,recipe,tester,role,profession:null,expires:1800000000}
    assert.equal(starter1221(t)[0],null)
    assert.throws(()=>starter1221({...t,tester:'W8'}))
    assert.throws(()=>starter1221({...t,profession:'other'}))
  }
})
test('W8 room and menu extension bound to both founders',()=>{
  const {args,subs,rows,views,frame,sent}=pairFixture()
  for(const o of [args.task,args.approval,...Object.values(args.tasks),...Object.values(args.events)]){
    o.id='Controller-P11-292';o.tester='W2'
  }
  args.roomSelf=r=>({game:'SWG',cluster:'QA',name:r})
  for(const r in views)views[r].character=r
  const g=guild1221(args,{pair292,extend292,Reader:class{}})
  rows.reverse().forEach(g.ready)
  g.begin()
  for(const r of ['actor','partner']){
    g.menu(r,'create',1)
    subs[r]({...frame(r),event:{type:'menu',id:r==='actor'?'101':'201',sequence:1,entries:[
      {item:1,parent:0,type:268,flags:3,label:'@guild:menu_create'}]}})
    g.dispatch(r,g.pending(r))
  }
  assert.equal(sent.length,4)
  assert.equal(g.snapshot().extensionHeld,false)
  assert.throws(()=>g.menu('actor','declare',2))
  g.close()
})
const point=i=>[0,0,1210-i*20/56]
const b={...binding,sign:1,recipe:'gcw247pad248',inventory:'105',path:Array.from({length:15},(_,i)=>point(i*4))}
function gcw(){
  let serial=0,cursor=0,seq=0,position=point(0)
  const rows=[[1,2,'5','0','0','0','5'],[2,3,'1','0','0','0','1']]
  const live=i=>({...frame(i),binding:b,cursor:++cursor,position,siteVerified:true,roleVerified:true,parent:'0',region:b.region})
  const scope=Object.fromEntries(['attempt','generation','build','authorization_sha','actor','region'].map(k=>[k,b[k]]))
  let next=1,frames=0,feedback=0
  const x=gcw1222({binding:b,approval:{...b,id:'Controller-P11-247',tester:'W7'},guard:()=>true,
    originalLandingWitness:()=>next===1,
    siteFrame:(i,a,z,stop)=>++frames<=57&&i===next&&stop===(frames===57),
    feedback:(i,stop)=>++feedback===frames&&i===next&&stop===(frames===57),
    observed:i=>i===next++&&(i<14||feedback===57),advance:i=>i===next,insideSettled:()=>true,outsideSettled:()=>true,
    padBoundary:(side,used)=>used===2&&next===(side?15:1),
    sleep:async()=>{},targetAbsent:()=>true,snapshot:()=>({serial:++serial,scope,complete:true,rows,used:rows.length}),
    beforeMovement:()=>live(3),verifyPhase:(kind,row)=>row,
    peer:{key:b.peer,actor:b.actor,epoch:1,stamp:2,nextCommand:()=>++seq},
    messages:{movement:(actor,n,stamp,q)=>q},emit:q=>{position=q.position;return true},
    readSelf:async()=>({...live(3),serial:cursor,speed:0,serverObserved:true,previousClosed:true,upright:true,onFoot:true,clear:true})},award247)
  for(const [i,phase] of ['combatant','pvp','declared','landing'].entries()){
    x.observe({...b,phase,level:90,rank:1,faction:'imperial',duty:i<2?'combatant':'declared',
      treePlusPadOnly:true,siteVerified:true,scriptVerified:true,presenceEligible:i>=2,
      serverObserved:true,parent:'0',placementCount:1,position,command:'pvp',observedSend:true},live(1))
  }
  const path=Array.from({length:57},(_,i)=>({position:point(i),parent:'0',passable:true,dry:true,clear:true,edgeClear:true,measured:true,region:b.region}))
  x.beforeOutside(live(1));x.selected(live(1));x.receive(live(2),fixture(1,0))
  return {live,x,path,rows}
}
test('W3 cursor across movement and pages, then bounded reader',async()=>{
  const {live,x,path,rows}=gcw()
  await x.cross(path)
  x.selected(live(3));x.receive(live(4),fixture(2,22))
  rows.push([3,2,'5','0','22','1','6'],[4,3,'1','0','22','1','2'])
  const r=x.result(live(5))
  assert(r.display.unchanged)
  const p=spawnSync('python3',['-B',new URL('../W3/a1220/score247.py',import.meta.url).pathname],{input:JSON.stringify(r.score)})
  assert.equal(p.status,0);assert.equal(JSON.parse(p.stdout).inside.FactionalPresence.observation.delta,2)
})
test('intervening credit makes crossing unavailable',async()=>{
  const {x,path,rows}=gcw()
  rows.push([3,1,'0','0','0','0','0'])
  await assert.rejects(x.cross(path))
})
