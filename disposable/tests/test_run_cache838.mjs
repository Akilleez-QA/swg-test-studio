// Synthetic client boundary. test_cache_client838 exercises the underlying
// real packet codecs, owner journal, resolved geometry and directed reply.
import test from 'node:test'
import assert from 'node:assert/strict'
import {runCache838,result838} from '../run_cache838.mjs'

const privateText='never-publish'
const recipe=route=>'cache68'+route.toLowerCase()
const digest=n=>String(n).repeat(64)
function fixture(route='Imperial',options={}){
  const calls=[],steps=[],setup={kind:'entry',recipe:recipe(route),receipt:digest(1),secret:privateText}
  const journal=[[2,1,null],[4,3,null],[0x1f08,7,0],[0x1e08,0x107,1],[null,null,null]].map(
    ([active_mask,done_mask,terminals_completed],i)=>({active_mask,done_mask,terminals_completed,
      present:i!==4,revision:i+3,raw:privateText}))
  const reads={actor:privateText,stage:'entry',route,issue:null,approach:null,attempted:null,
    transitions:[],journal:[],spoken:[],sent:[],played_delta_s:null,past_900:null,response:null,
    removed:null,measured:false}
  let pending=null,closed=false
  const edge=name=>{
    reads.transitions.push(name)
    reads.journal.push(journal[reads.journal.length])
    reads.revision=reads.journal.at(-1).revision
  }
  function arm(kind,i){
    const {revision,active_mask,done_mask}=reads.journal.at(-1)
    pending={kind,recipe:setup.recipe,revision,previous:digest(i),active_mask,done_mask,private:privateText}
    reads.stage=kind
  }
  const client={
    read:()=>structuredClone(reads),pending:()=>pending,
    async approach(s){
      assert.equal(s,setup)
      steps.push('approach')
      reads.approach={steps:13,reads:15,sent:15,complete:true,arrival:true,issue:null,private:privateText}
      edge('approach');edge('arrived');reads.stage='draci'
    },
    land(landing){
      assert.equal(landing.kind,pending.kind)
      steps.push(landing.kind)
      pending=null
    },
    advance(){
      assert.equal(pending,null)
      switch(reads.stage){
      case 'draci':
        reads.sent.push('converse');reads.stage='s_41';break
      case 's_41':case 's_10':case 's_44':
        reads.spoken.push(reads.stage)
        reads.sent.push('reply')
        reads.stage={s_41:'s_10',s_10:'s_44',s_44:'s_48'}[reads.stage]
        break
      case 's_48':reads.spoken.push('s_48');reads.stage='launch';break
      case 'launch':edge('launched');arm('terminal',1);break
      case 'terminal':reads.sent.push('use');reads.stage='progress';break
      case 'progress':edge('one-terminal');arm('return',2);break
      case 'return':reads.stage='interval';break
      case 'interval':
        reads.played_delta_s=options.played??930
        reads.past_900=reads.played_delta_s>900
        reads.stage='prompt'
        break
      case 'removal':
        edge('removed');reads.removed=true;reads.sent.push('converse');reads.stage='reply';break
      case 'reply':
        reads.response='s_20';reads.measured=true;reads.stage='complete';break
      default:throw Error(privateText)
      }
    },
    confirm(row){
      steps.push('abandon');assert.equal(row.revision,6)
      reads.sent.push('abandon');reads.stage='removal'
    },
    stop(){closed=true}
  }
  async function call(op,p){
    calls.push({op,p})
    if(options.error===op)throw Error(privateText)
    if(op==='arrival')return options.denied?false:true
    if(op==='leg')return {kind:p.kind,receipt:digest(calls.length)}
    if(op==='abandon'){
      if(options.stale)reads.revision++
      return {...p,confirmed:!options.reject}
    }
    throw Error(privateText)
  }
  return {client,setup,reads,steps,calls,closed:()=>closed,
    run:()=>runCache838({client,setup,call,guard:()=>!options.stop||!calls.length})}
}
for(const route of ['Imperial','Rebel'])test(route+' consumes exact host callbacks once, preserving passive close checks',async()=>{
  const f=fixture(route)
  const r=await f.run()
  assert.equal(r.issue,null)
  assert.equal(r.measured,true)
  assert.equal(f.closed(),false)
  assert.deepEqual(result838(f.client),r)
  assert.equal(JSON.stringify(r).includes(privateText),false)
  assert.deepEqual(f.steps,['approach','terminal','return','abandon'])
  assert.deepEqual(f.calls,[{op:'arrival',p:{}},
    {op:'leg',p:{kind:'terminal',recipe:recipe(route),revision:5,previous:digest(1),active_mask:0x1f08,done_mask:7}},
    {op:'leg',p:{kind:'return',recipe:recipe(route),revision:6,previous:digest(2),active_mask:0x1e08,done_mask:0x107}},
    {op:'abandon',p:{quest:'quest/legacy_button_'+(route==='Imperial'?'':'reb_')+'darklighter',revision:6}}])
  assert.equal((await f.run()).issue,'replay')
  assert.equal(f.calls.length,4)
  f.reads.issue='directed'
  assert.equal(result838(f.client).measured,false)
  assert.equal(result838(f.client).response,null)
})
test('no walking on lost admission or reservation refusal, no retry of an uncertain leg',async()=>{
  for(const [opts,issue,n] of [[{stop:true},'scope',1],[{denied:true},'arrival',1],
    [{error:'arrival'},'arrival',1],[{error:'leg'},'exchange',2]]){
    const f=fixture('Imperial',opts)
    const r=await f.run()
    assert.equal(r.issue,issue)
    assert.equal(f.closed(),true)
    assert.equal(f.calls.length,n)
    assert.equal(f.steps.length,n-1)
    assert.equal(JSON.stringify(r).includes(privateText),false)
  }
})
test('foreground confirmation is never inferred and stale replies are declined',async()=>{
  for(const [opts,issue,n] of [[{played:900},'confirmation',3],[{stale:true},'stale',4],
    [{reject:true},'confirmation',4],[{error:'abandon'},'confirmation',4]]){
    const f=fixture('Rebel',opts)
    const r=await f.run()
    assert.equal(r.issue,issue)
    assert.equal(f.calls.length,n)
    assert.equal(f.steps.includes('abandon'),false)
    assert.equal(r.removed,null)
    assert.equal(r.measured,false)
    assert.equal(result838(f.client).issue,issue)
  }
})
test('malformed evidence cannot export private values or fabricate success',async()=>{
  const f=fixture()
  await f.run()
  f.reads.journal[2].active_mask=privateText
  f.reads.spoken[0]=privateText
  f.reads.approach.issue=privateText
  const r=result838(f.client)
  assert.equal(r.measured,false)
  assert.equal(r.issue,'unverified')
  assert.equal(r.journal.length,2)
  assert.equal(JSON.stringify(r).includes(privateText),false)
})
