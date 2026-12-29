// Passive owner observations plus one explicit command. No timers or automatic followups.
import {actorFields} from './actor_fields.mjs'
import {bMode} from './swg_test_studio/b_mode.mjs'
import {skipEquipment484} from './equipment484.mjs'

const need=ok=>{if(!ok)throw Error('Invalid ordinary ability state')}
const id=value=>typeof value==='string'&&/^[1-9][0-9]{0,18}$/.test(value)&&BigInt(value)<2n**63n
const end=r=>need(r.pos===r.packet.length)
const flag=r=>{const n=r.byte();need(n<=1);return n===1}
const ref=r=>{const table=r.text();r.u32();return {table,key:r.text()}}
const zero=v=>[0,false,'0',''].includes(v)

// The protected client supplies effective matching command-table rows. The owner
// map stores grant counts, not rank. Only an independent exact rank map can label it.
export function abilityCatalog(rows,ranks=new Map()){
  const result=new Map(),visibility=new Map()
  for(const row of rows){
    const name=row.commandName.trim(),key=name.toLowerCase()
    // CommandTable loads in order. A disabled or ineligible override must
    // never leave the earlier ability available.
    result.delete(key)
    if(!zero(row.disabled)){visibility.delete(key);continue}
    if(!zero(row.visible))visibility.set(key,row.visible)
    if(!row.characterAbility || !zero(row.godLevel)||!zero(row.fromServerOnly)||
       ![1,2,'1','2'].includes(visibility.get(key))||
       !['none','optional','required','all'].includes(row.targetType))continue
    const grant=row.characterAbility.trim()
    if(![name,grant].every(s=>typeof s==='string'&&/^[a-z0-9_]+$/i.test(s))||
       grant.toLowerCase()==='admin')continue
    const rank=ranks.get(name)??null
    need(rank===null||Number.isSafeInteger(rank)&&rank>0)
    result.set(key,Object.freeze({name,grant,rank,targetType:row.targetType,
      toolbarOnly:!zero(row.toolbarOnly),group:row.cooldownGroup||null,group2:row.cooldownGroup2||null}))
  }
  return name=>result.get(name.toLowerCase())
}

function enqueue(controller,actor,seq,crc,target){
  const p=Buffer.alloc(46)
  p.writeUInt16LE(5)
  p.writeUInt32LE(controller,2)
  p.writeUInt32LE(0x23,6)
  p.writeUInt32LE(278,10)
  p.writeBigInt64LE(BigInt(actor),14)
  p.writeUInt32LE(seq,26)
  p.writeUInt32LE(crc,30)
  p.writeBigInt64LE(BigInt(target),34)
  return p
}

function timer(r,opcode,entry){
  const flags=r.byte(),sequence=r.u32(),crc=r.u32()
  need(flags>0&&flags<64)
  const groups={}
  for(const [bit,name] of [[4,entry.group],[32,entry.group2]]){
    if(flags&bit){
      const groupCRC=r.u32()
      groups[bit]={groupCRC,name:name&&opcode(name.toLowerCase())===groupCRC?name:null}
    }
  }
  const values={}
  for(const [i,key] of ['warmup','execute','cooldown','failed','failedRetry','cooldown2'].entries()){
    const bit=1<<i
    if(flags&bit){
      const current=r.float(),maximum=r.float()
      if(groups[bit])need(current>=0&&maximum>=0)
      values[key]={...groups[bit],current,maximum}
    }
  }
  end(r)
  return {sequence,crc,flags,values}
}

// MessageQueueCombatSpamArchive. Never return message text or bystander identities.
function combat(r,actor){
  const type=r.byte(),attacker=r.id()
  r.take(12)
  const defender=r.id()
  r.take(12)
  if(attacker!==actor&&defender!==actor)return
  need(type<=2)
  let attack=null,success=null
  if(type===2)r.take(2*r.u32())
  else{
    if(type===0)r.id();else ref(r)
    attack=ref(r)
    success=flag(r)
    if(success){
      r.take(8+9*4)
      flag(r);flag(r);r.float();flag(r);r.float();flag(r);r.int()
    }else{flag(r);flag(r)}
  }
  const critical=flag(r),glancing=flag(r),proc=flag(r),kind=r.int()
  end(r)
  return {type,attackerSelf:actor===attacker,defenderSelf:actor===defender,attack,success,critical,glancing,proc,spamType:kind}
}

// Native CREO6 through both pool vectors, including the ADD tag in the effects map.
function pools(r,delta,client,base,state){
  const count=r.u16(),seen=new Set()
  need(count>0&&count<=35&&(delta||count>=23))
  for(let i=0;i<(delta?count:23);i++){
    const f=delta?r.u16():i
    need(f<=34&&!seen.has(f));seen.add(f)
    if(f===1)ref(r)
    else if(f===2)flag(r)
    else if([3,5,6,7].includes(f)){
      const n=r.u32();r.u32();need(n<=1024)
      for(let j=0;j<n;j++){
        const op=delta||f===7?r.byte():0
        need(op<=(delta?2:0))
        if(f===7){r.text();r.text();r.text();r.take(16)}
        else if(op!==2)r.take(f===6?4:8)
      }
    }else if(f===8)r.u16()
    else if([0,4,9,15,19,20,29].includes(f))r.u32()
    else if([10,11,24].includes(f))r.text()
    else if([12,13,16,17,34].includes(f))r.take(8)
    else if(f===14){r.take(8);r.text();r.take(8)}
    else if([18,25,27,28,30,31,32].includes(f))r.byte()
    else if(f===21||f===22){
      const next=client.readPool(r,delta),prior=state[f]
      need(delta?prior&&((next.revision-prior.revision)>>>0)<=next.count:!prior)
      state[f]=client.mergePool(prior,next)
      need(state[f].values?.length>=3)
    }else if(delta&&(f===23||f===33)){
      const n=r.u32()
      if(n)skipEquipment484(r,base,n);else r.u32()
    }else if(delta&&i===count-1&&r.pos<r.packet.length)r.take(r.packet.length-r.pos)
    else need(false)
  }
  if(delta||count===23)end(r)
}

export function ordinaryAbility({client,peer,current,authorize,catalog,signal,onObservation}){
  const {Reader,opcode}=client,actor=peer.actor,tracker={},fields=actorFields(actor,client),state={}
  const base=opcode('BaselinesMessage'),delta=opcode('DeltasMessage'),controller=opcode('ObjControllerMessage')
  need(id(actor)&&signal&&!signal.aborted)
  let scene,used=false,closed=false,problem=null,active,settle,ack=null,index=0
  const observations=[]
  function guard(){
    const s=current()
    need(!closed&&!signal.aborted&&peer.actor===actor&&s?.actor===actor&&s.connected===true&&
         s.current===true&&s.ordinary===true&&scene&&s.scene===scene&&s.session&&
         (!active||s.session===active.session))
    return s
  }
  function close(){
    if(closed)return
    closed=true
    signal.removeEventListener('abort',close)
    if(settle){settle.reject(Error('Ability observation interrupted'));settle=null}
  }
  signal.addEventListener('abort',close,{once:true})
  function snapshot(){
    const h=state[21],m=state[22]
    return {...fields.read(),health:h?.values[0]??null,action:h?.values[2]??null,maxHealth:m?.values[0]??null,
      maxAction:m?.values[2]??null,poolRevision:h?.revision??null,maxRevision:m?.revision??null}
  }
  function learned(name){
    guard()
    const row=catalog(name),map=tracker.current
    need(row&&row.name.toLowerCase()===name.toLowerCase()&&map&&!map.entries.has('admin'))
    const count=map.entries.get(row.grant)
    need(Number.isInteger(count)&&count>0)
    return {...row,grantCount:count,commandRevision:map.revision}
  }
  function record(kind,detail){
    need(observations.length<4096)
    const event={index,elapsedMs:performance.now()-active.started,kind,...detail}
    observations.push(event)
    onObservation?.(structuredClone(event))
  }
  function raw(packet,event){
    if(closed)return
    try{
      if(event?.type==='scene'){need(!scene);scene=event.scene}
      if(event?.type==='logout'||(event?.type==='object'&&event.id===actor&&event.present===false)){
        close();return
      }
      if(active)guard()
      if(!packet)return
      index++
      const r=new Reader(packet),members=r.u16(),op=r.u32()
      if(op===base||op===delta){
        if(r.id()!==actor||r.take(4).toString('ascii')!=='OERC')return
        const pack=r.byte()
        if(![1,4,6].includes(pack))return
        need(members===5&&r.u32()===packet.length-r.pos)
        const old=active?snapshot():null
        if(pack===4)need(bMode(packet,client,!!tracker.current,tracker)===null)
        if(pack===6)pools(new Reader(packet.subarray(23)),op===delta,client,base,state)
        else fields.raw(packet)
        if(!active)return
        const now=snapshot()
        if(old.poolRevision!==now.poolRevision||old.maxRevision!==now.maxRevision){
          const changes={}
          for(const key of ['health','action','maxHealth','maxAction']){
            if(old[key]!==now[key])changes[key]={before:old[key],after:now[key],
              delta:old[key]===null||now[key]===null?null:now[key]-old[key]}
          }
          record('pools',{changes,revision:now.poolRevision,maxRevision:now.maxRevision})
        }
        if(old.modifierRevision!==now.modifierRevision)record('modifiers',{modifiers:now.modifiers,revision:now.modifierRevision})
        return
      }
      if(!active||op!==controller)return
      const destination=r.u32(),code=r.u32(),subject=r.id()
      if(![279,1096,308,445].includes(code))return
      if(code!==308&&subject!==actor)return
      need(members===5&&(destination===11||code===308&&destination===27)&&r.float()===0)
      if(code===279){
        const sequence=r.u32()
        if(sequence!==active.sequence)return
        const wait=r.float(),result=r.int(),detail=r.int()
        end(r);need(!ack&&wait>=0)
        ack={sequence,wait,result,detail}
        record('queue',ack)
        settle?.resolve({...ack});settle=null
      }else if(code===1096){
        const t=timer(r,opcode,active.ability)
        if(t.sequence!==active.sequence)return
        need(t.crc===active.crc)
        record('timer',t)
      }else if(code===308){
        const c=combat(r,actor)
        if(c)record('combat',c)
      }else if(r.id()===actor){
        const message=ref(r)
        const prose=r.take(r.u32()*2)
        r.float();r.take(3)
        const flags=r.u32();end(r)
        if(message.table&&message.key)record('flytext',{message,flags})
        if(prose.length>=7){
          const p=new Reader(prose),pad=p.u16()
          if(pad<=1&&p.byte()===1&&p.int()===-1){
            const key=ref(p)
            for(let i=0;i<3;i++){p.id();ref(p);p.take(2*p.u32())}
            const integer=p.int(),decimal=p.float()
            p.byte();p.take(pad);end(p)
            record('prose',{message:key,integer,decimal,flags})
          }
        }
      }
    }catch(e){problem='invalid-owner-update';close();throw e}
  }
  function activate(name,target){
    need(!used)
    const ability=learned(name),s=guard()
    need(target==='self'||target==='none'||id(target))
    const recipient=target==='self'?actor:target==='none'?'0':target
    need(!['required','all'].includes(ability.targetType)||recipient!=='0')
    need(ability.targetType!=='none'||recipient==='0'||recipient===actor)
    const wireTarget=ability.targetType==='none'?'0':recipient
    const crc=opcode(ability.name.toLowerCase()),sequence=peer.nextCommand()
    need(Number.isInteger(sequence)&&sequence>0&&sequence<=0xffffffff)
    used=true
    const request={actor,ability,sequence,crc,target,wireTarget,method:'protocol',toolbarEvidence:null}
    need(authorize(structuredClone(request))===true&&guard().session===s.session)
    need(learned(name).commandRevision===ability.commandRevision)
    const packet=enqueue(controller,actor,sequence,crc,wireTarget)
    active={...request,session:s.session,before:snapshot(),started:performance.now()}
    return new Promise((resolve,reject)=>{
      settle={resolve,reject}
      try{need(peer.send(packet)!==false)}
      catch(error){problem='send-uncertain';close()}
    })
  }
  function read(){
    if(!active)return null
    const {session,started,...request}=active
    return structuredClone({...request,ack,observations,latest:snapshot(),closed,problem})
  }
  return {raw,learned,activate,read,close}
}
