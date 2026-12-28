// Controller-P09-400 only. No transport, lifecycle, setup actions, polling or verdict.
import {createHash} from 'node:crypto'
import {readFileSync} from 'node:fs'
import {isDeepStrictEqual} from 'node:util'

const digest=b=>createHash('sha256').update(b).digest('hex')
const pin=value=>digest(JSON.stringify(value))
const hex=(x,n=64)=>typeof x==='string'&&x.length===n&&/^[0-9a-f]+$/.test(x)&&!/^0+$/.test(x)
const need=b=>{if(!b)throw Error('Unverified Burst operation')}
const reader=readFileSync(new URL('./measure825.mjs',import.meta.url))
need(digest(reader)==='0786907b8deea518d78b1003bc9808c19e9383284fc0938a3ae7bc0a44f40183')
const {burst825}=await import('data:text/javascript;base64,'+reader.toString('base64'))
const command='me_hot_ae_1',crc=1120184167,normal=0x40000000
const roles=['medic','ally'],slots=['actor','partner']
const networkId=v=>typeof v==='string'&&/^[1-9][0-9]{0,18}$/.test(v)&&BigInt(v)>1n&&BigInt(v)<2n**63n

// Applied by the owner's existing pinned loader only. Expose no general command.
export function wire825(source){
  need(digest(source)==='4ee89c325183e72a29d2c68af002e4e84b2c42888e5b6aae38c053dd3656c311')
  return source+`
export const burstCommand825=(actor,sequence,ally)=>{
  if(actor===ally||!Number.isInteger(sequence)||sequence<=0x40000000||sequence>=0x80000000)
    throw Error('Unexpected Burst command')
  return command(actor,sequence,'me_hot_ae_1','c',ally)
}
`
}

function identities(task){
  need(task.id==='Controller-P09-400'&&task.tester==='W2'&&task.scene==='tatooine'&&
    hex(task.generation)&&hex(task.attempt,32)&&hex(task.authorization_sha))
  for(const records of [task.bindings,task.profiles,task.births])
    need(records&&Object.keys(records).length===2&&slots.every(k=>Object.hasOwn(records,k)))
  const subjects={},seen=new Set()
  const signed=Object.hasOwn(task.births.actor,'creation_receipt_sha')
  for(const [i,role] of slots.entries()){
    const {characterId:id,scene,username}=task.profiles[role],b=task.births[role],slot=task.bindings[role]
    need(Object.keys(task.profiles[role]).length===3&&networkId(id)&&
      typeof username==='string'&&/^qa[a-z0-9]{13}$/.test(username)&&scene===task.scene&&
      typeof slot==='string'&&/^qa(?:0[1-9]|10)$/.test(slot)&&b.slot===slot&&b.attempt===task.attempt&&
      b.status==='created'&&b.roster_confirmed===true&&Number.isSafeInteger(b.created_ms)&&
      b.profile===pin({characterId:id,scene,username})&&b.actor==='actor_'+pin(['object',id])&&
      b.account==='account_'+pin(['user',username])&&Object.hasOwn(b,'creation_receipt_sha')===signed&&
      (!signed||hex(b.creation_receipt_sha)))
    for(const token of [slot,b.profile,b.actor,b.account,...(signed?[b.creation_receipt_sha]:[])]){
      need(!seen.has(token))
      seen.add(token)
    }
    subjects[roles[i]]=id
  }
  return subjects
}

function packet825(wire,ids,sequence){
  const p=wire.burstCommand825(ids.medic,sequence,ids.ally)
  need(Buffer.isBuffer(p)&&p.length===48&&p.readUInt16LE(0)===5&&p.readUInt32LE(2)===0x80ce5e46&&
    p.readUInt32LE(6)===0x23&&p.readUInt32LE(10)===278&&p.readBigInt64LE(14)===BigInt(ids.medic)&&
    p.readUInt32LE(22)===0&&p.readUInt32LE(26)===sequence&&p.readUInt32LE(30)===crc&&
    p.readBigInt64LE(34)===BigInt(ids.ally)&&p.readUInt32LE(42)===1&&p.readUInt16LE(46)===99)
  return p
}

const positive=row=>row&&row.heal_delta>0&&row.health_after-row.health_before===row.heal_delta
const healing=row=>row&&({elapsed_ms:row.elapsed_ms,source:row.source,health_before:row.health_before,
  health_after:row.health_after,heal_delta:row.heal_delta,capped:row.capped})
function project(e,coverage=false){
  // W2 has already mapped every incoming ID to the original pair or rejected it.
  const r=e.receipt
  const players={}
  for(const role of roles){
    const p=e.players[role]
    players[role]={before:p.before,max:p.max,after:p.after,
      initial:healing(p.observedInitial),tick:healing(p.observedTick),
      direct_initial:healing(p.direct?.initial)??null,direct_later:healing(p.direct?.later)??null,
      pool_possibly_mixed:p.poolPossiblyMixed}
  }
  const mixed=coverage&&roles.some(k=>players[k].pool_possibly_mixed)
  return {window_m:e.window_m,distance_m:e.distance_m,rank:1,command,sequence:e.sequence,
    selected:e.selected,pre_area:r?.preArea??null,applied:r?.applied??null,excluded:mixed?null:r?.excluded??null,
    complete:!mixed&&r?.complete===true,players,limitations:mixed?[...e.limitations,'pool-ambiguous']:e.limitations}
}

// Both current() and guard() are synchronous. The host performs asynchronous
// one-shot authorization between begin() and issue() without blocking either stream.
export function pair825({task,Reader,opcode,wire,current,next,send,guard}){
  const frozen=structuredClone(task),ids=identities(frozen)
  need([Reader,opcode,wire.burstCommand825,current,next,send,guard].every(x=>typeof x==='function'))
  const meter=burst825({Reader,opcode,...ids,current})
  const result={recipe:'burst400',stage:'inside',issue:null,attempted:0,sent:0,measured:false,casts:[]}
  let phase='inside',pending,gate,window,placement,first,ended,issuedAt,issueUncertain=false
  const age=()=>Date.now()-issuedAt
  const healthy=()=>isDeepStrictEqual(task,frozen)&&Object.values(frozen.births).every(b=>
    Date.now()>=b.created_ms&&Date.now()-b.created_ms<=300000)
  const active=()=>healthy()&&age()>=0&&age()<=180000&&Date.now()<pending.expires_ms
  const report=()=>structuredClone({...result,issue_uncertain:issueUncertain})
  function position(x){
    need(x.scene===task.scene&&x.generation===task.generation&&x.isolated===true)
    return roles.map(k=>{
      const p=x[k], o=p.self
      need(p.ordinary===true&&p.eligible===true&&p.exterior===true&&o.ready===true&&
        o.present===true&&o.id===ids[k]&&Number.isSafeInteger(o.life)&&o.life>0&&
        [p.x,p.y,p.z].every(Number.isFinite))
      return [o.life,p.x,p.y,p.z]
    })
  }
  function stop(reason='stopped'){
    if(phase==='done'||phase==='stopped')return report()
    phase='stopped'
    result.issue=reason
    if(window){
      try{result.casts.push(project(window.finish()))}catch{}
      window=undefined
    }
    gate=pending=undefined
    return report()
  }
  function validate(r,i){
    const second=i===11,range=second?20:10
    const step=second?'ready-out':'ready-in'
    const go=r.go
    need(r.attempt===task.attempt&&r.generation===task.generation&&r.authorization_sha===task.authorization_sha&&
      hex(r.medicSHA)&&hex(r.allySHA)&&r.medicSHA!==r.allySHA&&r.x===2484&&r.z===4775&&
      r.medic===ids.medic&&r.ally===ids.ally&&hex(r.prior)&&hex(r.receipt_sha)&&
      hex(r.arm_sha)&&hex(r.peer_sha)&&go?.arm_sha===r.arm_sha&&go.sequence===r.sequence&&
      hex(go.medic_ready_sha)&&hex(go.ally_ready_sha)&&go.medic_ready_sha!==go.ally_ready_sha&&
      r.pair===digest(['B825',r.medicSHA,r.allySHA,r.x,r.z].join('|'))&&r.step===step&&
      r.ended===(second?ended:'-')&&r.intent===digest([r.pair,i,step,r.prior,r.ended].join('|'))&&
      r.command===command&&r.rank===1&&r.radius===15&&r.max_range===48&&
      r.medic_health_regen===0&&r.ally_health_regen===0&&Number.isSafeInteger(r.expires_ms)&&
      Number.isSafeInteger(r.issued_ms)&&r.expires_ms-r.issued_ms<=180000&&active())
    if(second)need(first.pair===r.pair&&first.receipt!==r.receipt_sha&&first.deadline===r.expires_ms&&
                   first.begin===r.issued_ms&&hex(ended))
    const x=current(),stamp=[],pose=position(x)
    if(second)need(isDeepStrictEqual(first.pose[0],pose[0])&&first.pose[1][0]===pose[1][0])
    need(x.selected===ids.ally&&
      x.friendlyEligible===true&&x.lineOfSight===true&&x.cleanModifiers===true&&
      x.cooldownReady===true&&x.priorEffectsClear===true&&x.isolated===true&&
      (!second||x.priorEndObserved===true))
    for(const role of roles){
      const peer=x[role],o=peer.self,hp=o.attributes,max=o.maxAttributes
      const xyz=r[role+'_xyz']
      need([hp.revision,max.revision,hp.values[2]].every(v=>Number.isInteger(v)&&v>=0&&v<=0xffffffff)&&
        Array.isArray(xyz)&&xyz.length===3&&xyz.every(Number.isFinite)&&
        Math.hypot(peer.x-xyz[0],peer.y-xyz[1],peer.z-xyz[2])<=.25&&
        Math.hypot(peer.x-r.x,peer.z-r.z-(role==='ally'?range:0))<=.25&&
        Number.isInteger(r[role+'_max'])&&r[role+'_max']>720&&
        hp.values[0]===r[role+'_health']&&max.values[0]===r[role+'_max']&&max.values[0]-hp.values[0]===720)
      if(role==='medic')need(peer.learned?.get(command)>0&&peer.learned.get('me_hot_1')>0&&
        !(peer.learned.get('me_hot_ae_2')>0||peer.learned.get('me_hot_ae_3')>0)&&
        hp.values[2]===r.action&&Number.isInteger(r.action)&&r.action>=675&&max.values[2]>=r.action)
      stamp.push([o.life,hp.revision,max.revision,hp.values[0],max.values[0],hp.values[2],peer.x,peer.y,peer.z])
    }
    const distance=Math.hypot(x.medic.x-x.ally.x,x.medic.y-x.ally.y,x.medic.z-x.ally.z)
    need([distance,r.distance].every(d=>Number.isFinite(d)&&(second?d>15&&d<48:d>0&&d<15))&&
      Math.abs(distance-r.distance)<=.5)
    const n=next()
    need(Number.isSafeInteger(n)&&n>0&&n<normal&&r.sequence===(n|normal)&&(!second||n>first.index))
    placement=pose
    return {scope:task.authorization_sha,attempt:task.attempt,generation:task.generation,
      actor:ids.medic,target:ids.ally,sequence:n|normal,command,crc,pair:r.pair,
      step,intent:r.intent,receipt:r.receipt_sha,arm_sha:r.arm_sha,peer_sha:r.peer_sha,stamp:pin(stamp)}
  }
  function begin(ready){
    try{
      need(phase==='inside'||phase==='outside')
      const i=phase==='outside'?11:6
      pending=structuredClone(ready)
      issuedAt=pending.issued_ms
      need(guard('ready',structuredClone(pending))===true)
      gate=Object.freeze(validate(pending,i))
      phase='armed'
      return {...gate}
    }catch{stop('unverified-ready');return null}
  }
  function issue(authorized){
    try{
      need(phase==='armed'&&isDeepStrictEqual(authorized,gate))
      phase='consuming'
      need(guard('issue',{...gate})===true&&isDeepStrictEqual(gate,validate(pending,first?11:6)))
      const packet=packet825(wire,ids,gate.sequence)
      window=meter.open(gate)
      need(phase==='consuming'&&active())
      if(!first)first={pair:pending.pair,receipt:pending.receipt_sha,deadline:pending.expires_ms,
        begin:issuedAt,index:gate.sequence-normal,pose:placement}
      phase='observing'
      ++result.attempted
      issueUncertain=true
      need(send(packet,gate.sequence)===true)
      issueUncertain=false
      ++result.sent
      return true
    }catch{stop(issueUncertain?'delivery-unknown':'unverified-arm');return false}
  }
  function receive(role,p){
    if(phase!=='observing')return
    try{
      need(active()&&Buffer.isBuffer(p)&&isDeepStrictEqual(position(current()),placement))
      window[role](p)
    }catch{stop('stream-interrupted')}
  }
  function finish(proof){
    if(phase!=='observing')return stop('out-of-order')
    try{
      need(active()&&proof&&guard('finish',{gate:{...gate},proof:structuredClone(proof)})===true)
      const {server}=proof
      need(['coverage','trace'].includes(server?.kind))
      const row=project(window.finish({server}),server.kind==='coverage')
      window=undefined
      result.casts.push(row)
      need(!row.limitations.length&&row.complete&&row.pre_area==='ally'&&Array.isArray(row.excluded)&&
        row.applied.includes('medic')&&row.applied.every(k=>{
          const p=row.players[k]
          return positive(p.initial)&&positive(p.tick)&&p.initial.elapsed_ms<p.tick.elapsed_ms
        }))
      if(result.sent===1){
        need(row.applied.includes('ally')&&hex(proof.ended))
        ended=proof.ended
        result.stage=phase='outside'
      }else{
        result.stage=phase='done'
        result.measured=true
      }
      pending=gate=undefined
      return report()
    }catch{return stop('incomplete-evidence')}
  }
  return Object.freeze({begin,issue,medic:p=>receive('medic',p),ally:p=>receive('ally',p),
    finish,stop:()=>stop(),report})
}
