import test from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {registerHooks} from 'node:module'
import {setTimeout as wait} from 'node:timers/promises'
import {pair838,pairGuard838} from '../pair838.mjs'

// Reuse the two in-memory World streams and raw frame builders. Expose only
// the fixture, delegate its guard and give the loop its proof before finish().
const fixture=new URL('./test_owners838.mjs?pairFixture',import.meta.url)
const mock=registerHooks({load(url,ctx,next){
  if(url!==fixture.href)return next(url,ctx)
  const original=readFileSync(fixture,'utf8').split("test('two independent owner streams")
  assert.equal(original.length,2)
  const source=original[0]
    .replace("return phase!==options.deny","return options.guard(phase,data)")
    .replace("return cb.finish({server,ended:","return ({server,ended:")+
    '\nexport {run,pools,transform,roles,ids}'
  return {format:'module',source,shortCircuit:true}
}})
const {run,pools,transform,roles,ids}=await import(fixture.href)
mock.deregister()

function example(t,options={}){
  let interrupted=false,g,insideAck=false
  const calls=[]
  const guard=()=>{if(interrupted)throw Error('private host diagnostic')}
  const verify=pairGuard838(guard)
  const f=run(t,{guard:verify})
  async function call(op,args){
    const {phase}=args,out=phase==='outside'
    calls.push(phase+'-'+op)
    if(options.stuck===op){
      interrupted=true
      return new Promise(()=>{})
    }
    if(op==='arm'){
      assert(!out||insideAck)
      assert.equal(args.actor,ids.actor)
      assert.equal(args.target,ids.partner)
      assert.equal(args.step,out?'ready-out':'ready-in')
      assert.equal(args.sequence,out?0x40000040:0x40000020)
      const ready=f.ready(args,out)
      assert.equal(verify('ready',ready),false)
      if(options.substitute)return {...ready,sequence:0x40000060}
      if(options.expired)return {...ready,expires_ms:Date.now()-1}
      if(!out){
        f.boot('actor',ready.medic_xyz,true)
        f.boot('partner',ready.ally_xyz)
      }
      for(const k of roles)f.emit(k,pools(k,1080,out?11:8))
      if(out)setImmediate(()=>f.emit('partner',transform('partner',ready.ally_xyz)))
      return ready
    }
    if(op==='issue'){
      g=args
      assert.equal(verify('issue',g),false)
      assert.equal(f.commands('actor').length,out?1:0)
      await wait(1)
      if(options.moved)f.emit('partner',pools('partner',1081,9))
      if(options.lost)interrupted=true
      return !options.deny
    }
    if(op==='effects'){
      assert.deepEqual(args,{phase})
      assert.equal(f.commands('actor').length,out?2:1)
      await wait(5)
      if(options.unknown)throw Error('private host diagnostic')
      return f.measure(g,out)
    }
    assert.equal(op,'complete')
    assert.equal(args.report.casts.length,out?2:1)
    assert.equal(args.report.issue,null)
    assert.equal(args.report.casts.at(-1).sequence,g.sequence)
    for(const id of Object.values(ids))assert(!JSON.stringify(args).includes(id))
    if(options.refuse===phase)return false
    if(out)return args.report
    insideAck=true
    return {stage:'outside',issue:null,measured:false}
  }
  return {f,calls,invoke:()=>pair838({owners:f.cb,guard,call})}
}

test('two signed windows on one pair, causal effects and completion before the next arm',async t=>{
  const {f,calls,invoke}=example(t)
  const result=await invoke()
  assert.equal(result.measured,true,JSON.stringify(result))
  assert.deepEqual(result.casts.map(c=>c.excluded),[[],['ally']])
  assert.deepEqual(calls,['inside','outside'].flatMap(p=>['arm','issue','effects','complete'].map(k=>p+'-'+k)))
  assert.deepEqual(f.calls,['ready','issue','finish','ready','issue','finish'])
  await assert.rejects(invoke)
  assert.equal(f.commands('partner').length,0)
  assert.deepEqual(f.commands('actor').map(b=>b.readUInt32LE(26)),[0x40000020,0x40000040])
})

for(const [reason,options,sent] of [
  ['stale sequence',{substitute:true},0],['expired grant',{expired:true},0],
  ['authorization denied',{deny:true},0],['guard loss after host approval',{lost:true},0],
  ['owner state changed while waiting',{moved:true},0],
  ['guard loss during a silent wait',{stuck:'effects'},1],
  ['unknown effect delivery',{unknown:true},1],['first completion refused',{refuse:'inside'},1],
  ['last completion refused',{refuse:'outside'},2],
])test(reason+' stops the loop without a retry',async t=>{
  const {f,calls,invoke}=example(t,options)
  const result=await invoke()
  assert.equal(result.measured,false)
  assert(result.issue)
  assert(!JSON.stringify(result).includes('private host diagnostic'))
  assert.equal(result.sent,sent,JSON.stringify(result))
  assert.equal(f.commands('actor').length,sent)
  assert.equal(f.commands('partner').length,0)
  if(sent<2)assert(!calls.includes('outside-arm'))
  await assert.rejects(invoke)
})
