// SWG-400 GU-20.0-064. No network, timers, sends, gameplay verdicts or persistent state.
// S725 framing adapted for two independent ordinary owner streams.
const roles=['medic','ally'], command='me_hot_ae_1', crc=1120184167
const need=b=>{if(!b) throw Error('unverified Burst input')}
const uint=n=>Number.isInteger(n)&&n>=0&&n<=0xffffffff
const hp=n=>uint(n)&&n>0&&n<=0x7fffffff
const id=x=>typeof x==='string'&&/^[1-9]\d*$/.test(x)
const done=r=>need(r.pos===r.packet.length)
const ref=r=>{const table=r.text();r.u32();return table+':'+r.text()}
const vector=r=>[r.float(),r.float(),r.float()]
const dist=(a,b)=>Math.hypot(...a.map((v,i)=>v-b[i]))
function prose(bytes,Reader) {
  if(!bytes.length) return null
  const p=new Reader(bytes), pad=p.u16()
  if(pad>1||p.byte()!==1||p.int()!==-1) return null
  const key=ref(p)
  if(!['healing:heal_fly','healing:perform_me_hot_ae_1_success','healing:perform_heal_damage_success'].includes(key))return null
  for(let i=0;i<3;i++){p.id();ref(p);p.take(p.u32()*2)}
  const amount=p.int()
  p.float();p.byte();p.take(pad);done(p)
  need(uint(amount))
  return {key,amount}
}
function timer(r,sequence) {
  const flags=r.byte()
  need(flags>0&&!(flags&~63)&&r.u32()===sequence&&r.u32()===crc)
  if(flags&4) need(r.u32()===278556343) // opcode('me_hot')
  if(flags&32) r.u32()
  let cooldown=null
  for(let i=0;i<6;i++) if(flags&(1<<i)){
    const current=r.float(),maximum=r.float()
    if(i===2){need(current>=0&&maximum>=0);cooldown={current,maximum}}
  }
  done(r)
  return {failed:!!(flags&24),cooldown}
}
function snapshot(x,who) {
  const peer=x[who],o=peer.self,a=o.attributes,m=o.maxAttributes
  need(peer.ordinary===true&&peer.eligible===true&&o.ready===true&&o.present===true)
  need(id(o.id)&&hp(o.life)&&uint(a.revision)&&uint(m.revision))
  const health=a.values[0],max=m.values[0],action=a.values[2]
  need(hp(health)&&hp(max)&&health<=max&&uint(action))
  const xyz=[peer.x,peer.y,peer.z]
  need(xyz.every(Number.isFinite)&&peer.exterior===true)
  return {id:o.id,life:o.life,xyz,health,max,action,rev:a.revision,maxRev:m.revision}
}
// Unique monotone matching of private amounts to pool increases. Extra
// changes stay unassigned. Two plausible alignments supply no pool pair.
function matchGains(positive,gains) {
  if(!gains.length)return null
  const indices=[]
  let i=0
  for(const gain of gains){
    while(i<positive.length&&positive[i].delta!==gain.amount)i++
    if(i===positive.length)return null
    indices.push(i++)
  }
  i=positive.length-1
  for(let k=gains.length-1;k>=0;k--){
    while(i>=0&&positive[i].delta!==gains[k].amount)i--
    if(i--!==indices[k])return null
  }
  return indices.map(n=>positive[n])
}
function vectorUpdate(r,p,us) {
  need(r.u32()===r.packet.length-r.pos)
  const fields=r.u16()
  need(fields>0&&fields<=64)
  for(let i=0;i<fields;i++){
    const field=r.u16()
    if(field===22) throw Error('maximum changed')
    if(field!==21){
      // A single unrelated CREO6 field cannot contain another pool field.
      if(i===fields-1)return
      if([0,4,9,15,19,20].includes(field))r.take(4)
      else if([2,18].includes(field))r.byte()
      else if(field===8)r.u16()
      else if([12,13,16,17].includes(field))r.take(8)
      else if([10,11].includes(field))r.text()
      else throw Error('unparsed pool boundary')
      continue
    }
    const count=r.u32(),next=r.u32()
    need(count>0&&count<=32&&((next-p.rev)>>>0)===count)
    let hpWrites=0
    for(let n=0;n<count;n++){
      need(r.byte()===2)
      const index=r.u16(),value=r.int()
      need((index===0||index===2)&&uint(value))
      if(index===2){p.action=value;continue}
      need(value<=p.max&&p.changes.length<256)
      p.changes.push({us,health_before:p.health,health_after:value,delta:value-p.health,revision:next})
      p.health=value
      hpWrites++
    }
    if(hpWrites>1)p.coalesced=true
    p.rev=next
  }
  done(r)
}

// An optional local, scoped application record from Studio. Never infer a
// negative from absence of client feedback. Never export IDs or absolute XYZ.
function causal(s,ctx) {
  if(!s)return null
  const {ids,generation,scene,sequence,range,pools}=ctx
  const role=x=>x===ids.medic?'medic':x===ids.ally?'ally':null
  const list=xs=>{
    need(Array.isArray(xs)&&xs.length<=2&&new Set(xs).size===xs.length)
    return xs.map(x=>{ const k=role(x);need(k);return k })
  }
  need(s.generation===generation&&s.scene===scene&&s.sequence===sequence&&s.crc===crc)
  need(s.caster===ids.medic&&s.selected===ids.ally&&s.radius===15&&s.maxRange===48)
  need(Number.isFinite(s.distance)&&s.distance>0&&s.distance<48&&
       (range===10?s.distance<15:s.distance>15))
  const prior=role(s.preArea)
  need(prior)
  if(s.kind==='coverage'){
    const applied=list(s.applied)
    const complete=s.terminated===true&&s.complete===true&&s.noOtherHealing===true
    return {preArea:prior,earlierSelfSubstitution:prior==='medic',distance:s.distance,applied,
      effects:[],complete,excluded:complete&&prior==='ally'&&s.friendlyEligible===true&&
      s.lineOfSight===true&&applied.includes('medic')?roles.filter(k=>!applied.includes(k)):null}
  }
  const primary=role(s.primary)
  need(primary)
  const area=list(s.area),defenders=list(s.defenders)
  const applied=list(s.effects.map(f=>f.recipient))
  const complete=s.complete===true&&s.callbacksComplete===true&&s.terminated===true
  const effects=s.effects.map(f=>{
    const who=role(f.recipient),max=pools[who].max
    need(f.caster===ids.medic&&Number.isSafeInteger(f.hot)&&f.hot>=-99999&&f.hot<=99999)
    need(Array.isArray(f.events)&&f.events.length>0&&f.events.length<=64)
    let last=-1
    const rows=f.events.map((e,i)=>{
      need(e.hot===f.hot&&e.caster===ids.medic&&e.recipient===f.recipient)
      need(e.kind===(i===0?'application':'callback')&&Number.isSafeInteger(e.ms)&&e.ms>=0&&e.ms>last)
      need(hp(e.before)&&e.before<=max&&hp(e.after)&&e.after<=max&&uint(e.delta))
      need(e.after-e.before===e.delta)
      last=e.ms
      return {cast:range,recipient:who,elapsed_ms:e.ms,source:e.kind,health_before:e.before,
        health_after:e.after,heal_delta:e.delta,capped:e.after===max}
    })
    const ended=Number.isSafeInteger(f.ended_ms)&&f.ended_ms>=last
    if(complete)need(ended)
    return {recipient:who,initial:rows[0],firstPositiveTick:rows.slice(1).find(r=>r.heal_delta>0)??null,
      ended_ms:ended?f.ended_ms:null,events:rows}
  })
  return {preArea:prior,primary,area,defenders,applied,distance:s.distance,
    earlierSelfSubstitution:prior==='medic',effects,complete,
    excluded:complete&&prior==='ally'&&s.friendlyEligible===true&&s.lineOfSight===true&&
      applied.includes('medic')?roles.filter(k=>!applied.includes(k)):null}
}

export function burst825({Reader,opcode,medic,ally,current}) {
  need(id(medic)&&id(ally)&&medic!==ally&&typeof current==='function')
  need(opcode(command)===crc&&opcode('me_hot')===278556343)
  const ids={medic,ally},controller=opcode('ObjControllerMessage'),delta=opcode('DeltasMessage')
  const base=opcode('BaselinesMessage')
  let first=null,issued=0,enabled=true
  function open(request) {
    const {target,sequence}=request
    need(enabled&&issued<2&&request.command===command&&target===ally&&uint(sequence)&&sequence!==0)
    const range=issued===0?10:20
    const x=current(), {scene,generation}=x
    const before={medic:snapshot(x,'medic'),ally:snapshot(x,'ally')}
    const distance=dist(before.medic.xyz,before.ally.xyz)
    need(scene&&generation&&Number.isFinite(distance)&&distance>0&&distance<48&&
         (range===10?distance<15:distance>15))
    need(x.selected===ally&&x.friendlyEligible===true&&x.lineOfSight===true&&x.cleanModifiers===true&&
         x.cooldownReady===true&&x.priorEffectsClear===true&&x.isolated===true&&x.medic.learned?.get(command)>0)
    need(before.medic.action>=675&&roles.every(k=>before[k].id===ids[k]&&before[k].health<before[k].max))
    if(first)need(x.priorEndObserved===true&&first.sequence!==sequence&&first.generation===generation&&first.scene===scene&&
      first.medic.life===before.medic.life&&first.ally.life===before.ally.life&&
      dist(first.medic.xyz,before.medic.xyz)===0)
    else first={...before,generation,scene,sequence}
    enabled=false;issued++
    const started=process.hrtime.bigint()
    const pool=o=>({...o,changes:[],medical:[],fly:[],coalesced:false})
    const pools={medic:pool(before.medic),ally:pool(before.ally)}
    const faults=new Set(),fault=key=>faults.add(key)
    let closed=false,ack=null,cooldown=null,timers=0,failed=false
    function raw(who,packet) {
      if(closed)return
      const us=Number((process.hrtime.bigint()-started)/1000n)
      const owner=ids[who],p=pools[who]
      try{
        const r=new Reader(packet),size=r.u16(),op=r.u32()
        if(op===delta||op===base){
          if(r.id()!==owner||r.take(4).toString('ascii')!=='OERC'||r.byte()!==6)return
          need(op===delta&&size===5)
          return vectorUpdate(r,p,us)
        }
        if(op!==controller)return
        const flags=r.u32(),code=r.u32(),subject=r.id()
        if(![279,1096,308,445].includes(code))return
        if(code===308){
          // Only use this recipient's own session. Ignore the other copy.
          if(subject!==medic)return
          need(size===5&&(flags===27||flags===11)&&r.float()===0)
          const type=r.byte(),source=r.id(),a=vector(r),recipient=r.id(),b=vector(r)
          if(recipient!==owner)return
          need(source===medic&&type===2)
          const bytes=r.take(r.u32()*2)
          const modifiers=r.take(3),kind=r.int()
          done(r)
          if(kind!==14)return
          need(!modifiers.some(Boolean)&&p.medical.length<128)
          const msg=prose(bytes,Reader)
          need(msg&&msg.key!=='healing:heal_fly')
          p.medical.push({...msg,us,distance:dist(a,b)})
          return
        }
        if(subject!==owner)return
        need(size===5&&flags===11&&r.float()===0)
        if(code===445){
          const emitter=r.id()
          if(emitter!==owner)return
          ref(r)
          const bytes=r.take(r.u32()*2)
          r.float();r.take(3)
          const heal=!!(r.u32()&512)
          done(r)
          if(!heal)return
          const msg=prose(bytes,Reader)
          need(msg?.key==='healing:heal_fly'&&p.fly.length<64)
          p.fly.push({us,amount:msg.amount})
        }else if(code===279){
          need(who==='medic'&&!ack&&r.u32()===sequence)
          ack={us,queueWait:r.float(),result:r.int(),detail:r.int()}
          need(ack.queueWait>=0);done(r)
        }else{
          need(who==='medic')
          const t=timer(r,sequence)
          timers++;failed||=t.failed
          if(t.cooldown){
            need(!cooldown||t.cooldown.maximum===cooldown.maximum)
            cooldown={us,...t.cooldown}
          }
        }
      }catch{fault(who+'-frame')}
    }
    function finish({server}={}) {
      need(!closed);closed=true
      let receipt=null
      try{
        const last=current()
        need(last.scene===scene&&last.generation===generation&&last.isolated===true)
        for(const who of roles){
          const v=snapshot(last,who),p=pools[who]
          need(v.id===ids[who]&&v.life===p.life&&dist(v.xyz,p.xyz)===0)
          if(v.rev!==p.rev||v.maxRev!==p.maxRev||v.max!==p.max||v.health!==p.health||v.action!==p.action)
            fault(who+'-discontinuity')
        }
      }catch{fault('context')}
      try{receipt=causal(server,{ids,generation,scene,sequence,range,pools})}catch{fault('server-binding')}
      if(!ack||ack.result!==0||failed||!timers||!cooldown)fault('command-incomplete')
      const players={}
      for(const who of roles){
        const p=pools[who]
        const initial=p.medical.filter(m=>m.key==='healing:perform_me_hot_ae_1_success')
        const generic=p.medical.filter(m=>m.key==='healing:perform_heal_damage_success')
        const positive=p.changes.filter(c=>c.delta>0)
        if(initial.length>1)fault(who+'-duplicate-application')
        const aligned=initial.length===1&&generic.length===p.fly.length&&p.fly.length>0&&
          generic.every((g,i)=>g.amount===p.fly[i].amount)&&initial[0].amount===p.fly[0].amount
        const gains=p.fly.filter(m=>m.amount>0)
        const matched=aligned&&!p.coalesced?matchGains(positive,gains):null
        const effect=receipt?.effects.find(f=>f.recipient===who)
        const applied=receipt?.applied.includes(who)
        if(receipt?.complete&&!applied&&(initial.length||generic.length||p.fly.length))
          fault(who+'-receipt-conflict')
        if(effect&&aligned&&receipt.complete&&(effect.events.length!==p.fly.length||
           effect.events.some((e,i)=>e.heal_delta!==p.fly[i].amount)))fault(who+'-effect-conflict')
        // Match the same owner's independent streams in ordinal order. Never
        // split a merged pool increase, count the action label twice or use a
        // magnitude as identity. Keep candidate observations separate.
        const sample=i=>{
          const c=matched[i],g=gains[i]
          return {cast:range,recipient:who,source:'owner-pool+medical+fly',
            elapsed_ms:c.us/1000,fly_us:g.us,health_before:c.health_before,
            health_after:c.health_after,heal_delta:g.amount,capped:c.health_after===p.max}
        }
        const direct=matched?.length>=2&&initial[0].amount>0&&
          matched[1].us>matched[0].us&&gains[1].us>gains[0].us?
          {initial:sample(0),later:sample(1)}:null
        if(applied&&receipt.complete&&!effect&&(!direct||direct.initial.capped||direct.later.capped))
          fault(who+'-incomplete-owner-effects')
        players[who]={before:before[who].health,after:p.health,max:p.max,changes:p.changes,
          privateHeal:p.fly,application:initial,medical:generic,feedbackAligned:aligned,
          poolPossiblyMixed:p.coalesced||p.changes.some(c=>c.delta<=0)||(positive.length>0&&matched?.length!==positive.length),
          direct,
          // Neither positive pool deltas nor arrival time identify a scheduled heal.
          observedInitial:effect?.initial??null,observedTick:effect?.firstPositiveTick??null}
      }
      if(receipt?.earlierSelfSubstitution)fault('target-substituted-before-area')
      if(receipt&&(server.friendlyEligible!==true||server.lineOfSight!==true))fault('precheck-unknown')
      if(!receipt?.complete)fault('incomplete-source')
      if(receipt?.complete&&!receipt.applied.includes('medic'))fault('caster-effect-missing')
      if(faults.size&&receipt)receipt.excluded=null
      if(receipt&&server.kind==='coverage'&&!faults.size)for(const who of receipt.applied){
        const v=players[who]
        v.observedInitial=v.direct.initial
        v.observedTick=v.direct.later
      }
      enabled=range===10&&[...faults].every(f=>f==='incomplete-source')
      return {command,crc,sequence,window_m:range,distance_m:distance,selected:'ally',
        ack,cooldown,timers,failed,players,receipt,limitations:[...faults]}
    }
    return Object.freeze({medic:packet=>raw('medic',packet),ally:packet=>raw('ally',packet),finish})
  }
  return Object.freeze({open})
}
