// Synthetic pinned-library packets only. No socket or game connection.
import {beginCharacter,createReserved} from '../character_entry.mjs'
import test from 'node:test'
import assert from 'node:assert/strict'
import {load,enroll,observeOrdinary,takeEnrollment,bindWorld,loginRegistered} from '../fresh_create.mjs'
const {opcode,Reader,authenticate,LoginSnapshot,parseWorld}=await load(process.env.STUDIO_TEST_LIBRARY)
const u=(n,len=4)=>{const b=Buffer.alloc(len);b.writeUIntLE(n,0,len);return b}
const cat=(...args)=>Buffer.concat(args)
const str=s=>cat(u(s.length,2),Buffer.from(s))
const wide=s=>cat(u(s.length),Buffer.from(s,'utf16le'))
const msg=(op,...parts)=>cat(u(1+parts.length,2),u(opcode(op)),...parts)
const username='qa'+'a'.repeat(13), name='Badogihaku', token='test-only'
const id=Buffer.alloc(8)
id.writeBigInt64LE(9007199254740993n)
const ticket={expires:Math.floor(Date.now()/1000)+300,id:'Controller-P03-727',profession:'medic_1a'}
const template='object/creature/player/human_male.iff'
const success=msg('ClientCreateCharacterSuccess',id)
const permitted=(fields=[1,1,0,1,0])=>msg('ClientPermissionsMessage',...fields.map(i=>Buffer.of(i)))

function snapshot({station=37,user=username,actors=[],maximum=8,body=template}={}) {
  const r=new LoginSnapshot()
  r.receive(msg('LoginClientToken',cat(u(token.length),Buffer.from(token)),u(station),str(user)))
  r.receive(msg('LoginEnumCluster',cat(u(1),u(7),str('swg'),u(0)),u(maximum)))
  r.receive(msg('LoginClusterStatus',cat(u(1),u(7),str('not-a-target'),u(44463,2),u(49153,2),
    u(1),u(0),u(8),u(0),u(2),Buffer.of(0),u(100),u(10))))
  r.receive(msg('EnumerateCharacterId',cat(u(actors.length),
    ...actors.map(s=>cat(wide(s),u(opcode(body)),s==='Prior'?Buffer.alloc(8,1):id,u(7),u(1))))))
  return r
}

async function run({initial,confirmation={actors:[name]},permission=permitted(),reply=success,task=ticket,custom}={}) {
  const sent=[],selections=[]
  let closes=0
  class Peer {
    constructor(target,hooks) {
      assert.deepEqual(target,{host:'127.0.0.1',gamePort:44463})
      this.h=hooks
      queueMicrotask(()=>hooks.open())
    }
    send(p) {
      sent.push(p)
      const incoming=sent.length===1?permission:reply
      queueMicrotask(()=>Array.isArray(incoming)?incoming.forEach(p=>this.h.receive(p)):
          incoming?this.h.receive(incoming):this.h.fail())
    }
    close(){++closes}
  }
  async function exchange(target,cred,{selection}){
    assert.deepEqual(target,{host:'127.0.0.1',port:44453})
    assert.deepEqual(cred,{username})
    selections.push(selection)
    if(typeof selection==='function')return selection(snapshot(initial))
    return snapshot(selection==='empty'?initial:confirmation).enrollment(username,selection==='empty')
  }
  const client={LoginSnapshot,exchange,GamePeer:Peer,authenticate,opcode,Reader,parseWorld}
  const out=custom?.reservation?await createReserved({username,name,role:'first',expires:task.expires,
    settings:custom.settings},client,{...custom,mode:'create'},custom.reservation):custom?await beginCharacter('create',{username,name,role:'first',expires:task.expires,
    settings:custom.settings,roster:custom.roster},client,{...custom,mode:'create'}):await enroll({username,name,ticket:task},client)
  return {out,sent,selections,closes}
}

test('one regular human, no selection, fresh roster and exact 64-bit identity',async()=>{
  const {sent,out,selections,closes}=await run()
  assert.deepEqual(selections,['empty','confirm'])
  assert.equal(closes,1)
  assert.deepEqual(out,{status:'created',verified:true,created_ms:out.created_ms,characterId:'9007199254740993'})
  assert.ok(Number.isInteger(out.created_ms))
  assert.deepEqual(sent,[authenticate(Buffer.from(token)),msg('ClientCreateCharacter',
    str(''),wide(name),str(template),str('mos_eisley'),str(''),str(''),str('science_medic'),
    Buffer.of(0),Buffer.of(0,0,128,63),wide(''),Buffer.of(0),str('medic_1a'),str('class_medic_phase1_novice'))])
})
test('occupied account, wrong station name and expired stop before game handoff',async()=>{
  for(const [input,reason] of [[{initial:{actors:[name]}},'account-not-empty'],
    [{initial:{user:'other'}},'account-mismatch'],[{task:{...ticket,expires:1}},'expired']]) {
    const {sent,out}=await run(input)
    assert.deepEqual(out,{status:'blocked',reason})
    assert.equal(sent.length,0)
  }
})
test('ordinary creation requires tutorial skip permission and a false admin flag',async()=>{
  for(const flags of [[1,1,0,1],[1,0,1,1,0],[1,1,0,0,0],[1,1,0,1,1],[0,1,0,1,0],[1,1,2,1,0]]) {
    const {sent,out}=await run({permission:permitted(flags)})
    assert.equal(out.status,'blocked')
    assert.equal(sent.length,1)
  }
})
test('uncertain outcomes never retry or open World',async()=>{
  for(const input of [{reply:null},{reply:permitted()},{reply:success.subarray(0,10)},{reply:[success,success]},
    {reply:msg('ClientCreateCharacterFailed',wide('wrong'),str('name'))},
    {permission:permitted(),confirmation:{actors:[]}},
    {confirmation:{station:5,actors:[name]}},{confirmation:{actors:['Other']}},
    {confirmation:{actors:[name,name]}}]){
    const {out,sent,closes}=await run(input)
    assert.equal(out.status,'uncertain')
    assert.equal(closes,1)
    assert.equal(sent.length,2)
  }
})
test('matching rejection is terminal',async()=>{
  const reply=msg('ClientCreateCharacterFailed',wide(name),cat(str('name'),u(0),str('declined')))
  const {sent,out,selections}=await run({reply})
  assert.deepEqual(out,{status:'rejected',reason:'creation-refused'})
  assert.equal(sent.length,2)
  assert.deepEqual(selections,['empty'])
})
test('template never enables entitlement or alternate commands',async()=>{
  for(const [caseId,profession] of [['Controller-P02-89','force_sensitive_1a'],['W3-1002-scout',null],['Controller-P01-77',null]]){
    const {sent,out}=await run({task:{...ticket,id:caseId,profession}})
    assert.equal(out.status,'created')
    const r=new Reader(sent[1]);assert.equal(r.u16(),14);r.u32();r.text();r.wide()
    assert.equal(r.text(),template);r.text();r.text();r.text();assert.equal(r.text(),'combat_marksman')
    assert.equal(r.byte(),0);r.float();r.wide();assert.equal(r.byte(),0)
    assert.equal(r.text(),profession??'commando_1a')
    assert.equal(r.text(),profession?'class_forcesensitive_phase1_novice':'class_commando_phase1_novice')
  }
  const denied=await run({task:{...ticket,id:'Controller-P02-89'}})
  assert.equal(denied.out.status,'blocked')
  assert.equal(denied.sent.length,0)
})

test('CommonAPI maximum is 15 ASCII bytes including prefix, bad shapes never reach LoginServer',async()=>{
  assert.equal(Buffer.byteLength(username),15)
  let calls=0
  for(const bad of [username+'x','qa'+'e'.repeat(28),username.slice(1),'qa'+'v'.repeat(12)+'-',username.slice(0,14)+'é']){
    const out=await enroll({username:bad,name,ticket},{opcode,exchange(){calls++}})
    assert.deepEqual(out,{status:'blocked',reason:'unsupported'})
  }
  assert.equal(calls,0)
})

const settings={species:'twilek',sex:'female',profession:'trader_structures',expectedLevel:1}
const catalog={species:{twilek:['male','female']},levels:[1,2],
  professions:{trader_structures:{roadmap:'trader_0b',starter:'crafting_artisan',skill:'class_structures_phase1_novice'}}}
const custom={catalog,settings,current:g=>g.role==='first'&&g.username===username}
const confirmation={actors:[name],body:'object/creature/player/twilek_female.iff'}
function verify(out,roadmap,level,scene='terrain/example.trn'){
  const reader=out.observation??observeOrdinary(out,{opcode,Reader,parseWorld})
  const player=Buffer.alloc(8,2)
  const baseline=(who,type,pack,data)=>msg('BaselinesMessage',who,Buffer.from(type),Buffer.of(pack),cat(u(data.length),data))
  for(const packet of [
    msg('CmdStartScene',Buffer.of(0),id,str(scene),Buffer.alloc(16)),
    msg('SceneCreateObjectByName',player,Buffer.alloc(28),str('object/player/shared_player.iff')),
    baseline(player,'YALP',3,cat(u(20,2),Buffer.alloc(46),str(roadmap),Buffer.alloc(38))),
    msg('SceneEndBaselines',player),
    baseline(id,'OERC',6,cat(u(9,2),Buffer.alloc(49),u(level,2))),
    msg('SceneEndBaselines',id)
  ])assert.equal(reader.raw(packet).status,'pending')
  return reader.raw(msg('UpdateContainmentMessage',player,id))
}
test('role settings reach creation and require owner-bound World readback',async()=>{
  const {out,sent}=await run({custom,confirmation})
  assert.equal(out.status,'created')
  assert.equal(out.verified,false)
  for(const field of [confirmation.body,...Object.values(catalog.professions.trader_structures)])
    assert.ok(sent[1].includes(str(field)))
  assert.equal(verify(out,'trader_0b',1).verified,true)
  assert.throws(()=>observeOrdinary(out,{opcode,Reader,parseWorld}))
  for(const [path,lvl] of [['trader_0a',1],['trader_0b',2]])
    assert.equal(verify((await run({custom,confirmation})).out,path,lvl).status,'mismatch')
  assert.equal((await run({custom})).out.status,'uncertain')
})
test('unsupported inputs and revoked grants never open an account',async()=>{
  for(const change of [{settings:{...settings,level:2}},{settings:{...settings,sex:'x'}},
    {settings:{...settings,profession:'trader'}},{current:()=>false},{signal:AbortSignal.abort()}]){
    const {out,selections}=await run({custom:{...custom,...change}})
    assert.equal(out.status,'blocked')
    assert.deepEqual(selections,[])
  }
})

test('ordinary World handoff module stays independent of the enrollment adapter',async()=>{
  const stock=await import(process.env.STUDIO_TEST_LIBRARY+'/lib/login.js')
  assert.equal(stock.LoginSnapshot.prototype.enrollment,undefined)
  assert.equal(typeof stock.LoginSnapshot.prototype.handoff,'function')
})

if(process.env.STUDIO_TEST_CATALOG)test('all matched source choices',async()=>{
  const options=JSON.parse(process.env.STUDIO_TEST_CATALOG)
  let count=0
  for(const [species,sexes] of Object.entries(options.species))for(const sex of sexes)
    for(const [profession,choice] of Object.entries(options.professions)){
      const body='object/creature/player/'+species+'_'+sex+'.iff'
      const {sent,out}=await run({custom:{...custom,catalog:options,settings:{species,sex,profession}},
        confirmation:{body,actors:[name]}})
      assert.equal(out.status,'created')
      for(const value of [body,choice.roadmap,choice.skill,choice.starter])assert.ok(sent[1].includes(str(value)))
      assert.equal(verify(out,choice.roadmap,1).verified,true)
      const tutorial=await run({custom:{...custom,catalog:options,settings:{species,sex,profession,useNewbieTutorial:true},
        availableScenes:['tutorial'],useNewbieTutorial:true},confirmation:{body,actors:[name]}})
      const expected=Buffer.from(sent[1])
      expected[expected.length-str(choice.skill).length-str(choice.roadmap).length-1]=1
      assert.deepEqual(tutorial.sent[1],expected)
      assert.equal(verify(tutorial.out,choice.roadmap,1,'terrain/tutorial.trn').verified,true)
      count++
    }
  assert.ok(count>0)
  console.log('Source combinations checked',count)
})

test('confirmed private handoff is bound to the original live host and actor',async()=>{
  let live=true
  const current=()=>live
  const {out}=await run({custom:{...custom,current},confirmation})
  assert.equal('station' in out,false)
  assert.throws(()=>takeEnrollment({...out},current))
  assert.throws(()=>takeEnrollment(out,()=>true))
  live=false
  assert.throws(()=>takeEnrollment(out,current))
  live=true
  const binding=takeEnrollment(out,current)
  assert.equal(binding.station,37)
  assert.equal(binding.characterId,out.characterId)
  assert.equal(binding.username,username)
  assert.equal(binding.name,name)
  assert.throws(()=>takeEnrollment(out,current))
  assert.equal(verify(out,'trader_0b',1).verified,true)
})

test('new approved World login consumes its own token and checks saved identity',async()=>{
  const {out}=await run({custom,confirmation})
  const binding=takeEnrollment(out,custom.current)
  const client={LoginSnapshot,opcode,Reader,parseWorld}
  const accept=value=>value===binding
  const resume=(login,check=accept)=>bindWorld(binding,login,client,check)
  assert.throws(()=>resume(snapshot(confirmation),()=>false))
  for(const changed of [{station:4},{actors:[]},{actors:['Other']},{body:template}])
    assert.throws(()=>resume(snapshot({...confirmation,...changed})))
  const login=snapshot(confirmation)
  const first=resume(login)
  assert.throws(()=>resume(login))
  const next=resume(snapshot(confirmation))
  assert.equal(next.handoff.character.id,out.characterId)
  assert.notEqual(first.observation,next.observation)
  assert.notEqual(first.handoff.token,next.handoff.token)
})

test('registered character login only uses the selected saved identity and a live roster',async()=>{
  const profile={username,characterId:String(id.readBigInt64LE()),scene:'example'}
  const request={profile,role:'first',expires:ticket.expires}
  let calls=0
  const login=(changes,previous,current=()=>true)=>beginCharacter('modify',{...request,previous},{
    LoginSnapshot,opcode,Reader,parseWorld,
    async exchange(_target,_cred,{selection}){
      calls++
      assert.equal(typeof selection,'function')
      const roster=snapshot({...confirmation,...changes})
      try{return selection(roster)}finally{roster.clear()}
    }
  },{mode:'modify',catalog,current})
  await assert.rejects(login({},undefined,()=>false))
  assert.equal(calls,0)
  await assert.rejects(login({actors:[]}))
  const first=await login({})
  const actual=verify(first,'trader_0b',1)
  const change=(who,type,pack,field,value)=>{
    const payload=cat(u(1,2),u(field,2),value)
    first.observation.raw(msg('DeltasMessage',who,Buffer.from(type),Buffer.of(pack),cat(u(payload.length),payload)))
  }
  change(id,'OERC',6,8,u(2,2))
  change(Buffer.alloc(8,2),'YALP',3,11,str('updated'))
  assert.deepEqual(first.observation.current(),{characterId:profile.characterId,level:2,roadmap:'updated'})
  assert.equal(first.observation.read().level,1)
  first.observation.close()
  assert.throws(()=>first.observation.current())
  assert.equal(actual.verified,true)
  const previous={...first.binding,level:actual.level,roadmap:actual.roadmap}
  await assert.rejects(login({station:38},previous))
  await assert.rejects(login({actors:['Changed']},previous))
  const second=await login({},previous)
  assert.equal(verify(second,'trader_0b',2).status,'mismatch')
  assert.equal(verify(await login({},previous),'trader_0b',1).status,'verified')
})

test('registered transition checks migrated body and phase-specific World values',async()=>{
  const options={...catalog,species:{...catalog.species,human:['female']},
    professions:{...catalog.professions,medic:{roadmap:'medic_1a'}}}
  const before={sex:'female',species:'human',body:'object/creature/player/human_female.iff',
    profession:'medic',roadmap:'medic_1a',level:2}
  const after={...settings,body:confirmation.body,roadmap:'trader_0b',level:1}
  const profile={username,characterId:String(id.readBigInt64LE()),scene:'example'}
  const login=(body,previous)=>loginRegistered({profile,role:'first',expires:ticket.expires,
    previous,transition:{before,after}},{LoginSnapshot,opcode,Reader,parseWorld,
    async exchange(_target,_cred,{selection}){
      const roster=snapshot({...confirmation,body})
      try{return selection(roster)}finally{roster.clear()}
    }
  },{catalog:options,current:()=>true})
  await assert.rejects(login(before.body))
  const first=await login(after.body)
  assert.equal(verify(first,before.roadmap,before.level).verified,true)
  const previous={...first.binding,level:after.level,roadmap:after.roadmap}
  await assert.rejects(login(after.body,{...previous,roadmap:before.roadmap}))
  const second=await login(after.body,previous)
  assert.equal(verify(second,after.roadmap,after.level).verified,true)
})

test('explicit choice requires matching host scope and never changes mode',async()=>{
  const host={...custom,mode:'create'}
  await assert.rejects(beginCharacter('modify',{},null,host),/authorization/)
  await assert.rejects(beginCharacter('create',{profile:{}},null,host),/choice/)
  await assert.rejects(beginCharacter('auto',{},null,{...host,mode:'auto'}),/choice/)
  const {sent,out}=await run({custom,initial:{actors:[name]}})
  assert.equal(sent.length,0)
  assert.notEqual(out.status,'created')
})

test('append preserves exact existing roster, enforces capacity and binds only new ID',async()=>{
  const scope={...custom,roster:'append'}
  const initial={...confirmation,actors:['Prior']}
  const both={...confirmation,actors:['Prior',name]}
  const {out}=await run({custom:scope,initial,confirmation:both})
  assert.equal(out.status,'created')
  const binding=takeEnrollment(out,scope.current)
  const bind=data=>bindWorld(binding,snapshot(data),{opcode,Reader,parseWorld,LoginSnapshot},()=>true)
  assert.throws(()=>bind(confirmation))
  assert.equal(bind(both).handoff.character.id,out.characterId)
  assert.equal((await run({custom:scope,initial,confirmation})).out.status,'uncertain')
  const full=await run({custom:scope,initial:{...initial,maximum:1}})
  assert.equal(full.out.reason,'account-full')
  assert.equal(full.sent.length,0)
})

test('reserved empty account consumes a single confirmed ordinary handoff', async()=>{
  const {createHash}=await import('node:crypto')
  const account='account_'+createHash('sha256').update(JSON.stringify(['user',username])).digest('hex')
  const reservation={attempt:'b'.repeat(32),role:'first',status:'consumed',expires:ticket.expires,account}
  const input={custom:{...custom,reservation},confirmation}
  const {out,selections}=await run(input)
  assert.deepEqual(selections,['empty','confirm'])
  assert.equal(out.binding.characterId,'9007199254740993')
  assert.equal(out.binding.attempt,reservation.attempt)
  await assert.rejects(run(input))
  const occupied=await run({...input,initial:{actors:[name]},custom:{...custom,
    reservation:{...reservation,attempt:'c'.repeat(32)}}})
  assert.equal(occupied.out.reason,'account-not-empty')
  assert.equal(occupied.sent.length,0)
})

test('tutorial requires an explicit matched Create and confirmed starting scene',async()=>{
  const scope={...custom,settings:{...settings,useNewbieTutorial:true},
    current:g=>g.useNewbieTutorial===true,useNewbieTutorial:true,availableScenes:['tutorial']}
  for(const changes of [{useNewbieTutorial:undefined},{settings},{availableScenes:[]},
    {settings:{...settings,useNewbieTutorial:1}},{current:()=>false}]){
    const result=await run({custom:{...scope,...changes},confirmation})
    assert.equal(result.out.status,'blocked')
    assert.equal(result.sent.length,0)
  }
  const permission=permitted([1,1,0,0,0])
  assert.equal((await run({permission,custom,confirmation})).out.status,'blocked')
  const {out}=await run({permission,custom:scope,confirmation})
  const binding=takeEnrollment(out,scope.current)
  assert.equal(binding.useNewbieTutorial,true)
  const world=bindWorld(binding,snapshot(confirmation),{opcode,Reader,parseWorld,LoginSnapshot},scope.current)
  const observed=verify(world,'trader_0b',1)
  assert.equal(observed.scene,'terrain/example.trn')
  assert.equal(observed.status,'mismatch')
  assert.equal(verify(out,'trader_0b',1,'terrain/tutorial.trn').verified,true)
})
