import {test} from 'node:test'
import assert from 'node:assert/strict'
import {creditGate} from './credit1315.mjs'
test('require post-flush callback before the matching cursor, exactly once',()=>{
  for(const i of [0,1]){
    let live=true
    const gate=()=>creditGate(()=>live)
    const g=gate(),h=gate(),early=gate(),lost=gate()
    assert.throws(()=>early.take('actor'))
    assert.equal(early.allow(i),false)
    assert.equal(g.allow(i),true)
    g.take(['actor','partner'][i])
    assert.throws(()=>g.take(['actor','partner'][i]))
    assert.equal(h.allow(i),true)
    assert.throws(()=>h.take(['partner','actor'][i]))
    assert.equal(lost.allow(i),true)
    live=false
    assert.throws(()=>lost.take('actor'))
  }
})
