import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {pathToFileURL} from 'node:url'
import {resolve} from 'node:path'
import {install1596,classify1596} from '../swg_test_studio/sync1596.mjs'
const base=pathToFileURL(resolve(process.argv[2])+'/')
const wire=await import(new URL('world-messages.js',base))
const raw=readFileSync(new URL('world.js',base),'utf8')
const code=install1596(raw)
assert.throws(()=>install1596(code))
assert.throws(()=>install1596(''))
const actor={id:'14'}
const packet=Buffer.alloc(71)
packet.writeUInt16LE(5);packet.writeUInt32LE(11,6)
packet.writeUInt32LE(2161008198,2)
packet.writeUInt32LE(113,10)
packet.writeBigInt64LE(14n,14)
packet.writeInt32LE(-2,30)
packet.writeFloatLE(1,46)
const run=async phase=>{
 const seen=[],sent=[]
 const sample=code.replaceAll("from './","from '"+base.href)
 .replace('export class World {', 'export class World { probe(p,out,phase){this.#peer={send:v=>out.push(v)};this.#phase=phase;this.#receive(p)}')
 .replace('const event = wire.parseWorld(packet, this.#actor);','$& this.capture(event);')
 const {World}=await import('data:text/javascript;base64,'+Buffer.from(sample).toString('base64'))
 const w=new World({character:actor},()=>{},()=>{})
 w.capture=x=>seen.push(x)
 const probe=p=>w.probe(p,sent,phase)
 if(phase==='connecting')return assert.throws(()=>probe(packet))
 for(const n of [-2,-13,-2147483648]){
   const p=Buffer.from(packet);p.writeInt32LE(n,30)
   probe(p)
   assert.deepEqual(sent.pop(),wire.teleportAck(actor.id,n))
   assert.equal(sent.length+seen.length,0)
 }
 for(const offset of [14,26,46,50,62,66,70]){
   const p=Buffer.from(packet);p[offset]=1
   assert.throws(()=>probe(p))
 }
 for(const p of [packet.subarray(0,62),Buffer.concat([packet,Buffer.alloc(1)])])assert.throws(()=>probe(p))
 const reserved=Buffer.from(packet);reserved.writeInt32LE(-1,30)
 assert.throws(()=>probe(reserved))
 const parent=Buffer.concat([packet,Buffer.alloc(8)]);parent.writeInt32LE(241,10)
 assert.throws(()=>probe(parent))
 assert.equal(sent.length+seen.length,0)
 const normal=Buffer.from(packet);normal.writeInt32LE(2,30)
 probe(normal)
 assert.equal(seen.length,1)
 assert.deepEqual(sent,[wire.teleportAck(actor.id,2)])
 assert.equal(classify1596(normal,{type:'motion'},actor.id,phase),'ordinary')
}
for(const phase of ['connecting','loading','ready'])await run(phase)
console.log('Verified actual World receiver offline. No session started.')

import {fixtures1597} from './fixtures1597.mjs'
const suite=fixtures1597(wire,classify1596)
assert.deepEqual(suite.failed,[])
console.log(suite.total,'classifications verified')
