import assert from 'node:assert/strict'
import test from 'node:test'
import {readFileSync} from 'node:fs'
import {load} from '../fresh_create.mjs'
import {progressionOwner} from '../progression_owner.mjs'
const client=await load(process.env.STUDIO_TEST_LIBRARY)
const binding={characterId:'42',body:'object/creature/player/human_male.iff'}
const open=(claim=()=>true)=>progressionOwner({client,binding,claim,current:b=>b===binding})
function packet(text){
  const p=Buffer.alloc(12+text.length)
  p.writeUInt16LE(3)
  p.writeUInt32LE(client.opcode('ConGenericMessage'),2)
  p.writeUInt16LE(text.length,6)
  p.write(text,8,'ascii')
  return p
}
// Optionally feed the emitted records from the isolated Java simulation.
const frame=(type,key)=>'STUDIO1|'+type+'|42|11|'+key.repeat(32)
const [start,complete,second,failed,third]=process.env.STUDIO_SYNTHETIC_FRAMES?
  readFileSync(process.env.STUDIO_SYNTHETIC_FRAMES,'ascii').trimEnd().split('\n'):[
    frame('P','a'),frame('C','a')+'|'+binding.body+'|example_1a|example|12|class_next|combat_general|0|1|6|expertise,other|',
    frame('P','b'),frame('F','b'),frame('P','c')]
test('only the original reliable owner stream can settle its pending delivery',async()=>{
  const seen=new Set()
  const claim=({correlation})=>!seen.has(correlation)&&!!seen.add(correlation)
  const owner=open(claim)
  assert.equal(owner.raw(packet('ordinary output')),false)
  assert.equal(owner.raw(packet(start)),true)
  const pending=await owner.pending
  assert.equal(pending.characterId,binding.characterId)
  assert.equal(owner.raw(packet(complete)),true)
  const message=await owner.prepared
  assert.equal(message.correlation,pending.correlation)
  assert.equal(message.result.points,6)
  assert.ok(message.result.skills.includes('expertise'))
  assert.deepEqual(message.result.ranks,[])
  assert.throws(()=>owner.raw(packet(complete)))
  assert.throws(()=>open(claim).raw(packet(start)))
  const failure=open(claim)
  failure.raw(packet(second))
  failure.raw(packet(failed))
  await assert.rejects(failure.prepared,/reported progression failure/)
  const disconnected=open(claim)
  disconnected.raw(packet(third))
  disconnected.close()
  await assert.rejects(disconnected.prepared)
  const wrong=packet(start)
  wrong.writeUInt32LE(1,wrong.length-4)
  for(const p of [wrong,packet(complete),packet(start.replace('|42|','|43|')),packet(start).subarray(0,-1)]){
    assert.throws(()=>open().raw(p))
  }
  for(const p of [packet(start),packet(failed),packet(complete.replace('|11|','|12|'))]){
    const other=open()
    other.raw(packet(start))
    assert.throws(()=>other.raw(p))
    await assert.rejects(other.prepared)
  }
})
