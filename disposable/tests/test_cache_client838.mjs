// No network or World. Synthetic events and the actual stateless parsers.
import test from 'node:test'
import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
import {registerHooks} from 'node:module'
import {readFileSync} from 'node:fs'
import {pathToFileURL} from 'node:url'

const base=pathToFileURL((process.env.STUDIO_TEST_LIBRARY)+'/lib/')
const packets=new URL('world-messages.js?codec838',base)
const {cacheClient838}=await import('../cache_client838.mjs')
const {extend825}=await import('../transport825.mjs')
const serializer=registerHooks({load(h,c,next){
  return h===packets.href?{format:'module',source:extend825(readFileSync(packets,'utf8')),shortCircuit:true}:next(h,c)
}})
const messages=await import(packets)
serializer.deregister();
const {EntityIndex}=await import(new URL('entities.js',base))
const {Reader,opcode}=await import(new URL('login.js',base))
const actor='900001',play='900002',npc='900003',cell='900004',terminal='900005',building='900006'
const file='conversation/legacy_darklighter_guard', scene='terrain/tatooine.trn'
const padName='object/tangible/quest/shared_legacy_darklighter_pallet1_datapad.iff'
const caveName='object/building/tatooine/shared_cave_tatooine_legacy_darklighter.iff'
const padPos=[44.5428,-81.0157,-236.401],local=[46.5428,-81.0157,-236.401],world=[-321,8,-6924]
const cat=(...a)=>Buffer.concat(a)
const u=n=>{const b=Buffer.alloc(4);b.writeUInt32LE(n);return b}
const h=n=>{const b=Buffer.alloc(2);b.writeUInt16LE(n);return b}
const id=n=>{const b=Buffer.alloc(8);b.writeBigInt64LE(BigInt(n));return b}
const text=s=>cat(h(s.length),Buffer.from(s))
function prose(key){
  const p=cat(Buffer.of(1),u(0xffffffff),text(file),u(0),text(key),Buffer.alloc(3*20+9))
  return cat(u(2+Math.ceil(p.length/2)),h(0),h(p.length%2),p,Buffer.alloc(p.length%2))
}
const ctrl=(kind,...v)=>cat(h(5),u(opcode('ObjControllerMessage')),u(11),u(kind),id(actor),u(0),...v)
const radial=(target,seq,type,flags)=>ctrl(327,id(target),id(actor),u(1),Buffer.of(2,0),h(type),Buffer.of(flags),u(0),Buffer.of(seq))
function directed(target=actor) {
  const part=n=>cat(id(n),Buffer.alloc(12))
  const p=cat(Buffer.of(1),u(0xffffffff),text(file),u(0),text('s_20'),part(npc),part(target),part(0),Buffer.alloc(9))
  const b=cat(h(p.length%2),p,Buffer.alloc(p.length%2))
  return ctrl(244,id(npc),id(target),u(0),u(8),h(16),h(0),h(0),Buffer.of(0),u(b.length/2),b,u(0))
}
function fixture(route='Imperial',opts={}){
  const imp=route==='Imperial',z=imp?-6940:-6930
  const credit=imp?0xd0151a4d:0xeeb03749,cache=imp?0xeb8dab25:0x5ff84267
  const stem='quest/legacy_button_'+(imp?'':'reb_'),quest=stem+'darklighter'
  const session={actor,recipe:'cache68'+route.toLowerCase(),generation:'c'.repeat(64),
    attempt:'5'.repeat(32),nonce:'a'.repeat(32),request_sha:'d'.repeat(64)}
  const start=[-282,5,z],draci=[-304.11,5,-6940.35],outside=[-301.11,5,-6940.35]
  const approach=[]
  function segment(to){
    const from=approach.at(-1)??start,n=Math.ceil(Math.hypot(to[0]-from[0],to[2]-from[2])/1.5)
    for(let i=1;i<=n;i++)approach.push(from.map((x,j)=>x+(to[j]-x)*i/n))
  }
  segment([imp?-288:-276,5,z])
  const split=approach.length
  segment(outside)
  const samples=[...approach.slice(0,split),approach[split-1],...approach.slice(split),outside]
  const setup={...session,kind:'entry',previous:null,receipt:'e'.repeat(64),observed_ms:10,scene:'tatooine',
    parent:'0',world:start,local:start,clear:true,floor:true,posture:0,approach,arrival_count:split,speaker:npc,
    journal:{completed:stem+'valarian',normal_grant:quest,grant_count:1,other_cache_absent:true,terminal_credit:false}}
  const current={peer:{},actor,scene,epoch:1,connected:true,ready:true,combat:false,piloting:false,
    ordinary:true,posture:0,parent:'0',position:start,exterior:true}
  const observer={current:()=>current,hazard:()=>null}
  let ms=10,seq=0
  const packets=[]
  const peer={actor,get stamp(){return ms},nextCommand(){return ++seq},send(p){packets.push(p)}}
  function self({index}){
    if(index===split)map(4,3)
    const hash=createHash('sha256').update(['A766',session.request_sha,session.nonce,setup.receipt,index].join('|')).digest('hex')
    return {...session,index,read_sha:hash,observed_ms:ms,status:'ready',scene:'tatooine',parent:'0',
      posture:0,local:samples[index-1],world:samples[index-1],yaw:1}
  }
  const api=cacheClient838({actor,route,reader:{Reader,opcode},messages,EntityIndex,observer,peer,self,
    guard:()=>true,sleep:async n=>{ms+=n},verifyPosition:()=>true})
  function event(e){api.receive(null,e)}
  const feed=p=>api.receive(p,messages.parseWorld(p,{id:actor}))
  const entity=(id,position,template=1)=>event({type:'object',present:true,id,position,rotation:[0,0,0,1],template})
  const ready=id=>event({type:'baselines',id})
  function frame(who,v,body,delta=false){
    feed(cat(h(5),u(opcode(delta?'DeltasMessage':'BaselinesMessage')),id(who),
      Buffer.from(who===play?'YALP':'OERC'),Buffer.of(v),u(body.length),body))
  }
  const field=(v,f,b)=>frame(play,v,cat(h(1),h(f),b),true)
  const tick=n=>field(3,9,u(n*30))
  const row=(q,a,d,complete=0)=>cat(Buffer.of(0),u(q),id(0),h(a),h(d),Buffer.of(complete),u(0),Buffer.of(0))
  const packed=(rev,rows)=>cat(u(rows.length),u(rev),...rows)
  let revision=10
  const prior=row(credit,0,0,1)
  const map=(a,d)=>field(8,7,packed(++revision,a===undefined?[prior]:[prior,row(cache,a,d)]))
  function speaker(){
    entity(npc,draci)
    const first=cat(u(0),text(''),u(0),text(''))
    frame(npc,3,cat(h(19),first,u(0),Buffer.alloc(12),h(0),Buffer.alloc(8+4*4),Buffer.of(1,0,0),Buffer.alloc(24)))
    if(!opts.unknown)frame(npc,6,cat(h(18),first,Buffer.of(0),Buffer.alloc(8+4+8+8+8),h(1),u(0),h(0),h(0),
      Buffer.alloc(16+8),h(0),Buffer.alloc(8+4+16)))
    ready(npc)
  }
  event({type:'scene',scene})
  entity(actor,start);ready(actor)
  speaker()
  entity(play,null,'object/player/shared_player.iff')
  event({type:'parent',id:play,parent:actor})
  frame(play,3,cat(h(20),Buffer.alloc(38),u(0),Buffer.alloc(44)))
  frame(play,8,cat(h(9),Buffer.alloc(44),packed(revision,[prior,row(cache,2,1)]),h(0)))
  ready(play)
  function step(stage){
    const r=api.advance()
    assert.equal(r.issue,null,JSON.stringify(r))
    assert.equal(r.stage,stage)
  }
  async function launch(){
    const r=await api.approach(setup)
    assert.equal(r.stage,'draci',JSON.stringify(r))
    step('draci')
    step('draci')
    assert.equal(packets.length,samples.length+1)
    feed(radial(npc,1,26,1));step('s_41')
    feed(ctrl(221,id(npc),Buffer.of(0),text(''),u(0)))
    function line(key,next,...options){
      feed(ctrl(223,prose(key)));feed(ctrl(224,Buffer.of(options.length),...options.map(prose)))
      step(next)
    }
    line('s_41','s_10','s_8')
    line('s_10','s_44','s_43','s_13')
    map(0x1f08,7)
    line('s_44','s_48','s_47')
    feed(ctrl(222,id(npc),text(file),u(0),text('s_48'),u(0),u(0)))
    step('launch');step('terminal')
  }
  function leg(back=false){
    return {...session,...api.pending(),scene:'tatooine',parent:back?'0':cell,local:back?outside:local,
      world:back?outside:world,clear:true,floor:true,posture:0,sight:true,distance:back?3:2,
      target:back?npc:terminal,receipt:(back?'9':'8').repeat(64),observed_ms:ms+(back?200:100)}
  }
  function move(parent,position){
    Object.assign(current,{parent,position,exterior:parent==='0'})
    event({type:'transform',id:actor,parent,position,sequence:2})
  }
  function load(){
    entity(building,world.map((v,i)=>v-local[i]),opcode(caveName));ready(building)
    entity(cell);event({type:'parent',id:cell,parent:building});event({type:'cell',id:cell,index:opts.index??11});ready(cell)
    entity(terminal,padPos,opts.name??opcode(padName));event({type:'parent',id:terminal,parent:cell});ready(terminal)
    event({type:'object',present:false,id:npc})
    move(cell,local)
  }
  async function interval(){
    await launch()
    api.land(leg())
    assert.equal(api.advance().waiting,'landing')
    load();step('terminal')
    feed(radial(terminal,2,21,3));step('progress')
    map(0x1e08,0x107);step('return')
    move('0',outside);speaker()
    api.land(leg(true));step('interval')
    for(let i=1;i<=31;i++)tick(i)
    step('interval')
    tick(32);step('prompt')
  }
  return {api,setup,event,feed,launch,load,leg,interval,step,packets,current,quest,map,
    yes:()=>({confirmed:true,revision,quest}),fight:()=>frame(npc,6,cat(h(1),h(2),Buffer.of(1)),true)}
}
for(const route of ['Imperial','Rebel'])test(route+' same owner and directed result across both landings',async()=>{
  const f=fixture(route)
  await f.interval()
  const n=f.packets.length
  f.step('prompt');assert.equal(f.packets.length,n)
  assert.equal(f.api.confirm(f.yes()).stage,'removal')
  f.map();f.step('removal')
  f.feed(radial(npc,3,26,1));f.step('reply')
  f.feed(directed())
  const result=f.api.stop()
  assert.equal(result.measured,true,JSON.stringify(result))
  assert.equal(result.response,'s_20')
  assert.deepEqual(result.sent,['converse','reply','reply','reply','use','abandon','converse'])
  assert.equal(result.played_delta_s,930)
  assert.equal(f.packets.length,n+3)
  for(const value of [npc,actor,terminal,cell])assert.ok(!JSON.stringify(result).includes(value))
})
test('unknown or combat speaker cannot start the conversation',async()=>{
  const f=fixture('Imperial',{unknown:true})
  await f.api.approach(f.setup)
  const n=f.packets.length
  assert.equal(f.api.advance().waiting,'target')
  assert.equal(f.packets.length,n)
  const g=fixture()
  await g.api.approach(g.setup)
  g.fight()
  assert.equal(g.api.advance().issue,'speaker-combat')
})
test('wrong geometry or template cannot start Use',async()=>{
  for(const opts of [{index:10},{name:opcode('unrelated')}]){
    const f=fixture('Imperial',opts)
    await f.launch()
    const n=f.packets.length
    f.load();f.api.land(f.leg())
    assert.equal(f.api.advance().issue,'terminal')
    assert.equal(f.packets.length,n)
  }
})
test('wrong scene, changed actor and wrong revision interrupt without replay',async()=>{
  for(const modify of [f=>f.event({type:'scene',scene}),f=>f.current.peer={},
      f=>f.api.confirm({...f.yes(),revision:0})]){
    const f=fixture()
    await f.interval()
    const n=f.packets.length
    modify(f)
    assert.ok(f.api.advance().issue)
    assert.equal(f.packets.length,n)
  }
})

test('only a measured voluntary leave admits the seated update before LogoutMessage',async()=>{
  function seat(f,posture=8){
    f.current.posture=posture
    const body=cat(h(1),h(13),Buffer.of(posture))
    f.feed(cat(h(5),u(opcode('DeltasMessage')),id(actor),Buffer.from('OERC'),Buffer.of(3),u(body.length),body))
  }
  async function observed(){
    const f=fixture()
    await f.interval()
    f.api.confirm(f.yes())
    f.map();f.step('removal')
    f.feed(radial(npc,3,26,1));f.step('reply')
    f.feed(directed())
    assert.equal(f.api.read().measured,true)
    return f
  }
  const normal=await observed(),n=normal.packets.length
  normal.api.beginLeave()
  seat(normal)
  normal.feed(cat(h(1),u(opcode('LogoutMessage'))))
  assert.equal(normal.api.read().issue,null)
  assert.equal(normal.api.read().measured,true)
  assert.equal(normal.packets.length,n)
  const early=await observed()
  seat(early)
  assert.equal(early.api.read().issue,'owner')
  const incomplete=fixture()
  await incomplete.interval()
  incomplete.api.beginLeave()
  seat(incomplete)
  incomplete.feed(directed())
  assert.equal(incomplete.api.read().measured,false)
  assert.equal(incomplete.api.read().issue,'interrupted')
  for(const bad of [f=>seat(f,1),f=>{f.current.combat=true;seat(f)},
    f=>{f.current.ordinary=false;seat(f)},f=>{seat(f);f.feed(directed())}]){
    const f=await observed()
    f.api.beginLeave()
    bad(f)
    assert.equal(f.api.read().measured,false)
    assert.equal(f.api.read().response,null)
    assert.ok(f.api.read().issue)
  }
})
