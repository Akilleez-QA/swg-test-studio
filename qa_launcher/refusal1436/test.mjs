import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {birth1198} from './birth1198.mjs'
const entries=JSON.parse(readFileSync(new URL('./labels.json',import.meta.url)))
const opcode=k=>({ClientPermissionsMessage:1,ClientCreateCharacter:2,ClientCreateCharacterFailed:3,ClientCreateCharacterSuccess:4})[k]
const word=(v,n=4)=>{const b=Buffer.alloc(n);b.writeUIntLE(v,0,n);return b}
const text=v=>Buffer.concat([word(v.length,2),Buffer.from(v)])
const name='Ababababab'
function one(table,key,index=0,mutate=f=>f){
  const t={id:'Controller-P13-367',tester:'W3',recipe:'entertainer367',profession:'entertainer_1a',expires:Math.floor(Date.now()/1000)+60}
  const b=birth1198(t,name,opcode)
  b.request({characters:[],station:1,galaxy:1},Buffer.concat([word(6,2),word(1),Buffer.from([1,1,0,1,0])]))
  const frame=mutate(Buffer.concat([word(3,2),word(3),word(name.length),Buffer.from(name,'utf16le'),text(table),word(index),text(key)]))
  try{return b.response(frame).refusal}finally{assert.throws(()=>b.response(frame))}
}
assert.equal(entries.length,19)
for(const [table,key,label] of entries){
  assert.equal(one(table,key),label)
  assert.equal(one(table,key,1),'creation-refused-other')
  assert.equal(one(table.toUpperCase(),key),'creation-refused-other')
  assert.equal(one(table,key+'x'),'creation-refused-other')
  assert.throws(()=>one(table,key,0,f=>f.subarray(0,-1)))
  assert.throws(()=>one(table,key,0,f=>{f[10]^=1;return f}))
}
