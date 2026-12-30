import {updatePlayer,playerFacts} from './ordinary_player.mjs'
// Owner-only PLAY view 8. A partial list must never authorize destruction.
const need=ok=>{if(!ok)throw Error('Incomplete waypoint stream')}
const template='object/player/shared_player.iff'

function view(r,delta,prior,player){
  const fields=r.u16(),seen=new Set(),changes=[]
  need(delta?fields>0&&fields<=9:fields===9)
  let state=prior
  for(let i=0;i<fields;i++){
    const f=delta?r.u16():i
    need(f<9&&!seen.has(f))
    seen.add(f)
    if(f===1){
      const count=r.u32(),revision=r.u32()
      need(count*51<=r.packet.length-r.pos)
      const rows=new Map(prior?.rows)
      // A delta may overlap the end of the initial baseline.
      const advance=delta?(revision-prior.revision)>>>0:count
      need(advance<=count)
      for(let j=0;j<count;j++){
        const op=r.byte(),id=r.id(),appearance=r.u32()
        const position=[r.float(),r.float(),r.float()],cell=r.id(),sceneCrc=r.u32(),name=r.wide()
        need(op<=(delta?2:0)&&BigInt(id)>0n&&r.id()===id)
        const color=r.byte(),active=r.byte()
        need(active<=1)
        if(j<count-advance)continue
        need(rows.has(id)===(op!==0))
        const row={id,appearance,position,cell,sceneCrc,name,color,active:!!active}
        if(op===1)rows.delete(id)
        else rows.set(id,row)
        changes.push({kind:['add','erase','set'][op],row})
      }
      state={rows,revision}
    }else if(f===0){
      const count=r.u32(),revision=r.u32(),xp=new Map(player.xp?.rows)
      const advance=delta?(revision-player.xp.revision)>>>0:count
      need(advance<=count)
      for(let j=0;j<count;j++){
        const op=r.byte(),key=r.text(),value=r.int()
        need(op<=(delta?2:0))
        if(j<count-advance)continue
        if(op===1)xp.delete(key)
        else xp.set(key,value)
      }
      player.xp={revision,rows:xp}
    }else if(f===7){
      const count=r.u32(),revision=r.u32(),rows=new Map()
      for(let j=0;j<count;j++){
        need(r.byte()===0)
        const crc=r.u32()
        need(!rows.has(crc))
        r.id()
        const active=r.u16(),done=r.u16(),completed=r.byte(),age=r.u32(),reward=r.byte()
        need(completed<2&&reward<2)
        rows.set(crc,{active,done,completed:!!completed,age,reward:!!reward})
      }
      need(!player.journal||revision>=player.journal.revision)
      player.journal={revision,rows}
    }else if(f===4||f===5){
      const bytes=r.u32()
      const size=r.u32()
      need(bytes===Math.ceil(size/8))
      player['bits'+f]={size,data:Buffer.from(r.take(bytes))}
    }else if(f===6){
      player.currentQuest=r.u32()
    }else if(f===8)player.workingValue=r.text()
    else r.u32()
  }
  need(r.pos===r.packet.length)
  return {state,changes}
}

export function waypointList(actor,{Reader,opcode},onSkillState){
  // Both fields are scalars. Revisions count field receipts on this receiver.
  function record(p,key,value,baseline,order){
    if(value===undefined)return
    const template=key==='skillTemplate'
    const receipt={value,source:template?'PLAY3':'PLAY8',field:template?11:8,
      baseline,order,revision:(p[key]?.revision??0)+1}
    p[key]=receipt
    if(onSkillState){
      const pending=p.skillReceipts??=[]
      pending.push({key,...receipt})
    }
  }
  const players=new Map(),base=opcode('BaselinesMessage'),delta=opcode('DeltasMessage')
  let owner,invalid=false,invalidJournal=false,actorReady=false
  function read(){
    need(!invalid&&!invalidJournal)
    const p=players.get(owner)
    if(!actorReady||!p?.ready||!p.state)return null
    return {actor,player:owner,revision:p.state.revision,rows:structuredClone([...p.state.rows.values()])}
  }
  function receive(packet,event,order){
    if(invalid)return
    try{
      const id=event?.id
      if(event?.type==='baselines'&&id===actor)actorReady=true
      if(event?.type==='object'){
        need(!owner||owner!==id)
        players.delete(id)
        if(event.present&&(event.template===template||event.template===opcode(template)))
          players.set(id,{})
      }
      const player=players.get(id)
      if(player&&event.type==='parent'){
        if(event.parent===actor){
          need(!owner||owner===id)
          owner=id
        }else{
          need(owner!==id)
          players.delete(id)
        }
      }
      if(player&&event.type==='baselines')player.ready=true
      if(!packet||packet.length<19)return
      const op=packet.readUInt32LE(2)
      if(op!==base&&op!==delta)return
      const key=String(packet.readBigInt64LE(6)),p=players.get(key)
      if(!p)return
      if(packet[18]!==8){
        updatePlayer(p,packet,Reader,op===delta,order)
        if(packet[18]===3&&p[3]){
          record(p,'skillTemplate',p[3].templateValue,op===base,order)
          delete p[3].templateValue
        }
        if(packet[18]===3&&(!actorReady||!p.ready||key!==owner)){
          // Keep early receipts private until both baselines and ownership match.
          const early=p.early??=[]
          if(early.length>=128){
            p.early=[{source:null,order}]
            p[3]=null
            return
          }
          early.push({source:p[3],order})
        }
        return
      }
      if(invalidJournal)return
      try{
        need(packet.readUInt16LE()===5&&packet.toString('latin1',14,18)==='YALP'&&
          packet.readUInt32LE(19)===packet.length-23&&!!p.state===(op===delta))
        const {state,changes}=view(new Reader(packet.subarray(23)),op===delta,p.state,p)
        record(p,'workingSkill',p.workingValue,op===base,order)
        delete p.workingValue
        p.state=state
        if(key===owner&&op===delta&&changes.length)return structuredClone(changes)
      }catch{invalidJournal=true}
    }catch{invalid=true}
  }
  function query(kind,key){
    need(kind==='xp'?typeof key==='string'&&key.length>0:Number.isInteger(key)&&key>=0&&key<=0xffffffff)
    const data=players.get(owner)?.[kind]
    if(invalid||invalidJournal||!data||!actorReady||!players.get(owner)?.ready)return null
    return {key,revision:data.revision,value:structuredClone(data.rows.get(key)??null)}
  }
  function facts(slot){
    const p=players.get(owner)
    return invalid||!actorReady||!p?.ready?null:playerFacts(p,slot)
  }
  function flags(id){
    need(Number.isInteger(id)&&id>=0&&id<=0x7fffffff)
    const p=players.get(owner)
    if(invalid||invalidJournal||!actorReady||!p?.ready||!p.state)return null
    const test=b=>id<b.size?!!(b.data[id>>>3]&(1<<(id&7))):false
    return {actor,player:owner,id,active:test(p.bits5),completed:test(p.bits4),currentQuest:p.currentQuest}
  }
  function rankSource(){
    const p=players.get(owner)
    return invalid||!actorReady||!p?.ready?null:p[6]??null
  }
  function progressSource(){
    const p=players.get(owner)
    return invalid||!actorReady||!p?.ready?null:p[3]??null
  }
  function earlyProgress(){
    const p=players.get(owner)
    if(invalid||!actorReady||!p?.ready||!p.early)return []
    const rows=p.early
    delete p.early
    return rows
  }
  function readSkillState(){
    const p=players.get(owner)
    if(invalid||!actorReady||!p?.ready)return null
    return structuredClone({actor,player:owner,skillTemplate:p[3]?p.skillTemplate??null:null,
      workingSkill:invalidJournal?null:p.workingSkill??null})
  }
  function deliverSkills(){
    const p=players.get(owner)
    if(!onSkillState||invalid||!actorReady||!p?.ready||!p.skillReceipts)return
    const pending=p.skillReceipts
    delete p.skillReceipts
    for(const row of pending)onSkillState({actor,player:owner,...row})
  }
  return {read,receive,query,facts,flags,progressSource,rankSource,earlyProgress,readSkillState,deliverSkills}
}
