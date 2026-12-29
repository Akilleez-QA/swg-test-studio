// S725. One genuine learned self conversion for SWG-727 and SWG-931.
// Only the authenticated shared launcher owns a World or a command sender.
import {createHash} from 'node:crypto'
import {readFileSync} from 'node:fs'
import {isDeepStrictEqual as same} from 'node:util'
import {loginPages} from './login423.mjs'
import {bMode} from './swg_test_studio/b_mode.mjs'
import {tradeEvent} from './swg_test_studio/trade_wire.mjs'
import {skillSet} from './swg_test_studio/ship_observe.mjs'
import {skipEquipment484,equipment484,delta484} from './equipment484.mjs'
import {expertise756,freshMedic766,freshTraining915} from './expertise756.mjs'
import {complete3} from './quest_world541.mjs'
import {measure725} from './medic_measure725.mjs'

const need=b=>{if(!b)throw Error('Unverified S725 owner observation')}
const family='me_reckless_stimulation', expertise='expertise_me_reckless_stimulation_1'
const ranks=[[1000,1100],[1500,1300],[2000,1700],[2500,2200],[3000,2600],[3500,3000]]
  .map(([gain,cost],i)=>({gain,cost,rank:i+1,command:family+'_'+(i+1)}))
const hash=b=>createHash('sha256').update(b).digest('hex')
const pin=(s,n=64)=>typeof s==='string'&&s.length===n&&/^[a-f0-9]+$/.test(s)&&!/^0+$/.test(s)
const uint=n=>Number.isInteger(n)&&n>=0&&n<=0xffffffff
const flags=['cleanModifiers','noSickness','cooldownReady','uncontended']
const controls=Object.fromEntries(flags.map(k=>[k,true]))
const indexed=new Set(['object','details','parent','baselines','motion','transform'])

// Read only the current CreatureObject pools, not CREO1 base maxima.
// Unlike display details(), the named effects map has an ADD tag (see
// combat6). A mixed equipment delta can also precede the current pools.
// Leave vector revision merging to the pinned status.js and EntityIndex.
function pools6(reader,r,delta,base,gear,readWeapon){
  const count=r.u16(), seen=new Set(), fields={}
  need(count>0&&count<=35&&(delta||count>=23))
  function list(read){
    const n=r.u32(); r.u32()
    need(n<=1024)
    for(let j=0;j<n;j++)read()
  }
  for(let i=0;i<(delta?count:23);i++){
    const f=delta?r.u16():i
    need(f<=34&&!seen.has(f));seen.add(f)
    if(f===1){r.text();r.u32();r.text()}
    else if(f===2){const b=r.byte();need(b<=1);fields.inCombat=!!b}
    else if(!delta&&[3,5,6].includes(f))list(()=>r.take(f===6?4:8))
    else if(!delta&&f===7)list(()=>{need(r.byte()===0);r.text();r.text();r.text();r.take(16)})
    else if(f===8)fields.level=r.take(2).readInt16LE(0)
    else if([0,4,9,15,19,20,29].includes(f))r.u32()
    else if([10,11,24].includes(f))r.text()
    // CreatureObject.cpp shared nonpersistent package, m_currentWeapon.
    else if(f===12&&readWeapon)readWeapon(r.id())
    else if([12,13,16,17,34].includes(f))r.take(8)
    else if(f===14){r.take(8);r.text();r.take(8)}
    else if([18,25,27,28,30,31,32].includes(f))r.byte()
    else if(f===21||f===22)fields[f===21?'attributes':'maxAttributes']=reader.readPool(r,delta)
    else if(delta&&f===23){
      const n=r.u32()
      if(gear){
        if(n)gear.current=delta484(gear.current,r,base,n)
        else need(r.u32()===gear.current.revision)
      }else if(n)skipEquipment484(r,base,n)
      else r.u32()
    }else if(delta&&i===count-1&&r.pos<r.packet.length)r.take(r.packet.length-r.pos)
    else need(false)
  }
  need(!delta&&count>23?r.packet.length-r.pos>=8:r.packet.length===r.pos)
  if(gear&&!delta&&count>23)gear.current=equipment484(r,base,null)
  return fields
}

function checkTask(t,p){
  need(t.kind==='ordinary'&&t.scene==='tatooine'&&t.plan_kind==='protocol'&&
    (freshTraining915(t)||t.id==='Controller-P03-727'&&t.mode==='medic725'&&
      (t.scope766!==undefined?freshMedic766(t):
      t.tester==='W2'&&['epsilon','delta'].includes(t.slot)&&t.command===ranks[0].command||
      t.tester==='W3'&&t.slot==='iota'&&t.command===family))&&
    pin(t.attempt,32)&&['generation','scope','build','setup','digest','player_utility'].every(k=>pin(t[k]))&&
    Number.isSafeInteger(t.expires)&&t.expires*1000>Date.now())
  need(p.scene===t.scene&&typeof p.characterId==='string'&&/^[1-9][0-9]{0,18}$/.test(p.characterId)&&
    BigInt(p.characterId)>1n&&BigInt(p.characterId)<2n**63n&&typeof p.username==='string'&&
    same(Object.keys(p).sort(),['characterId','scene','username'])&&
    t.profile===hash(JSON.stringify(p,Object.keys(p).sort()))&&
    (t.actor_binding===null||t.actor_binding===hash(JSON.stringify(['object',p.characterId]))))
  need(hash(readFileSync(new URL('./medic_measure725.mjs',import.meta.url)))===
    '6d094655dd8310734ebade112345e60523fa8065031e3cf23232e665491063be')
}

export function medic725(task,profile,EntityIndex,reader){
  task=Object.freeze({...task})
  checkTask(task,profile)
  const actor=profile.characterId,{Reader,opcode}=reader,entities=new EntityIndex(),mode={}
  const {scope,generation,attempt,expires}=task
  const base=opcode('BaselinesMessage'),delta=opcode('DeltasMessage')
  let bus,scene,skills,life,gate,checks,meter,admin=false,seen6=false,issue=null
  let frameStage=null,level,states,standing,setupRequest,armed,armPools=false
  const training=freshTraining915(task),gear=training?{}:null
  let offered,used915=false
  const fresh=training||freshMedic766(task),setupScope=fresh||task.scope756==='C741POOL-A729'
  const pages=loginPages({serverClose:!fresh,expertiseReset:fresh,training915:training})
  if(task.scope756!==undefined)need(setupScope&&task.slot==='iota'&&task.tester==='W3')
  const setup=setupScope?expertise756(task,actor,reader,()=>{
    const s=projection()
    return {...s,allowed:eligibleContext()&&(fresh||!requested),life,level,skills,
      armed:!!armed||!!offered,trainingOffer:offered,commands:mode.current}
  }):null
  let chosen,requested=false,attempted=false,sent=false,closed=false
  const stop=(why='stopped')=>{issue??=why}
  // The fresh self cast has no UI channel. Only the complete, validated
  // independent veteran list may coexist with it. Keep that page unanswered
  // and its ID reserved for this entire session, even after a server close.
  const blockingChoice=()=>{
    if(!pages.pending())return false
    const p=pages.diagnostic()
    return !fresh||p?.callback!=='veteran'||p.template!=='list'||p.reason!==null
  }
  const eligibleContext=()=>!issue&&!closed&&Date.now()<expires*1000&&
    !!bus&&!!scene&&!pages.blocked()&&!blockingChoice()
  function choose(){
    const self=entities.get(actor)
    const options=ranks.filter(r=>mode.current?.entries.get(r.command)>0)
    if(fresh||task.tester==='W2')return options.length===1&&options[0].rank===1?options[0]:null
    if(chosen)return options.includes(chosen)?chosen:null
    // A complete positive command entry is mandatory, never infer a rank
    // from level. Prefer one with the required room and health now.
    return options.find(r=>self?.attributes?.values?.[0]>r.cost&&
      self.maxAttributes?.values?.[2]-self.attributes.values[2]>=r.gain)??options[0]??null
  }
  function projection(){
    const self=entities.get(actor),learned=mode.current?.entries
    const live=!!life&&life===self?.life&&self.present===true&&self.ready===true
    const h=self?.attributes,m=self?.maxAttributes
    const pools=!!(live&&uint(h?.revision)&&uint(m?.revision)&&
      [0,2].every(i=>uint(h.values?.[i])&&uint(m.values?.[i])&&m.values[i]>0&&h.values[i]<=m.values[i]))
    const row=choose()
    const r={
      ordinary:admin?false:live&&learned?true:null,live,
      learned:learned?ranks.some(r=>learned.get(r.command)>0):null,
      expertise:skills?skills.names.has(expertise):null,
      not_in_combat:typeof self?.inCombat==='boolean'?!self.inCombat:null,
      posture_ok:Number.isInteger(self?.posture)?(fresh?self.posture===0:[0,1,2].includes(self.posture)):null,
      room:pools&&row?m.values[2]-h.values[2]>=row.gain:null,
      health_above_cost:pools&&row?h.values[0]>row.cost:null,pools}
    // A blocked frame freezes the last successfully parsed values. A seated
    // posture does not establish ground support, a safe stand or authority.
    const posture=r.posture_ok===null?null:r.posture_ok?'permitted':self.posture===8?'seated':'other'
    return {...r,...(fresh||task.tester==='W3'?{rank:row?.rank??null,posture,frame_stage:frameStage}
                                      :{rank_one:learned?!!row:null}),
            eligible:!!row&&eligibleContext()&&Object.values(r).every(v=>v===true),issue}
  }
  const configured=()=>!fresh||onFoot()&&setup.status().phase==='learned'
  function matchesArm(){
    if(!armed||!armPools)return false
    const actual=packetGate()
    return same(actual,{...armed,action:armed.maxAction-1200,revision:armed.revision+1})
  }
  function status(){
    const row=projection()
    if(row.eligible&&(!configured()||fresh&&!matchesArm()))row.eligible=false
    return row
  }
  // The converted pools need not still meet the pre-cast threshold.
  function current(){
    const s=status(),self=entities.get(actor)
    const eligible=eligibleContext()&&s.live&&s.ordinary===true&&s.learned&&chosen===choose()&&
        s.expertise&&s.pools&&s.not_in_combat&&s.posture_ok&&configured()
    return {self,scene,generation,eligible,ordinary:s.ordinary,learned:mode.current?.entries,
            medicExpertise:s.expertise,selfOnly:true,...checks}
  }
  // Mirror the verified on-foot exclusion bits. Never issue a posture
  // request on unknown footing, another actor, an elevated role or transport.
  function onFoot(){
    const me=entities.get(actor)
    return states!==undefined&&me?.parent==='0'&&
      [16,17,18,19,27,28,29,30,31,32,33].every(k=>(states&(1n<<BigInt(k)))===0n)
  }
  function preparation(){
    need(setup&&!requested)
    const s=status(),x=setup.status()
    const able=!!(eligibleContext()&&s.live&&s.ordinary&&s.not_in_combat&&s.pools&&onFoot())
    if(training){
      const ground=states===undefined?null:onFoot()
      // Never freeze an offer on just the first half of the stock introduction.
      // Use the same bounded startup wait as other incomplete owner evidence.
      if(!offered&&!issue&&!closed&&s.live&&s.ordinary&&s.not_in_combat&&
         x.issue==='context'&&pages.settling())
        return {...x,phase:'loading',eligible:false,issue:null,ground}
      if(x.phase!=='loading'&&x.phase!=='blocked'&&(!able||!gear.current)){
        x.phase='blocked'
        x.eligible=false
        x.issue=!gear.current?'equipment':'context'
      }
      // Freeze the actual level and balance with the native counters before
      // arming. Two adjacent levels can have the same available balance.
      if(x.eligible&&!offered)offered={skills:skills.revision,commands:mode.current.revision,
        gear:gear.current.revision,life,level:x.level,unspent:x.unspent}
      return {...x,ground}
    }
    const seated=!fresh&&s.posture==='seated'&&
      (x.phase==='learned'||x.phase==='blocked'&&x.issue==='posture')
    const posture=standing&&entities.get(actor)?.posture!==0?'pending':
      standing?'stood':seated&&able?'available':null
    if(fresh&&x.issue==='context'){
      if(!bus||!scene||closed)x.issue='context-peer'
      else if(pages.blocked()){
        x.dialog=pages.summary()
        const reason=pages.diagnostic()?.reason
        x.issue=reason==='consequential'?'context-consequential':
          ['changed-page','stale-or-duplicate','unbound-update'].includes(reason)?
          'context-page-order':'context-page'
      }else if(blockingChoice())x.issue='context-choice'
    }
    return {...x,posture,ground:states===undefined?null:onFoot()}
  }
  function intent(action){
    need(!fresh||training&&action==='expertise')
    const x=preparation()
    need(x.ground&&eligibleContext()&&status().pools)
    if(action==='stand')need(x.posture==='available'&&!standing&&!x.attempted)
    else need(action==='expertise'&&x.phase==='available'&&x.eligible&&!x.attempted&&
      x.posture!=='pending'&&status().posture_ok)
    return {action,actor,attempt,generation,scope,digest:task.digest,life,
      skills:skills.revision,commands:mode.current.revision,
      sequence:bus.next(),facts:hash(JSON.stringify(x,training?Object.keys(x).sort():undefined))}
  }
  function readySetup(action){
    need(!setupRequest&&!used915)
    if(training){
      need(offered&&action==='expertise')
      used915=true
    }
    setupRequest=Object.freeze(intent(action))
    return setupRequest
  }
  function doSetup(answer){
    const original=setupRequest
    setupRequest=undefined
    need(original&&same(original,answer)&&same(intent(original.action),answer))
    if(original.action==='stand'){
      standing=original
      need(bus.stand(original.sequence)===true)
    }else setup.train(bytes=>{
      if(training){
        need(verified915(bytes))
        return bus.train(bytes)
      }
      // Independent fixed vector pin includes all thirteen names and clear=false.
      need(Buffer.isBuffer(bytes)&&bytes.length===414&&
        hash(bytes)==='2719b614c8792e7bdf980133933baa0ddd6071094c1f606c49e0078940d20327')
      return bus.train(bytes)
    })
    return preparation()
  }
  function verified915(bytes){
    return Buffer.isBuffer(bytes)&&bytes.length===547&&
      hash(bytes)==='134069ba362a9d661be9a932d58f55e0135fdd1a19b9672b399e830b8155887d'
  }
  function packetGate(){
    const self=entities.get(actor),n=bus.next()
    need(Number.isInteger(n)&&n>0&&n<0x40000000)
    const {attributes:h,maxAttributes:m}=self
    return {attempt,scope,generation,command:(chosen??choose()).command,actor,sequence:n|0x40000000,life,
      health:h.values[0],action:h.values[2],maxHealth:m.values[0],maxAction:m.values[2],
      revision:h.revision,maxRevision:m.revision}
  }
  // One private, read-only preimage for the supervisor's cast.arm. It
  // must match the actual setup.json. This does not allocate a sequence,
  // change a pool, or authorize a cast. Only a later genuine SET can qualify.
  function arm(){
    const s=projection()
    need(fresh&&!armed&&!requested&&!setupRequest&&eligibleContext()&&configured()&&
      s.pools&&s.rank===1&&s.posture_ok&&s.health_above_cost)
    const before=packetGate()
    need(before.health===before.maxHealth&&before.action===before.maxAction&&before.maxAction>1200)
    armed=Object.freeze(before)
    return armed
  }
  function raw(packet,event){
    if(closed||issue)return
    // Fixed local labels only. Neither errors nor packet or dialog data leave the peer.
    let parsing='envelope'
    try{
      meter?.raw(packet)
      setup?.raw(packet,event)
      if(tradeEvent(packet))return stop('transfer')
      if(event?.type==='scene'){
        parsing='scene'
        need(!scene&&event.scene==='terrain/tatooine.trn')
        scene=event.scene
      }
      if(event?.type==='logout')return stop('logout')
      if(fresh){
        const op=packet.readUInt32LE(2)
        const updating=op===opcode('SuiUpdatePageMessage')
        if((updating||op===opcode('SuiCreatePageMessage'))&&
           (event?.type!=='page'||event.update!==updating||packet.length<10||
            training&&packet.readUInt16LE(0)!==2||
            packet.readUInt32LE(6)!==event.page))return stop('dialog')
      }
      if(event?.type==='page'||event?.type==='pageClose'){
        parsing='dialog'
        pages.receive(event,!requested&&(!training||!offered))
        if((requested||fresh&&armed||offered)&&event.type==='page')return stop('dialog')
      }
      parsing='envelope'
      const op=packet.readUInt32LE(2)
      if(op===opcode('ObjControllerMessage')&&[279,1096].includes(packet.readUInt32LE(10))&&
         String(packet.readBigInt64LE(14))===actor&&!meter){
        if(!standing||packet.readUInt32LE(10)!==279||packet.length!==42||
          packet.readUInt16LE(0)!==5||packet.readUInt32LE(6)!==11||packet.readUInt32LE(22)!==0||
          packet.readUInt32LE(26)!==standing.sequence||packet.readInt32LE(34)!==0)
          return stop('other-command')
      }
      if((op===base||op===delta)&&String(packet.readBigInt64LE(6))===actor){
        parsing='owner-envelope'
        const self=entities.get(actor)
        need(scene&&life&&self?.life===life&&self.present&&packet.readUInt16LE(0)===5&&
          packet.toString('ascii',14,18)==='OERC'&&packet.readUInt32LE(19)===packet.length-23)
        const pack=packet[18],r=new Reader(packet.subarray(23))
        if(pack===1){
          parsing=op===base?'skills-base':'skills-delta'
          if(op===base){need(!skills);skills=skillSet(r)}
          else if(setup)setup.delta(r,fresh?stage=>{parsing=stage}:undefined)
          else {
            // No training in this peer. Do not retain obsolete evidence
            // on any skill change or unparsed sibling before a skill.
            const n=r.u16();need(skills&&n>0&&n<=2)
            for(let i=0;i<n;i++){need(r.u16()<2);r.int()}
            need(r.pos===r.packet.length)
          }
        }
        if(setup&&pack===3){
          parsing='posture'
          need((op===delta)===(states!==undefined))
          if(op===delta)complete3(r)
          else need(event?.fields?.posture!==undefined&&event.fields.states!==undefined)
          if(event?.fields?.states!==undefined)states=BigInt(event.fields.states)
        }
        if(pack===4){
          parsing='commands'
          const why=bMode(packet,reader,!!mode.current,mode)
          if(why){admin=why==='owner-admin';mode.current=null;return stop('role')}
        }
        if(pack===6){
          parsing=op===base?'pools-base':'pools-delta'
          need((op===base)!==seen6)
          seen6=true
          event={id:actor,type:'details',fields:pools6(reader,r,op===delta,base,gear)}
          if(armed&&!attempted){
            need(!event.fields.maxAttributes)
            const update=event.fields.attributes
            if(update){
              need(!armPools&&update.count===1&&update.revision===armed.revision+1&&
                update.changes?.length===1&&update.changes[0].code===2&&update.changes[0].index===2&&
                update.changes[0].value===armed.maxAction-1200)
              armPools=true
            }
          }
          if(event.fields.level!==undefined)level=event.fields.level
        }
      }
      if(indexed.has(event?.type)&&event.id===actor){
        if(event.type==='object'&&(!event.present||life))return stop('owner-lifetime')
        parsing='owner-index'
        entities.apply(event)
        if(event.type==='object')life=entities.get(actor).life
      }
      parsing='gate'
      if(offered){
        const x=preparation()
        if(!['available','pending','learned'].includes(x.phase)||life!==offered.life||
           gear.current?.revision!==offered.gear||mode.current?.revision!==offered.commands||
           skills?.revision!==offered.skills+x.learned)stop('changed')
      }
      if(gate&&(!status().eligible||!same(gate,packetGate())))stop('changed')
    }catch{frameStage=parsing;stop('frame')}
  }
  function begin(){
    need(!requested&&!setupRequest)
    if(setup){
      const x=preparation()
      need(x.phase==='learned'&&x.ground&&x.posture!=='pending')
    }
    requested=true
    if(!status().eligible)return null
    chosen=choose()
    gate=Object.freeze(packetGate())
    return gate
  }
  function send(response){
    need(requested&&!attempted)
    try{
      need((!setup||onFoot())&&gate&&status().eligible&&same(gate,packetGate())&&same(response,{...gate,...controls}))
      checks=Object.fromEntries(flags.map(k=>[k,response[k]]))
      const {sequence,command}=gate
      meter=measure725({Reader,opcode,actor,command,sequence,current})
      gate=null
      attempted=true
      sent=null
      // command_table.tab:309–314. No command target. Server converts self.
      need(bus.send(sequence,command,0)===true)
      sent=true
    }catch{stop(attempted?'send-uncertain':'rejected')}
    finally{gate=null}
    return {attempted,sent}
  }
  function finish(){
    need(!closed)
    const result=meter?.finish()??null
    closed=true
    return result
  }
  const common={bind:ops=>{need(!bus&&ops);bus=ops},raw,stop:()=>stop()}
  if(training)return Object.freeze({...common,fresh766:true,training915:true,
    preparation,readySetup,doSetup,verified915})
  return Object.freeze({...common,status,begin,send,finish,
    ...(fresh?{fresh766:true,preparation,arm}:setup?{preparation,readySetup,doSetup}:{})})
}

export {pools6}
