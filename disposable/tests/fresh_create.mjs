// Synthetic pinned-library packets only. No socket or game connection.
import {createCharacter} from '../../swg_test_studio/character_builder.mjs'
import test from 'node:test'
import assert from 'node:assert/strict'
import {load,enroll,createOrdinary,observeOrdinary} from '../fresh_create.mjs'
const {opcode,Reader,authenticate,LoginSnapshot,parseWorld,wire,sui}=await load(process.env.STUDIO_TEST_LIBRARY)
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

function snapshot({station=37,user=username,actors=[],body=template}={}) {
  const r=new LoginSnapshot()
  r.receive(msg('LoginClientToken',cat(u(token.length),Buffer.from(token)),u(station),str(user)))
  r.receive(msg('LoginEnumCluster',cat(u(1),u(7),str('swg'),u(0)),u(8)))
  r.receive(msg('LoginClusterStatus',cat(u(1),u(7),str('not-a-target'),u(44463,2),u(49153,2),
    u(1),u(0),u(8),u(0),u(2),Buffer.of(0),u(100),u(10))))
  r.receive(msg('EnumerateCharacterId',cat(u(actors.length),
    ...actors.map(s=>cat(wide(s),u(opcode(body)),id,u(7),u(1))))))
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
    return snapshot(selection==='empty'?initial:confirmation).enrollment(username,selection==='empty')
  }
  const client={exchange,GamePeer:Peer,authenticate,opcode,Reader,parseWorld,wire,sui}
  const out=custom?await (custom.setup?createCharacter:createOrdinary)({username,name,role:'first',expires:task.expires,
    settings:custom.settings},client,custom):await enroll({username,name,ticket:task},client)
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
function verify(out,roadmap,level){
  const reader=out.raw?out:observeOrdinary(out,{opcode,Reader,parseWorld})
  const player=Buffer.alloc(8,2)
  const baseline=(who,type,pack,data)=>msg('BaselinesMessage',who,Buffer.from(type),Buffer.of(pack),cat(u(data.length),data))
  for(const packet of [
    msg('CmdStartScene',Buffer.of(0),id,str('terrain/example.trn'),Buffer.alloc(16)),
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
      count++
    }
  assert.ok(count>0)
  console.log('Source combinations checked',count)
})

const target=Buffer.alloc(8,3),targetId=String(target.readBigInt64LE())
const object=msg('SceneCreateObjectByName',target,Buffer.alloc(28),
  str('object/tangible/terminal/shared_terminal_character_builder.iff'))
const useMenu=flags=>msg('ObjControllerMessage',u(0),u(327),id,u(0),target,id,u(1),
  Buffer.of(1,0),u(21,2),Buffer.of(flags),wide(''),Buffer.of(7))
function page(number,prompt,rows){
  const commands=[]
  const command=(code,values,...keys)=>commands.push(cat(Buffer.of(code),u(values.length),
    ...values.map(wide),u(keys.length),...keys.map(str)))
  command(3,[prompt],'Prompt.lblPrompt','Text')
  command(3,['Test Center Terminal'],'bg.caption.lblTitle','Text')
  rows?.forEach((row,i)=>{
    command(4,[String(i)],'List.dataList','Name')
    command(3,[row],'List.dataList.'+i,'Text')
  })
  command(5,[],'',String.fromCharCode(9),'callback',
    ...(rows?['List.lstList','SelectedRow']:['txtInput','LocalText','cmbInput','SelectedText']))
  return msg('SuiCreatePageMessage',u(number),str(rows?'script.listbox':'script.inputbox'),
    cat(u(commands.length),...commands),target,Buffer.alloc(16))
}
function levelDelta(value,who=id){
  const data=cat(u(1,2),u(8,2),u(value,2))
  return msg('DeltasMessage',who,Buffer.from('OERC'),Buffer.of(6),cat(u(data.length),data))
}
async function setupRole(level,authorizeBuilder){
  const {out}=await run({custom:{...custom,setup:true,authorizeBuilder,
    settings:{species:settings.species,sex:settings.sex,profession:settings.profession,level}},confirmation})
  assert.equal(out.status,'created')
  verify(out,'trader_0b',1)
  return out
}
test('ordinary authorized terminal uses server choices and requires own level update',async()=>{
  const out=await setupRole(2,g=>g.characterId===String(id.readBigInt64LE())&&g.target===targetId&&g.level===2)
  assert.equal(out.raw(object).status,'ready')
  const sent=[]
  out.start({target:targetId,sequence:7,send:p=>{sent.push(p);return true}})
  assert.equal(out.raw(useMenu(3)).phase,'root')
  assert.equal(out.raw(page(1,'Current Testing Options:',['One','Two','Three','Skills'])).phase,'skills')
  assert.equal(out.raw(page(2,'Select the desired Roadmap option',['First','Second','Set Level'])).phase,'input')
  assert.equal(out.raw(page(3,'Enter your desired level.')).phase,'readback')
  assert.deepEqual(sent,[wire.menuRequest(out.characterId,targetId,7),wire.notifyMenu(targetId,21),
    wire.pageResponse(1,0,['3']),wire.pageResponse(2,0,['2']),wire.pageResponse(3,0,['2',''])])
  assert.equal(out.raw(levelDelta(2,target)).verified,false)
  assert.equal(out.raw(levelDelta(2)).verified,true)
  assert.equal(out.close().level,2)
})
test('unchanged levels skip the terminal, withdrawn or disabled access stops',async()=>{
  assert.equal((await setupRole(1,()=>false)).read().levelSubmitted,false)
  for(const grant of [false,true]){
    const out=await setupRole(2,()=>grant),sent=[]
    out.raw(object)
    out.start({target:targetId,sequence:7,send:p=>{sent.push(p);return true}})
    assert.equal(out.raw(useMenu(2)).status,'blocked')
    assert.equal(sent.length,Number(grant))
  }
})

if(process.env.STUDIO_TEST_CATALOG)test('all source levels use the requested value and require server confirmation',async()=>{
  const options=JSON.parse(process.env.STUDIO_TEST_CATALOG)
  for(const level of options.levels){
    const {out}=await run({confirmation,custom:{...custom,setup:true,catalog:options,
      settings:{species:settings.species,sex:settings.sex,profession:settings.profession,level},
      authorizeBuilder:g=>g.level===level&&g.resetsExpertise}})
    verify(out,'trader_0b',1)
    if(level!==1){
      const sent=[]
      assert.deepEqual(out.raw(object).targets,[targetId])
      out.start({target:targetId,sequence:7,send:p=>{sent.push(p);return true}})
      out.raw(useMenu(3))
      out.raw(page(1,'Current Testing Options:',['One','Two','Three','Skills']))
      out.raw(page(2,'Select the desired Roadmap option',['First','Second','Set Level']))
      out.raw(page(3,'Enter your desired level.'))
      assert.deepEqual(sent.at(-1),wire.pageResponse(3,0,[String(level),'']))
      assert.equal(out.read().verified,false)
      out.raw(levelDelta(level))
    }
    assert.equal(out.read().verified,true)
    assert.equal(out.read().level,level)
  }
  console.log('Source levels checked',options.levels.length)
})
