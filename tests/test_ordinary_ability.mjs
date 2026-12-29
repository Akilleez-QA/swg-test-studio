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
const promise=api.activate(entry.commandName,'self')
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
console.log('Ordinary ability checks passed')
