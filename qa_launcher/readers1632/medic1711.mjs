// One approved ordinary cast. The supervisor alone owns durable reservation,
// native encoding, transport and authenticated completion of the original slice.
import {isDeepStrictEqual as same} from 'node:util'
const normal=0x40000000
const id=x=>typeof x==='string'&&/^[1-9]\d{0,18}$/.test(x)&&BigInt(x)>1n&&BigInt(x)<2n**63n
const pos=n=>Number.isSafeInteger(n)&&n>0
const text=x=>typeof x==='string'&&!!x.trim()
export function medic1711(plan,io){
  const j=structuredClone(plan)
  let original=null
  let state='new',gate=null,claimed=false,dispatched=false
  const out={issue:null,attempted:false,sent:false,ack:null,server:null,applied:null}
  const read=()=>structuredClone({...out,gate,state})
  function check(field,expected,actual){
    if(!same(expected,actual)){
      out.issue??={stage:state,field,expected,actual:actual??null}
      throw Error()
    }
  }
  function stop(field){
    out.issue??={stage:state,field,expected:'verified original observation',actual:null}
    state='held'
    return read()
  }
  function ready(){
    const x=io.current(),p=x.pair
    check('job',j,x.job)
    check('eligibility',true,x.current===true&&x.exclusive===true&&x.ordinary===true&&
      x.quiet===true&&x.learned===j.command&&pos(x.swiftHeal)&&x.compatible===true)
    check('ally phase',j.phase,p.phase)
    check('ally prerequisite',null,p.first)
    check('range key',j.command==='me_bacta_grenade_5'?'me_bacta_bomb_5':j.command,p.rangeKey)
    check('both ranges',true,p.commandRange===true&&p.guardRange===true)
    check('pair',true,p.medic===j.medic&&p.ally===j.ally&&p.command===j.command&&
      p.ordinaryMedic===true&&p.ordinaryAlly===true&&p.learned===true&&p.inRange===true&&
      p.los===true&&p.reverseLos===true&&p.validMedic===true&&p.validAlly===true&&p.friend===true&&
      p.vehicle===false&&p.duel===false&&p.attack===false&&p.reverseAttack===false&&
      id(p.weapon)&&Number.isFinite(p.distance)&&p.distance>0&&p.validPair===true&&p.help===true&&p.sameScene===true&&
      pos(p.health)&&pos(p.maxHealth)&&p.health<=p.maxHealth)
    if(j.phase==='initial'){
      check('injured',true,p.ready===true&&p.first===null&&p.damaged===true&&p.injured===true&&p.health<p.healableMax&&p.health<p.maxHealth)
    }else{
      check('same original follow-up',true,x.reuseApproved===true&&x.initialApplied===true&&x.initial?.applied===true&&x.initial.issue===null&&x.initial.gate.phase==='initial'&&
        x.initial.gate.cast!==j.cast&&same({...x.initial.gate,sequence:undefined,cast:j.cast,phase:j.phase},
        {...j,sequence:undefined})&&
        p.ready===true&&p.first===null)
    }
    if(j.phase==='reuse')original=structuredClone(x.initial.server)
    return p
  }
  function begin(){
    if(state!=='new')return null
    state='preflight'
    try{
      check('scope',true,[j.attempt,j.build,j.generation,j.session,j.allySession,j.cast].every(text)&&
        j.session!==j.allySession&&id(j.medic)&&id(j.ally)&&j.medic!==j.ally&&
        pos(j.medicLife)&&pos(j.allyLife)&&['initial','reuse'].includes(j.phase)&&
        text(j.command)&&/^me_bacta_(ampule_[1-6]|grenade_[1-5])$/.test(j.command))
      ready()
      const seq=io.next()
      check('sequence',true,pos(seq)&&seq<normal)
      gate={...j,sequence:seq|normal}
      if(j.phase==='reuse')check('new sequence',true,io.current().initial.gate.sequence!==gate.sequence)
      state='armed'
      return structuredClone(gate)
    }catch{stop('preflight');return null}
  }
  function send(approval){
    if(state!=='armed')return null
    state='approval'
    try{
      check('approval',gate,approval)
      const seq=gate.sequence-normal
      ready()
      check('sequence',seq,io.next())
      // Durable key is the original proof, family and authorized phase,
      // independent of rank changes, nonce, operator recreation or sequence.
      state='reservation'
      claimed=io.reserve(structuredClone(gate))===true
      check('exclusive reservation',true,claimed)
      const p=ready()
      check('sequence',seq,io.next())
      out.health={health:p.health,maxHealth:p.maxHealth}
      state='dispatch'
      let checked=false
      const verify=(n,packet)=>{
        if(state!=='dispatch'||checked||!claimed)return false
        checked=true
        try{
          const b=packet
          dispatched=n===seq&&Buffer.isBuffer(b)&&b.length>=46&&b.readUInt16LE()===5&&
            b.readUInt32LE(2)===0x80ce5e46&&b.readUInt32LE(6)===0x23&&b.readUInt32LE(10)===278&&
            String(b.readBigInt64LE(14))===j.medic&&b.readUInt32LE(22)===0&&
            b.readUInt32LE(26)===gate.sequence&&b.readUInt32LE(30)===io.opcode(j.command)&&
            String(b.readBigInt64LE(34))===j.ally&&46+2*b.readUInt32LE(42)===b.length&&
            io.stockMatches(structuredClone(gate),Buffer.from(b))===true
          return dispatched
        }catch{return false}
      }
      out.attempted=true
      out.sent=null
      const sent=io.ordinary(structuredClone(gate),verify)
      check('verified outbound',true,dispatched)
      check('confirmed send',true,sent)
      out.sent=true
      state='pending'
      return read()
    }catch{return stop('dispatch unavailable')}
  }
  function finish(record){
    if(state!=='pending')return null
    state='receipt'
    try{
      const r=io.authenticate(record)
      check('receipt binding',gate,r.gate)
      check('one uninterrupted slice',true,r.complete===true&&r.exclusive===true&&r.outboundCount===1)
      check('ack count',1,r.acks.length)
      const a=r.acks[0]
      check('ack identity',true,a.kind==='command'&&a.actor===j.medic&&a.sequence===gate.sequence)
      out.ack=a
      check('queue result',0,a.result)
      check('server count',1,r.executions.length)
      const e=r.executions[0]
      check('original command',true,e.actor===j.medic&&e.command===j.command&&e.sequence===gate.sequence)
      check('original ally',j.ally,e.target)
      check('actual recipient',j.ally,e.actual)
      check('native binding',true,e.complete===true&&e.authorityVerified===true&&
        e.attempt===j.attempt&&text(e.authority)&&text(e.lifetime))
      const times=[e.enqueue,e.execute,e.success]
      check('execution and return',true,times.every(v=>Number.isFinite(v)&&v>=0)&&
        e.enqueue<=e.execute&&e.execute<=e.success)
      if(j.phase==='reuse'){
        check('same authority',original.authority,e.authority)
        check('same lifetime',original.lifetime,e.lifetime)
        check('ordered execution',true,e.execute>=original.success)
      }
      out.server=structuredClone(e)
      check('successful action',true,e.action)
      out.applied=true
      state='settled'
      return read()
    }catch{return stop('receipt unavailable')}
  }
  return Object.freeze({begin,send,finish,read})
}
