import assert from 'node:assert/strict'
import {keys,receipt1198} from './receipt1198.mjs'
import {tradeFlow} from '../../swg_test_studio/trade_flow.mjs'
const attempt='a'.repeat(32),ids=['5','6','7'],events=[]
const party=(actor,bag)=>({actor,bag,session:actor.repeat(32),fresh:true,ordinary:true,approved:true})
const snap=(at,a=[],b=[])=>({at,attempt,sender:'3',recipient:'4',complete:true,a,b})
const rows=parent=>keys.map((key,i)=>({key,id:ids[i],parent,arrangement:-1,ready:true,present:true,
 ...(i===2?{unique:true,temporary:true}:{charges:1})}))
const t={attempt,ticket:'SWG-1198',build:'f'.repeat(12),a:party('1','3'),b:party('2','4'),openedAt:0,expiresAt:100,now:60,
 baseline:{...snap(1),freeA:3,freeB:3},issued:{...snap(2,rows('3')),normalStatic:true},events,
 received:{...snap(40,[],rows('4')),departed:ids,directB:ids},
 challenge:{...snap(50,[],rows('4')),targetBag:'4',key:keys[2],heldThroughout:'7',normalStatic:true,
 attempts:1,spaceAvailable:true,ordinary:true,explicitDuplicateRefusal:true}}
const event=(role,kind,data={})=>events.push({role,kind,attempt,step:events.length+1,at:events.length+3,...data})
const send=(role,action,data)=>event(role,'sent',{action,...data})
function custody(){event('a','custody',{actor:'1',partner:'2',items:ids,held:true});event('b','custody',{actor:'2',partner:'1',items:[],held:true})}
send('a','request');event('b','requested',{actor:'2',partner:'1'});send('b','join')
event('a','begin',{partner:'2'});event('b','begin',{partner:'1'});custody()
for(const item of ids){send('a','offer',{item});event('b','offer',{item})}
send('a','accept');event('b','accept');send('b','accept');event('a','accept')
event('a','verification');event('b','verification');custody()
send('a','verify');event('b','verify');custody();send('b','verify');event('a','verify')
event('b','complete');event('a','complete')
const read=(x,verify=()=>true)=>receipt1198(x,{verify,tradeFlow})
assert.deepEqual(read(t),{stage:'observed',transfer:true,duplicate:true})
assert.equal(read(t,()=>false).transfer,null)
for(const change of [x=>x.b.session=x.a.session,x=>x.baseline.b.push({}),x=>x.issued.a[1].charges=2,
 x=>x.events[8].item='7',x=>x.events[11].item='6',x=>x.events[12].kind='money',
 x=>x.events[4].partner='9',x=>x.events[22].attempt='f'.repeat(32),x=>x.events.pop(),
 x=>x.received.departed=[],x=>x.received.directB=[],x=>x.received.b[2].parent='3',
 x=>x.received.b[2].unique=false,x=>x.received.b[2].temporary=null,x=>x.received.b[0].charges=null,
 x=>x.received.b[1].id='8',x=>x.received.a.push({}),x=>x.received.complete=false]){
 const x=structuredClone(t);change(x);assert.equal(read(x).transfer,null)
}
for(const change of [x=>delete x.challenge,x=>x.challenge.explicitDuplicateRefusal=false,x=>x.challenge.spaceAvailable=false,
 x=>x.challenge.attempts=2,x=>x.challenge.heldThroughout='8',x=>x.challenge.b.push({})]){
 const x=structuredClone(t);change(x);assert.deepEqual(read(x),{stage:'duplicate',transfer:true,duplicate:null})
}
console.log('Synthetic receipt boundaries passed')
