// Synthetic pinned-library packets only. No socket or game connection.
import test from 'node:test'
import assert from 'node:assert/strict'
import {load,enroll} from '../fresh_create.mjs'
const {opcode,Reader,authenticate,LoginSnapshot}=await load(process.env.STUDIO_TEST_LIBRARY)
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

function snapshot({station=37,user=username,actors=[]}={}) {
  const r=new LoginSnapshot()
  r.receive(msg('LoginClientToken',cat(u(token.length),Buffer.from(token)),u(station),str(user)))
  r.receive(msg('LoginEnumCluster',cat(u(1),u(7),str('swg'),u(0)),u(8)))
  r.receive(msg('LoginClusterStatus',cat(u(1),u(7),str('not-a-target'),u(44463,2),u(49153,2),
    u(1),u(0),u(8),u(0),u(2),Buffer.of(0),u(100),u(10))))
  r.receive(msg('EnumerateCharacterId',cat(u(actors.length),
    ...actors.map(s=>cat(wide(s),u(opcode(template)),id,u(7),u(1))))))
  return r
}

async function run({initial,confirmation={actors:[name]},permission=permitted(),reply=success,task=ticket}={}) {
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
  const out=await enroll({username,name,ticket:task},{exchange,GamePeer:Peer,authenticate,opcode,Reader})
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
