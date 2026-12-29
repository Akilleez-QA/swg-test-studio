// Successor-only private factory. Does not start the reader or perform a send.
import {isDeepStrictEqual as same} from 'node:util'
const need=(ok,why)=>{if(!ok)throw Error('718-'+why)}
const digest=v=>typeof v==='string'&&/^[0-9a-f]{64}$/.test(v)&&new Set(v).size>1
export function join1638(setup,peer,modules,{preflight,verified}){
  const original=structuredClone(setup)
  const {grant:g,ids,prior_sha}=original
  const {reader1638,provider1632,beast718,ordinary,opcode,combatEvent}=modules
  need([reader1638,provider1632,beast718,ordinary,opcode,combatEvent,preflight,verified].every(x=>typeof x==='function'),'components')
  const current=()=>{
    const binding=preflight()
    need(binding?.current===true&&binding.preArmReader===true&&binding.sequenceWitness===true&&
      digest(binding.generation)&&binding.generation===g.generation&&
      digest(binding.previousGeneration)&&binding.generation!==binding.previousGeneration&&
      digest(binding.native)&&binding.native===g.native&&same(binding.setup,original)&&
      peer.current(structuredClone(g),[...ids])===true,'preflight')
  }
  need(digest(prior_sha)&&same(setup,{grant:g,ids,prior_sha}),'setup')
  current()
  const authenticate=reader1638(original,{opcode,combatEvent,verified:()=>{current();return verified()}})
  const contribution=provider1632(original,{authenticate,opcode,combatEvent})
  const bound={current:(a,b)=>{current();return same(a,g)&&same(b,ids)},
    observe:()=>peer.observe(),spend:x=>peer.spend(x),send:f=>peer.send(f),contribution}
  return beast718(g,ids,bound,{ordinary,opcode,combatEvent})
}
