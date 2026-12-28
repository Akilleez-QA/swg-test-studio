import assert from 'node:assert/strict'
import test from 'node:test'
import {createHash} from 'node:crypto'
import {registerHooks} from 'node:module'
import {readFileSync} from 'node:fs'
import {pathToFileURL} from 'node:url'
import {pair825,wire825} from '../fire825.mjs'

if(!process.env.STUDIO_TEST_LIBRARY) test('Needs pinned library',{skip:true},()=>{})
else {
const sha=b=>createHash('sha256').update(b).digest('hex')
const pin=x=>sha(JSON.stringify(x))
const base=pathToFileURL(process.env.STUDIO_TEST_LIBRARY+'/lib/')
const file=n=>new URL(n+'.js',base)
for(const [k,digest] of [
  ['login','45d4fc5ecdb5e1a4e8aea77eabd21793f4791d31f647b7df5be7649ce7d6185a'],
  ['status','e71b946828deb55adec76975d8128d9c8c3652c3c77db4d9da8c71c5656527eb']])
  assert.equal(sha(readFileSync(file(k))),digest)
const {Reader,opcode}=await import(file('login'))
const source=wire825(readFileSync(file('world-messages'),'utf8'))
const hook=registerHooks({load(url,ctx,next){
  return url===file('world-messages').href?{format:'module',source,shortCircuit:true}:next(url,ctx)
}})
const wire=await import(file('world-messages'))
hook.deregister()

// Synthetic CM308, CM445 and CREO6 fixture layout adapted from W2/A825/framing.mjs.
// Never create a socket, client, authorization or operator file.
const atom=(n,k=4)=>{const b=Buffer.alloc(k);b.writeUIntLE(n,0,k);return b}
const f=value=>{const b=Buffer.alloc(4);b.writeFloatLE(value);return b}
const net=value=>{const b=Buffer.alloc(8);b.writeBigUInt64LE(BigInt(value));return b}
const join=(...a)=>Buffer.concat(a)
const u=n=>atom(n,2),byte=n=>atom(n,1)
const str=x=>join(u(x.length),Buffer.from(x)),ref=(a='',b='')=>join(str(a),atom(0),str(b))
const part=join(net(0),ref(),atom(0))
function oob(key,value){
  const p=join(byte(1),atom(0xffffffff),ref('healing',key),part,part,part,atom(value),f(0),byte(0))
  const pad=p.length%2
  return join(atom(1+Math.ceil(p.length/2)),u(pad),p,Buffer.alloc(pad))
}
const command='me_hot_ae_1',medic='975310100121',ally='975310200351',ids={medic,ally}
const ctl=(code,who,flags,...args)=>join(u(5),atom(opcode('ObjControllerMessage')),atom(flags),atom(code),net(who),f(0),...args)
const medical=(who,key)=>ctl(308,medic,27,byte(2),net(medic),Buffer.alloc(12),net(who),Buffer.alloc(12),oob(key,180),Buffer.alloc(3),atom(14))
const fly=who=>ctl(445,who,11,net(who),ref(),oob('heal_fly',180),f(2),Buffer.alloc(3),atom(512))
function delta(id,revision,value){
  const body=join(u(1),u(21),atom(1),atom(revision),byte(2),u(0),atom(value))
  return join(u(5),atom(opcode('DeltasMessage')),net(id),Buffer.from('OERC'),byte(6),atom(body.length),body)
}
function fixture(options={}){
  const generation=pin('generation'),attempt='5'.repeat(32),authorization_sha=pin('authorization')
  const task={id:'Controller-P09-400',tester:'W2',scene:'tatooine',generation,attempt,authorization_sha,
    bindings:{actor:'qa01',partner:'qa02'},profiles:{},births:{}}
  for(const [i,k] of ['actor','partner'].entries()){
    const characterId=i?ally:medic,username='qa'+(i?'b':'a').repeat(13)
    const p=task.profiles[k]={characterId,scene:'tatooine',username}
    task.births[k]={attempt,slot:task.bindings[k],status:'created',created_ms:Date.now()-20,roster_confirmed:true,
      profile:pin(p),actor:'actor_'+pin(['object',characterId]),account:'account_'+pin(['user',username]),
      creation_receipt_sha:pin(k)}
  }
  options.change?.(task)
  const peer=(id,z)=>({ordinary:true,eligible:true,x:2484,y:40,z,exterior:true,learned:new Map([[command,1],['me_hot_1',1]]),
    self:{ready:true,present:true,id,life:3,attributes:{values:[1080,0,1000],revision:11},
      maxAttributes:{values:[1800,0,2000],revision:6}}})
  const x={scene:'tatooine',generation,selected:ally,isolated:true,friendlyEligible:true,lineOfSight:true,
    cleanModifiers:true,cooldownReady:true,priorEffectsClear:true,medic:peer(medic,4775),ally:peer(ally,4785)}
  let sequence=5
  const sent=[],calls=[]
  const inputs={task,Reader,opcode,wire,current:()=>x,next:()=>sequence+1,
    guard:(phase,check)=>{calls.push(phase);return phase!==options.deny},
    send:(packet,n)=>{
      sent.push(packet)
      assert.equal(n,++sequence|0x40000000)
      if(options.uncertain)throw Error('lost')
      return true
    }}
  const api=pair825(inputs)
  const issued_ms=Date.now()-5,expires_ms=issued_ms+180000
  const medicSHA=pin('permit 1'),allySHA=pin('permit 2'),ended=pin('first expiry')
  const pair=sha(['B825',medicSHA,allySHA,2484,4775].join('|'))
  function ready(second=false){
    const step=second?'ready-out':'ready-in',prior=pin('verified parent '+step),e=second?ended:'-'
    const intent=sha([pair,second?11:6,step,prior,e].join('|'))
    const arm_sha=pin("arm "+step),seq=(sequence+1)|0x40000000
    const go={arm_sha,sequence:seq,medic_ready_sha:pin(step+"m"),ally_ready_sha:pin(step+"a")}
    return {go,arm_sha,peer_sha:pin("peer "+step),sequence:seq,medic,ally,
      medic_xyz:[2484,40,4775],ally_xyz:[2484,40,second?4795:4785],
      attempt,generation,authorization_sha,medicSHA,allySHA,x:2484,z:4775,step,pair,prior,ended:e,intent,
      issued_ms,expires_ms,receipt_sha:pin(step),command,rank:1,radius:15,max_range:48,distance:second?20:10,
      medic_health:1080,medic_max:1800,ally_health:1080,ally_max:1800,action:1000,medic_health_regen:0,ally_health_regen:0}
  }
  function outside(){
    x.priorEndObserved=true
    x.ally.z=4795
    for(const role of ['medic','ally']){
      x[role].self.attributes.values[0]=1080
      x[role].self.attributes.revision++
    }
    return ready(true)
  }
  function effect(gate,opts={}){
    const n=gate.sequence,second=gate.step==='ready-out'
    api.medic(ctl(279,medic,11,atom(n),f(.25),atom(0),atom(0)))
    api.medic(ctl(1096,medic,11,byte(4),atom(n),atom(opcode(command)),atom(opcode('me_hot')),f(0),f(10)))
    const applied=second&&!opts.both?[medic]:[medic,ally]
    for(const id of applied){
      const role=id===medic?'medic':'ally'
      const hp=x[role].self.attributes
      const copy=k=>{
        const frame=medical(id,k)
        api[role](frame)
        if(id===ally)api.medic(frame)
      }
      for(let i=0;i<(opts.noTick?1:2);i++){
        hp.values[0]+=180; hp.revision++
        api[role](delta(id,hp.revision,hp.values[0]))
        api[role](fly(id))
        copy('perform_heal_damage_success')
        if(i===0)copy('perform_me_hot_ae_1_success')
      }
    }
    return {server:{kind:'coverage',generation,scene:x.scene,sequence:n,crc:opcode(command),caster:medic,
      selected:ally,preArea:ally,radius:15,maxRange:48,distance:second?20:10,friendlyEligible:true,lineOfSight:true,
      applied,complete:true,noOtherHealing:true,terminated:true},ended:second?undefined:ended}
  }
  const first=()=>{
    const gate=api.begin(ready())
    assert.ok(api.issue(gate))
    return api.finish(effect(gate))
  }
  return {api,task,x,sent,calls,ready,outside,effect,first}
}
test('W3 ready-in/out, exact Medic command to same ally, W2 effects and genuine negative coverage',()=>{
  const f=fixture()
  assert.equal(f.first().stage,'outside')
  const gate=f.api.begin(f.outside())
  assert.ok(f.api.issue(gate))
  const r=f.api.finish(f.effect(gate))
  assert.equal(r.issue,null)
  assert.equal(r.stage,'done')
  assert.equal(r.measured,true)
  assert.equal(r.sent,2)
  assert.deepEqual(r.casts.map(c=>c.applied),[['medic','ally'],['medic']])
  assert.deepEqual(r.casts.map(c=>c.excluded),[[],['ally']])
  assert.equal(r.casts[0].players.ally.tick.heal_delta,180)
  assert.equal(r.casts[0].players.medic.initial.heal_delta,180)
  assert.equal(r.casts[1].players.ally.initial,null)
  for(const [i,p] of f.sent.entries()){
    assert.equal(p.readBigInt64LE(14),BigInt(medic))
    assert.equal(p.readBigInt64LE(34),BigInt(ally))
    assert.equal(p.readUInt32LE(30),1120184167)
    assert.equal(p.readUInt32LE(26),0x40000006+i)
  }
  assert.deepEqual(f.calls,['ready','issue','finish','ready','issue','finish'])
  assert.equal(f.api.begin(f.ready()),null)
  assert.equal(f.api.issue(gate),false)
  assert.equal(f.sent.length,2)
  for(const secret of [medic,ally,'qaaaaaaaaaaaaaa',gate.scope,gate.intent,gate.stamp,gate.receipt,gate.pair])
    assert(!JSON.stringify(r).includes(secret))
})
test('one actor, one account, substituted role, birth or profile never binds',()=>{
  for(const change of [t=>t.bindings.actor='qa02',t=>t.tester='W3',t=>t.profiles.actor.characterId=ally,
    t=>t.births.partner.account=t.births.actor.account,t=>t.births.partner.attempt='f'.repeat(32),
    t=>t.births.actor.roster_confirmed=false,t=>t.births.actor.profile=pin('alternate'),
    t=>delete t.births.actor.creation_receipt_sha,t=>t.profiles.actor.extra='field',
    t=>t.births.actor.creation_receipt_sha=t.births.partner.creation_receipt_sha])
    assert.throws(()=>fixture({change}))
})
test('original two raw creation records bind only under the current host check',()=>{
  const change=t=>{for(const b of Object.values(t.births))delete b.creation_receipt_sha}
  const f=fixture({change})
  assert.equal(f.first().stage,'outside')
  const denied=fixture({change,deny:'ready'})
  assert.equal(denied.api.begin(denied.ready()),null)
})
test('setup envelope, authority, ordered phase, deadline and actual pools must agree',()=>{
  for(const diff of [{command:'me_hot_1'},{action:674},{step:'ready-out'},{intent:pin('other arm')},
    {generation:pin('other')},{expires_ms:Date.now()-1},{medic_health_regen:1},{ally_health:1079},
    {distance:16},{radius:20},{ally_max:1820},{x:6272},{ended:pin('premature')}]) {
    const f=fixture()
    assert.equal(f.api.begin({...f.ready(),...diff}),null)
    assert.equal(f.api.begin(f.ready()),null)
    assert.equal(f.sent.length,0)
  }
})
test('changed pose, pool, selection, learned command, role, scope or reply stops the pending arm',()=>{
  for(const affect of [(f,g)=>g.target=medic,f=>f.x.ally.z+=1,f=>f.x.medic.ordinary=false,
    f=>f.x.medic.self.attributes.revision++,f=>f.x.selected=medic,
    f=>f.x.medic.learned.delete(command),f=>f.task.tester='W3',f=>f.x.ally.self.life++]) {
    const f=fixture(),g=f.api.begin(f.ready())
    affect(f,g)
    assert.equal(f.api.issue(g),false)
    assert.equal(f.sent.length,0)
  }
})
test('denied permission and uncertain delivery never permit another send',()=>{
  for(const options of [{deny:'ready'},{deny:'issue'},{uncertain:true}]){
    const f=fixture(options),g=f.api.begin(f.ready())
    assert.equal(f.api.issue(g),false)
    assert.equal(f.api.begin(f.ready()),null)
    assert.equal(f.api.report().issue_uncertain,!!options.uncertain)
    assert.equal(f.sent.length,options.uncertain?1:0)
  }
})
test('absent tick, mixed coverage, earlier self substitution or missing termination stop before second cast',()=>{
  for(const flags of [{noTick:true},{complete:false},{preArea:medic},{terminated:false},{noOtherHealing:false},
    {sequence:1},{lineOfSight:false},{applied:[medic]},{missingEnd:true}]){
    const f=fixture(),g=f.api.begin(f.ready())
    assert(f.api.issue(g))
    const proof=f.effect(g,flags)
    Object.assign(proof.server,flags)
    if(flags.missingEnd)delete proof.ended
    const r=f.api.finish(proof)
    assert(!r.measured)
    assert.equal(f.api.begin(f.outside()),null)
    assert.equal(f.sent.length,1)
  }
})
test('actual outside inclusion is retained, never replaced with an expected exclusion',()=>{
  const f=fixture()
  f.first()
  const gate=f.api.begin(f.outside())
  assert(f.api.issue(gate))
  const r=f.api.finish(f.effect(gate,{both:true}))
  assert.deepEqual(r.casts[1].applied,['medic','ally'])
  assert.deepEqual(r.casts[1].excluded,[])
  assert.equal(r.casts[1].players.ally.tick.heal_delta,180)
})
test('no stale owner, wrong anchor or missing first expiry can re-arm',()=>{
  for(const change of [f=>f.x.ally.self.life++,f=>f.x.priorEndObserved=false,
    f=>f.x.medic.x+=.1,f=>f.x.medic.self.attributes.values[2]=674]){
    const f=fixture()
    f.first()
    const ready=f.outside()
    change(f)
    assert.equal(f.api.begin(ready),null)
    assert.equal(f.sent.length,1)
  }
})
test('transient movement or lost ownership interrupts coverage permanently',()=>{
  for(const field of ['x','life','ordinary']){
    const f=fixture(), g=f.api.begin(f.ready())
    assert(f.api.issue(g))
    const obj=field==='life'?f.x.ally.self:f.x.ally, old=obj[field]
    obj[field]=field==='ordinary'?false:old+1
    f.api.ally(fly(ally))
    obj[field]=old
    const r=f.api.finish(f.effect(g))
    assert.equal(r.issue,'stream-interrupted')
    assert.equal(r.casts[0].excluded,null)
    assert.equal(f.api.begin(f.outside()),null)
  }
})
test('an unexplained ally gain invalidates negative coverage without erasing Health',()=>{
  const f=fixture()
  f.first()
  const g=f.api.begin(f.outside())
  assert(f.api.issue(g))
  const proof=f.effect(g)
  const hp=f.x.ally.self.attributes
  f.api.ally(delta(ally,++hp.revision,++hp.values[0]))
  const r=f.api.finish(proof)
  assert.equal(r.measured,false)
  assert.equal(r.casts[1].excluded,null)
  assert.equal(r.casts[1].players.ally.after,1081)
  assert(r.casts[1].limitations.includes('pool-ambiguous'))
})

test('B838 requires the matching observer marker before the one genuine sequence',()=>{
  for(const change of [r=>delete r.go,r=>r.go.sequence++,r=>r.go.arm_sha=pin('wrong arm'),
    r=>r.go.ally_ready_sha=r.go.medic_ready_sha,r=>r.go.sequence=++r.sequence,
    r=>r.ally=medic,r=>r.ally_xyz[1]+=2,r=>r.medic_xyz[0]++,r=>delete r.peer_sha]){
    const f=fixture(),r=f.ready()
    change(r)
    assert.equal(f.api.begin(r),null)
    assert.equal(f.sent.length,0)
  }
})
}
