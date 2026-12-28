// Synthetic staff-only packets, no startup, peer or socket.
import test from 'node:test'
import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
import {emptyOwner} from './owner103.mjs'
import {sources,context} from '../fresh_jedi.mjs'
import {load} from '../fresh_create.mjs'
import {registerHooks} from 'node:module'
import {pathToFileURL} from 'node:url'
import {spawnSync} from 'node:child_process'

const digest=x=>createHash('sha256').update(JSON.stringify(x)).digest('hex')
const files=sources()
const [wk,df,ar]=files.keys()
const inspect=wk+'?check'
files.set(inspect,files.get(wk).split('registerHooks({load(url,context,next){')[0]+'\nexport {source}')
const hooks=registerHooks({load(id,ctx,next){
  if(files.has(id))return {format:'module',shortCircuit:true,source:files.get(id)}
  return next(id,ctx)
}})
const {deferred501}=await import(df)
const {arrival707}=await import(ar)
const {source:generated}=await import(inspect)
const src=files.get(wk)
const home=new URL('../',import.meta.url)
const partial=src.slice(0,src.indexOf('// Preserve the pinned loopback exchange'))
const unit=partial.replaceAll("from './","from '"+home.href)+"\nexport {peer442}"
const {peer442}=await import('data:text/javascript;base64,'+Buffer.from(unit).toString('base64'))
hooks.deregister()
const root=process.env.STUDIO_TEST_LIBRARY
const {Reader,opcode}=await load(root)
const base=pathToFileURL(root+'/lib/')
const {EntityIndex}=await import(new URL('entities.js',base))
const {readPool}=await import(new URL('status.js',base))
const b=(n,len=4)=>{const v=Buffer.alloc(len);v.writeUIntLE(n,0,len);return v}
const c=(...args)=>Buffer.concat(args)
const short=n=>b(n,2),byte=n=>Buffer.of(n),net=id=>c(b(+id),b(0))
const names=['fs_dm_1','fs_flurry_1']
const command=k=>c(byte(0),short(k.length),Buffer.from(k),b(1))
const owner=keys=>c(emptyOwner().subarray(0,-12),b(keys.length),b(keys.length),...keys.map(command),b(321))
const packet=(id,n,body,d=false)=>c(short(5),b(opcode(d?'DeltasMessage':'BaselinesMessage')),net(id),
  Buffer.from('OERC'),byte(n),b(body.length),body)
const pool=h=>c(b(3),b(1),b(h),b(0),b(300))
const fields=(level,h)=>c(short(23),b(0),short(0),b(0),short(0),byte(0),Buffer.alloc(36),
    short(level),b(0),short(0),short(0),Buffer.alloc(24),short(0),Buffer.alloc(8),b(0),
    Buffer.alloc(16),byte(0),b(0),b(0),pool(h),pool(h))
const profile={characterId:'101',scene:'tatooine',username:'qa'+'c'.repeat(13)}
const task={kind:'ordinary',plan_kind:'protocol',mode:'jedi89',id:'Controller-P02-89',tester:'W2',
  slot:'qa01',scene:'tatooine',scope766:'C766AUTO',profile:digest(profile),
  attempt:'1'.repeat(32),scope:'2'.repeat(64),generation:'3'.repeat(64),build:'4'.repeat(64),
  digest:'5'.repeat(64),setup:'6'.repeat(64),player_utility:'7'.repeat(64),
  actor_binding:digest(['object',profile.characterId]),expires:Math.floor(Date.now()/1000)+250}
const cfg=context(task,profile)
test('generated worker binds exactly one tester entry to the same World',()=>{
  const syntax=spawnSync(process.execPath,['--input-type=module','--check'],{input:generated})
  assert.equal(syntax.status,0,String(syntax.stderr))
  assert.match(generated,/globalThis\.entry766=globalThis\.pending766\(task,entry766\)/)
  assert.match(generated,/globalThis\.entry766\(world\)\s+world\.start/)
  assert.match(generated,/source=globalThis\.world766\(source\)/)
  assert.doesNotMatch(generated,/studioInput605|pending616|activity605|studioInactivity605|jedi501/)
})
const fixture=({keys=names,health=50000,z=-5025,level=24}={})=>{
  const sent=[]
  const p=deferred501(cfg,profile,EntityIndex,{Reader,opcode,readPool},peer442)
  const event=e=>p.raw(Buffer.alloc(6),e)
  const spawn=(id,pos,parent='0')=>{
    event({id,type:'object',present:true,position:pos})
    event({id,type:'parent',parent})
    event({id,type:'baselines'})
  }
  const stand=(delta=false)=>p.raw(packet('101',3,delta?c(short(1),short(18),net(0)):short(19),delta),
    {type:'details',id:'101',fields:{posture:0,states:'0'}})
  event({type:'scene',scene:'terrain/tatooine.trn',position:[-4883,11,-5028]})
  spawn('101',[-4883,11,-5028])
  p.raw(packet('101',4,owner(keys)))
  stand()
  p.raw(packet('101',6,fields(level,8000)))
  spawn('202',[-4883,11,z])
  p.raw(packet('202',6,fields(90,health)))
  p.raw(c(short(4),b(0x08a1c126),b(1),b(0),net('202')))
  spawn('303',[0,0,0],'101')
  p.bind({next:()=>sent.length+1,send:make=>{sent.push(make(sent.length+1));return sent.length}})
  const bind=p.target501({weapon:'303',npc:'202',site:{x:-4883,z:-5028,actorHealth:8000,npcHealth:50000}})
  function ack(gate){
    p.raw(c(short(5),b(0x80ce5e46),b(11),b(279),net('101'),b(0),b(gate.sequence),Buffer.alloc(12)))
    return p.observe()
  }
  function calm(){
    p.raw(packet('101',6,c(short(1),short(2),byte(0)),true))
    stand(true)
  }
  return {p,sent,event,bind,ack,calm}
}
const decision=g=>({...g,legalNpc:true,weaponReady:true,inRange:true,lineOfSight:true,isolatedCone:true,inStance:false})
test('actual current actor through Flurry, Strike, Flurry exactly once',()=>{
  const {p,sent,bind,ack,calm}=fixture()
  assert.equal(bind.bound,true)
  for(const [i,action] of ['fs_flurry_1','fs_dm_1','fs_flurry_1'].entries()){
    const scope=i?cfg.comparisonScope[i-1]:cfg.scope
    if(i){
      assert.equal(p.clear501().clear,false)
      assert.deepEqual(p.compare501(scope),{bound:false})
      calm()
      assert.equal(p.pair501(scope).pair,true)
      assert.equal(p.compare501(scope).bound,true)
    }
    assert.equal(p.status().eligible,true)
    const gate=p.begin()
    assert.equal(gate.action,action)
    assert.equal(gate.scope,scope)
    assert.equal(p.send({...decision(gate),lineOfSight:i===2?null:true}).sent,true)
    assert.equal(ack(gate).ack.result,0)
    assert.equal(p.begin(),null)
    assert.equal(sent[i].readUInt32LE(30),opcode(action))
    assert.equal(sent[i].readBigInt64LE(34),202n)
  }
  calm()
  assert.deepEqual(p.compare501(cfg.scope),{bound:false})
  assert.equal(sent.length,3)
})
test('changed actors, direct equipment, static site, levels and missing command deny',()=>{
  for(const change of [{slot:'beta'},{actor_binding:'a'.repeat(64)},{id:'other'},{mode:'jedi442'},{npc:'202'}])
    assert.throws(()=>context({...task,...change},profile))
  for(const variant of [{keys:['fs_flurry_1']},{health:1},{z:-5000},{level:23}]){
    const {p,sent}=fixture(variant)
    assert.equal(p.status().eligible,false)
    assert.equal(p.begin(),null)
    assert.equal(sent.length,0)
  }
  for(const e of [{type:'parent',id:'303',parent:'0'},{type:'object',id:'202',present:false},
      {type:'motion',id:'101',parent:'0',position:[-4882,0,-5028],speed:2}]){
    const {p,sent,event}=fixture()
    const gate=p.begin();event(e)
    assert.equal(p.send(decision(gate)).sent,false)
    assert.equal(sent.length,0)
  }
})
test('changed sequence and missed dispatch never authorize a comparison',()=>{
  const {p,sent,calm}=fixture(), gate=p.begin()
  assert.equal(p.send({...decision(gate),sequence:7}).sent,false)
  calm()
  assert.equal(p.compare501(cfg.comparisonScope[0]).bound,false)
  assert.equal(sent.length,0)
})
test('scene readiness needs genuine owner baselines and server ready',()=>{
  const arrival=arrival707(cfg,profile)
  const scene={scene:'terrain/tatooine.trn',position:[-4883,11,-5028]}
  arrival.scene(scene)
  assert.equal(arrival.phase('selecting',{...scene,phase:'loading'}),true)
  assert.equal(arrival.phase('loading',{...scene,phase:'ready'}),false)
  arrival.event({type:'baselines',id:'101'})
  arrival.event({type:'serverReady'})
  assert.equal(arrival.phase('loading',{...scene,phase:'ready'}),true)
})
