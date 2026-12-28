// Synthetic owners, cells, positions, choices and wire frames. No sockets or client.
import test from 'node:test'
import assert from 'node:assert/strict'
import {action825} from '../action825.mjs'
import {draci829} from '../draci829.mjs'
import {cache825} from '../cache825.mjs'
import {journal464} from '../journal464.mjs'
import {pathToFileURL} from 'node:url'

if(!process.env.STUDIO_TEST_LIBRARY) test('Cache observation needs pinned library',{skip:true},()=>{})
else {
const base=pathToFileURL(process.env.STUDIO_TEST_LIBRARY+'/lib/')
const {Reader,opcode}=await import(new URL('login.js',base))
const {EntityIndex}=await import(new URL('entities.js',base))
const {parseWorld}=await import(new URL('world-messages.js',base))
const actor='900001',play='900002',npc='900003',cell='900004',terminal='900005'
const file='conversation/legacy_darklighter_guard'
const template='object/tangible/quest/legacy_darklighter_pallet1_datapad.iff'
const paths={
  Imperial:[0xd0151a4d,0xeb8dab25,'quest/legacy_button_darklighter',[-304,0,-6940]],
  Rebel:[0xeeb03749,0x5ff84267,'quest/legacy_button_reb_darklighter',[-260,0,-6930]]
}
const cat=(...a)=>Buffer.concat(a)
const u=n=>{const b=Buffer.alloc(4);b.writeUInt32LE(n);return b}
const h=n=>{const b=Buffer.alloc(2);b.writeUInt16LE(n);return b}
const id=n=>{const b=Buffer.alloc(8);b.writeBigInt64LE(BigInt(n));return b}
const text=s=>cat(h(s.length),Buffer.from(s))
function directed(target=actor) {
  const part=n=>cat(id(n),Buffer.alloc(12))
  const prose=cat(Buffer.of(1),u(0xffffffff),text(file),u(0),text('s_20'),
    part(npc),part(target),part(0),Buffer.alloc(9))
  const pad=prose.length%2
  const body=cat(h(pad),prose,Buffer.alloc(pad))
  return cat(h(5),u(opcode('ObjControllerMessage')),u(11),u(244),id(actor),u(0),
    id(npc),id(target),u(0),u(8),h(16),h(0),h(0),Buffer.of(0),u(body.length/2),body,u(0))
}
function fixture(route='Imperial',options={}) {
  const [prior,cache,quest,goal]=paths[route], index=new EntityIndex(), commands=[]
  const api=action825({actor,route,reader:{Reader,opcode},index,cache825,draci829,journal464,
    verifyPosition:options.verifyPosition})
  function event(e){if(e.id)index.apply(e);api.receive(null,e)}
  const feed=p=>api.receive(p,parseWorld(p,{id:actor}))
  const entity=(id,template)=>event({type:'object',present:true,id,template})
  const ready=id=>event({type:'baselines',id})
  const frame=(v,b,delta=false)=>feed(cat(h(5),u(opcode(delta?'DeltasMessage':'BaselinesMessage')),
    id(play),Buffer.from('YALP'),Buffer.of(v),u(b.length),b))
  const field=(v,f,b)=>frame(v,cat(h(1),h(f),b),true)
  const tick=n=>field(3,9,u(n*30))
  const row=(q,a,d,complete=0)=>cat(Buffer.of(0),u(q),id(0),h(a),h(d),Buffer.of(complete),u(0),Buffer.of(0))
  const credits=[row(options.prior??prior,0,0,1)]
  const packed=(rev,rows)=>cat(u(rows.length),u(rev),...rows)
  let revision=10
  const map=(a,d,additional=[])=>field(8,7,packed(++revision,
    [...credits,...a===undefined?[]:[row(cache,a,d)],...additional]))
  event({type:'scene',scene:'terrain/tatooine.trn'})
  entity(actor,1);ready(actor)
  entity(npc,2);ready(npc)
  entity(terminal,template)
  event({type:'parent',id:terminal,parent:cell});ready(terminal)
  entity(play,'object/player/shared_player.iff')
  event({type:'parent',id:play,parent:actor})
  if(!options.missingClock)frame(3,cat(h(20),Buffer.alloc(38),u(0),Buffer.alloc(44)))
  frame(8,cat(h(9),Buffer.alloc(44),packed(revision,[...credits,row(cache,2,1)]),h(0)))
  ready(play)
  const enter={actor,ordinary:true,combat:false,posture:0,scene:'tatooine',parent:'0',world:[-370,0,-6940],steps:0}
  const at={...enter,world:goal,steps:12}
  const draci={id:npc,life:index.get(npc).life,combat:false,in_range:true,menu:26}
  const talk={...at,world:[-304,0,-6940],steps:18,draci}
  const message=(key,...offers)=>({...talk,dialog:{speaker:npc,life:draci.life,file,key,offers}})
  const pad={id:terminal,life:index.get(terminal).life,template,menu:21,server_notify:true,
    local:[20,-4,11],cell:11,parent:cell}
  const cave={...at,steps:410,parent:cell,cell:11,local:[17,-4,11],terminal:pad}
  const back={...talk,steps:815}
  const yes=()=>({...back,confirm:{quest,revision,confirmed:true}})
  function send(m){commands.push(m);return true}
  const advance=(now,s=send)=>api.advance(now,s)
  function move() {
    assert.equal(advance(enter).stage,'arrival')
    map(4,3)
    assert.equal(advance(at).stage,'draci')
    assert.equal(advance(talk).stage,'s_41')
  }
  function launch() {
    move()
    assert.equal(advance(message('s_41','s_8')).stage,'s_10')
    assert.equal(advance(message('s_10','s_43','s_13')).stage,'s_44')
    map(0x1f08,7)
    assert.equal(advance(message('s_44','s_47')).stage,'s_48')
    assert.equal(advance(message('s_48')).stage,'launch')
    assert.equal(advance(talk).stage,'terminal')
  }
  function interval() {
    launch()
    assert.equal(advance(cave).stage,'progress')
    map(0x1e08,0x107)
    assert.equal(advance({...cave,terminal:null}).stage,'return')
    assert.equal(advance(back).stage,'interval')
    for(let n=1;n<=31;n++)tick(n)
  }
  function prompt(){
    interval()
    tick(32)
    assert.equal(advance(back).stage,'prompt')
  }
  function waiting() {
    prompt()
    assert.equal(advance(yes()).stage,'removal')
    advance(back)
    assert.equal(commands.length,6)
    map()
    assert.equal(advance(back).stage,'reply')
  }
  return {api,read:api.read,feed,advance,enter,at,talk,message,cave,back,yes,quest,event,index,
    commands,tick,map,row,move,launch,interval,prompt,waiting}
}

for(const route of ['Imperial','Rebel'])test(route+' sequence with actual PLAY journal, tick and directed prose readers',()=>{
  const x=fixture(route)
  x.waiting()
  assert.equal(x.read().measured,false)
  x.feed(directed())
  const result=x.read()
  assert.equal(result.issue,null)
  assert.equal(result.measured,true)
  assert.equal(result.played_delta_s,930)
  assert.deepEqual(result.transitions,['approach','arrived','launched','one-terminal','removed'])
  assert.deepEqual(result.journal.map(x=>x.revision),[10,11,12,13,14])
  assert.equal(result.journal[3].terminals_completed,1)
  assert.equal(result.journal[4].present,false)
  assert.deepEqual(result.spoken,['s_41','s_10','s_44','s_48'])
  assert.equal(result.response,'s_20')
  assert.deepEqual(x.commands.map(m=>m.key??m.op),['converse','s_8','s_43','s_47','use','abandon','converse'])
  assert.equal(x.commands[5].quest,x.quest)
  assert.equal(x.commands[5].revision,13)
  x.advance(x.back)
  assert.equal(x.commands.length,7)
  for(const id of [actor,play,npc,cell,terminal,'played_seconds'])assert.ok(!JSON.stringify(result).includes(id))
})

test('incomplete origin, noncanonical Valarian and opposite history do not enter',()=>{
  for(const options of [{prior:0x4f26bc33},{prior:0xeeb03749},{missingClock:true}]){
    const x=fixture('Imperial',options)
    assert.ok(x.advance(x.enter).issue)
    assert.equal(x.commands.length,0)
  }
  const y=fixture()
  assert.equal(y.advance(y.at).issue,'origin')
  const z=fixture()
  z.advance(z.enter)
  z.map(4,3)
  assert.equal(z.advance({...z.at,steps:0}).stage,'arrival')
  z.map(4,3,[z.row(0x5ff84267,2,1)])
  assert.equal(z.read().issue,'history')
})

test('wrong dialogue, off-route use, range and uncertain dispatch stop without replay',()=>{
  const x=fixture()
  x.move()
  assert.equal(x.advance(x.message('s_41','s_8','s_13')).issue,'dialog')
  assert.equal(x.commands.length,1)
  for(const change of [{cell:10},{menu:20},{life:88},{server_notify:false},
                       {local:[30,-4,11]},{template:'other'}]){
    const y=fixture()
    y.launch()
    const obs={...y.cave,terminal:{...y.cave.terminal,...change}}
    assert.equal(y.advance(obs).issue,'terminal')
    y.advance(y.cave)
    assert.equal(y.commands.length,4)
  }
  const z=fixture()
  z.launch()
  let attempts=0
  const refuse=()=>{attempts++;return false}
  z.advance(z.cave,refuse);z.advance(z.cave,refuse)
  assert.equal(attempts,1)
  assert.equal(z.read().attempted,'use')
})

test('900 played seconds, stale prompt, changed progress and gap cannot approve deletion',()=>{
  const x=fixture()
  x.interval()
  assert.equal(x.advance(x.back).stage,'interval')
  assert.equal(x.read().played_delta_s,900)
  assert.equal(x.read().past_900,false)
  assert.equal(x.commands.length,5)
  x.map(0x1c08,0x307)
  x.tick(32)
  assert.ok(x.read().issue)
  const y=fixture()
  y.prompt()
  const stale=y.yes()
  y.map(0x1e08,0x107)
  assert.equal(y.advance(stale).issue,'prompt')
  const z=fixture()
  z.interval()
  z.tick(33)
  assert.ok(z.read().issue)
  assert.equal(z.commands.length,5)
})

test('missing or wrong reply, unconfirmed deletion and actor interruption remain partial',()=>{
  const x=fixture()
  x.waiting()
  x.feed(directed('12345'))
  assert.equal(x.read().response,null)
  assert.equal(x.api.stop().measured,false)
  assert.equal(x.read().removed,true)
  const y=fixture()
  y.prompt()
  assert.equal(y.advance(y.yes(),()=>false).issue,'dispatch')
  assert.equal(y.read().removed,null)
  const z=fixture()
  z.prompt()
  z.event({type:'object',id:actor,present:false})
  z.advance(z.yes())
  assert.ok(z.read().issue)
  assert.equal(z.commands.length,5)
})

test('duplicate or early speech is ambiguous, a clean snapshot survives normal close',()=>{
  const x=fixture()
  x.waiting()
  x.feed(directed());x.feed(directed())
  assert.equal(x.read().response,null)
  assert.equal(x.read().measured,false)
  assert.ok(x.read().issue)
  const y=fixture()
  y.prompt()
  y.advance(y.yes())
  y.map()
  y.feed(directed())
  assert.ok(y.read().issue)
  assert.equal(y.advance(y.back).measured,false)
  const z=fixture('Rebel')
  z.waiting()
  z.feed(directed())
  const end=z.api.stop()
  assert.equal(end.measured,true)
  z.event({type:'logout'})
  assert.deepEqual(z.read(),end)
})

test('changed menu, mixed prompt and lost credit block the respective next command',()=>{
  const x=fixture()
  x.advance(x.enter);x.map(4,3);x.advance(x.at)
  assert.equal(x.advance({...x.talk,draci:{...x.talk.draci,menu:21}}).issue,'converse-menu')
  assert.equal(x.commands.length,0)
  const y=fixture()
  y.prompt()
  const c=y.yes()
  c.confirm.quest=paths.Rebel[2]
  assert.equal(y.advance(c).issue,'prompt')
  assert.equal(y.commands.length,5)
  const z=fixture()
  z.prompt()
  z.advance(z.yes())
  z.map(undefined,undefined,[z.row(paths.Rebel[0],0,0,1)])
  assert.ok(z.read().issue)
  z.advance(z.back)
  assert.equal(z.commands.length,6)
})

test('checked positioning is distinct from ordinary step evidence on the two long legs',()=>{
  const verifyPosition=(kind,r,binding)=>{
    assert.equal(kind,binding.kind)
    return r
  }
  const x=fixture('Imperial',{verifyPosition})
  const setup={kind:'entry',actor,recipe:'cache68imperial',attempt:'a'.repeat(32),
    generation:'b'.repeat(64),nonce:'c'.repeat(32),request_sha:'d'.repeat(64),
    scene:'tatooine',posture:0,clear:true,floor:true,receipt:'e'.repeat(64),previous:null,
    revision:10,observed_ms:10,parent:'0',local:x.enter.world,world:x.enter.world,
    journal:{completed:'quest/legacy_button_valarian',normal_grant:x.quest,grant_count:1,
      other_cache_absent:true,terminal_credit:false}}
  x.enter.positioning=setup
  const position=(parent,position)=>x.event({type:'transform',id:actor,parent,position,sequence:0})
  position('0',x.enter.world)
  assert.equal(x.api.pending(),null)
  x.launch()
  const n=x.talk.steps
  const t=x.api.pending()
  assert.equal(t.kind,'terminal')
  assert.equal(t.revision,12)
  assert.equal(t.previous,setup.receipt)
  const building='901001'
  x.event({type:'object',id:building,present:true,template:3,position:[0,0,0],rotation:[0,0,0,1]})
  x.event({type:'baselines',id:building})
  x.event({type:'object',id:cell,present:true,template:4})
  x.event({type:'parent',id:cell,parent:building})
  x.event({type:'cell',id:cell,index:11})
  x.event({type:'baselines',id:cell})
  const pad=[44.5428,-81.0157,-236.401], local=[pad[0]-2,pad[1],pad[2]]
  x.event({type:'transform',id:terminal,parent:cell,position:pad,sequence:0})
  position(cell,local)
  const arrival={...setup,...t,receipt:'f'.repeat(64),observed_ms:20,
    target:terminal,target_template:template,sight:true,building,
    building_template:'object/building/tatooine/cave_tatooine_legacy_darklighter.iff',
    parent:cell,cell:11,world:local,local}
  const use={...x.cave,steps:n,world:local,local,terminal:{...x.cave.terminal,local:pad},positioning:arrival}
  assert.equal(x.advance(use).stage,'progress')
  assert.equal(x.api.pending(),null)
  x.map(0x1e08,0x107)
  assert.equal(x.advance({...use,terminal:null}).stage,'return')
  const r=x.api.pending()
  assert.equal(r.kind,'return')
  assert.equal(r.revision,13)
  assert.equal(r.previous,arrival.receipt)
  position('0',x.talk.world)
  const back={...setup,...r,receipt:'1'.repeat(64),observed_ms:30,world:x.talk.world,local:x.talk.world}
  const result=x.advance({...x.talk,positioning:back})
  assert.equal(result.issue,null)
  assert.equal(result.stage,'interval')
  assert.equal(result.played_delta_s,null)
  assert.equal(x.api.pending(),null)
  assert.equal(x.commands.filter(m=>m.op==='use').length,1)
  assert.equal(x.commands.filter(m=>m.op==='abandon').length,0)
})
}
