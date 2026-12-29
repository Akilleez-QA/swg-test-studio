import {ordinary1617} from './ordinary1617.mjs'
// One existing W8 static transcript. No World, signing, live channels or network.


import {keys} from './receipt1198.mjs'

import {createHash} from 'node:crypto'
import {pathToFileURL} from 'node:url'
import assert from 'node:assert/strict'
const hash=x=>createHash('sha256').update(x).digest('hex')
const lib=f=>import(pathToFileURL(process.argv[2]+'/'+f+'.mjs'))
const {tradeFlow}=await lib('trade_flow'),{tradePacket}=await lib('trade_wire')
const original=(()=>{const attempt='a'.repeat(32),ids=['5','6','7'],events=[]
const party=(actor,bag)=>({actor,bag,session:actor.repeat(32),fresh:true,ordinary:true,approved:true})
const snap=(at,a=[],b=[])=>({at,attempt,sender:'3',recipient:'4',complete:true,a,b})
const rows=parent=>keys.map((key,i)=>({key,id:ids[i],parent,arrangement:-1,ready:true,present:true,
 ...(i===2?{unique:true,temporary:true}:{charges:1})}))
const t={attempt,ticket:'SWG-1198',build:'f'.repeat(12),a:party('1','3'),b:party('2','4'),openedAt:0,expiresAt:100,now:60,
 baseline:{...snap(1),freeA:3,freeB:4},issued:{...snap(2,rows('3')),normalStatic:true},events,
 received:{...snap(40,[],rows('4')),departed:ids,directB:ids},
 challenge:{...snap(50,[],rows('4')),targetBag:'4',key:keys[2],heldThroughout:'7',normalStatic:true,
 attempts:1,spaceAvailable:true,ordinary:true,explicitDuplicateRefusal:true}}
const event=(role,kind,data={})=>events.push({role,kind,attempt,step:events.length+1,at:events.length+3,...data})
const send=(role,action,data)=>event(role,'sent',{action,...data})
function custody(){event('a','custody',{actor:'1',partner:'2',items:ids,held:true});event('b','custody',{actor:'2',partner:'1',items:[],held:true})}
send('a','request');event('b','requested',{actor:'2',partner:'1'});send('b','join')
event('a','begin',{partner:'2'});event('b','begin',{partner:'1'});custody()
for(const item of ids){send('a','offer',{item});event('b','offer',{item})}
send('a','accept');event('b','accept');send('b','accept');event('a','accept')
event('a','verification');event('b','verification');custody()
send('a','verify');event('b','verify');custody();send('b','verify');event('a','verify')
event('b','complete');event('a','complete')

t.generation='e'.repeat(64)
t.a.tester=t.b.tester='W8'
const row=(actor,phase,at)=>({actor,phase,observed_ms:at,attempt,generation:t.generation,status:'ready',
 recipe:actor==='1'?'give1198':'receive1198',from:'3',to:'4',nonce:actor.repeat(32),request_sha:actor.repeat(64),
 ...(phase==='baseline'?{freeA:3,freeB:4,a:[],b:[]}:{giver:'1',receiver:'2',units:ids})})
t.peer={departed:ids,directB:ids,bothOut:true,rows:rows('4'),at:36}
t.transcriptSha='c'.repeat(64)
t.w4={base:row('1','baseline',1),give:row('1','issued',2),receive:row('2','issued',2),
 received:{...row('2','received',40),proof:t.transcriptSha},
 refused:{...row('2','refused',50),proof:t.transcriptSha,denial:'unique-denied-null-three-originals'}}
;return t})()
function remap(o){
 for(const k of Object.keys(o)){
  if(['actor','partner','giver','receiver'].includes(k))o[k]=String(+o[k]+10)
  else if(o[k]&&typeof o[k]==='object')remap(o[k])
 }
}
async function run(mode){
const t=structuredClone(original)
remap(t)
if(mode==='reverse') [t.events[27].role,t.events[28].role]=['a','b']
if(mode==='earlyB') [t.events[26],t.events[27]]=[{...t.events[27],step:27,at:29},{...t.events[26],step:28,at:30}]
const generation='aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa'
const build='bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb'
const {base,give,receive}=t.w4
for(const row of Object.values(t.w4))row.generation=generation
const party=(p,r,c)=>({...p,recipe:r.recipe,requestSha:r.request_sha,birthSha:c.repeat(64)})
const g={ticket:t.ticket,scene:'tatooine',attempt:t.attempt,openedAt:0,expiresAt:100,generation,build,
 a:party(t.a,give,'8'),b:party(t.b,receive,'9')}
const index=new Map()
const views={a:index,b:new Map()}
for(const view of Object.values(views)){
 view.children=parent=>[...view.values()].filter(o=>o.parent===parent)
}
const templates=['event_perk/shared_halloween_bat_pheromone','event_perk/shared_halloween_spider_pheromone','veteran_reward/shared_item_trick_treat_2'].map(n=>'object/tangible/'+n+'.iff')
const add=(id,fields)=>index.set(id,{id,present:true,ready:true,life:1,...fields})
for(const p of [g.a,g.b]){
 add(p.actor,{template:'object/creature/player/shared_human_male.iff',parent:'0',position:[0,0,0],sampleAt:1})
 add(p.bag,{parent:p.actor,arrangement:1,template:'object/tangible/inventory/shared_character_inventory.iff'})
}
const inbox={},exits=[],seen=new Set()
for(const [k,v] of index)views.b.set(k,structuredClone(v))
let clock=1,emits=0,proof,arms=0,seals=0,checked=0
const history=[]
const terrain='terrain/tatooine.trn'
const lane=(r,slot)=>({slot,resolve:()=>null,leave(){},
 state:(index,epoch,revision)=>({actor:g[r].actor,attempt:g.attempt,session:g[r].session,generation,ordinary:true,
 current:true,clear:true,phase:'ready',complete:mode!=='before',scene:terrain,peer:r,epoch,revision}),
 exit(){return r==='a'?null:{actor:g[r].actor,slot,generation,attempt:g.attempt,nonce:g[r].session,
   request_sha:g[r].requestSha,creation_receipt_sha:g[r].birthSha,process_ended:true,ordinary_logout:true,world_entered:true}}})
const dep={tradePacket,tradeFlow,tradeEvent:e=>JSON.parse(e)}
const port={boundPair:()=>true,current:()=>true,now:()=>clock,
 verifyFreshPair:()=>true,originals:()=>mode==="stale"?null:structuredClone(history),verifyReceipt:(q,r)=>{if(q.kind==='pair-arm'){checked++;return mode!=='unverified'}return true},
 arm:x=>({...x,money:false,stockEnabled:true}),retire:()=>true,
 reserve(q){
   assert(!seen.has(q.key));seen.add(q.key)
   const e=t.events[q.args.step-1]
   if(e){const {role,step,at,attempt,...body}=e;clock=at
    if(!['sent','custody'].includes(body.kind))inbox[role](mode==='abort'&&e.step===29?{kind:'abort'}:
      mode==='wrong'&&e.step===4?{...body,partner:'999'}:
      mode==='duplicate'&&e.step===29?{kind:'verify'}:body)}
   if(q.kind==='peer'){
     clock=36
     if(mode==='late')inbox.a({kind:'abort'})
     if(mode==='reopen')inbox.b({kind:'begin',partner:g.a.actor})
     if(mode==='foreign')inbox.a({kind:'begin',partner:'999'})
     if(mode==='repeat')inbox.b({kind:'complete'})
     for(const [i,x] of t.peer.rows.entries()){
       index.delete(x.id);views.b.set(x.id,{...x,life:2,template:templates[i]})
     }
   }
   return {key:q.key,at:clock}
 },
 inspectPair(res,{key,args}){
  arms++
  assert.equal(res.key,key)
  clock=2
  for(const [i,x] of t.issued.a.entries())add(x.id,{parent:g.a.bag,arrangement:-1,template:templates[i]})
  if(mode==='issued')index.get(give.units[0]).count=2
  return {key,usedA:args.text,usedB:args.text,base,give,receive,rawA:JSON.stringify(give),rawB:mode==='lost'?'':JSON.stringify(receive)}
 },
 commit(reservation,request,x){
   const reply=this.fixture(request,x)
   history.push(structuredClone({reservation,request,reply}))
   return reply
 },
 fixture(q,x){
  const {key,kind,args}=q
  switch(kind){
   case 'setup-used':return {key,give:g.a.requestSha,receive:g.b.requestSha,bothCurrent:true}
   case 'pair-arm':
     assert.deepEqual(x,{key,usedA:args.text,usedB:args.text,base,give,receive,rawA:JSON.stringify(give),rawB:JSON.stringify(receive),baseline:t.baseline,inventory:t.issued})
     seals++
     if(mode==='tamper')x.rawA+=' '
     return x
   case 'dispatch':case 'observe':assert.deepEqual(x.event,t.events[args.step-1]);return {key,...x,sender:args.actor,target:args.target,money:false,stockEnabled:true}
   case 'peer':return {key,...x}
   case 'seal':{const bytes=Buffer.from(JSON.stringify(args.transcript));proof=hash(bytes);return {key,bytes}}
   case 'cast-arm':clock=40;return {key,used:args.text,onlyReceiver:true,row:{...t.w4.received,proof},inventory:t.received}
   case 'checkpoint-transfer':return {key,saved:true}
   case 'read-refusal':throw Error('unavailable')
   default:throw Error('unexpected')
  }
 }, retainExit(name,row){exits.push(name)}
}
const hosts={actor:lane('a','qa01'),partner:lane('b','qa02')}
assert.throws(()=>ordinary1617(g,{...port,originals:null},dep,hosts),/unsupported-1198-originals/)
assert.throws(()=>ordinary1617(g,port,dep,{...hosts,partner:hosts.actor}),/alias/)
const bus=ordinary1617(g,port,dep,hosts)
for(const [name,r] of [['actor','a'],['partner','b']]){
 const w=bus.workers[name]
 w.receive({type:'scene',scene:terrain})
 w.applied1613({type:'baselines'},views[r],true)
 w.ready1613(g[r].actor,terrain,views[r])
 w.bind({typed(fn){assert(Buffer.isBuffer(fn(++emits)));return emits}})
 inbox[r]=e=>w.raw(Buffer.from(JSON.stringify(e)))
}
const result=await bus.run();await assert.rejects(bus.run(),/spent-pair/)
assert.deepEqual(exits.sort(),['actor','partner'])
assert.equal(arms,mode==='before'?0:1)
assert.equal(seals,['before','issued','lost'].includes(mode)?0:1)
if(['late','foreign','reopen','repeat','abort','wrong','duplicate'].includes(mode)){
 assert.equal(result.host.transfer,null);assert(history.length<=31);assert(result.host.hold);return
}
if(mode==='stale'){assert.equal(emits,0);assert.equal(history.length,2);return}
if(!['prefix','reverse','earlyB'].includes(mode)){
 assert.equal(emits,0);assert.equal(result.host.transfer,null)
 assert.equal(result.host.stage,'pair-arm')
 assert.equal(checked,mode==='unverified'?1:0)
 return
}
assert.equal(checked,1)
assert.equal(result.host.stage,'read-refusal')
assert.equal(result.host.transfer,true)
assert.equal(result.host.duplicate,null)
assert.equal(result.records.actor,null)
assert.equal(result.records.partner.process_ended,true)
assert.equal(seen.size,36)
assert.equal(emits,9)
assert.deepEqual(exits.sort(),['actor','partner'])
}
for(const mode of ['prefix','before','issued','lost','tamper','unverified','stale','reverse','earlyB','late','foreign','reopen','repeat','abort','wrong','duplicate'])await run(mode)
console.log('joint worker + inventory + prefix fixture passed')
