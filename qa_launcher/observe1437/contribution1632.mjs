// No transport. Studio supplies the authenticated evidence from this one live
// operation, including the entire outgoing command slice and all owner CM279s.
import {isDeepStrictEqual as same} from 'node:util'
const hex=(v,n=64)=>typeof v==='string'&&v.length===n&&/^[0-9a-f]+$/.test(v)&&!/^0+$/.test(v)
function requireIt(ok,field){if(!ok)throw Error('718-credit-'+field)}
export function provider1632(setup,{authenticate,opcode,combatEvent}){
 const {grant:g,ids,prior_sha}=structuredClone(setup)
 const [actor,device,beast,target,weapon]=ids
 requireIt(g.recipe==='beast718'&&g.tester==='W8'&&g.scene==='tatooine'&&g.ordinary===true&&g.fresh===true&&
  g.actor===actor&&ids.length===5&&new Set(ids).size===5&&ids.every(id=>typeof id==='string'&&/^[1-9][0-9]{0,18}$/.test(id)&&BigInt(id)>1n&&BigInt(id)<2n**63n)&&
  hex(g.request)&&hex(g.generation)&&hex(g.attempt,32)&&hex(prior_sha),'scope')
 let spent=false
 return function contribution(grant,p,sequence){
  requireIt(!spent,'consumed');spent=true
  requireIt(same(grant,g)&&same(ids,p)&&Number.isInteger(sequence)&&sequence>0x40000000&&sequence<0x80000000,'sequence')
  const e=authenticate(structuredClone(g),[...ids],prior_sha,sequence)
  requireIt(e?.complete===true&&e.sameLifetimes===true&&e.beforeArm===true&&e.spend===1&&
     Array.isArray(e.commands)&&e.commands.length===1&&Array.isArray(e.acks)&&e.acks.length===1,'stream')
  const r=e.proof
  requireIt(r?.request===g.request&&r.generation===g.generation&&r.attempt===g.attempt&&same(r.ids,ids)&&
    r.prior_sha===prior_sha&&hex(r.evidence_sha)&&[actor,beast].includes(r.winner)&&
    Number.isSafeInteger(r.owner_damage)&&r.owner_damage>0&&r.owner_damage<2**31,'proof')
  requireIt([g.created,r.select_ms,r.credit_ms,g.expires].every(Number.isSafeInteger)&&
    g.created<=r.select_ms&&r.select_ms<=r.credit_ms&&r.credit_ms<g.expires,'time')
  const b=e.commands[0]
  requireIt(Buffer.isBuffer(b)&&b.length===48&&b.readUInt16LE(0)===5&&b.readUInt32LE(2)===opcode('ObjControllerMessage')&&
    b.readUInt32LE(6)===0x23&&b.readUInt32LE(10)===278&&b.readBigInt64LE(14)===BigInt(actor)&&
    b.readUInt32LE(22)===0&&b.readUInt32LE(26)===sequence&&b.readUInt32LE(30)===opcode('rangedshot')&&
    b.readBigInt64LE(34)===BigInt(target)&&b.readUInt32LE(42)===1&&b.readUInt16LE(46)===99,'send')
  const a=combatEvent(e.acks[0],actor)
  requireIt(a?.kind==='command'&&a.actor===actor&&a.sequence===sequence&&a.result===0,'ack')
  return {actor,target,weapon,request:g.request,sequence,owner_damage:r.owner_damage,credit:true}
 }
}
