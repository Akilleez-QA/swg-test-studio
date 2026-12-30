import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
import {createHash} from 'node:crypto'
import {emptyOwner} from '../disposable/tests/owner103.mjs'
import {abilityCatalog,ordinaryAbility} from '../disposable/ordinary_ability.mjs'
const root=pathToFileURL(resolve(process.argv[2])+'/')
const pins=JSON.parse(readFileSync(new URL('../disposable/swg_test_studio/parity_modules.json',import.meta.url)))
async function load(name){
  const url=new URL(name,root)
  assert.equal(createHash('sha256').update(readFileSync(url)).digest('hex'),pins['lib/'+name])
  return import(url)
}
const client={...await load('login.js'),...await load('status.js')}
const {opcode}=client,actor='43'
const cat=(...parts)=>Buffer.concat(parts)
const u=(n=0,size=4)=>{const b=Buffer.alloc(size);b.writeUIntLE(n,0,size);return b}
const f=n=>{const b=Buffer.alloc(4);b.writeFloatLE(n);return b}
const w=n=>u(n,2),tag=n=>u(n,1),id=n=>cat(u(Number(n)),u()),text=t=>cat(w(t.length),Buffer.from(t))
const pair=Buffer.alloc(8),zero=u()
const entry={commandName:'ExampleAction',characterAbility:'example_grant',disabled:0,fromServerOnly:0,
  godLevel:0,visible:2,targetType:'optional',toolbarOnly:0,cooldownGroup:'Shared',cooldownGroup2:'Alternate'}
assert.equal(abilityCatalog([entry,{...entry,disabled:1}])(entry.commandName),undefined)
assert.equal(abilityCatalog([entry,{...entry,targetType:'all'}])(entry.commandName).targetType,'all')
assert.equal(abilityCatalog([entry])(entry.commandName).rank,null)
const frame=(pack,body,delta=false)=>cat(w(5),u(opcode(delta?'DeltasMessage':'BaselinesMessage')),
  id(actor),Buffer.from('OERC'),tag(pack),u(body.length),body)
const event=(code,...data)=>cat(w(5),u(opcode('ObjControllerMessage')),u(11),u(code),id(actor),zero,...data)
const ack=(seq,result=0)=>event(279,u(seq),f(.5),u(result),u(7))
function fixture(row=entry){
  const sent=[],owner=new AbortController()
  const api=ordinaryAbility({peer:{actor,send:b=>sent.push(b),nextCommand:()=>9},client,
    catalog:abilityCatalog([row],new Map([[row.commandName,4]])),signal:owner.signal,
    authorize:()=>true,current:()=>({actor,scene:'scene',session:'original',connected:true,current:true,ordinary:true})})
  api.raw(null,{type:'scene',scene:'scene'})
  api.raw(frame(4,cat(emptyOwner().subarray(0,-12),u(1),u(1),tag(0),text('example_grant'),u(2),zero)))
  api.raw(frame(6,cat(w(23),zero,pair,tag(0),pair,zero,pair,pair,pair,w(1),zero,w(0),w(0),pair,pair,
    pair,w(0),pair,zero,pair,pair,tag(0),zero,zero,u(3),u(7),u(60),zero,u(30),
    u(3),u(4),u(80),zero,u(75))))
  return {api,sent,owner}
}
const {api,sent}=fixture()
api.raw(frame(6,cat(w(1),w(12),id(74)),true))
const promise=api.activate(entry.commandName,'self')
assert.equal(api.read().weapon,'74')
assert.equal(sent.length,1)
assert.equal(sent[0].readBigInt64LE(34),BigInt(actor))
assert.equal(sent[0].readUInt32LE(30),opcode('exampleaction'))
assert.throws(()=>api.activate(entry.commandName,'self'))
api.raw(ack(10))
assert.equal(api.read().ack,null)
api.raw(event(1096,tag(36),u(9),u(opcode('exampleaction')),u(opcode('shared')),u(opcode('alternate')),f(0),f(3),f(.1),f(4)))
api.raw(frame(6,cat(w(1),w(21),u(2),u(9),tag(2),w(0),u(54),tag(2),w(2),u(34)),true))
api.raw(frame(4,cat(w(1),w(3),u(1),u(1),tag(0),text('regen'),u(8),u(1)),true))
api.raw(ack(9))
assert.equal((await promise).result,0)
api.raw(event(308,tag(2),id(actor),Buffer.alloc(12),id(actor),Buffer.alloc(12),zero,tag(0),tag(0),tag(1),u(5)))
const report=api.read()
assert.equal(report.ability.grantCount,2)
assert.equal(report.ability.rank,4)
assert.equal(report.toolbarEvidence,null)
assert.equal(report.observations[0].values.cooldown.name,'Shared')
assert.equal(report.observations[0].values.cooldown2.maximum,4)
assert.equal(report.observations[1].changes.health.delta,-6)
assert.equal(report.observations[1].changes.action.delta,4)
assert.equal(report.latest.modifiers.regen.bonus,1)
assert.equal(report.observations.at(-1).proc,true)
assert.equal(report.observations.at(-1).kind,'combat')
assert.equal(report.observations.at(-1).spamType,5)
api.close()
const rejected=fixture({...entry,targetType:'none'})
const done=rejected.api.activate(entry.commandName,'self')
assert.equal(rejected.sent[0].readBigInt64LE(34),0n)
rejected.api.raw(ack(9,3))
assert.equal((await done).result,3)
rejected.api.close()
for(const invalid of [{godLevel:1},{fromServerOnly:1},{disabled:1},{characterAbility:'other'}]){
  const x=fixture({...entry,...invalid})
  assert.throws(()=>x.api.activate(entry.commandName,'self'))
  assert.equal(x.sent.length,0)
  x.api.close()
}
const aborted=fixture()
const pending=aborted.api.activate(entry.commandName,'self')
aborted.owner.abort()
await assert.rejects(pending)

const melee={...entry,commandName:'meleeHit',scriptHook:'meleeHit',characterAbility:'',
  targetType:'required',target:'enemy',validWeapon:'MELEE',invalidWeapon:'',
  addToCombatQueue:1,commandCategory:'commandClicky',cooldownGroup:'defaultattack',toolbarOnly:1}
for(const change of [{commandName:'other'},{fromServerOnly:1},{disabled:1},{godLevel:1},
    {target:'friend'},{validWeapon:'ALL'},{characterAbility:'missing'}]){
  const x=fixture({...melee,...change})
  assert.throws(()=>x.api.basicAttack(change.commandName??'meleeHit','77'))
  assert.equal(x.sent.length,0)
  x.api.close()
}
for(const commandName of ['saberHit','rangedShotpistol','rangedShotrifle','rangedShotlightRifle']){
  const saber=commandName==='saberHit'
  const row={...melee,commandName,scriptHook:saber?'saberHit':'rangedShot',
    targetType:saber?'optional':'required',validWeapon:saber?'ALL_LIGHTSABERS':'ALL',invalidWeapon:saber?'':'HEAVY'}
  assert.equal(abilityCatalog([row])(commandName).basic,true)
}
const attack=fixture(melee)
assert.throws(()=>attack.api.learned('meleeHit'))
assert.throws(()=>attack.api.activate('meleeHit','77'))
assert.throws(()=>attack.api.basicAttack('meleeHit',actor))
const removal=attack.api.basicAttack('meleeHit','77')
assert.equal(attack.sent[0].readBigInt64LE(34),77n)
const hit=event(204,u(17),id(actor),id(99),Buffer.alloc(3),u(opcode('meleehit')),tag(0),
  w(2),id(88),Buffer.alloc(4),w(5),id(77),Buffer.alloc(4),w(27))
hit.writeUInt32LE(27,6)
attack.api.raw(hit)
attack.api.raw(ack(9))
assert.equal((await removal).result,0)
const ref=(a,b)=>cat(text(a),zero,text(b))
attack.api.raw(event(308,tag(0),id(actor),Buffer.alloc(12),id(77),Buffer.alloc(12),id(99),
  ref('combat','sample'),tag(1),id(71),u(33),u(2),u(7),u(8),zero,zero,zero,u(27),u(1),
  tag(0),tag(0),zero,tag(0),zero,tag(0),zero,tag(0),tag(0),tag(1),u(4)))
const data=attack.api.read()
assert.equal(data.ability.grantCount,null)
assert.equal(data.observations[0].weapon,'99')
assert.equal(data.observations[0].damageAmount,27)
assert.equal(data.observations[0].commandNameMatches,true)
const spam=data.observations.at(-1)
assert.equal(spam.selectedPair,true)
assert.equal(spam.damage.blockingArmor,'71')
assert.equal(spam.damage.damageType,2)
assert.equal(spam.damage.elementalDamageType,8)
assert.equal(spam.damage.finalDamage,27)
assert.equal(spam.proc,true)
assert.deepEqual(spam.attack,{table:'combat',key:'sample'})
attack.api.close()

const dots=fixture(melee)
const queued=dots.api.basicAttack('meleeHit','77')
const spamBody=bytes=>event(308,tag(2),id(actor),Buffer.alloc(12),id(77),Buffer.alloc(12),
  u(bytes.length/2),bytes,tag(0),tag(0))
dots.api.raw(cat(spamBody(Buffer.from('@proc/example:trigger','utf16le')),tag(1),u(3)))
const noParticipant=cat(pair,ref('',''),zero)
const body=cat(tag(1),u(0xffffffff),ref('dot_message','fire_dmg_atkr'),
  noParticipant,noParticipant,noParticipant,u(17),f(0),tag(0))
const pad=body.length%2
dots.api.raw(cat(spamBody(cat(w(pad),body,Buffer.alloc(pad))),tag(0),u(4)))
dots.api.raw(ack(9))
await queued
const reports=dots.api.read().observations
assert.equal(reports[0].procMessage.key,'trigger')
assert.equal(reports[1].tick.message.key,'fire_dmg_atkr')
assert.equal(reports[1].tick.integer,17)
dots.api.close()
console.log('Ordinary ability checks passed')
