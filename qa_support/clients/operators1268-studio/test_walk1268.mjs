import assert from 'node:assert/strict'
import {approach} from './walk1268.mjs'
const sent=[], p=i=>[-6131-1.375*i,5,1860+.25*i]
const bus={clock:()=>Math.floor(performance.now()),move:(...args)=>sent.push(args)}
const w=approach(bus,()=>true)
for(let i=1;i<=9;++i){
  const row={index:i,op:i===9?'stop':'walk',position:p(i-1),target:p(Math.min(i,8))}
  const result=w.frame(row)
  await assert.rejects(w.frame(row))
  assert.deepEqual(await result,{sent:true,index:i})
}
assert.equal(sent.length,9)
assert.deepEqual(sent.map(x=>x.at(-1)),[...Array(8).fill(1.35),0])
assert(w.stopped&&w.accepts(p(8)))
w.correction(p(7))
assert(!w.valid())
for(const change of [{target:p(2)},{index:2},{op:'stop'},{target:[NaN,1,2]}]){
  const alt=approach(bus,()=>true)
  await assert.rejects(alt.frame({position:p(0),target:p(1),index:1,op:'walk',...change}))
  assert(!alt.valid())
}
assert.equal(sent.length,9)
