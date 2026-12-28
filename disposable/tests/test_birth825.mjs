// The fake peer and exchange below have no socket or external inputs.
import test from 'node:test'
import assert from 'node:assert/strict'
import {enroll} from '../fresh_create.mjs'

const ops=new Map(), opcode=name=>{
  if(!ops.has(name))ops.set(name,ops.size+1)
  return ops.get(name)
}
const name='Badogihaku',username='qa'+'b'.repeat(13),human='object/creature/player/human_male.iff'
const med={id:'Controller-P09-400',tester:'W2',recipe:'burst400',role:'actor',profession:'medic_1a'}
const ally={...med,role:'partner',profession:null}
const imperial={id:'Controller-P09-68',tester:'W7',recipe:'cache68imperial',role:'actor',profession:null}
const rebel={...imperial,recipe:'cache68rebel'}
const bytes=(n,k=4)=>{const b=Buffer.alloc(k);b.writeUIntLE(n,0,k);return b}
const short=s=>Buffer.concat([bytes(s.length,2),Buffer.from(s)])
const wide=s=>Buffer.concat([bytes(s.length),Buffer.from(s,'utf16le')])
const message=(tag,...fields)=>Buffer.concat([bytes(fields.length+1,2),bytes(opcode(tag)),...fields])
class Reader {
  constructor(b){this.b=b;this.pos=0}
  take(n){const i=this.pos;this.pos+=n;return this.b.subarray(i,this.pos)}
  u16(){return this.take(2).readUInt16LE()}
  u32(){return this.take(4).readUInt32LE()}
  id(){return this.take(8).readBigInt64LE().toString()}
}
async function exercise(plan,{prior=false,confirmed=true,permission=[1,1,0,1,0]}={}){
  const calls=[],sent=[]
  const actor={id:'23',name,galaxyId:5,type:'Normal',species:'Human',template:opcode(human)}
  async function exchange(target,identity,{selection}){
    assert.deepEqual(identity,{username})
    calls.push(selection)
    return {station:8,galaxy:5,gamePort:44463,token:Buffer.of(0),
            characters:(selection==='empty'?prior:confirmed)?[actor]:[]}
  }
  class GamePeer {
    constructor(target,fn){this.fn=fn;queueMicrotask(fn.open)}
    send(b){
      sent.push(b)
      const frame=sent.length===1?message('ClientPermissionsMessage',...permission.map(n=>Buffer.of(n))):
        message('ClientCreateCharacterSuccess',Buffer.of(23,0,0,0,0,0,0,0))
      queueMicrotask(()=>this.fn.receive(frame))
    }
    close(){}
  }
  const ticket={...plan,expires:Math.floor(Date.now()/1000)+150}
  const out=await enroll({username,name,ticket},{exchange,GamePeer,authenticate:()=>Buffer.of(1),opcode,Reader})
  return {calls,sent,out}
}

test('exact regular Medic and three ordinary Commando starts, no character selection',async()=>{
  for(const task of [med,ally,imperial,rebel]){
    const {out,sent,calls}=await exercise(task)
    assert.equal(out.status,'created')
    assert.deepEqual(calls,['empty','confirm'])
    assert.deepEqual(sent,[Buffer.of(1),message('ClientCreateCharacter',
      short(''),wide(name),short(human),short('mos_eisley'),short(''),short(''),
      short(task===med?'science_medic':'combat_marksman'),Buffer.of(0),Buffer.of(0,0,128,63),
      wide(''),Buffer.of(0),short(task===med?'medic_1a':'commando_1a'),
      short(task===med?'class_medic_phase1_novice':'class_commando_phase1_novice'))])
  }
})
test('swapped actors, recipes, roles or professions never reach the exchange',async()=>{
  for(const task of [{...med,tester:'W7'},{...med,role:'partner'},{...ally,role:'actor'},
    {...imperial,role:'partner'},{...imperial,recipe:'burst400'},{...rebel,tester:'W2'},
    {...med,id:'Controller-P03-727'},{...ally,id:'W3-1002-scout'},{...rebel,profession:'commando_1a'}]){
    const {out,calls}=await exercise(task)
    assert.deepEqual(out,{status:'blocked',reason:'unsupported'})
    assert.deepEqual(calls,[])
  }
})
test('existing character, privilege and uncertain roster halt without resend for all roles',async()=>{
  for(const task of [med,ally,imperial,rebel]){
    const present=await exercise(task,{prior:true})
    assert.equal(present.out.reason,'account-not-empty')
    assert.equal(present.sent.length,0)
    const denied=await exercise(task,{permission:[1,1,0,1,1]})
    assert.equal(denied.out.reason,'permission')
    assert.equal(denied.sent.length,1)
    const missing=await exercise(task,{confirmed:false})
    assert.deepEqual(missing.out,{status:'uncertain',reason:'roster'})
    assert.equal(missing.sent.length,2)
    assert.deepEqual(missing.calls,['empty','confirm'])
  }
})
