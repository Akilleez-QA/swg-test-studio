// No sockets, live profiles, real inputs, service or account. The complete
// simulated create/response/confirm sequence uses the actual P13 adapter.
import assert from 'node:assert/strict'
import {test} from 'node:test'
import release from '../release1198.mjs'
const {enroll}=await import('../fresh_create.mjs')
const {pending766,world766}=await import('../fresh_input.mjs')

const ent={id:'Controller-P13-367',tester:'W3',recipe:'entertainer367',profession:'entertainer_1a'}
const shop={id:'Controller-P13-219',tester:'W8',recipe:'chronicles219',profession:null}
const until=()=>Math.floor(Date.now()/1000)+360
const u=(n,k=4)=>{const b=Buffer.alloc(k);b.writeUIntLE(n,0,k);return b}
const cat=(...parts)=>Buffer.concat(parts)
const text=s=>cat(u(s.length,2),Buffer.from(s))
const wide=s=>cat(u(s.length),Buffer.from(s,'utf16le'))
const paths=['human_male.iff','sullustan_male.iff'].map(n=>'object/creature/player/'+n)
const names=['ClientPermissionsMessage','ClientCreateCharacter','ClientCreateCharacterSuccess',
  'ClientCreateCharacterFailed',...paths,...paths.map(p=>p.replace('player/','player/shared_'))]
const opcode=n=>names.indexOf(n)+1
const msg=(name,...parts)=>cat(u(1+parts.length,2),u(opcode(name)),...parts)
const id=Buffer.alloc(8)
id.writeBigInt64LE(9007199254740993n)
const name='Blabracred',username='qa'+'a'.repeat(13)
const success=msg('ClientCreateCharacterSuccess',id)
const refuse=msg('ClientCreateCharacterFailed',wide(name),cat(text('ui'),u(0),text('name_declined_not_authorized_for_species')))
class Reader{
  constructor(buffer){this.packet=buffer;this.pos=0}
  take(n){const i=this.pos;this.pos+=n;assert.ok(this.pos<=this.packet.length);return this.packet.subarray(i,this.pos)}
  u16(){return this.take(2).readUInt16LE()}
  u32(){return this.take(4).readUInt32LE()}
  id(){return this.take(8).readBigInt64LE().toString()}
}
async function simulate(plan,{full=false,flags=[1,1,0,1,0],response=[success],changed={},station=3}={}){
  const frames=[],steps=[],ticket={expires:until(),...plan}
  const calls={closed:0}
  class Peer{
    constructor(_,cb){this.cb=cb;queueMicrotask(()=>cb.open())}
    send(p){
      frames.push(p)
      const incoming=frames.length===1?[msg('ClientPermissionsMessage',...flags.map(n=>Buffer.of(n)))]:response
      queueMicrotask(()=>incoming.forEach(packet=>this.cb.receive(packet)))
    }
    close(){calls.closed++}
  }
  const result=await enroll({ticket,name,username},{
    Reader,opcode,GamePeer:Peer,authenticate:()=>Buffer.of(0),
    exchange:async(_,__,{selection})=>{
      steps.push(selection)
      const empty=selection==='empty',sullustan=plan.id===shop.id
      const row={id:'9007199254740993',name,galaxyId:7,type:'Normal',species:sullustan?'Sullustan':'Human',
        template:opcode(paths[Number(sullustan)]),...changed}
      return {characters:empty&&!full?[]:[row],station:empty?3:station,galaxy:7,gamePort:44463,
        ...(empty?{token:Buffer.of(0)}:{})}
    }
  })
  return {result,frames,steps,calls}
}

test('empty roster, one stock creation, exact verified roster for each fixed assignment',async()=>{
  for(const plan of [ent,shop]){
    const {result,frames,steps,calls}=await simulate(plan)
    assert.deepEqual(steps,['empty','confirm'])
    assert.deepEqual(result,{status:'created',verified:true,characterId:'9007199254740993',created_ms:result.created_ms})
    assert.ok(Number.isSafeInteger(result.created_ms))
    assert.equal(calls.closed,1)
    assert.deepEqual(frames,[Buffer.of(0),msg('ClientCreateCharacter',text(''),wide(name),text(paths[Number(plan===shop)]),
      text('mos_eisley'),text(''),text(''),text('combat_marksman'),Buffer.of(0),Buffer.of(0,0,128,63),
      wide(''),Buffer.of(0),text(plan.profession??'commando_1a'),
      text(plan===shop?'class_commando_phase1_novice':'class_entertainer_phase1_novice'))])
  }
})
test('wrong tester, recipe, role or expiration cannot get as far as roster',async()=>{
  for(const edit of [{tester:'W7'},{recipe:ent.recipe},{role:'actor'},{profession:'commando_1a'},
    {expires:0},{id:'Controller-P01-77'}]){
    const sample=await simulate({...shop,...edit})
    assert.equal(sample.result.status,'blocked')
    assert.deepEqual(sample.steps,[])
  }
})
test('occupied roster, elevated, missing or out-of-range permissions block before creation',async()=>{
  const occupied=await simulate(ent,{full:true})
  assert.equal(occupied.result.reason,'account-not-empty')
  assert.equal(occupied.frames.length,0)
  for(const flags of [[1,1,0,1,1],[0,1,0,1,0],[1,0,0,1,0],[1,1,2,1,0],[1,1,0,0,0]]){
    const sample=await simulate(shop,{flags})
    assert.equal(sample.result.reason,'permission')
    assert.equal(sample.frames.length,1)
  }
})
test('species denial is terminal, changed station or actor, Human substitution and duplicate response never verify',async()=>{
  const denied=await simulate(shop,{response:[refuse]})
  assert.deepEqual(denied.result,{status:'rejected',reason:'creation-refused',refusal:'species-permission'})
  assert.deepEqual(denied.steps,['empty'])
  assert.equal(denied.frames.length,2)
  for(const opt of [{station:5},{changed:{id:'42'}},{changed:{type:'Admin'}},{changed:{species:'Human'}},
      {changed:{template:opcode(paths[0])}},{response:[success,success]}]){
    const sample=await simulate(shop,opt)
    assert.equal(sample.result.status,'uncertain')
    assert.equal(sample.frames.length,2)
  }
})
test('legacy starter remains on its original Human path',async()=>{
  const sample=await simulate({id:'Controller-P03-727',profession:'medic_1a'})
  assert.equal(sample.result.status,'created')
  assert.ok(sample.frames[1].includes(text('science_medic')))
})

const scene='terrain/tatooine.trn',away='terrain/corellia.trn'
const build='154056d8f5b0ffef927bf6442fc507421defa7d48d4c0e6c8e337e4815ed224e'
const setup='3a89e0ffdc99c52b545698163b4df440231eb717cccfdf248f4d777feb16385f'
let serial=0
function input(plan){
  const fields={id:plan.id,tester:plan.tester,slot:'qa04',attempt:(++serial).toString(16).padStart(32,'0'),
    scope:'1'.repeat(64),actor_binding:'2'.repeat(64),generation:'3'.repeat(64),digest:'4'.repeat(64)}
  return [{...fields,mode:plan.recipe,scope766:'C766AUTO',kind:'ordinary',plan_kind:'protocol',
    scene:'tatooine',expires:until(),build,setup,profile:'5'.repeat(64),player_utility:release.player_utility},
    {...fields,source:'tester',event:'keypress',control:'enter-world',processed:Date.now()}]
}
const World=Function('wire','return '+world766(`class World {
  #peer; #scene;
  ready(peer,scene){this.#peer=peer;this.#scene=scene;this.#peer.send(wire.sceneReady());}
}`))({sceneReady:()=> 'sceneReady'})
test('one genuine event binding before SceneReady, no refresh on the one expected placement',()=>{
  for(const plan of [ent,shop]){
    const [task,event]=input(plan),entry=pending766(task,event)
    const log=[],peer={send:b=>log.push(b)},w=new World()
    try{
      entry(w);w.ready(peer,scene)
      w.ready(peer,{scene:plan===ent?scene:away})
      assert.deepEqual(log,[Buffer.of(2,0,0xc2,0x91,0x3b,0x17,0),'sceneReady','sceneReady'])
      assert.throws(()=>w.ready(peer,away))
      assert.throws(()=>pending766(task,event))
    }finally{entry.close()}
  }
})
test('no foreign or repeated scene, peer swap or admission mutation',()=>{
  for(const plan of [ent,shop]){
    for(const issue of ['wrong-initial','wrong-final','different-peer','different-task','event']){
      const [task,event]=input(plan),entry=pending766(task,event)
      const log=[],peer={send:p=>log.push(p)},w=new World()
      try{
        entry(w)
        if(issue==='wrong-initial'){assert.throws(()=>w.ready(peer,away));assert.equal(log.length,0);continue}
        w.ready(peer,scene)
        if(issue==='different-task')task.profile='7'.repeat(64)
        if(issue==='event')event.processed++
        const expected=plan===ent?scene:away
        assert.throws(()=>w.ready(issue==='different-peer'?{...peer}:peer,
          issue==='wrong-final'?(plan===ent?away:scene):expected))
        assert.equal(log.length,2)
      }finally{entry.close()}
    }
  }
})
test('missing control, stale or mismatched key, elevated or alternate task refused',()=>{
  const [task,event]=input(ent)
  for(const edit of [{processed:Date.now()-120001},{processed:Date.now()+5000},{source:'manual'},
    {attempt:'f'.repeat(32)},{actor_binding:'1'.repeat(64)},{event:'approval'}])
    assert.throws(()=>pending766(task,{...event,...edit}))
  for(const edit of [{command:'unused'},{role:'actor'},{mode:shop.recipe},{tester:'W8'},{kind:'admin'},
    {scene:'corellia'},{expires:0},{slot:'qa11'},{setup:'b'.repeat(64)},{player_utility:null},
    {generation:'4c00a0937d1f679938a8ebef1dfbaad4201ea0a8d9ad29dd065b92124157062a'}])
    assert.throws(()=>pending766({...task,...edit},event))
  assert.throws(()=>pending766(task,null))
})

test('C1200 exact tester, case, preset and profession before any roster or foreground action',async()=>{
  for(const [plan,other] of [[ent,shop],[shop,ent]]){
    for(const edit of [{tester:'W7'},{tester:other.tester},{recipe:other.recipe},{id:other.id}]){
      const p={...plan,...edit},sample=await simulate(p)
      assert.equal(sample.result.status,'blocked')
      assert.deepEqual(sample.steps,[])
      assert.throws(()=>pending766(...input(p)))
    }
    assert.equal((await simulate({...plan,profession:other.profession})).result.status,'blocked')
    const mismatch=await simulate(plan,{changed:{species:plan===ent?'Sullustan':'Human'}})
    assert.equal(mismatch.result.status,'uncertain')
    for(const edit of [
      {generation:'a1edd460621987e02e7ed8d45e225e71732e56ee3f0378f6363fc24a8c14faaf'},
      {player_utility:'d1ffdd869edc3f68a37d00d78164bd2b1ba0ed7f9f513fad05919a3973885008'}
    ]){
      const [task,event]=input(plan)
      Object.assign(task,edit)
      if(edit.generation)event.generation=edit.generation
      assert.throws(()=>pending766(task,event))
    }
  }
})
