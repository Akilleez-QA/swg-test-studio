// In-memory events and the pinned passive parsers only.
import test from 'node:test'
import assert from 'node:assert/strict'
import {pathToFileURL} from 'node:url'
import {market769} from '../market769.mjs'
const lib=pathToFileURL(process.env.STUDIO_TEST_LIBRARY+'/lib/')
const {opcode}=await import(new URL('login.js',lib))
const {parseWorld}=await import(new URL('world-messages.js',lib))
const {EntityIndex}=await import(new URL('entities.js',lib))
const actor='81234000000000555',one='81234000000000556',two='81234000000000557'
const stand=[-6142,23.7,1862],scene='terrain/tatooine.trn'
const jawa='object/mobile/shared_jawa_male.iff',ep3='object/mobile/ep3/shared_ep3_avatar_jawa.iff'
const emitFields=(key,customName='')=>({nameRef:{table:'mob/creature_names',key},customName})
function survey(){
  let t=100
  const obs=market769({actor,reader:{opcode},EntityIndex,now:()=>t})
  const feed=e=>obs.receive(null,e)
  const tick=(delta=100)=>{t+=delta}
  function add(id,template,position,fields={}){
    feed({type:'object',id,template,present:true,position})
    feed({type:'details',id,fields})
    feed({type:'baselines',id})
  }
  const west=()=>add('-10001',opcode('object/mobile/shared_3po_protocol_droid_silver.iff'),[-6158,23.58,1836])
  const east=()=>add('-10002','object/tangible/quest/shared_jawa_droid_r4_powerdown.iff',[-6142.56,23.6,1887.87])
  const produce=()=>add('-10003','object/tangible/furniture/tatooine/shared_frn_tato_fruit_stand_small_style_01.iff',[-6177.46,23.6,1846.1])
  const landmark=()=>{west();east();produce()}
  function motion(id,x,n){
    tick()
    const raw=Buffer.alloc(26)
    raw.writeUInt16LE(5);raw.writeUInt32LE(opcode('UpdateTransformMessage'),2)
    raw.writeBigInt64LE(BigInt(id),6)
    ;[x,23.5,1854].forEach((v,i)=>raw.writeInt16LE(4*v,14+2*i))
    raw.writeUInt32LE(n,20);raw.writeInt8(8,24)
    obs.receive(raw,parseWorld(raw,{id:actor}))
  }
  const drop=id=>feed({type:'object',id,present:false})
  const begin=()=>{tick();assert.equal(obs.begin('court',stand),true)}
  const end=()=>{tick();return obs.end()}
  feed({type:'scene',scene})
  add(actor,'self',stand,{posture:0})
  return {obs,add,feed,tick,west,east,produce,landmark,begin,end,motion,drop}
}
test('one full current interval excludes fixed quest, trader, Nolar and named actors without exposing subjects',()=>{
  const f=survey()
  f.landmark()
  f.add(one,jawa,[-6144.2,23.6,1872.19],emitFields('tatooine_icon_jawa'))
  f.add(two,opcode(jawa),[-6204.75,23.6,1847.03],emitFields('junk_jawa'))
  f.add('45101',jawa,stand,emitFields('jawa','Nolar Fe`li (a Jawa Trader)'))
  f.add('45102',jawa,stand,emitFields('jawa','MARKET_PRIVATE'))
  f.add('45103','unrelated',stand,{customName:'PRIVATE_UNRELATED'})
  f.begin()
  assert.equal(f.obs.report().measured,false)
  assert.equal(f.obs.begin('court',stand),false)
  f.tick(10000)
  const r=f.end()
  assert.equal(r.issue,null);assert.equal(r.measured,true)
  assert.equal(r.ambient_groups_observed,0)
  assert.deepEqual(r.tracks.map(t=>t.role),['quest','trader','nolar','named'])
  assert.equal(r.interval_ms,10100);assert.equal(r.coverage.simultaneous_ms,10100)
  assert.equal(r.coverage.witnesses.length,3)
  assert.doesNotMatch(JSON.stringify(r),/812340|4510|PRIVATE|Nolar|junk_jawa|mob\/|object\//)
  r.tracks[0].points[0].xyz[0]=0
  assert.equal(f.obs.report().tracks[0].points[0].xyz[0],-6144.2)
})
test('actual motion wire, sequence wrapping and visibility peaks across seam with one alias per ID',()=>{
  const f=survey();f.landmark();f.begin()
  f.add(one,opcode(jawa),stand,emitFields('jawa'))
  f.motion(one,-6145,0xfffffffe)
  f.motion(one,-6130,0xfffffffe);f.motion(one,-6129,0xfffffffd)
  f.motion(one,-6144,0xffffffff);f.motion(one,-6143.75,0)
  f.add(two,jawa,[-6177.4,23,1846],emitFields('jawa_healer'));f.tick()
  f.drop(one);f.drop(two)
  const r=f.end()
  assert.equal(r.measured,true);assert.equal(r.ambient_groups_observed,null)
  assert.deepEqual(r.seen.west,['j1','j2']);assert.deepEqual(r.seen.east,['j1'])
  assert.deepEqual(r.seen.seam,['j1']);assert.equal(r.counts.west.simultaneous,1)
  assert.deepEqual(r.counts.all,{distinct:2,simultaneous:2})
  assert.deepEqual(r.seen.produce_stalls,['j2'])
  assert.equal(r.tracks[0].crossing_observed,true)
  assert.deepEqual(r.tracks[0].points.map(p=>p.sequence),[null,0xfffffffe,0xffffffff,0])
  assert.equal(r.tracks[0].points.at(-1).speed,8)
  assert.equal(r.tracks[1].walking_observed,false)
})
test('correction, turn, containment, hide and reappearance never establish a crossing',()=>{
  const f=survey();f.landmark();f.begin()
  f.add(one,jawa,stand,emitFields('jawa'))
  f.motion(one,-6145,1);f.motion(one,-6145,2)
  f.feed({type:'transform',id:one,position:[-6143,23.5,1855],sequence:19,parent:'0'})
  f.motion(one,-6143,3)
  f.feed({type:'details',id:one,fields:{visible:false}})
  f.motion(one,-6145,4)
  f.feed({type:'details',id:one,fields:{visible:true}})
  f.motion(one,-6144,5)
  f.feed({type:'parent',id:one,parent:two});f.motion(one,-6143.5,6)
  f.drop(one);f.add(one,jawa,stand,emitFields('jawa'))
  const r=f.end()
  assert.deepEqual(r.tracks.map(t=>t.life),[1,1,1,2])
  assert.ok(r.tracks.every(t=>t.alias==='j1'&&!t.crossing_observed&&!t.walking_observed))
  assert.equal(r.tracks[0].points[3].source,'transform')
  assert.equal(r.counts.all.distinct,1)
})
test('partial and sequential landmark coverage cannot establish a zero result',()=>{
  const f=survey();f.west();f.produce();f.begin();f.tick()
  f.drop('-10003');f.east()
  assert.equal(f.end().issue,'market-overlap')
  const g=survey();g.east();g.west();g.begin()
  g.add('-19999','object/tangible/furniture/tatooine/shared_frn_tato_fruit_stand_small_style_01.iff',stand)
  assert.equal(g.end().issue,'market-missing-produce_stalls')
  assert.equal(g.obs.report().ambient_groups_observed,null)
})
test('unknown, unfinished, hidden and temporary are distinct from ambient counts',()=>{
  for(const [scenario,reason] of [['unready','market-loading'],['unknown','market-identity'],
      ['unresolved','market-identity'],['temporary','market-temporary'],['hidden',null]]){
    const f=survey();f.landmark();f.begin()
    if(scenario==='unready')f.feed({type:'object',id:one,template:jawa,present:true,position:stand})
    if(scenario==='unknown')f.add(one,jawa,stand,{})
    if(scenario==='unresolved')f.add(one,123456,stand,emitFields('jawa'))
    if(scenario==='hidden')f.add(one,jawa,stand,{visible:false,...emitFields('jawa')})
    if(scenario==='temporary')f.add(one,ep3,[-6163.81,22.51,1829.93],emitFields('lifeday_jawa'))
    const r=f.end()
    assert.equal(r.issue,reason)
    assert.deepEqual(r.seen.all,[])
    assert.equal(r.ambient_groups_observed,reason?null:0)
  }
})
test('stand, same observer lifetime, epoch and capacity are bounded, with no controls',()=>{
  const g=survey();assert.equal(g.obs.begin('court',[-6111,22,1855]),false)
  assert.deepEqual(Object.keys(g.obs),['receive','begin','end','report'])
  for(const [change,issue] of [
    [f=>f.motion(actor,-6144,1),'market-observer'],
    [f=>f.drop(actor),'market-observer'],
    [f=>f.feed({type:'scene',scene}),'market-scene'],
    [f=>f.feed({type:'details',id:actor,fields:{posture:8}}),'market-observer'],
    [f=>{f.add(one,jawa,stand,emitFields('jawa'));for(let i=1;i<=400;i++)f.motion(one,-6145,i)},'market-capacity']]){
    const f=survey();f.landmark();f.begin();change(f)
    const r=f.end()
    assert.equal(r.issue,issue);assert.equal(r.measured,false)
    assert.ok(JSON.stringify(r).length<65536)
  }
})
test('destroy before EndBaselines leaves an unresolved observation, no retrospective absence',()=>{
  const f=survey();f.landmark();f.begin()
  f.feed({type:'object',id:one,template:jawa,present:true,position:stand});f.drop(one)
  const r=f.end()
  assert.equal(r.issue,'market-identity')
  assert.equal(r.ambient_groups_observed,null)
  assert.deepEqual(r.tracks,[])
})
test('unsequenced movement and a changed label cannot establish a qualifying walk',()=>{
  const f=survey();f.landmark();f.begin();f.add(one,jawa,stand,emitFields('jawa'))
  for(const x of [-6145,-6144,-6143]){
    f.tick();f.feed({type:'motion',id:one,parent:'0',position:[x,23,1855]})
  }
  f.feed({type:'details',id:one,fields:{customName:'PRIVATE'}})
  const r=f.end()
  assert.equal(r.issue,'market-identity')
  assert.equal(r.tracks[0].walking_observed,false)
  assert.equal(r.tracks[0].crossing_observed,false)
  assert.equal(r.tracks[1].role,'named')
  assert.ok(!JSON.stringify(r).includes('PRIVATE'))
})

test('E1028 excluded actors are never eastern coverage or ambient groups',()=>{
  const f=survey()
  f.west();f.produce()
  f.add(one,jawa,stand,emitFields('junk_jawa'))
  f.add(two,jawa,stand,emitFields('tatooine_icon_jawa'))
  f.add('45101',jawa,stand,emitFields('jawa','Nolar Fe`li (a Jawa Trader)'))
  f.add('45102',jawa,stand,emitFields('jawa','named visitor'))
  f.begin(); f.tick(15000)
  const r=f.end()
  assert.equal(r.issue,'market-missing-east')
  assert.equal(r.ambient_groups_observed,null)
  assert.deepEqual(r.seen.all,[])
})
test('E1028 even a small observed position change ends the stationary survey',()=>{
  const f=survey()
  f.landmark();f.begin()
  f.feed({type:'motion',id:actor,parent:'0',sequence:1,position:[-6142,23.7,1862.125]})
  assert.equal(f.end().issue,'market-observer')
})
