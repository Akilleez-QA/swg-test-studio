import {install1596} from '../swg_test_studio/sync1596.mjs'
// One W2 operator, two admitted ordinary Worlds. No login, setup, movement,
// target-changing action, clock injection, file handling or session creation.
import {createHash} from 'node:crypto'
import {isDeepStrictEqual as same} from 'node:util'
import {pairInput825,world766} from './fresh_input.mjs'
import {pair825} from './fire825.mjs'
import {loginPages} from './login423.mjs'
import {bMode} from './swg_test_studio/b_mode.mjs'
import {tradeEvent} from './swg_test_studio/trade_wire.mjs'
import {complete3} from './quest_world541.mjs'
import {skipEquipment484} from './equipment484.mjs'

const need=b=>{if(!b)throw Error('Unverified paired owners')}
const digest=b=>createHash('sha256').update(b).digest('hex')
const roles=['actor','partner'],scene='terrain/tatooine.trn',priority=0x40000000
const command='me_hot_ae_1',crc=1120184167
const xyz=v=>Array.isArray(v)&&v.length===3&&v.every(Number.isFinite)
const near=(a,b)=>xyz(a)&&xyz(b)&&Math.hypot(...a.map((n,i)=>n-b[i]))<=.25
const indexed=new Set(['object','parent','details','baselines','transform','motion'])
const marker='globalThis.studioOwners838'
const once=(s,key,text)=>{need(s.split(key).length===2);return s.replace(key,()=>text)}

// The ordinary World keeps its normal acknowledgements, idle input, clock,
// scene handling and leave. The host instruments its own GamePeer clock.
export function world838(source){
  need(digest(source)==='73c602e5938b3f4f311fd884fab82f86235202d5c5dc9298a0d810f0e9f7afbd')
  let s=world766(install1596(source))
  const timer='    this.#timer = setInterval(() => {'
  s=once(s,timer,`    ${marker}.peer(this,this.#peer,this.#actor.id,{
      ready:()=>!this.#closed&&this.#phase==='ready',
      next:()=>this.#sequence+32,
      cast:(packet,sequence,ally)=>{
        if(this.#closed||this.#phase!=='ready'||sequence!==((this.#sequence+32)|0x40000000)||
           !packet.equals(wire.burstCommand825(this.#actor.id,sequence,ally)))return false;
        this.#sequence+=32;
        this.#peer.send(packet);
        return true
      }
    });
`+timer)
  const parse='const event = wire.parseWorld(packet, this.#actor);'
  s=once(s,parse,parse+` ${marker}?.raw(this,packet,event);`)
  return once(s,'this.#closed = true;',`this.#closed = true; ${marker}?.ended(this);`)
}

// Same CREO6 owner fields as medic725. The display parser lacks the ADD byte
// before each named effect. Use the native current/max vectors and revisions.
function pools(r,delta,readPool,base){
  const count=r.u16(), fields={}, seen=new Set()
  need(count>0&&count<=35&&(delta||count>=23))
  for(let i=0;i<(delta?count:23);i++){
    const f=delta?r.u16():i
    need(f<=34&&!seen.has(f));seen.add(f)
    if(f===1){r.text();r.u32();r.text()}
    else if(f===2){const b=r.byte();need(b<2);fields.inCombat=!!b}
    else if([3,5,6,7].includes(f)){
      const n=r.u32();r.u32();need(n<=1024)
      for(let j=0;j<n;j++){
        const op=delta||f===7?r.byte():0
        need(op<=(delta?2:0))
        if(f===7){r.text();r.text();r.text();r.take(16)}
        else if(op!==2)r.take(f===6?4:8)
      }
    }else if(f===8)fields.level=r.take(2).readInt16LE()
    else if([0,4,9,15,19,20,29].includes(f))r.u32()
    else if([10,11,24].includes(f))r.text()
    else if([12,13,16,17,34].includes(f))r.take(8)
    else if(f===14){r.take(8);r.text();r.take(8)}
    else if([18,25,27,28,30,31,32].includes(f))r.byte()
    else if(f===21||f===22)fields[f===21?'attributes':'maxAttributes']=readPool(r,delta)
    else if(delta&&(f===23||f===33)){
      const n=r.u32()
      if(n)skipEquipment484(r,base,n)
      else r.u32()
    }else if(delta&&i===count-1&&r.pos<r.packet.length)r.take(r.packet.length-r.pos)
    else need(false)
  }
  need(!delta&&count>23?r.packet.length-r.pos>=8:r.packet.length===r.pos)
  return fields
}

function owner(actor,EntityIndex,{Reader,opcode,readPool}){
  const index=new EntityIndex(),pages=loginPages({expertiseReset:true})
  const base=opcode('BaselinesMessage'),delta=opcode('DeltasMessage')
  const me=()=>index.get(actor)
  let mode={},seen3=false,seen6=false,life,scenes=0,leaving=false,positions=0
  function raw(packet,e,arrival,casting){
    const op=packet.readUInt32LE(2)
    need(!tradeEvent(packet)&&e?.type!=='logout')
    if(e?.type==='scene'){
      need(e.scene===scene&&(!scenes||arrival&&scenes===1))
      index.clear();mode={};life=undefined;seen3=seen6=leaving=false;scenes++
    }
    if(op===opcode('SuiCreatePageMessage')||op===opcode('SuiUpdatePageMessage'))
      need(e?.type==='page'&&e.update===(op===opcode('SuiUpdatePageMessage')))
    if(e?.type==='page'||e?.type==='pageClose'){
      need(pages.receive(e,!casting)&&!pages.blocked())
      if(pages.pending())need(pages.diagnostic()?.callback==='veteran')
    }
    if(op===opcode('ObjControllerMessage')&&[279,1096].includes(packet.readUInt32LE(10))&&
       String(packet.readBigInt64LE(14))===actor)need(casting)
    if((op===base||op===delta)&&String(packet.readBigInt64LE(6))===actor){
      need(scenes&&me()?.present&&life===me().life&&packet.readUInt16LE()===5&&
        packet.toString('ascii',14,18)==='OERC'&&packet.readUInt32LE(19)===packet.length-23)
      const pack=packet[18], r=new Reader(packet.subarray(23))
      if(pack===4)need(!bMode(packet,{Reader,opcode},!!mode.current,mode))
      if(pack===3){
        need((op===delta)===seen3)
        if(seen3)complete3(r)
        else need(e?.fields?.posture!==undefined&&e.fields.states!==undefined)
        seen3=true
      }
      if(pack===6){
        need((op===delta)===seen6)
        e={type:'details',id:actor,fields:pools(r,op===delta,readPool,base)}
        seen6=true
      }
    }
    if(e?.id!==actor||!indexed.has(e.type))return
    need(scenes)
    if(e.type==='object'){
      if(!e.present){
        need(arrival&&scenes===1&&life&&!leaving)
        leaving=true;index.clear();mode={}
        return
      }
      need(!life&&!leaving)
    }
    if(!index.apply(e))return // EntityIndex rejects negative sync and stale motion
    if(e.type==='object')life=me().life
    if(e.position&&me()?.present)positions++
  }
  function read(){
    const self=me(), learned=mode.current?.entries
    const live=!!life&&self?.life===life&&self.present&&self.ready&&!leaving
    const ordinary=live&&learned?!learned.has('admin'):null
    const exterior=!!(live&&self.parent==='0'&&xyz(self.position))
    const h=self?.attributes?.values,m=self?.maxAttributes?.values
    const healthy=!!(h&&m&&[0,2].every(i=>Number.isSafeInteger(h[i])&&h[i]>=0&&
      Number.isSafeInteger(m[i])&&m[i]>=h[i])&&h[0]>0)
    const eligible=!!(ordinary&&exterior&&healthy&&seen3&&seen6&&self.posture===0&&
      self.inCombat===false&&(self.speed===undefined||self.speed===0)&&
      [1,16,17,18,19,27,28,29,30,31,32,33].every(i=>(BigInt(self.states)&(1n<<BigInt(i)))===0n))
    const [x,y,z]=exterior?self.position:[]
    return {self,ordinary,eligible,exterior,x,y,z,learned,positions}
  }
  return {raw,read}
}

// All callbacks are private, synchronous and local to this admitted W2 pair.
// guard('ready') verifies W4's two exact signed W3 checks and go before those
// checks can contribute ability, geometry or cooldown facts to current().
export function owners838({task,tasks,events,worlds,reader,EntityIndex,wire,guard,peerBound}){
  need(!globalThis.studioOwners838&&typeof guard==='function'&&typeof peerBound==='function'&&
    typeof reader.readPool==='function')
  const actors={},views={},peers={},buses={},links=new Map()
  const frozen=structuredClone(tasks)
  for(const role of roles){
    const t=tasks[role],b=task.births[role],id=task.profiles[role].characterId
    need(t.attempt===task.attempt&&t.generation===task.generation&&t.scope===task.authorization_sha&&
      t.slot===task.bindings[role]&&t.profile===b.profile&&b.actor==='actor_'+t.actor_binding&&
      ['build','setup','player_utility'].every(k=>t[k]===tasks.actor[k]))
    actors[role]=id
    views[role]=owner(id,EntityIndex,reader)
    links.set(worlds[role],role)
  }
  let phase='inside',issue=null,reserved,locked,approved=false,ended=false,closed=false
  const active=()=>!closed&&!issue&&same(tasks,frozen)&&Date.now()<tasks.actor.expires*1000
  const ready=()=>active()&&roles.every(k=>buses[k]?.ready()&&views[k].read().eligible)
  const next=()=>buses.actor.next()
  function current(){
    const attested=approved&&ready()
    return {generation:task.generation,scene:task.scene,selected:reserved?.target,
      friendlyEligible:attested,lineOfSight:attested,cleanModifiers:attested,cooldownReady:attested,
      priorEffectsClear:attested,isolated:attested,priorEndObserved:ended,
      medic:views.actor.read(),ally:views.partner.read()}
  }
  const meter=pair825({task,...reader,wire,next,current,guard:(kind,value)=>{
    if(!active()||guard(kind,value)!==true)return false
    if(kind==='ready')approved=true
    return true
  },send:(packet,n)=>phase==='casting'&&active()&&reserved.sequence===n&&
    buses.actor.cast(packet,n,reserved.target)})
  function fail(reason){
    if(phase!=='done'){issue??=reason;phase='stopped';meter.stop()}
    return null
  }
  function peer(world,ref,id,bus){
    const k=links.get(world)
    need(k&&id===actors[k]&&!peers[k]&&ref&&!Object.values(peers).includes(ref))
    peers[k]=ref;buses[k]=bus
    peerBound(k,ref)
  }
  function raw(world,packet,event){
    if(closed||issue||phase==='done')return
    try{
      const k=links.get(world)
      need(active()&&peers[k])
      views[k].raw(packet,event,phase==='moving'&&!ended,phase==='casting')
      if(phase==='casting')meter[k==='actor'?'medic':'ally'](packet)
      if(meter.report().issue)fail('interrupted')
    }catch{fail('owner-frame')}
  }
  function snapshot(k){
    const o=views[k].read().self,h=o.attributes,m=o.maxAttributes
    return {life:o.life,xyz:[...o.position],health:h.values[0],maxHealth:m.values[0],
      action:h.values[2],maxAction:m.values[2],revision:h.revision,maxRevision:m.revision}
  }
  function settled(r){
    if(!r||!reserved||!ready()||r.sequence!==reserved.sequence||r.step!==reserved.step)return false
    const m=views.actor.read(),a=views.partner.read(),p=snapshot('actor'),q=snapshot('partner')
    return !!(m.self.level===34&&m.learned.get(command)>0&&m.learned.get('me_hot_1')>0&&
      a.positions>reserved.ally.positions&&
      (ended?same(p.xyz,reserved.medic.xyz):m.positions>reserved.medic.positions)&&
      near(p.xyz,r.medic_xyz)&&near(q.xyz,r.ally_xyz)&&p.action===r.action&&
      p.health===r.medic_health&&q.health===r.ally_health&&p.maxHealth===r.medic_max&&q.maxHealth===r.ally_max)
  }
  function status(r){
    return {phase,issue,eligible:!!ready(),settled:settled(r),
      learned:!!(views.actor.read().learned?.get(command)>0),ordinary:roles.map(k=>views[k].read().ordinary)}
  }
  function reserve(){
    try{
      need((phase==='inside'||phase==='outside')&&ready())
      const n=next()
      need(Number.isInteger(n)&&n>0&&n<priority)
      reserved={actor:actors.actor,target:actors.partner,command,crc,sequence:n|priority,
        attempt:task.attempt,generation:task.generation,scope:task.authorization_sha,
        step:ended?'ready-out':'ready-in',medic:snapshot('actor'),ally:snapshot('partner')}
      for(const k of roles)reserved[k==='actor'?'medic':'ally'].positions=views[k].read().positions
      phase='moving'
      return structuredClone(reserved)
    }catch{return fail('reservation')}
  }
  function begin(r){
    try{
      need(phase==='moving'&&settled(r))
      locked=meter.begin(r)
      need(locked)
      phase='armed'
      return {...locked}
    }catch{return fail('arrival')}
  }
  function issueOnce(g){
    if(phase!=='armed'||!same(g,locked))return fail('authority')
    phase='casting'
    if(!meter.issue(g))return fail('issue')
    return true
  }
  function finish(proof){
    if(phase!=='casting'){fail('order');return report()}
    const out=meter.finish(proof)
    if(out.issue)fail('coverage')
    else {ended=true;approved=false;phase=out.stage}
    return report()
  }
  const report=()=>{const r=meter.report();return {...r,issue:issue??r.issue}}
  const input=pairInput825(tasks,events,worlds)
  globalThis.studioOwners838=Object.freeze({peer,raw,ended:w=>{if(links.has(w))fail('closed')}})
  function close(){
    if(closed)return
    fail('stopped');closed=true
    input.close()
    delete globalThis.studioOwners838
  }
  return Object.freeze({status,reserve,begin,issue:issueOnce,finish,report,stop:()=>{fail('stopped');return report()},close})
}
