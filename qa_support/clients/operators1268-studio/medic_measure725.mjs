// SWG-727 / SWG-931. Bind once immediately before the single approved send.
// Receive only. No transport, target discovery, state change, retry or verdict.
const group = 'me_reckless_stimulation'
const need = b => { if (!b) throw Error('unavailable SWG-727 evidence') }
const uint = n => Number.isInteger(n) && n >= 0 && n <= 0xffffffff
const positive = n => uint(n) && n > 0
const end = r => need(r.pos === r.packet.length)

function pools(self) {
  const h = self.attributes, m = self.maxAttributes
  need(uint(h?.revision) && uint(m?.revision))
  const [health,,action] = h.values, [maxHealth,,maxAction] = m.values
  need(positive(health) && health <= maxHealth && positive(maxHealth))
  need(uint(action) && action <= maxAction && positive(maxAction))
  return {health, action, maxHealth, maxAction}
}

// GameControllerMessage.def CM_commandTimer. SetupSwgSharedNetworkMessages.cpp:490-531.
function timer(r) {
  const flags = r.byte(), sequence = r.u32(), crc = r.u32()
  need(flags && !(flags & ~63))
  const primary = flags & 4 ? r.u32() : null
  if (flags & 32) r.u32()
  let cooldown = null
  for (let i = 0; i < 6; ++i) if (flags & (1 << i)) {
    const current = r.float(), maximum = r.float()
    if (i === 2) {
      need(Number.isFinite(current) && Number.isFinite(maximum) && current >= 0 && maximum >= 0)
      cooldown = {current, maximum}
    }
  }
  end(r)
  return {sequence, crc, primary, cooldown, failed:!!(flags & 24)}
}

// Only self-directed spam:plus_action and its DI value, never raw text.
function feedback(r, Reader, actor) {
  if (r.id() !== actor) return
  const ref = a => { const table=a.text(); a.u32(); return table+':'+a.text() }
  const plain = ref(r), bytes = r.take(r.u32()*2)
  r.take(11) // scale, RGB bytes, flags
  end(r)
  if (!bytes.length) {
    if (['spam:low_health','spam:full_action_pool'].includes(plain)) return {key:plain}
    return
  }
  const p = new Reader(bytes), pad = p.u16()
  if (pad > 1 || p.byte() !== 1 || p.int() !== -1 || ref(p) !== 'spam:plus_action') return
  for (let n=0;n<3;n++) { p.id(); ref(p); p.take(p.u32()*2) }
  const gain = p.int()
  p.float(); p.byte(); p.take(pad); end(p)
  need(uint(gain))
  return {key:'spam:plus_action',gain}
}

export function measure725({Reader, opcode, actor, sequence, command, current}) {
  need(typeof command==='string' && typeof current==='function')
  const rankMatch = /^me_reckless_stimulation_([1-6])$/.exec(command)
  need(rankMatch && positive(sequence) && typeof actor==='string' && /^[1-9]\d*$/.test(actor))
  const rank=Number(rankMatch[1]), crc=opcode(command), groupCrc=opcode(group)
  const first=current(), life=first.self?.life, scene=first.scene, generation=first.generation
  const same = x => x.self?.id===actor && x.self.life===life && x.generation===generation &&
    x.scene===scene && x.self.present===true && x.self.ready===true && x.ordinary===true &&
    x.eligible===true && x.learned?.get(command)>0
  need(generation && scene && positive(life) && same(first) && first.selfOnly===true &&
    first.cleanModifiers===true && first.noSickness===true && first.cooldownReady===true &&
    first.medicExpertise===true)
  const before=pools(first.self), values={...before}
  const [gain,cost]=[[1000,1100],[1500,1300],[2000,1700],[2500,2200],[3000,2600],[3500,3000]][rank-1]
  need(before.health>cost && before.maxAction-before.action>=gain)
  const startRevision=first.self.attributes.revision
  const maxRevision=first.self.maxAttributes.revision
  const started=process.hrtime.bigint()
  const us=()=>Number((process.hrtime.bigint()-started)/1000n)
  let revision=first.self.attributes.revision, after=null, fault=null, closed=false
  let ack=null, matchedTimer=false, cooldown=null, failed=false, fly=null, later=0, mixed=false
  const changes=[]
  const stop=reason=>{fault??=reason}
  const controller=opcode('ObjControllerMessage'), delta=opcode('DeltasMessage'), base=opcode('BaselinesMessage')
  function poolFrame(r) {
    need(r.u32()===r.packet.length-r.pos && r.u16()===1 && r.u16()===21)
    const count=r.u32(), next=r.u32()
    need(count>0 && count<=32 && ((next-revision)>>>0)===count)
    const rows=[]
    for(let n=0;n<count;n++){
      need(r.byte()===2)
      const index=r.u16(), value=r.int()
      need((index===0||index===2)&&uint(value))
      rows.push({field:index===0?'health':'action',value})
    }
    end(r)
    revision=next
    if(after){later+=rows.length;return}
    for(const row of rows){
      const {field,value}=row
      need(!changes.some(c=>c.field===field) && value<=before[field==='health'?'maxHealth':'maxAction'])
      changes.push({...row,us:us()})
      values[field]=value
    }
    if(changes.length===2){
      after={...values}
      if(after.health>=before.health||after.action<=before.action) mixed=true
    }
  }
  function raw(packet) {
    if (closed || fault) return
    try {
      const r=new Reader(packet), count=r.u16(), op=r.u32()
      if(op===delta||op===base){
        if(r.id()!==actor||r.take(4).toString('ascii')!=='OERC'||r.byte()!==6)return
        need(op===delta && count===5)
        poolFrame(r)
        return
      }
      if(op!==controller) return
      const destination=r.u32(), code=r.u32()
      if(![279,1096,445].includes(code) || r.id()!==actor)return
      need(count===5 && destination===11 && r.float()===0)
      if(code===279){
        const seq=r.u32(), wait=r.float(), result=r.int(), detail=r.int()
        end(r)
        need(seq===sequence && !ack && Number.isFinite(wait) && wait>=0)
        ack={wait,result,detail,us:us()}
      }else if(code===1096){
        const t=timer(r)
        need(t.sequence===sequence && t.crc===crc)
        matchedTimer=true
        failed||=t.failed
        if(t.cooldown){
          need(t.primary===groupCrc && (!cooldown||cooldown.maximum===t.cooldown.maximum))
          cooldown={...t.cooldown,us:us()}
        }
      }else{
        const value=feedback(r,Reader,actor)
        if(value){need(!fly);fly={...value,us:us()}}
      }
    } catch { stop('ambiguous-or-incomplete-frame') }
  }
  function finish(){
    need(!closed);closed=true
    try {
      const last=current()
      if(!same(last))stop('owner-context-changed')
      else if(last.self.maxAttributes?.revision!==maxRevision ||
              last.self.attributes?.revision!==revision)stop('pool-stream-discontinuity')
    } catch {stop('owner-context-unavailable')}
    const delta=after?{healthSpent:before.health-after.health,actionGained:after.action-before.action}:null
    return {command,requestedRank:rank,timerRank:matchedTimer?rank:null,ack,failed:matchedTimer?failed:null,
      startRevision,endRevision:revision,maxRevision,
      cooldown,feedback:fly,before,changes,after,delta,laterPoolWrites:later,
      interference: fault||mixed?'possible':'unknown',fault,windowUs:us()}
  }
  return Object.freeze({raw,finish})
}
