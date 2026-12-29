import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
import {readFileSync} from 'node:fs'
import {pathToFileURL} from 'node:url'
const lib=process.argv[2], base=process.argv[3]
const {mission367}=await import('./mission1192.mjs')
const {default:release}=await import('./release1198.mjs')
const {EntityIndex}=await import(pathToFileURL(lib+'/entities.js'))
const {parseWorld}=await import(pathToFileURL(lib+'/world-messages.js'))
const reader={...await import(pathToFileURL(lib+'/login.js')),readPool:(await import(pathToFileURL(lib+'/status.js'))).readPool}
const {opcode}=reader
const sha=s=>createHash('sha256').update(s).digest('hex')
const actor='9007199254741991',target='9007199254742907',bag='11'
const xyz=[3528,5,-4804],point=[3528,5,-4801],peer={}
const terminal='object/tangible/terminal/shared_terminal_mission_entertainer.iff'
const player='object/player/shared_player.iff',pack='object/tangible/mission_bag/shared_mission_bag.iff'
const names=new Map([terminal,player,pack].map(t=>[opcode(t),t]))
const index=new EntityIndex(v=>names.get(v)??v),sent=[]
const t={id:'Controller-P13-367',mode:'entertainer367',tester:'W3',kind:'ordinary',plan_kind:'protocol',scene:'tatooine',scope766:'C766AUTO',slot:'qa03',attempt:'a'.repeat(32),generation:sha('generation'),scope:sha('scope'),expires:Math.floor(Date.now()/1000)+100,actor_binding:sha(JSON.stringify(['object',actor])),player_utility:release.player_utility}
const receipt={scene:'tatooine',actor,recipe:t.mode,generation:t.generation,attempt:t.attempt,fixture:'birth1391',observed_ms:Date.now(),until_ms:Date.now()+29000,target,range:3,parent:'0',actor_xyz:xyz,world_xyz:xyz,target_xyz:point,target_world_xyz:point,level:90,profession:'entertainer_1a',solo:true,posture:0,specialty:'intEntertainer',template:'object/tangible/terminal/terminal_mission_entertainer.iff'}
const current=()=>({peer,epoch:1,scene:'terrain/tatooine.trn',actor,terminal:receipt,connected:true,ready:true,ordinary:true,piloting:false,combat:false,posture:0,alive:true,clear:true,parent:'0',position:xyz})
const api=mission367({task:t,actor,index,reader,current,guard:()=>true,send:p=>{sent.push(p);return true}})
function feed(p){
 const e=parseWorld(p,{id:actor})
 if(e?.id)index.apply(e)
 api.receive(p,e)
}
const fixture=readFileSync(base+'/tests/packets1189.fixture.mjs','utf8')
const take=(a,b)=>fixture.slice(fixture.indexOf(a),fixture.indexOf(b,fixture.indexOf(a)))
const primitives=take('const z=n=>','const menu=')+take('const frame=','const terminal=')+take('const mission=','let count=')+take('  function spawn(','  function item(')
const run=Function('opcode','actor','target','bag','xyz','point','feed','api','assert','receipt','sent','terminal','player','pack','mode',primitives+`
api.receive(Buffer.alloc(6),{type:'scene',scene:'terrain/tatooine.trn'})
spawn(actor,1,null,xyz)
feed(frame(actor,'OERC',6,combat()));end(actor)
spawn('83',opcode(player),actor)
feed(base('83','YALP',...prefix,u(0),u(0),text('x'),u(0),u(0),u(0),text('entertainer_1a'),u(0),u(0),id(0),u(0),z(8),z(8),b(0),b(0)));end('83')
spawn(bag,opcode(pack),actor);end(bag)
for(const [k,v,c] of [['90',100,dancer],['91',5600,musician]]){
 spawn(k,1,bag);feed(mission(k,v,c));end(k)
}
spawn(target,opcode(terminal),null,point)
const visible=()=>feed(base(target,'ONAT',...prefix,u(0),h(0),z(8),u(0),u(1),u(0),u(1),b(1)))
if(mode!=='missing')visible()
if(mode!=='no-end')end(target)
if(mode==='duplicate')visible()
if(mode==='retired'){feed(msg('SceneDestroyObject',id(target)));spawn(target,opcode(terminal),null,point);visible();end(target)}
if(mode==='hidden')feed(delta(target,'ONAT',3,cat(h(12),b(0))))
if(mode==='expired')receipt.until_ms=Date.now()-1
if(mode==='old')receipt.target='6076126'
if(mode==='wrong')receipt.generation='1'.repeat(64)
if(mode==='parent')feed(msg('UpdateContainmentMessage',id(target),id(actor),u(1)))
if(mode==='position')receipt.target_xyz=[3529,5,-4801]
if(!['ok','lost','equal'].includes(mode)){assert.equal(api.status().ready,false);assert.throws(()=>api.request());assert.equal(sent.length,0);return}
assert.equal(api.status().ready,true,JSON.stringify(api.status()))
api.request();assert.throws(()=>api.request())
assert.equal(sent.length,1);assert.equal(sent[0].readUInt32LE(10),245);assert.equal(sent[0].readBigInt64LE(28),BigInt(target))
if(mode==='lost')feed(msg('SceneDestroyObject',id(target)))
feed(delta('90','OSIM',3,cat(h(13),u(6)),cat(h(8),u(5550)),cat(h(14),u(dancer))))
feed(delta('91','OSIM',3,cat(h(14),u(musician)),cat(h(13),u(7)),cat(h(8),u(mode==='equal'?5550:5750))))
const result=api.finish()
if(mode==='lost')assert.ok(result.issue)
else assert.deepEqual(result,{attempted:true,sent:true,issue:null,level:90,solo:true,measured:true,sequence:2,dancer:5550,musician:mode==='equal'?5550:5750,matched:true})
`)
run(opcode,actor,target,bag,xyz,point,feed,api,assert,receipt,sent,terminal,player,pack,process.argv[4])
