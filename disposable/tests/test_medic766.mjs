// In-memory frames only. Exercise the scoped worker binding without importing
// its entry point, starting a client, reading a profile or making any requests.
import test from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
import {pathToFileURL} from 'node:url'
import {emptyOwner} from './owner103.mjs'
import {medic725} from '../medic725.mjs'

const hash=v=>createHash('sha256').update(v).digest('hex')
const pin=v=>hash(JSON.stringify(v))
const lib=process.env.STUDIO_TEST_LIBRARY
const manifest=JSON.parse(readFileSync(new URL('../swg_test_studio/parity_modules.json',import.meta.url)))
async function pinned(k){
  if(!lib)return {}
  const f='lib/'+k+'.js',url=pathToFileURL(lib+'/'+f)
  assert.equal(hash(readFileSync(url)),manifest[f])
  return import(url)
}
const reader={...await pinned('login'),...await pinned('status')}
const {EntityIndex}=await pinned('entities'),{parseWorld}=await pinned('world-messages')
const source=readFileSync(new URL('../ordinary_worker727.mjs',import.meta.url),'utf8')
const bind=Function('medic725','createHash',source.slice(source.indexOf('const need='),source.indexOf('const worker='))+
  '\nreturn bind')(medic725,createHash)
const actor='42',player='80',command='me_reckless_stimulation_1'
const profile={characterId:actor,scene:'tatooine',username:'synthetic'}
const task={id:'Controller-P03-727',tester:'W3',mode:'medic725',kind:'ordinary',scene:'tatooine',
  slot:'qa01',command,scope766:'C766AUTO',plan_kind:'protocol',attempt:'9'.repeat(32),
  scope:pin(1),digest:pin(2),generation:pin(3),build:pin(4),player_utility:pin(5),setup:pin(6),
  profile:pin(profile),actor_binding:pin(['object',actor]),expires:Math.floor(Date.now()/1000)+90}
const checks={cleanModifiers:true,noSickness:true,cooldownReady:true,uncontended:true}
const plan='hot_duration_1 hot_duration_2 hot_duration_3 hot_duration_4 heal_damage_1 heal_damage_2 heal_damage_3 heal_damage_4 enhance_duration_1 enhance_duration_2 enhance_duration_3 enhancement_specialist_1 reckless_stimulation_1'
  .split(' ').map(k=>'expertise_me_'+k)
const starter=['phase1_novice','phase1_02','phase1_03','phase1_04','phase1_05','phase1_master',
  'phase2_novice','phase2_02'].map(k=>'class_medic_'+k)
const cat=(...rows)=>Buffer.concat(rows)
const u=(n,size=4)=>{const b=Buffer.alloc(size);b.writeUIntLE(n,0,size);return b}
const w=n=>u(n,2),tag=n=>u(n,1),id=n=>{const b=Buffer.alloc(8);b.writeBigInt64LE(BigInt(n));return b}
const text=s=>cat(w(s.length),Buffer.from(s))
const pair=Buffer.alloc(8),zero=u(0)
const run=(name,fn)=>test(name,{skip:!lib},fn)
function fixture({changes={},medic='medic_1a',level=26,pretrained=true,abilities=pretrained?[command]:[],
                  skills=[...starter,'expertise',...(pretrained?plan:[])],
                  health=2500,maxHealth=2500,action=2600,maxAction=2600}={}){
  const client=bind({...task,...changes},profile,EntityIndex,reader)
  const sent=[]
  client.bind({next:()=>1,send:(...args)=>{sent.push(args);return true},train:b=>{sent.push(b);return true}})
  const emit=e=>client.raw(Buffer.alloc(6),e)
  const raw=p=>client.raw(p,parseWorld(p,{id:actor}))
  const frame=(n,body,delta=false,who=actor)=>raw(cat(w(5),u(reader.opcode(delta?'DeltasMessage':'BaselinesMessage')),
    id(who),Buffer.from(who===actor?'OERC':'YALP'),tag(n),u(body.length),body))
  const change=(revision,field,value)=>frame(6,cat(w(1),w(21),u(1),u(revision),tag(2),w(field),u(value)),true)
  const learn=names=>frame(1,cat(w(1),w(3),u(names.length),u(1+names.length),
    ...names.map(k=>cat(tag(1),text(k)))),true)
  const grant=k=>frame(4,cat(w(1),w(14),u(1),u(1),tag(0),text(k),u(1)),true)
  emit({type:'scene',scene:'terrain/tatooine.trn'})
  emit({type:'object',id:actor,present:true})
  frame(1,cat(w(4),pair,pair,u(skills.length),u(1),...skills.map(text)))
  frame(3,cat(w(19),Buffer.alloc(28),w(0),Buffer.alloc(24),Buffer.of(1,0,0),Buffer.alloc(24)))
  frame(4,cat(emptyOwner().subarray(0,-12),u(abilities.length),u(abilities.length),
    ...abilities.map(k=>cat(tag(0),text(k),u(1))),zero))
  frame(6,cat(w(23),zero,pair,tag(0),pair,zero,pair,pair,pair,w(level),zero,w(0),w(0),pair,pair,
    pair,w(0),pair,zero,pair,pair,tag(0),zero,zero,u(3),u(7),u(health),zero,u(action),
    u(3),u(4),u(maxHealth),zero,u(maxAction)))
  emit({type:'baselines',id:actor})
  if(medic!==null){
    emit({type:'object',id:player,present:true,template:'object/player/shared_player.iff'})
    emit({type:'parent',id:player,parent:actor})
    frame(3,cat(w(20),Buffer.alloc(24),zero,zero,text('other'),zero,zero,zero,text(medic),
      zero,zero,pair,zero,pair,pair,tag(0),tag(1)),false,player)
    emit({type:'baselines',id:player})
  }
  return {client,change,learn,grant,frame,emit,sent}
}

run('C766AUTO only allows the exact single Medic job, fresh aliases and bound character',()=>{
  for(const tester of ['W2','W3','W7','W8'])for(let i=1;i<=10;i++){
    const slot='qa'+String(i).padStart(2,'0')
    const f=fixture({changes:{tester,slot}})
    assert.equal(f.client.preparation().phase,'learned')
    assert.equal(f.client.status().rank,1)
    assert.equal(f.client.status().room,false)
    assert.deepEqual(f.sent,[])
  }
  for(const changes of [{scope766:undefined},{scope766:'other'},{scope756:'C741POOL-A729'},{tester:'W1'},
    {id:'Controller-P03-90'},{slot:'iota'},{slot:'qa1'},{slot:'qa11'},{slot:'qa00'},{actor_binding:null},
    {actor_binding:pin('other')},{command:'me_reckless_stimulation_2'},{expires:1}])
    assert.throws(()=>fixture({changes}))
})

run('C766 distinguishes an incomplete observation from a mismatched actual starter',()=>{
  for(const [input,phase,issue] of [
    [{medic:null},'loading',null],[{medic:'officer_1a'},'blocked','profession'],
    [{level:25},'blocked','level'],[{level:27},'blocked','level'],
    [{skills:['class_medic_phase2_02']},'blocked','expertise-root'],
    [{abilities:[command,'me_reckless_stimulation_2']},'blocked','inconsistent'],
    [{skills:['expertise',plan.at(-1)]},'blocked','inconsistent'],
    [{pretrained:false,skills:[...starter,'expertise',plan[0]]},'blocked','readback']
  ]){
    const {client,sent}=fixture(input)
    assert.equal(client.preparation().phase,phase)
    assert.equal(client.preparation().issue,issue)
    assert.equal(client.readySetup,undefined)
    assert.throws(()=>client.arm())
    assert.throws(()=>client.begin())
    assert.equal(sent.length,0)
  }
})
run('late ordinary setup needs both inbound proofs and never sends a second allocation',()=>{
  const f=fixture({pretrained:false})
  assert.equal(f.client.preparation().unspent,13)
  assert.equal(f.client.readySetup,undefined)
  assert.equal(f.client.preparation().phase,'blocked')
  f.learn(plan)
  assert.equal(f.client.preparation().phase,'blocked')
  f.grant(command)
  assert.equal(f.client.preparation().phase,'learned')
  assert.equal(f.client.status().rank,1)
  assert.equal(f.client.status().eligible,false)
  assert.equal(f.client.arm().maxHealth,2500)
  assert.deepEqual(f.sent,[])
})
run('fresh full pools then measured 1200 gap, one actual queue sequence and real write projection',()=>{
  const f=fixture()
  const before=f.client.arm()
  assert.deepEqual(before,{actor,attempt:task.attempt,scope:task.scope,generation:task.generation,
    command,life:1,sequence:0x40000001,health:2500,action:2600,maxHealth:2500,maxAction:2600,
    revision:7,maxRevision:4})
  assert.equal(f.client.status().eligible,false)
  assert.throws(()=>f.client.arm())
  f.change(8,2,1400)
  assert.equal(f.client.status().eligible,true)
  const request=f.client.begin()
  assert.deepEqual(request,{...before,action:1400,revision:8})
  assert.equal(f.client.send({...request,...checks}).sent,true)
  assert.deepEqual(f.sent,[[before.sequence,command,0]])
  assert.throws(()=>f.client.begin())
  f.change(9,0,1400)
  f.change(10,2,2400)
  const result=f.client.finish()
  assert.deepEqual(result.delta,{healthSpent:1100,actionGained:1000})
  assert.equal(result.fault,null)
  assert.equal(result.timerRank,null)
  assert.equal(result.feedback,null)
  assert.equal(result.ack,null)
})
run('no activation on guessed room, inadequate health, regeneration, missing command or wrong amount',()=>{
  for(const args of [{health:1100,maxHealth:1100},{health:2300},{action:1000},
    {maxAction:1200,action:1200},{abilities:[]}]){
    const {client,sent}=fixture(args)
    assert.throws(()=>client.arm())
    assert.equal(client.status().eligible,false)
    assert.deepEqual(sent,[])
  }
  for(const [rev,index,value] of [[8,2,1600],[8,0,2100],[9,2,1400],[8,2,1399]]){
    const {client,change,sent}=fixture()
    client.arm()
    change(rev,index,value)
    assert.equal(client.status().eligible,false)
    assert.deepEqual(sent,[])
  }
})
run('drift, identity loss, stale readiness or unverified modifiers deny the only attempted cast',()=>{
  for(const fault of ['regen','identity','level','effects','command','pose']){
    const {client,change,emit,frame,sent}=fixture()
    client.arm()
    change(8,2,1400)
    const request=client.begin()
    const reply={...request,...checks}
    if(fault==='regen')change(9,2,1401)
    if(fault==='identity')emit({type:'object',id:actor,present:false})
    if(fault==='level')frame(6,cat(w(1),w(8),w(27)),true)
    if(fault==='effects')reply.cleanModifiers=false
    if(fault==='command')reply.command='me_reckless_stimulation_2'
    if(fault==='pose')frame(3,cat(w(1),w(13),tag(1)),true)
    assert.equal(client.send(reply).attempted,false)
    assert.deepEqual(sent,[])
    assert.throws(()=>client.begin())
  }
})
run('typed worker arm is private, needs both clocks and never sends or reuses an arm',async()=>{
  const {client,change,sent}=fixture()
  const caller=Function('samples','game','check',
    'let approved,stopping=false,ended=false,issued=false;'+
    source.slice(source.indexOf('async function advance('),source.indexOf('\n}\n`)\nsplice(\'  scoutGate')+2)+
    ';return advance')
  await assert.rejects(caller(1,client,assert.ok)({op:'arm'}))
  const step=caller(2,client,assert.ok)
  await assert.rejects(step({op:'arm',amount:1}))
  assert.equal((await step({op:'setup'})).phase,'learned')
  const pre=await step({op:'arm'})
  assert.equal(pre.health,pre.maxHealth)
  assert.equal(pre.action,pre.maxAction)
  await assert.rejects(step({op:'arm'}))
  change(8,2,1400)
  assert.equal((await step({op:'status'})).eligible,true)
  change(8,2,1400)
  assert.equal((await step({op:'status'})).eligible,false)
  assert.deepEqual(sent,[])
})
