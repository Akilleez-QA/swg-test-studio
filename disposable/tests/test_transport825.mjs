// Pinned, stateless codecs and synthetic packets. No login or World.
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {registerHooks} from 'node:module'
import {pathToFileURL} from 'node:url'
import test from 'node:test'
import {action825} from '../action825.mjs'
import {extend825,transport825} from '../transport825.mjs'

if(!process.env.STUDIO_TEST_LIBRARY) test('Cache commands need pinned library',{skip:true},()=>{})
else {
const base=pathToFileURL(process.env.STUDIO_TEST_LIBRARY+'/lib/')
const url=new URL('world-messages.js?test825',base)
const source=readFileSync(url,'utf8')
const hooks=registerHooks({load(href,context,next){
  if(href===url.href)return {source:extend825(source),format:'module',shortCircuit:true}
  return next(href,context)
}})
const wire=await import(url)
hooks.deregister()
const {opcode,Reader}=await import(new URL('login.js',base))
const actor='71',npc='73',term='75',cell='77',file='conversation/legacy_darklighter_guard'
const template='object/tangible/quest/legacy_darklighter_pallet1_datapad.iff'
const bytes=(...a)=>Buffer.concat(a)
const int=(x,n=4)=>{const b=Buffer.alloc(n);b.writeUIntLE(x,0,n);return b}
const h=n=>int(n,2),b=n=>int(n,1),id=n=>bytes(int(+n),int(0))
const text=s=>bytes(h(s.length),Buffer.from(s))
const wide=buf=>bytes(int(buf.length/2),buf)
function prose(key,table=file){
  const payload=bytes(b(1),int(0xffffffff),text(table),int(0),text(key),Buffer.alloc(3*20+9))
  const pad=payload.length%2
  return wide(bytes(h(0),h(pad),payload,Buffer.alloc(pad)))
}
const ctrl=(kind,...fields)=>bytes(h(5),int(opcode('ObjControllerMessage')),int(11),int(kind),id(actor),int(0),...fields)
const start=(who=npc)=>ctrl(221,id(who),b(0),text(''),int(0))
const speech=(key,table)=>ctrl(223,prose(key,table))
const choices=(...keys)=>ctrl(224,b(keys.length),...keys.map(k=>prose(k)))
const end=(key='s_48')=>ctrl(222,id(npc),text(file),int(0),text(key),int(0),int(0))
const receipt=(seq,result)=>ctrl(279,int(seq),int(0),int(result),int(0))
const radial=(who,seq,type,flags,parent=0,items=1)=>ctrl(327,id(who),id(actor),int(items),
  ...Array.from({length:items},(_,i)=>bytes(b(i+2),b(parent),h(type),b(flags),int(0))),b(seq))
const path=route=>'quest/legacy_button_'+(route==='Rebel'?'reb_':'')+'darklighter'

function fixture(route='Imperial'){
  const sent=[]
  const live={actor,scene:'tatooine',ordinary:true,combat:false,posture:0,parent:'0',steps:0,world:[-360,0,-6940]}
  const draci={id:npc,life:2,combat:false,in_range:true}
  const pad={id:term,life:3,template,local:[0,3,4],parent:cell,cell:11}
  let rev=20,t=1000,seq=50,rank=0,directed='observing',elapsed=0
  const cache=()=>({
    status:'current',route,revision:rev,present:rank!==4,active:rank!==4,completed:false,
    active_mask:[2,4,0x1f08,0x1e08,null][rank],done_mask:[1,3,7,0x107,null][rank],
    phase:[null,null,'launched','tracking',null][rank],terminals_completed:rank===3?1:0,
    played_seconds:elapsed,elapsed_seconds:elapsed,past_900:elapsed>900
  })
  const entities=new Map([[actor,1],[npc,2],[term,3]].map(([id,life])=>
    [id,{id,life,ready:true,present:true,parent:id===term?cell:'0'}]))
  // Isolate transport from W7/W8's separately tested PLAY and directed readers.
  const action=action825({actor,route,index:entities,journal464:()=>({
    read:()=>({revision:rev}),quest:key=>({completed:key===(route==='Imperial'?0xd0151a4d:0xeeb03749),present:false})
  }),draci829({journal464}){
    journal464({actor,scope:'P09-68'})
    return {cache,read:()=>({state:directed}),abandonObserved(){directed='awaiting-removal'},
      converseObserved(){directed='awaiting-reply'},stop(){},receive(){}}
  }})
  let fail=false
  const api=transport825({actor,route,wire,current:()=>({...action.read(),...live}),nextCommand:()=>++seq,
    clock:()=>t,send:p=>{sent.push(p);return !fail}})
  function feed(packet){
    const e=wire.parseWorld(packet,{id:actor})
    assert.ok(e?.type)
    return api.receive(e)
  }
  const advance=()=>action.advance(api.facts(),api.send).stage
  function begin(){
    assert.equal(advance(),'arrival')
    rank++;rev++
    Object.assign(live,{steps:15,world:route==='Imperial'?[-304,0,-6940]:[-260,0,-6930]})
    assert.equal(advance(),'draci')
    Object.assign(live,{steps:30,world:[-304,0,-6940],draci})
    assert.equal(api.request('converse'),true)
    assert.equal(api.facts().draci,undefined)
  }
  function speak(){
    begin()
    assert.ok(feed(radial(npc,1,26,1)))
    assert.equal(advance(),'s_41')
    assert.ok(feed(start()))
  }
  function choose(key,...options){
    assert.ok(feed(speech(key)))
    assert.equal(api.facts().dialog,undefined)
    assert.ok(feed(choices(...options)))
    return advance()
  }
  function launch(){
    speak()
    assert.equal(choose('s_41','s_8'),'s_10')
    assert.equal(choose('s_10','s_43','s_13'),'s_44')
    rev++;rank++
    assert.equal(choose('s_44','s_47'),'s_48')
    assert.ok(feed(end()))
    assert.equal(advance(),'launch')
    assert.equal(advance(),'terminal')
    delete live.draci
    Object.assign(live,{steps:80,terminal:pad,parent:cell,cell:11,local:[0,0,0]})
    assert.equal(api.request('use'),true)
    assert.equal(api.facts().terminal,undefined)
  }
  function prompt(){
    launch()
    assert.ok(feed(radial(term,2,21,3,0,2)))
    assert.equal(advance(),'progress')
    rev++;rank++
    assert.equal(advance(),'return')
    delete live.terminal
    Object.assign(live,{steps:142,parent:'0',draci})
    assert.equal(advance(),'interval')
    elapsed=930
    assert.equal(advance(),'prompt')
  }
  function abandon(){
    prompt()
    live.confirm={confirmed:true,quest:path(route),revision:rev}
    assert.equal(advance(),'removal')
    delete live.confirm
  }
  function removed(){rev++;rank++;directed='removed';assert.equal(advance(),'removal')}
  return {api,action,sent,live,draci,pad,advance,feed,begin,speak,launch,prompt,abandon,removed,
    refuse(){fail=true},delay(){t+=3601}}
}

for(const route of ['Imperial','Rebel'])test(route+' only current offered replies, one Use and confirmed Cache deletion',()=>{
  const f=fixture(route)
  f.abandon()
  f.removed()
  assert.ok(f.api.request('converse'))
  assert.ok(f.feed(radial(npc,3,26,1)))
  assert.equal(f.advance(),'reply')
  assert.deepEqual(f.action.read().spoken,['s_41','s_10','s_44','s_48'])
  assert.deepEqual(f.api.read().sent,f.action.read().sent)
  assert.equal(f.action.read().measured,false) // W8's direct response is still needed.
  const p=f.sent
  assert.deepEqual(p.slice(0,7),[wire.menuRequest(actor,npc,1,false),wire.startConversation(actor,51,npc),
    ...[52,53,54].map(n=>wire.answerConversation(actor,n,0)),wire.menuRequest(actor,term,2,false),
    wire.notifyMenu(term,21)])
  const r=new Reader(p[7])
  assert.deepEqual([r.u16(),r.u32(),r.u32(),r.u32(),r.id(),r.u32(),r.u32(),r.u32(),r.id(),r.wide()],
    [5,opcode('ObjControllerMessage'),35,278,actor,0,55,opcode('abandonquest'),'0','0 '+path(route)])
  assert.equal(r.pos,p[7].length)
  assert.deepEqual(p.slice(8),[wire.menuRequest(actor,npc,3,false),wire.startConversation(actor,56,npc)])
  assert.equal(f.api.send({op:'abandon',quest:path(route),revision:23}),false)
  assert.equal(p.length,10)
})
test('wrong serializer and invalid route blocked',()=>{
  assert.throws(()=>extend825(source+' '))
  assert.throws(()=>wire.abandon825(actor,1,'arbitrary'))
})
test('stale and conflicting radial, lifetime, range and changed target stop before use',()=>{
  for(const row of [radial(npc,2,21,3),radial(term,1,21,3),radial(term,2,21,1),
                    radial(term,2,21,7),radial(term,2,21,3,1),radial(term,2,21,3,0,3)]){
    const f=fixture()
    f.launch()
    assert.equal(f.feed(row),false)
    assert.equal(f.sent.length,6)
  }
  for(const drift of [f=>f.pad.life++,f=>f.pad.local[0]++,f=>f.live.ordinary=false,f=>f.live.parent='0']){
    const f=fixture()
    f.launch()
    assert.ok(f.feed(radial(term,2,21,3)))
    drift(f)
    assert.equal(f.api.facts(),null)
    assert.equal(f.sent.length,6)
  }
})
test('one response per matching server offer and no answer to any unrelated page',()=>{
  for(const frame of [speech('s_41','other'),speech('s_44'),start('91'),end(),choices('s_8')]){
    const f=fixture()
    f.speak()
    assert.equal(f.feed(frame),false)
    assert.equal(f.sent.length,2)
  }
  const f=fixture()
  f.speak()
  assert.ok(f.feed(speech('s_41')))
  assert.equal(f.feed(choices('s_13','s_8')),false)
  assert.equal(f.sent.length,2)
  const g=fixture()
  g.speak()
  assert.ok(g.feed(speech('s_41'))&&g.feed(choices('s_8')))
  assert.equal(g.api.receive({type:'page',page:1}),false)
  assert.equal(g.api.facts(),null)
  assert.equal(g.sent.length,2)
})
test('timeout, nonzero command result and uncertain dispatch all remain terminal',()=>{
  const f=fixture()
  f.begin();f.delay()
  assert.equal(f.feed(radial(npc,1,26,1)),false)
  assert.equal(f.sent.length,1)
  const g=fixture()
  g.speak()
  assert.equal(g.feed(receipt(51,4)),false)
  assert.deepEqual(g.api.read().rejected,{op:'converse',result:4})
  assert.equal(g.api.request('converse'),false)
  const x=fixture()
  x.begin()
  assert.ok(x.feed(radial(npc,1,26,1)))
  x.refuse()
  x.advance()
  assert.equal(x.api.read().attempted,'converse')
  assert.equal(x.action.read().issue,'dispatch')
  assert.deepEqual(x.api.read().sent,[])
})
test('no implicit confirmation, stale revision, wrong branch, or early second conversation',()=>{
  for(const bad of [null,{confirmed:false,revision:23,quest:path('Imperial')},
    {confirmed:true,revision:22,quest:path('Imperial')},{confirmed:true,revision:23,quest:path('Rebel')}]){
    const f=fixture()
    f.prompt()
    f.live.confirm=bad
    assert.equal(f.api.send({op:'abandon',quest:path('Imperial'),revision:23}),false)
    assert.equal(f.sent.length,7)
  }
  const f=fixture()
  f.abandon()
  assert.equal(f.api.request('converse'),false)
  assert.equal(f.sent.length,8)
})
}
