import assert from 'node:assert/strict'
import {select1656,close1656,baseline1713} from './startup1656.mjs'
const profile={username:'inert',scene:'tatooine',characterId:'9'}
const character={id:'9',galaxyId:12},galaxy={id:12,name:'swg',status:'Online'}
let n=0
async function exchange(target,credentials,input){
 n++
 assert.deepEqual(target,{host:'127.0.0.1',port:44453})
 if(input){
   assert.equal(input.selection,character)
   return {galaxy,character,gamePort:44464}
 }
 return {characters:[character],galaxies:[galaxy]}
}
assert.equal((await select1656(exchange,profile,()=>true)).character,character)
await assert.rejects(select1656(exchange,profile,()=>n<3),/roster/)
assert.equal(n,3)
await assert.rejects(select1656(exchange,{...profile,characterId:'10'},()=>true),/actor/)
assert.equal(n,4)
const closes={}
for(const role of ['actor','partner']){
 const c=close1656(role,{peer:role},(k,r)=>closes[k]=r)
 for(const phase of ['connecting','authorizing','selecting','loading','ready'])
   c.state({type:'state',phase,scene:'terrain/tatooine.trn',position:[1,2,3]})
 if(role==='actor'){
   c.request()
   c.state({type:'state',phase:'leaving'})
   c.end('loggedOut')
 }else c.end('disconnected')
 assert.equal(c.exit(),null)
 assert.throws(()=>c.end('loggedOut'))
}
assert.equal(closes.actor.previous_frame,'leaving')
assert.equal(closes.partner.leave_requested,false)
assert.equal(closes.partner.frame,'disconnected')
console.log('PASS selection and current veto, wrong owner, independent close sequences')

const fake={samples:()=>({actor:null,partner:null}),diagnostic:()=>({actor:{revision:5},partner:{revision:6},fault:'partner-observer'}),
  cause:()=>({name:'partner',field:'range',actual:7.2,peer:'private'})}
assert.deepEqual(baseline1713(fake,{},()=>true),{samples:fake.samples(),actor:5,partner:6,terminal:true,current:true,
  lane:'partner',field:'range',expected:6,actual:7.2})
const redacted=baseline1713(fake,{partner:{issue:()=>({field:'private',actual:'secret'})}},()=>false)
assert.equal(redacted.field,'provider')
assert.equal(redacted.actual,null)
assert.equal(redacted.current,false)
