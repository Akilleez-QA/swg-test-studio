import {link1663} from './link1663.mjs'
import assert from 'node:assert/strict'
const identities={},decisions={},sent=[],units=['10','12','14']
for(const k of ['actor','partner']){
 identities[k]={actor:k,peer:k,openedAt:Date.now()-1000,expiresAt:Date.now()+30000}
 decisions[k]={...identities[k],current:true,ordinary:true,clear:true}
}
const c=link1663({identities,decisions},m=>sent.push(m))
let n=0
c.registerLeave(()=>n++,{actor:{measured:()=>units},partner:{measured:()=>[]}})
const grant={ticket:'SWG-1198'}
const b=c.bind({actor:'a',partner:'b'})
await c.receive({id:1,op:'response',decisions,value:{grant}})
await b
assert(c.current(grant))
const reservation={key:'synthetic'}
const r=c.exchange('issue',{reservation})
await c.receive({id:2,op:'converge',reservation,units,decisions})
assert.deepEqual(sent.pop(),{op:'measured',id:2,units})
await assert.rejects(c.receive({id:2,op:'converge',reservation,units,decisions}))
await c.receive({id:2,op:'response',decisions,value:{units}})
assert.deepEqual(await r,{units})
decisions.actor.current=false
assert.equal(c.current(grant),true)
const next=c.exchange('arm',{})
await assert.rejects(c.receive({id:3,op:'response',decisions,value:{}}))
assert.equal(c.current(grant),false)
c.fail()
await assert.rejects(next)
assert.equal(n,1)
const ended=link1663({identities,decisions},()=>{})
ended.close('partner',{})
assert.equal(ended.decision('actor'),null)
ended.fail()
assert.equal(ended.loss().name,'partner')
assert.equal(ended.loss().field,'closed')
console.log('PASS bound lifetime, one convergence, duplicate challenge and veto')
