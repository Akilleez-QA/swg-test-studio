// C741POOL W3 iota, or a separate C766AUTO disposable. The signed ordinary host owns the only send.
// Exact A729 tree 17, fixed order, no user-supplied skill names or reset.
import {createHash} from 'node:crypto'
const family='me_reckless_stimulation'
const ability='expertise_'+family+'_1'
const series=(name,n)=>Array.from({length:n},(_,i)=>'expertise_me_'+name+'_'+(i+1))
const plan=Object.freeze([...series('hot_duration',4),...series('heal_damage',4),
  ...series('enhance_duration',3),'expertise_me_enhancement_specialist_1',ability])
// A767, skills.tab 183–192. These are inbound setup observations only.
const roadmap=['phase1_novice','phase1_02','phase1_03','phase1_04','phase1_05',
  'phase1_master','phase2_novice','phase2_02'].map(k=>'class_medic_'+k)
// Additional ordinary startup inserts, inbound only. player_saga_quest.java
// 11–19,79–85 and pgc_quests.java 76 schedule Chronicles independently.
// base_player.java 587–590,1503–1506 also repairs language and drops demo.
const startup=[...roadmap,'class_medic_phase1','class_medic_phase2','expertise',...plan,
  'class_chronicles_novice','social_language_wookiee_comprehend']
// A901/A908. The CL40 owner learns all twenty passive ranks in one ordinary
// request. Only the server observer can measure the intermediate modifiers.
const survival=Object.freeze(['strength','agility','precision','energy_armor','kinetic_armor']
  .flatMap(stem=>series(stem,4)))
const roadmap40=[...roadmap,...['03','04','05'].map(k=>'class_medic_phase2_'+k)]
const startup40=[...startup.filter(k=>!plan.includes(k)),...roadmap40.slice(roadmap.length)]
const need=b=>{if(!b)throw Error('Incomplete C741 owner proof')}
const uint=n=>Number.isInteger(n)&&n>=0&&n<=0xffffffff
const hex=(s,n=64)=>typeof s==='string'&&s.length===n&&/^[a-f0-9]+$/.test(s)&&!/^0+$/.test(s)
const stamp=x=>createHash('sha256').update(JSON.stringify(x)).digest('hex')

// The host binds an exclusively allocated fresh character to this attempt.
// No established alias or earlier assignment can opt into this path.
export function freshMedic766(t){
  return t.scope766==='C766AUTO'&&t.scope756===undefined&&t.scope762===undefined&&
    ['W2','W3','W7','W8'].includes(t.tester)&&typeof t.slot==='string'&&/^qa(?:0[1-9]|10)$/.test(t.slot)&&
    t.command===family+'_1'&&hex(t.actor_binding)
}

export function freshTraining915(t){
  return t.id==='Controller-P07-407'&&t.mode==='medic407'&&t.tester==='W3'&&
    t.scope766==='C766AUTO'&&t.scope756===undefined&&t.scope762===undefined&&
    !Object.hasOwn(t,'role')&&!Object.hasOwn(t,'command')&&hex(t.actor_binding)&&
    typeof t.slot==='string'&&/^qa(?:0[1-9]|10)$/.test(t.slot)
}

// Same CREO1 sibling alignment as pilot151. SETALL consumes n+1 sequence
// positions. Never use base attributes for conversion room or health.
function attributes(r){
  const count=r.u32()
  need(count<=128)
  r.u32()
  for(let i=0;i<count;i++){
    const op=r.byte()
    need(op<=4)
    if(op===4)continue
    const index=r.u16()
    need(index<=32)
    if(op===1||op===2)r.int()
    if(op===3){i+=index;need(i<count);r.take(4*index)}
  }
}

// A C766 startup change may already be in the initial CREO1. Bind each
// old operation to that exact snapshot or to a previously verified sequence.
// Only a contiguous suffix may change the set. No clear or Medic removal.
function startupSkills(r,skills,n,revision,stage,allowed){
  const {names:prior,revision:at,baseline=prior,initial=at}=skills
  need(n>0&&n<=4096&&revision>=n&&revision<=at+n&&uint(at+n))
  const names=new Set(prior),history=new Map(skills.history)
  const seen=new Set(Array.from(history.values(),x=>x.name))
  for(let i=0;i<n;i++){
    stage('skills-op')
    const op=r.byte()
    need(op===1||op===0)
    stage('skills-name')
    const name=r.text(),seq=revision-n+i+1
    need(name&&!name.includes('\ufffd')&&!name.includes('\0'))
    stage('skills-op')
    need(op===1||name==='demo_combat')
    stage('skills-replay')
    if(history.has(seq)){
      const prev=history.get(seq)
      need(prev.op===op&&prev.name===name)
      continue
    }
    need(!seen.has(name))
    if(seq<=at){
      need(seq<=initial&&revision>=initial&&baseline.has(name)===(op===1))
    }else{
      stage('skills-member')
      if(op===0)need(names.delete(name))
      else {
        need(allowed.includes(name)&&!names.has(name)&&names.size<4096)
        names.add(name)
      }
    }
    history.set(seq,{op,name})
    seen.add(name)
  }
  return {names,revision:Math.max(at,revision),initial,baseline,history}
}

// SkillObjectArchive AutoDeltaSet. Commit only after the entire packet
// validates. C741 training still requires a strictly new allocation.
function applySkills(r,skills,approved,stage){
  stage('skills-fields')
  const count=r.u16(),seen=new Set()
  need(skills?.names instanceof Set&&uint(skills.revision)&&count>0&&count<=4)
  let updated
  for(let i=0;i<count;i++){
    stage('skills-fields')
    const field=r.u16()
    need(field<=3&&!seen.has(field))
    seen.add(field)
    stage('skills-sibling')
    if(field<2)r.int()
    else if(field===2)attributes(r)
    else{
      stage('skills-armed')
      need(approved)
      stage('skills-counter')
      const n=r.u32(),revision=r.u32()
      if(approved===startup||approved===startup40){
        updated=startupSkills(r,skills,n,revision,stage,approved)
        continue
      }
      const names=new Set(skills.names)
      need(n>0&&n<=approved.length&&revision===skills.revision+n)
      const offset=approved===survival?survival.filter(k=>names.has(k)).length:0
      for(let j=0;j<n;j++){
        need(r.byte()===1)
        const name=r.text()
        need(approved.includes(name)&&!names.has(name)&&names.size<4096)
        if(approved===survival)need(name===survival[offset+j])
        names.add(name)
      }
      updated={names,revision}
    }
  }
  stage('skills-tail')
  need(r.pos===r.packet.length)
  if(updated)Object.assign(skills,updated)
}

// current() is restricted to this ordinary Medic peer's already matched
// CREO1 skills, CREO4 command map and CREO6 level plus its live guards.
export function expertise756(task,actor,reader,current){
  const fresh=freshMedic766(task),training=freshTraining915(task)
  need((training||task.id==='Controller-P03-727'&&task.mode==='medic725'&&(fresh||task.scope766===undefined&&
    task.tester==='W3'&&task.slot==='iota'&&task.scope756==='C741POOL-A729'&&task.command===family))&&
    task.kind==='ordinary'&&task.plan_kind==='protocol'&&
    task.scene==='tatooine'&&hex(task.attempt,32)&&
    ['scope','digest','profile','generation','player_utility','build','setup'].every(k=>hex(task[k]))&&
    typeof actor==='string'&&/^[1-9][0-9]{0,18}$/.test(actor)&&BigInt(actor)>1n&&BigInt(actor)<2n**63n&&
    (task.actor_binding===null||task.actor_binding===stamp(['object',actor]))&&
    Number.isSafeInteger(task.expires)&&task.expires*1000>Date.now()&&typeof current==='function')
  const expires=task.expires*1000,player=profession(actor,reader,fresh||training)
  let life,prior,failed,attempted=false,sent=false,used=false
  function stop(why){failed??=why}
  function raw(packet,event){
    if(failed)return
    try{player.receive(packet,event)}catch{stop('profession-frame')}
  }
  function delta(r,stage=()=>{}){
    try{
      if(failed==='profession-frame')stage('skills-profession')
      need(!failed)
      const s=current()
      const allowed=training?(sent===true?survival:!s.armed&&startup40):
        fresh?!s.armed&&startup:sent===true&&plan
      applySkills(r,s.skills,allowed,stage)
    }catch{
      stop('skills-frame')
      throw Error('Unverified C741 skills')
    }
  }
  function status(){
    const s=current(),names=s.skills?.names,commands=s.commands?.entries
    const known=names instanceof Set&&uint(s.skills.revision)&&commands instanceof Map&&uint(s.commands.revision)
    const level=Number.isInteger(s.level)&&s.level>=1&&s.level<=90?s.level:null
    const medic=failed==='profession-frame'?null:player.read()
    const unspent=known&&level!==null?remaining(level,names):null
    const ranks=known?[1,2,3,4,5,6].filter(n=>commands.get(family+'_'+n)>0):[]
    const rank=ranks.includes(s.rank)?s.rank:ranks[0]??null
    // During an in-flight allocation, committed entries alone cannot
    // establish the available balance. Never count them twice.
    const learned=training&&known?survival.filter(k=>names.has(k)).length:null
    const result=(phase,issue=null)=>({phase,medic,level,unspent:attempted&&phase!=='learned'?null:unspent,
                                     eligible:phase==='available',
                                     ...(training?{learned}:{rank}),issue,attempted,sent})
    if(failed)return result('blocked',failed)
    if(Date.now()>=expires)return result('blocked','expired')
    if(life!==undefined&&life!==s.life){stop('lifetime');return result('blocked',failed)}
    if(s.ordinary===false||s.not_in_combat===false||s.allowed===false)return result('blocked','context')
    if(!known||s.live!==true||s.ordinary!==true||s.not_in_combat!==true||
       s.allowed!==true||!Number.isSafeInteger(s.life)||s.life<=0)return result('loading')
    life=s.life
    if(training){
      if(medic===false)return result('blocked','profession')
      const opening=s.trainingOffer??prior
      if(opening&&level!==opening.level)return result('blocked','changed')
      if(level!==null&&level<40)return result('blocked','level')
      if(medic!==true||level===null)return result('loading')
      if(!names.has('expertise'))return result('blocked','expertise-root')
      if(!roadmap40.every(k=>names.has(k))||names.has('class_medic_phase2_master')||ranks.length)
        return result('blocked','inconsistent')
      if([...names].some(k=>k.startsWith('expertise_')&&(!prior||!survival.includes(k))))
        return result('blocked','collision')
      const initial=opening?opening.unspent:Math.floor(level/2)
      if(initial<survival.length||unspent!==initial-learned)return result('blocked','points')
      if(!s.posture_ok)return result('blocked','posture')
      if(!prior)return uint(s.skills.revision+20)?result('available'):result('blocked','counter')
      if(sent!==true||s.skills!==prior.skills||s.skills.revision!==prior.skillsAt+learned||
        commands.size!==prior.commands.size||s.commands.revision!==prior.commandsAt||
        [...prior.commands].some(([k,v])=>commands.get(k)!==v)||
        [...prior.existing].some(k=>!names.has(k))||names.size!==prior.existing.size+learned)
        return result('blocked','changed')
      return result(learned===20?'learned':'pending')
    }
    if(fresh){
      // C766COMMON configures the disposable once. Wait for both owner
      // streams. This client must never submit a second allocation.
      if(medic===false)return result('blocked','profession')
      if(level!==null&&level!==26)return result('blocked','level')
      if(!names.has('expertise'))return result('blocked','expertise-root')
      if(ranks.some(n=>n!==1))return result('blocked','inconsistent')
      if(medic!==true||level===null||unspent===null)return result('loading')
      if(!roadmap.every(k=>names.has(k)))return result('blocked','inconsistent')
      if(!rank||!plan.every(k=>names.has(k))||unspent!==0)return result('blocked','readback')
      if(s.posture_ok!==true)return result('blocked','posture')
      return result('learned')
    }
    if(prior){
      if(sent!==true||medic!==true||level!==prior.level||s.skills!==prior.skills||
         [...prior.existing].some(k=>!names.has(k))||
         [...prior.commands].some(([k,v])=>!(commands.get(k)>=v))||
         [...names].some(k=>!prior.existing.has(k)&&!plan.includes(k))){
        stop('changed')
        return result('blocked',failed)
      }
      // The two owner streams are independent. A successful write to the
      // transport, or either of these observations alone, is insufficient.
      if(!rank||!plan.every(k=>names.has(k)))return result('pending')
      if(s.skills.revision!==prior.skillsAt+plan.length||s.commands.revision<=prior.commandsAt||
         unspent!==prior.unspent-plan.length)return result('blocked','readback')
      return result('learned')
    }
    if(rank)return names.has(ability)?result('learned'):result('blocked','inconsistent')
    if(plan.some(k=>names.has(k)))return result('blocked','collision')
    if(medic===false)return result('blocked','profession')
    if(medic!==true||level===null||unspent===null)return result('loading')
    if(unspent<plan.length)return result('blocked','points')
    if(s.posture_ok!==true)return result('blocked','posture')
    return result('available')
  }
  function train(send){
    need(!fresh&&!used&&typeof send==='function')
    used=true
    const row=status()
    need(row.eligible)
    const s=current()
    prior={level:row.level,unspent:row.unspent,skills:s.skills,existing:new Set(s.skills.names),
           commands:new Map(s.commands.entries),skillsAt:s.skills.revision,commandsAt:s.commands.revision}
    const bytes=encode(reader,training?survival:plan)
    attempted=true
    sent=null
    try{need(send(bytes)===true);sent=true}
    catch{stop('send-uncertain')}
    return status()
  }
  return Object.freeze({raw,delta,status,train})
}

// A756, PLAY3 including Object and IntangibleObject fields.
// PlayerObject.cpp 590–627 and d0cd99e package_data.txt 280–295.
function template(r,delta){
  const n=r.u16(),seen=new Set()
  need(delta?n>0&&n<=20:n===20)
  let medic
  for(let i=0;i<n;i++){
    const f=delta?r.u16():i
    need(f<20&&!seen.has(f));seen.add(f)
    if(f===0)r.float()
    else if(f===1){r.text();r.u32();r.text()}
    else if(f===2)r.take(2*r.u32())
    else if(f===5||f===6){
      const size=r.int()
      need(size>=0&&size<=Math.floor((r.packet.length-r.pos)/4))
      r.take(4*size)
    }else if(f===7)r.text()
    else if(f===11){
      const name=r.text()
      need(/^[a-z0-9_]+$/.test(name))
      medic=name==='medic_1a'
    }else if(f===14)r.take(8)
    else if(f===16||f===17){
      const bytes=r.int(),bits=r.int()
      need(bits>=0&&bytes===Math.ceil(bits/8))
      r.take(bytes)
    }else if(f>=18)need(r.byte()<=1)
    else r.int()
  }
  need(r.pos===r.packet.length)
  return medic
}

function profession(actor,{Reader,opcode},fresh){
  const path='object/player/shared_player.iff',crc=opcode(path),players=new Map()
  const base=opcode('BaselinesMessage'),delta=opcode('DeltasMessage')
  let scene=false,owner
  function receive(packet,e){
    if(e?.type==='scene'){
      need(!scene&&e.scene==='terrain/tatooine.trn')
      scene=true
    }else if(e?.type==='logout')need(false)
    else if(e?.type==='object'&&(players.has(e.id)||e.template===path||e.template===crc)){
      need(e.id!==owner&&typeof e.id==='string'&&/^[1-9][0-9]{0,18}$/.test(e.id)&&
        BigInt(e.id)>1n&&BigInt(e.id)<2n**63n&&e.id!==actor&&players.size<512)
      players.set(e.id,{invalid:players.has(e.id)||e.present!==true})
    }else if(players.has(e?.id)){
      const p=players.get(e.id)
      if(e.type==='parent'){
        if(e.parent===actor){
          need(!p.invalid&&(!owner||e.id===owner)&&(!p.parent||p.parent===actor))
          owner=e.id
        }else need(e.id!==owner)
        p.parent=e.parent
      }else if(e.type==='baselines')p.ready=true
    }
    if(!Buffer.isBuffer(packet)||packet.length<6)return
    const op=packet.readUInt32LE(2)
    if(op!==base&&op!==delta)return
    need(packet.length>=14)
    const id=String(packet.readBigInt64LE(6)),p=players.get(id)
    if(!p||p.invalid||p.parent&&p.parent!==actor)return
    try{
      need(packet.length>=19)
      if(packet[18]!==3)return
      need(packet.length>=25&&packet.readUInt16LE(0)===5&&packet.toString('latin1',14,18)==='YALP'&&
           packet.readUInt32LE(19)===packet.length-23&&(op===base)===(p.medic===undefined))
      const value=template(new Reader(packet.subarray(23)),op===delta)
      if(op===base)p.medic=value
      else need(value===undefined||fresh&&value===true&&p.medic===true)
    }catch{
      p.invalid=true
      need(id!==owner)
    }
  }
  return {receive,read(){
    const p=players.get(owner)
    return scene&&p?.ready&&p.parent===actor&&!p.invalid?p.medic??null:null
  }}
}

// Only category roots and compressed rank limits from the matching public
// A756 tables, SHA-256. medic_1a has trees 16/17/30.
// skills.tab          dea66fd6f0e6e9dd71fc500f0efc053abd65ce5ca9efa490e1ea371de87d829c
// expertise.tab       156a718d7cd5d7ce1a44319b49d1aaa74b6980a55f4da8c80d375130916f699b
// player_level.tab    7d72682a3a1d79fbde402a9423f9106c997c1a3d49b538bf66e016015b586aaa
// skill_template.tab  abbcad9f24d07371d792f5c1999bc634bb9e4a05401bccd1c61d55243415654a
// Unrecognised or conflicting categories cannot establish available points.
const ordinaryRoots=new Set(('class combat force crafting social outdoors jedi science pilot costume pvp species '+
  'utility sm bh internal demo common shipwright').split(' '))
const known=new Set()
function tree(prefix,rows){
  for(const entry of rows.split(' ')){
    const [stem,limit=1]=entry.split(':')
    for(let i=1;i<=limit;i++)known.add('expertise_'+prefix+'_'+stem+'_'+i)
  }
}
tree('me','strength:4 enhance_strength carbine_damage:4 dueterium_rounds humanoid_crits:3 burst '+
  'agility:4 enhance_agility unarmed_damage:4 poison_knuckle unarmed_crit:3 cranial_smash '+
  'agro_healing:3 evasion precision:4 enhance_precision kinetic_armor:4 enhance_block energy_armor:4 enhance_dodge')
tree('me','hot_duration:4 revive_duration:3 blood_cleaners bacta_bomb heal_damage:4 cure_affliction heal_action:3 '+
  'serotonin_boost bacta_grenade enhance_duration:3 enhancement_specialist reckless_stimulation stasis vital_action:4 '+
  'bacta_resistance dot_damage:3 serotonin_purge induce_insanity vital_damage:4 electrolyte_drain dot_duration:3 '+
  'traumatize thyroid_rupture')
tree('bm','incubation_base incubation_mod:3 abilility_aquisition_mod loyalty_mod:3 train_mount add_first_pet_bar '+
  'attack metagame_mod:4 add_second_pet_bar mending soothing_comfort specialized_supplements pet_recovery:3 '+
  'add_third_pet_bar exceptional_nutrition:2 dexterity_training:2 fortitude:3 savagery:3 beast_mastery '+
  'creature_knowledge_command genetic_engineering:4 dna_harvesting:3 improved_healing:3 evasion:3 pet_dodge:3 erratic_genius:3')
function remaining(level,names){
  if(!names.has('expertise'))return null
  // Five at 10, then one at each even level through 90.
  let count=level<10?0:Math.floor(level/2)
  for(const key of names){
    if(key==='expertise')continue
    if(known.has(key))count--
    else if(!/^[a-z0-9_]+$/.test(key)||!ordinaryRoots.has(key.split('_',1)[0]))return null
  }
  return count>=0?count:null
}

// ExpertiseRequestMessage.cpp 13–27. Two members after the opcode.
// The ordinary client sends the ordered vector followed by clear=false.
function encode({opcode},plan){
  need(opcode('ExpertiseRequestMessage')===0xc19085d5)
  const head=Buffer.alloc(10)
  head.writeUInt16LE(3)
  head.writeUInt32LE(0xc19085d5,2)
  head.writeUInt32LE(plan.length,6)
  return Buffer.concat([head,...plan.map(name=>{
    const entry=Buffer.alloc(2+name.length)
    entry.writeUInt16LE(name.length)
    entry.write(name,2,'ascii')
    return entry
  }),Buffer.of(0)])
}
