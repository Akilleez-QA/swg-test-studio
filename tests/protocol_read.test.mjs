import { test } from 'node:test'
import assert from 'node:assert/strict'
import { baseline } from '../swg_test_studio/protocol_read.mjs'

class Reader {
  pos=0
  constructor(packet){this.packet=packet}
  read(n){const i=this.pos; this.pos+=n; if(this.pos>this.packet.length) throw Error(); return i}
  u16(){return this.packet.readUInt16LE(this.read(2))}
  u32(){return this.packet.readUInt32LE(this.read(4))}
  int(){return this.packet.readInt32LE(this.read(4))}
  byte(){return this.packet[this.read(1)]}
  text(){const count=this.u16(),i=this.read(count); return this.packet.subarray(i,i+count).toString()}
  float(){return this.packet.readFloatLE(this.read(4))}
  id(){return String(this.packet.readBigInt64LE(this.read(8)))}
}
const z=n=>Buffer.alloc(n)
const cat=(...parts)=>Buffer.concat(parts)
const u=n=>{const b=z(4);b.writeUInt32LE(n);return b}
const count=n=>Buffer.from([n,0])
const str=s=>cat(count(s.length),Buffer.from(s))
test('complete owner command baseline required for presence and absence',()=>{
 const prefix=cat(count(16),z(8),u(2),z(12),u(1),z(5),str('mod'),z(8),z(44),z(8))
 const present=cat(prefix,u(1),z(5),str('place_streetlamp'),u(1),u(8))
 assert.equal(baseline(new Reader(present),'OERC'),'present')
 assert.equal(baseline(new Reader(cat(prefix,z(12))),'OERC'),'absent')
 assert.throws(()=>baseline(new Reader(present.subarray(0,-1)),'OERC'))
 assert.throws(()=>baseline(new Reader(cat(prefix,u(1),z(4),u(1))),'OERC'))
})
test('city role requires a complete, consistent player package',()=>{
 for (const [role,title] of ['not_citizen','mayor','militia','citizen'].entries()){
   const packet=cat(count(17),z(4),str(''),z(4),str(''),z(21),str(role?'town':''),Buffer.from([role]),z(28))
   assert.equal(baseline(new Reader(packet),'YALP'),title)
   assert.throws(()=>baseline(new Reader(packet.subarray(0,-1)),'YALP'))
 }
})
