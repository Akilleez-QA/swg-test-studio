// Synthetic, in-memory Palace observer and stock World ordering regression.
// The operator entry point is never imported. No peer implementation, input,
// user environment, live credentials, requests or asset path are used.
import test from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
import {isDeepStrictEqual} from 'node:util'
import {pathToFileURL} from 'node:url'
const base=new URL('../',import.meta.url)
const entry=new URL('ordinary_worker727.mjs',base)
const {bindPalace723}=await import(new URL('palace_peer723.mjs',base))
const {world766}=await import(new URL('fresh_input.mjs',base))
const {emptyOwner}=await import(new URL('tests/owner103.mjs',base))
const {wirePage,receipt,announcement,update,choice,info,chronicles}=await import(new URL('tests/notices113.mjs',base))
const root=process.env.STUDIO_TEST_LIBRARY
if(!root){
  test('pinned World requires STUDIO_TEST_LIBRARY',{skip:true},()=>{})
}else{
assert.ok(root&&root.startsWith('/'),'STUDIO_TEST_LIBRARY required')
const pins=JSON.parse(readFileSync(new URL('swg_test_studio/parity_modules.json',base)))
const sh=x=>createHash('sha256').update(x).digest('hex')
const digest=x=>sh(JSON.stringify(x))
for(const f of ['entities','world','login','world-messages','status']){
  const file='lib/'+f+'.js'
  assert.equal(sh(readFileSync(root+'/'+file)),pins[file])
}
const reader=await import(root+'/lib/login.js')
const {opcode}=reader
const wire=await import(root+'/lib/world-messages.js')
const entities=await import(root+'/lib/entities.js')
const pools=await import(root+'/lib/status.js')
function slice(s,a,b){
  const i=s.indexOf(a),j=s.indexOf(b,i+1)
  assert(i>=0&&j>i,a+'…'+b)
  return s.substring(i,j)
}
const factory=slice(readFileSync(entry,'utf8'),'const need=','await import(worker.href)')
const env={}
let source
Function('entry','globalThis','readFileSync','createHash','registerHooks','bindPalace723',
  factory.replace('import.meta.url','entry.href'))(entry,env,readFileSync,createHash,
  x=>{source=x.load(new URL('swg_test_studio/parity_worker.mjs',entry).href).source},bindPalace723)
// Exercise the generated hash checks and raw/ready/actor patches, but only
// to produce text: no actual transport, imports or process command stream.
const adapt=slice(source,'function loadLibrary(','  registerHooks({load(url, context, next)')
assert(!adapt.includes('import('))
const files=Function('pathToFileURL','readFileSync','createHash','check','world766',
  adapt+'return files}\nreturn loadLibrary')(pathToFileURL,readFileSync,createHash,assert.ok,world766)(root,pins,'fresh766')
const world=files.get(pathToFileURL(root+'/lib/world.js').href)
assert(world.includes('globalThis.studioGame.raw(packet,event)'))
const worldBody=world.slice(world.indexOf('export class World')).replace('export class World', 'class World')
const arm=slice(source,'async function start({root,','  const target = {host:')
const receiver=slice(source,'  let announcedObjects=false','  world.start({host:')
const loop=slice(source,'input.on(\'line\'', "input.on('close'")
const program=slice(source,'let samples=0','import { createHash')+
  slice(source,'let started = false','function loadLibrary(')+
  slice(source,'globalThis.studioActor =','async function start(')+
  arm+'const ticket={character:{id:profile.characterId},token:Buffer.alloc(0)}; expected=44463;\n'+
  receiver+'world.start(null,FakePeer)}\n const watchdog=undefined;\n'+loop+
  '\nreturn {start:cfg=>{started=true;return start(cfg)}}'
assert.doesNotMatch(program,/exchange\(|import\(|new GamePeer|new Socket/)
const actor='101',scene='terrain/tatooine.trn',apron=[-5870.891087,90.101901,-6204.990675]
const profile={characterId:actor,scene:'tatooine',username:'qa'+'x'.repeat(13)}
const task={kind:'ordinary',id:'Controller-P01-77',mode:'palace723',tester:'W8',slot:'qa01',
  cohort:'unclassified',plan_kind:'protocol',scope766:'C766AUTO',scene:profile.scene,
  actor_binding:digest(['object',actor]),profile:digest(profile),expires:Math.ceil(Date.now()/1000)+60,
  attempt:'1'.repeat(32),scope:digest(1),generation:digest(2),digest:digest(3),
  build:'4b785474b73291f98bab68e6987b63dd3abb91c006884e4ed31e8062b12f7755',
  setup:'3a89e0ffdc99c52b545698163b4df440231eb717cccfdf248f4d777feb16385f',
  player_utility:'897ae16265dd770372e1030d4d0ae3c7dbb379e74d1db64ecc97bc09f086cccb'}
const write=(n,m,x)=>{let b=Buffer.alloc(n);b[m](x);return b}
const i=x=>write(4,'writeUInt32LE',x),h=x=>write(2,'writeUInt16LE',x)
const id=x=>write(8,'writeBigInt64LE',BigInt(x)),f=x=>write(4,'writeFloatLE',x)
const c=(...parts)=>Buffer.concat(parts),text=x=>c(h(x.length),Buffer.from(x))
const packet=(name,...fields)=>c(h(fields.length+1),i(opcode(name)),...fields)
const load=(p,who=actor)=>packet('CmdStartScene',Buffer.of(0),id(who),text(scene),c(...p.map(f)),f(0))
const object=(n,p,t)=>packet('SceneCreateObjectByCrc',id(n),c(...[1,0,0,0,...p].map(f)),i(opcode(t)))
const parent=(n,to)=>packet('UpdateContainmentMessage',id(n),id(to),i(0))
const end=n=>packet('SceneEndBaselines',id(n))
const frame=(n,tag,k,b)=>packet('BaselinesMessage',id(n),Buffer.from(tag),Buffer.of(k),c(i(b.length),b))
const combat=c(h(18),i(0),h(0),i(0),h(0),Buffer.of(0),Buffer.alloc(36),h(1),i(0),h(0),h(0),Buffer.alloc(24),h(0),Buffer.alloc(8),i(0),Buffer.alloc(16))
const stance=c(h(19),Buffer.alloc(28),h(0),Buffer.alloc(24),Buffer.of(1,0,0),Buffer.alloc(16),id(0))
const journal=rev=>c(h(9),Buffer.alloc(44),i(0),i(rev),h(0))
const cookie='a'.repeat(32)
async function fixture(){
  const local={...env},events=[],sent=[]
  let port,rx,line
  class FakePeer {
    constructor(target,bus){assert.equal(target,null);port=bus;rx=bus.receive}
    send(packet){sent.push(packet.readUInt32LE(2))}
    close(){}
  }
  let now=0,pulse
  const World=Function('performance','globalThis','setInterval','clearInterval','EntityIndex','wire','LoginError',
    worldBody+'\nreturn World')({now:()=>now},local,fn=>{pulse=fn;return 0},()=>{},entities.EntityIndex,wire,reader.LoginError)
  const fake={stdin:{destroy(){}}}
  const shim={on:(type,fn)=>{assert.equal(type,'line');line=fn},close(){}}
  const stream=Function('globalThis','isDeepStrictEqual','input','mark','check','process',
    'pins','loadLibrary','FakePeer','World','pending766',program)(
    local,isDeepStrictEqual,shim,(event,detail={})=>events.push({event,...detail}),assert.ok,fake,
    pins,async()=>[{}, {World}, entities,reader,pools,wire],FakePeer,World,()=>undefined)
  await stream.start({root,hashes:pins,task,profile})
  port.open()
  rx(packet('ClientPermissionsMessage',Buffer.of(1)))
  const roster=(p,rev,custom={})=>{
    rx(object(actor,p,'object/creature/player/shared_human_male.iff'))
    rx(parent(actor,0))
    rx(frame(actor,'OERC',3,stance))
    rx(frame(actor,'OERC',4,emptyOwner()))
    rx(frame(actor,'OERC',6,combat))
    rx(end(actor))
    rx(object(102,p,'object/player/shared_player.iff'))
    rx(parent(102,actor))
    if(!custom.noJournal)rx(frame(102,'YALP',8,custom.broken?Buffer.of(0,0):journal(rev)))
    rx(end(102))
    rx(object(103,p,'object/tangible/inventory/shared_character_inventory.iff'))
    rx(parent(103,actor));rx(end(103))
    rx(packet('CmdSceneReady'))
    now+=1100; pulse()
  }
  const socket={remoteAddress:()=>({address:'127.0.0.1',port:44463}),address:()=>({port:1})}
  let serial=1
  const sample=()=>{
    const stamp=performance.now()+serial++
    local.studioSent(socket,stamp)
    return ()=>local.studioReply(socket,stamp)
  }
  return {rx,line,roster,sample,events,sent,names:()=>events.map(r=>r.event)}
}
const init=['connecting','authorizing','selecting','loading','ready','objects']
async function started(opts){
  const a=await fixture(),p=[3500,5,-4800]
  a.rx(load(p))
  a.roster(p,4,opts)
  assert.deepEqual(a.names(),init)
  a.line(cookie)
  return a
}
function quiet(a){
  assert.ok(a.sent.every(op=>['ClientIdMsg','SelectCharacter','CmdSceneReady','NewbieTutorialResponse'].some(k=>opcode(k)===op)))
}
async function reminder(after=[],blocked=null,initial=[announcement(11)]){
  const a=await started()
  const before=a.sample()
  for(const e of initial)a.rx(wirePage(e,opcode))
  quiet(a)
  a.rx(load(apron))
  for(const e of after)a.rx(Buffer.isBuffer(e)?e:wirePage(e,opcode))
  const during=a.sample()
  before();during()
  assert.deepEqual(a.names(),init)
  a.roster(apron,7)
  before();during()
  assert.deepEqual(a.names(),init)
  a.sample()()
  assert.deepEqual(a.events.at(-1),{event:'reply',challenge:cookie,port:1})
  a.line('b'.repeat(32));a.sample()()
  assert.deepEqual(a.names(),[...init,'reply','reply'])
  a.line('next {"op":"approach"}')
  await new Promise(setImmediate)
  const q=a.events.at(-1)
  if(blocked){
    assert.equal(q.event,'step')
    assert.equal(q.issue,'dialog-blocked')
    const [reason,template,callback,event]=blocked.split(' ')
    assert.deepEqual(q.dialog,{reason,template,callback,event})
    assert.equal(q.stage,'approach')
    assert.ok(!a.names().includes('quest_step'))
    quiet(a)
    return
  }
  assert.equal(q.event,'quest_step',JSON.stringify(q))
  assert.equal(q.action,'self')
  a.line('quest-reply '+JSON.stringify({serial:q.serial,pose:{scene,phase:'SITE',receipt:digest(5),local:apron,world:apron,
    yaw:0,posture:0,parent:'0',legacy:'absent',space:'absent'}}))
  await new Promise(setImmediate)
  const r=a.events.at(-1)
  assert.equal(r.event,'step');assert.equal('dialog' in r,false);assert.equal(r.issue,null);assert.equal(r.before.revision,7)
  assert.equal(r.cohort,'fresh')
  assert.equal(a.sent.filter(n=>n===opcode('CmdSceneReady')).length,2)
  quiet(a)
}

const stale=()=>{const e=update(announcement(11));e.commands[0].wide[0]='Different';return e}
const substituted=()=>{const e=announcement(22);e.commands[0].narrow[2]='Unknown';e.commands[1].narrow[2]='Unknown';return e}
const closed=n=>packet('SuiForceClosePage',i(n))
test('matching independent open veteran list across arrival',()=>reminder())
test('distinct display-only page and matching redundant update leave the list open',()=>reminder([info(12),update(info(12))]))
test('redundant same-page label across placement stays unchanged',()=>reminder([update(announcement(11))]))
test('server closure of an unrelated page leaves the list open',()=>reminder([closed(15)]))
test('server closure of the exact original page permits only fresh self',()=>reminder([closed(11)],null))
test('unknown second callback blocks even with verified list',()=>reminder([substituted()],'unknown-callback list other create'))
test('altered same-page content blocks',()=>reminder([stale()],'changed-page list veteran update'))
test('unbound update blocks',()=>reminder([update(announcement(21))],'unbound-update list none update'))
test('unrelated consequential choice blocks',()=>reminder([choice(13)],'consequential message voucher create'))
test('unrelated transfer blocks',()=>reminder([announcement(12,true)],'consequential list transfer create'))
test('duplicate page identifier blocks',()=>reminder([announcement(11)],'stale-or-duplicate list veteran create'))
test('different veteran reminder blocks',()=>reminder([announcement(22)],'stale-or-duplicate list veteran create'))
test('replacement of the exact original page after unsolicited close blocks',()=>reminder([closed(11),announcement(11)],'stale-or-duplicate list veteran create'))
test('unrelated exact A800 and independent list remain untouched',()=>{
  const reset=receipt(44)
  reset.commands[2].wide[0]='@spam:expertise_reset_from_changes'
  return reminder([reset])
})

test('login page IDs stay reserved across exact closes, even without a prior create',()=>
  reminder([closed(59),info(59)],'stale-or-duplicate message display create'))
test('a malformed reminder has no authority even as the first page',()=>{
  const bad=announcement(11)
  bad.commands.at(-1).wide[0]='other'
  return reminder([],'unknown-or-interactive list veteran create',[bad])
})
test('mixed callbacks block and expose only category labels',()=>{
  const bad=announcement(12)
  bad.commands[1].narrow[2]='PrivateSyntheticCallback'
  return reminder([bad],'mixed-subscriptions list mixed create')
})

test('verified Chronicles and veteran remain untouched on opposite sides of placement',()=>
  reminder([chronicles(6)]))
test('an altered Chronicles layout cannot enter the site',()=>{
  const bad=chronicles(6)
  bad.commands[2].wide[0]='true'
  return reminder([bad],'producer-mismatch message chronicles create')
})
}
