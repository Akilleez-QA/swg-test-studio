// No live credentials, profiles, transport, servers or operator actions.
// The two unmodified World state machines receive only in-memory test frames.
import {createHash} from 'node:crypto'
import {registerHooks} from 'node:module'
import {readFileSync} from 'node:fs'
import {pathToFileURL} from 'node:url'
import assert from 'node:assert/strict'
import test from 'node:test'
import {wire825} from '../fire825.mjs'

const root=new URL('../',import.meta.url)
const {owners838,world838}=await import('../owners838.mjs')
const sha=b=>createHash('sha256').update(b).digest('hex')
const pin=a=>sha(JSON.stringify(a))
const hashes=JSON.parse(readFileSync(new URL('swg_test_studio/parity_modules.json',root)))
const file=n=>pathToFileURL(process.env.STUDIO_TEST_LIBRARY+'/lib/'+n+'.js').href
for(const n of ['world','status','login','entities','world-messages'])
  assert.equal(sha(readFileSync(new URL(file(n)))),hashes['lib/'+n+'.js'])
const hook=registerHooks({load(url,c,next){
  if(url===file('world')||url===file('world-messages')){
    const source=readFileSync(new URL(url),'utf8')
    return {format:'module',source:url===file('world')?world838(source):wire825(source),shortCircuit:true}
  }
  return next(url,c)
}})
const reader={...await import(file('login')),...await import(file('status'))}
const {EntityIndex}=await import(file('entities')),wire=await import(file('world-messages'))
const {World}=await import(file('world'))
hook.deregister()

class Memory {
  constructor(_,options){Object.assign(this,options);this.sent=[]}
  send(packet){this.sent.push(packet)}
  close(){}
}
const {opcode}=reader
const ids={actor:'4001187712345',partner:'4001187712368'}
const roles=['actor','partner'],cmd='me_hot_ae_1',selector='terrain/tatooine.trn'
const cat=(...rows)=>Buffer.concat(rows)
const u=(n,k=4)=>{const b=Buffer.alloc(k);b.writeUIntLE(n,0,k);return b}
const w=n=>u(n,2),tag=n=>u(n,1)
const id=n=>{const b=Buffer.alloc(8);b.writeBigInt64LE(BigInt(n));return b}
const f=n=>{const b=Buffer.alloc(4);b.writeFloatLE(n);return b}
const text=v=>cat(w(v.length),Buffer.from(v)),ref=(v='',k='')=>cat(text(v),u(0),text(k))
const zero=u(0),pair=id(0),xyz=pos=>cat(...pos.map(f))
const msg=(name,...rest)=>cat(w(1+rest.length),u(opcode(name)),...rest)
const ct=(role,key,flags,...body)=>cat(w(5),u(opcode('ObjControllerMessage')),u(flags),u(key),id(ids[role]),zero,...body)
const actor=(k,p)=>msg('SceneCreateObjectByCrc',id(ids[k]),xyz([0,0,0,1]),xyz(p),u(7))
const scene=(k,p)=>msg('CmdStartScene',tag(0),id(ids[k]),text(selector),xyz(p),f(0))
const frame=(k,n,body,delta=false)=>msg(delta?'DeltasMessage':'BaselinesMessage',id(ids[k]),Buffer.from('OERC'),tag(n),cat(u(body.length),body))
const pools=(k,hp,revision)=>frame(k,6,cat(w(1),w(21),u(1),u(revision),tag(2),w(0),u(hp)),true)
const transform=(k,p)=>ct(k,113,11,zero,u(1),xyz([0,0,0,1]),xyz(p))
const patch=(k,ability)=>frame(k,4,cat(w(1),w(14),u(1),u(3),tag(0),text(ability),u(1)),true)
const part=cat(pair,ref(),zero)
function prose(key){
  const b=cat(tag(1),u(0xffffffff),ref('healing',key),part,part,part,u(180),zero,tag(0))
  return cat(u(1+Math.ceil(b.length/2)),w(b.length%2),b,Buffer.alloc(b.length%2))
}
let serial=0
function run(t,options={}){
  const attempt=pin(++serial).slice(0,32),generation=pin('generation'),scope=pin('scope')
  const task={id:'Controller-P09-400',tester:'W2',generation,attempt,authorization_sha:scope,
    bindings:{actor:'qa01',partner:'qa02'},scene:'tatooine',profiles:{},births:{}}
  const events={},tasks={},worlds={},peers={},calls=[]
  const expires=Math.floor(Date.now()/1000)+180
  for(const k of roles){
    const actor_binding=pin(['object',ids[k]]),slot=task.bindings[k]
    const p=task.profiles[k]={characterId:ids[k],scene:task.scene,username:'qa'+k[0].repeat(13)}
    task.births[k]={attempt,slot,actor:'actor_'+actor_binding,profile:pin(p),account:'account_'+pin(['user',p.username]),
      status:'created',roster_confirmed:true,created_ms:Date.now()-1000,creation_receipt_sha:pin(k)}
    const binds={id:task.id,tester:'W2',slot,attempt,scope,generation,digest:pin(slot),actor_binding}
    tasks[k]={...binds,kind:'ordinary',mode:'burst400',role:k,plan_kind:'protocol',scene:task.scene,
      scope766:'C766AUTO',expires,profile:pin(p),build:pin('build'),setup:pin('setup'),player_utility:pin('class')}
    events[k]={...binds,control:'enter-world',event:'keypress',source:'tester',processed:Date.now()}
    worlds[k]=new World({character:{id:ids[k]},token:Buffer.alloc(0)},()=>{},()=>{})
  }
  options.alter?.(tasks,events)
  const cb=owners838({task,tasks,events,worlds,reader,EntityIndex,wire,guard:(phase,data)=>{
    calls.push(phase);return phase!==options.deny
  },peerBound:(k,p)=>{assert(p instanceof Memory);peers[k]=p}})
  t.after(()=>{cb.close();for(const w of Object.values(worlds))w.close()})
  const emit=(k,...args)=>args.forEach(p=>peers[k].receive(p))
  const boot=(k,p,learned=false,abilities=learned?[cmd,'me_hot_1']:[])=>{
    const level=learned?34:4
    emit(k,scene(k,p),actor(k,p),
      frame(k,3,cat(w(19),Buffer.alloc(28),w(0),Buffer.alloc(24),Buffer.of(1,0,0),Buffer.alloc(24))),
      frame(k,4,cat(w(16),Buffer.alloc(72),u(abilities.length),u(abilities.length),
        ...abilities.map(s=>cat(tag(0),text(s),u(1))),u(0))),
      frame(k,6,cat(w(23),zero,pair,tag(0),pair,zero,pair,pair,pair,w(level),zero,w(0),w(0),pair,pair,
        pair,w(0),pair,zero,pair,pair,tag(0),zero,zero,u(3),u(7),u(1800),zero,u(1000),
        u(3),u(4),u(1800),zero,u(1500))),
      msg('SceneEndBaselines',id(ids[k])),msg('CmdSceneReady'))
    worlds[k].tick(performance.now()+1200)
  }
  for(const k of roles){
    worlds[k].start({},Memory)
    peers[k].open()
    emit(k,msg('ClientPermissionsMessage',tag(1)))
    boot(k,[100,3,90])
  }
  const medicSHA=pin('m'),allySHA=pin('a'),pairSHA=sha('B825|'+medicSHA+'|'+allySHA+'|2484|4775')
  const issued_ms=Date.now()-100,expires_ms=issued_ms+180000
  const ready=(g,out=false)=>{
    const sequence=g.sequence,step=g.step,arm_sha=pin('arm'+step),ended=out?pin('expiry'):'-',prior=pin('prior'+step)
    return {attempt,generation,authorization_sha:scope,sequence,step,prior,ended,arm_sha,peer_sha:pin('peers'+step),
      go:{sequence,arm_sha,medic_ready_sha:pin('rm'+step),ally_ready_sha:pin('ra'+step)},receipt_sha:pin('go'+step),
      medic:ids.actor,ally:ids.partner,medic_xyz:[2484,2,4775],ally_xyz:[2484,2,out?4795:4785],
      medicSHA,allySHA,pair:pairSHA,x:2484,z:4775,intent:sha([pairSHA,out?11:6,step,prior,ended].join('|')),
      issued_ms,expires_ms,command:cmd,rank:1,radius:15,max_range:48,distance:out?20:10,
      medic_health:1080,ally_health:1080,medic_max:1800,ally_max:1800,
      medic_health_regen:0,ally_health_regen:0,action:1000}
  }
  function inside(){
    assert(cb.status().eligible,JSON.stringify(cb.status()))
    const r=ready(cb.reserve())
    assert.equal(cb.status(r).settled,false)
    boot('actor',r.medic_xyz,true)
    boot('partner',r.ally_xyz)
    for(const k of roles)emit(k,pools(k,1080,8))
    assert(cb.status(r).settled,JSON.stringify(cb.status(r)))
    return r
  }
  function measure(g,out=false){
    const seq=g.sequence
    emit('actor',ct('actor',279,11,u(seq),zero,zero,zero),
      ct('actor',1096,11,tag(4),u(seq),u(opcode(cmd)),u(opcode('me_hot')),zero,f(10)))
    for(const k of (out?['actor']:roles)){
      const medical=name=>ct('actor',308,27,tag(2),id(ids.actor),Buffer.alloc(12),id(ids[k]),Buffer.alloc(12),prose(name),Buffer.alloc(3),u(14))
      for(let i=0;i<2;i++){
        emit(k,pools(k,1260+i*180,(out?12:9)+i),
          ct(k,445,11,id(ids[k]),ref(),prose('heal_fly'),f(2),Buffer.alloc(3),u(512)),medical('perform_heal_damage_success'))
        if(!i)emit(k,medical('perform_me_hot_ae_1_success'))
      }
    }
    const server={kind:'coverage',generation,scene:'tatooine',sequence:seq,caster:ids.actor,
      selected:ids.partner,preArea:ids.partner,crc:opcode(cmd),radius:15,maxRange:48,distance:out?20:10,
      noOtherHealing:true,complete:true,terminated:true,friendlyEligible:true,lineOfSight:true,
      applied:out?[ids.actor]:[ids.actor,ids.partner]}
    return cb.finish({server,ended:out?undefined:pin('expiry')})
  }
  function commands(k){return peers[k].sent.filter(b=>b.length>14&&b.readUInt32LE(2)===opcode('ObjControllerMessage')&&b.readUInt32LE(10)===278)}
  return {cb,peers,emit,boot,ready,inside,measure,commands,calls}
}

test('two independent owner streams and same-peer reload, then measured non-forced ally arrival',t=>{
  const {cb,peers,emit,ready,inside,measure,commands,calls}=run(t)
  const g=cb.begin(inside())
  assert(g,JSON.stringify(cb.status()))
  assert(cb.issue(g))
  const first=measure(g)
  assert.equal(first.stage,'outside',JSON.stringify(first))
  const r=ready(cb.reserve(),true)
  assert(!cb.status(r).settled)
  for(const k of roles)emit(k,pools(k,1080,11))
  assert(!cb.status(r).settled)
  emit('partner',transform('partner',r.ally_xyz))
  assert(cb.status(r).settled)
  const g2=cb.begin(r)
  assert(cb.issue(g2))
  const out=measure(g2,true)
  assert.equal(out.measured,true,JSON.stringify(out))
  assert.deepEqual(out.casts.map(c=>c.excluded),[[],['ally']])
  assert.equal(commands('partner').length,0)
  assert.deepEqual(commands('actor').map(b=>b.readUInt32LE(26)),[0x40000020,0x40000040])
  assert(commands('actor').every(b=>String(b.readBigInt64LE(34))===ids.partner))
  for(const k of roles)assert.equal(peers[k].sent.filter(p=>p.readUInt32LE(2)===0x173b91c2).length,1)
  for(const id of Object.values(ids))assert(!JSON.stringify(out).includes(id))
  assert.deepEqual(calls,['ready','issue','finish','ready','issue','finish'])
})
test('a replacement or new scene after the first real end cannot continue',t=>{
  const {cb,inside,measure,ready,emit,commands}=run(t)
  const g=cb.begin(inside())
  assert(cb.issue(g))
  measure(g)
  const r=ready(cb.reserve(),true)
  emit('partner',scene('partner',r.ally_xyz))
  assert.equal(cb.status().phase,'stopped')
  assert.equal(cb.begin(r),null)
  assert.equal(commands('actor').length,1)
})
test('admin change disqualifies the same pre-issue owner',t=>{
  const {cb,inside,emit,commands}=run(t)
  const g=cb.begin(inside())
  emit('actor',patch('actor','admin'))
  assert(!cb.issue(g))
  assert.equal(commands('actor').length,0)
})
test('missing real owner entry cannot enable the binding',t=>{
  assert.throws(()=>run(t,{alter:(tasks,events)=>events.partner.actor_binding=tasks.actor.actor_binding}))
})
test('denied response never sends',t=>{
  const {cb,inside,commands}=run(t,{deny:'issue'})
  const g=cb.begin(inside())
  assert(!cb.issue(g))
  assert.equal(commands('actor').length,0)
})
test('substituted target consumes the pending gate with no command',t=>{
  const {cb,inside,commands}=run(t)
  const g=cb.begin(inside())
  assert(!cb.issue({...g,target:ids.actor}))
  assert(!cb.issue(g))
  assert.equal(commands('actor').length,0)
})
test('stale self motion and negative sync cannot satisfy the next placement',t=>{
  const {cb,inside,measure,ready,emit,commands}=run(t)
  const g=cb.begin(inside())
  assert(cb.issue(g))
  assert.equal(measure(g).stage,'outside')
  const motion=(p,n)=>msg('UpdateTransformMessage',id(ids.partner),cat(...p.map(x=>w(x*4))),u(n),tag(0),tag(0))
  emit('partner',motion([2484,2,4785],7))
  const r=ready(cb.reserve(),true)
  for(const k of roles)emit(k,pools(k,1080,11))
  emit('partner',motion(r.ally_xyz,6),ct('partner',113,11,zero,u(0xffffffff),xyz([0,0,0,1]),xyz(r.ally_xyz)))
  assert.equal(cb.status(r).settled,false)
  emit('partner',motion(r.ally_xyz,8))
  assert.equal(cb.status(r).settled,true)
  assert.equal(commands('actor').length,1)
})
test('genuine owner command and pool deltas suffice without reloading either peer',t=>{
  const {cb,ready,emit,commands}=run(t)
  const r=ready(cb.reserve())
  emit('actor',transform('actor',r.medic_xyz),
    frame('actor',6,cat(w(1),w(8),w(34)),true),
    frame('actor',4,cat(w(1),w(14),u(2),u(2),tag(0),text(cmd),u(1),tag(0),text('me_hot_1'),u(1)),true))
  emit('partner',transform('partner',r.ally_xyz))
  for(const k of roles)emit(k,pools(k,1080,8))
  assert.equal(cb.status(r).settled,true,JSON.stringify(cb.status(r)))
  const g=cb.begin(r)
  emit('partner',pools('partner',1081,9))
  assert.equal(!!cb.issue(g),false)
  assert.equal(commands('actor').length,0)
})
