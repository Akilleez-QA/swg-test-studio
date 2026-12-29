import {test} from 'node:test'
import assert from 'node:assert/strict'
import {warLedger,tables1222,launch1222} from './launch1222.mjs'
import {pairInput1222} from './input1222.mjs'
import {fixture} from '../dispatch1221-studio/pairFixture.mjs'
function setup(){
  const x=fixture(),{args}=x
  for(const v of [args.task,args.approval,...Object.values(args.tasks),...Object.values(args.events)]){
    v.id='Controller-P11-292';v.tester='W2'
  }
  for(const r of ['actor','partner']){
    args.events[r].processed=Date.now()
    args.tasks[r].expires=Math.floor(Date.now()/1000)+100
  }
  return x
}
test('two independent foreground controls, closed attempt cannot rebind',()=>{
  const {args:{tasks,events}}=setup(),worlds={actor:{},partner:{}}
  const h=pairInput1222(tasks,events,worlds),sent=[]
  try{
    for(const w of Object.values(worlds))h.connect(w,'terrain/tatooine.trn',x=>sent.push(x))
    assert.equal(sent.length,2)
  }finally{h.close()}
  assert.throws(()=>pairInput1222(tasks,events,worlds))
})
test('inactive source cannot open a World',async()=>{
  await assert.rejects(launch1222(setup().args,{},{}),/Unverified/)
})
function ledger(){
  const {args,frame}=setup()
  const input={war:'revision-1'}
  const l=warLedger(args.task,(r,f,kind)=>({...f,role:r,kind,current:true,mutual:true,
    own:r==='actor'?1:2,enemy:r==='actor'?2:1,victim:'200',warPvp:true,grounded:true,eligible:true,
    credited:true,before:[0,0],after:[1,0],...input}))
  l.mutual('actor',frame('actor'))
  return {l,frame,input}
}
test('only mirrored identities, no replay or unrelated war',()=>{
  for(const drift of [{war:'other'},{enemy:99},{actor:'100'},{current:false}]){
    const {l,frame,input}=ledger()
    Object.assign(input,drift)
    assert.throws(()=>l.mutual('partner',frame('partner')))
  }
  const {l,frame}=ledger()
  l.mutual('partner',frame('partner'));l.ended('revision-1')
  assert.throws(()=>l.mutual('actor',frame('actor')))
})
test('one actual credit and both correlated scores and notices',()=>{
  const {l,frame}=ledger()
  l.mutual('partner',frame('partner'))
  const view={data:{kills:[1,0]}},war='revision-1'
  const s={history:[{action:'offer',war,actor:view,partner:view}],streams:['actor','partner'].map(role=>({role,kill:{winner:'actor',war}}))}
  assert.equal(l.attribution(s),null)
  l.credit('actor',{...frame('actor'),cursor:2})
  assert.deepEqual(l.attribution(s),{winner:'actor',war})
  s.streams.pop()
  assert.equal(l.attribution(s),null)
  assert.throws(()=>l.credit('actor',frame('actor')))
})
test('missing current UI is unknown, never an implicit close',()=>{
  const {args,frame}=setup()
  const t=tables1222(args.task,()=>undefined,()=>()=>undefined)
  const f={...frame('actor'),event:{type:'page',page:5,commands:[{narrow:['','','onInactiveGuildWarTableDictionaryResponse']}]}}
  t.observe('actor',f)
  assert.throws(()=>t.view('actor',{}),/unavailable/)
  assert.throws(()=>t.observe('actor',{event:{type:'pageClose',page:5}}),/close/)
})
