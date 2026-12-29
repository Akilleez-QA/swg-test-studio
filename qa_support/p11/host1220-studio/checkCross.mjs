import {fixture,frame,binding} from './fixtures.mjs'
import {crossing} from './crossing.mjs'
import assert from 'node:assert/strict'
import {test} from 'node:test'
import {spawnSync} from 'node:child_process'
const point=i=>[0,0,1210-i*20/56]
Object.assign(binding,{sign:1,recipe:'gcw247pad248',path:Array.from({length:15},(_,i)=>point(i*4))})
const setup=(patch={})=>{
  let position=point(0),serial=0,sends=0
  const base=i=>({...frame(i),siteVerified:true,roleVerified:true,parent:'0',region:binding.region})
  const x=crossing({binding,guard:()=>true,sleep:async()=>{},
    move:async(q,speed)=>{assert(speed>=0&&speed<=1.35);sends++;position=q.position;return true},
    readSelf:async()=>({...base(3),position,speed:0,serverObserved:true,clear:true,onFoot:true,upright:true,serial:++serial,...patch})})
  const samples=Array.from({length:57},(_,i)=>({position:point(i),parent:'0',region:binding.region,
    edgeClear:true,passable:true,dry:true,measured:true,clear:true}))
  x.selected(base(1));x.receive(base(2),fixture(7,0))
  return {x,base,samples,sends:()=>sends}
}
test('one paced crossing through W3 score reader, preserve incomplete and stock facts',async()=>{
  const {x,samples,sends,base}=setup()
  await x.cross(samples)
  assert.equal(sends(),57)
  x.selected(base(3));x.receive(base(4),fixture(8,22))
  assert.deepEqual(x.display().percent,[0,22])
  for(const mode of ['qa','stock']){
    const rec=(i,src)=>[i,mode==='qa'?`QA247 imperial test ${src} 101 1 0 ${i>50?22:0} ${i>50?1:0} ${i>50?2:1}`:
     `GcwScore: imperial test 1 (from ${src} - 101)`]
    const win=i=>({first:i,last:i+1,complete:true,records:[rec(i,'grantGcwPointsToRegion'),rec(i+1,'FactionalPresence')]})
    const input={binding,mode,outside:win(49),inside:win(51)}
    input.inside.records.shift()
    const run=spawnSync('python3',['-B',new URL('../W3/a1220/score247.py',import.meta.url).pathname],{input:JSON.stringify(x.scoreInput(input))})
    assert.equal(run.status,0)
    const v=JSON.parse(run.stdout)
    assert.equal(v.inside.FactionalPresence.observation.delta,mode==='qa'?2:null)
    assert.equal(v.inside.grantGcwPointsToRegion.observation,null)
    assert.throws(()=>x.scoreInput({...input,inside:win(50)}))
  }
  await assert.rejects(x.cross(samples))
})
test('no sends on stale position, unknown ground, award drift or obstruction',async()=>{
  for(const patch of [{position:[0,0,0]},{serverObserved:false},{awardCursor:51},{otherEligible:1},{parent:'9'},{}]){
    const {x,samples,sends}=setup(patch)
    if(!Object.keys(patch).length)samples[43].edgeClear=false
    await assert.rejects(x.cross(samples));assert.equal(sends(),0)
  }
})
import {bind247} from './duty.mjs'
test('single confirmed duty change and actual landing or no route',()=>{
  const trial=(at,change)=>{
    const d=bind247({binding,guard:()=>true})
    const answers=['combatant','pvp','declared','landing'].map((type,i)=>d.observe({type,binding,current:true,ordinary:true,
      cursor:i,level:90,rank:1,faction:'imperial',pad:binding.pad,treePlusPadOnly:true,scriptVerified:true,siteVerified:true,
      duty:i<2?'combatant':'declared',observedSend:true,command:'pvp',presenceEligible:true,serverObserved:true,parent:'0',
      placementCount:1,position:point(0),...(i===at?change:{})}))
    assert.equal(answers[0],undefined)
    assert.equal(typeof answers[3].cross,'function')
  }
  trial()
  for(const [i,v] of [[0,{rank:2}],[1,{observedSend:false}],[2,{duty:'combatant'}],[3,{position:point(56)}],
    [3,{placementCount:2}],[2,{presenceEligible:null}]])assert.throws(()=>trial(i,v))
})
import {bindMeasured247} from './duty.mjs'
test('movement encoder uses bound actor and exterior parent, stops on repeated command counter',async()=>{
  const {samples,base}=setup()
  let sent=0,serial=0,position=point(0)
  const host=bindMeasured247({binding,guard:()=>true,sleep:async()=>{},
    peer:{key:binding.peer,actor:binding.actor,epoch:1,stamp:27,nextCommand:()=>3},
    messages:{movement:(...args)=>args},
    emit:([actor,n,stamp,p,speed])=>{
      assert.deepEqual([actor,n,stamp,p.parent],[binding.actor,3,27,'0'])
      assert(speed>0&&speed<=1.35);position=p.position;sent++;return true
    },
    readSelf:async()=>({...base(3),position,speed:0,serverObserved:true,clear:true,onFoot:true,upright:true,serial:++serial})})
  let x
  for(const [i,type] of ['combatant','pvp','declared','landing'].entries())
    x=host.observe({type,binding,current:true,ordinary:true,cursor:i,level:90,rank:1,faction:'imperial',pad:binding.pad,
      treePlusPadOnly:true,scriptVerified:true,siteVerified:true,duty:i<2?'combatant':'declared',observedSend:true,command:'pvp',
      presenceEligible:true,serverObserved:true,parent:'0',placementCount:1,position})
  x.selected(base(1));x.receive(base(2),fixture(7,0))
  await assert.rejects(x.cross(samples),/motion-clock/)
  assert.equal(sent,1)
})
