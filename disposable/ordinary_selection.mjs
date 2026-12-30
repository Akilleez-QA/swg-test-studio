import {randomUUID} from 'node:crypto'
// Owner commands on the current ordinary receiver. Submissions are not replies.
const check=v=>{if(!v)throw Error('Unavailable ordinary selection')}
export function selections({actor,client,guard,submit,readObject,readQuest,onObservation}){
  const emit=data=>onObservation?.({actor,...data})
  const prior=new Map()
  function target(kind,id,lifetime){
    const snapshot=readObject(id)
    check(snapshot&&snapshot.lifetime===lifetime)
    const packet=Buffer.alloc(34)
    packet.writeUInt16LE(5)
    packet.writeUInt32LE(client.opcode('ObjControllerMessage'),2)
    packet.writeUInt32LE(35,6)
    packet.writeUInt32LE(kind==='lookAt'?294:1221,10)
    packet.writeBigInt64LE(BigInt(actor),14)
    packet.writeBigInt64LE(BigInt(id),26)
    return submit({kind,actor,id,lifetime,object:snapshot},packet,()=>{
      check(readObject(id)?.lifetime===lifetime)
    })
  }
  const targets={lookAt:null,intendedTarget:null}
  function readTargets(){
    guard()
    const result={}
    for(const [kind,sample] of Object.entries(targets)){
      if(!sample){result[kind]=null;continue}
      const object=sample.lifetime?readObject(sample.id):null
      result[kind]={...sample,object:object?.lifetime===sample.lifetime?object:null}
    }
    return result
  }
  function personalProse(packet,order){
    try{
      const r=new client.Reader(packet)
      r.take(7)
      if(r.u32()!==0||r.u32()*2!==packet.length-15)return
      const pad=r.u16()
      if(pad>1||r.byte()!==1||r.int()!==-1)return
      const ref=()=>({table:r.text(),index:r.u32(),key:r.text()})
      const message=ref(),roles={}
      for(const role of ['actor','target','other']){
        const id=r.id(),label=ref()
        const bytes=r.take(2*r.u32())
        roles[role]={id,label}
        if(role==='target'&&(message.table==='set_bonus'&&message.key==='vendor_item_purchased'||
            message.table==='spam'&&['guild_member_login','guild_member_logoff'].includes(message.key))){
          const literal=bytes.toString('utf16le')
          if(!literal.isWellFormed())return
          roles.target.text=literal||null
        }
      }
      const integer=r.int(),decimal=r.float()
      r.byte()
      r.take(pad)
      if(r.pos===packet.length)return {kind:'personalProse',order,message,roles,integer,decimal}
    }catch{} // Mixed or unsupported records remain available as raw system data.
  }
  let speaker,boundSession,sessionId,offered
  function npc(packet,event,order){
    const session=guard().session
    offered=null
    if(event.type==='npcStart'){
      if(boundSession!==session||!sessionId){
        boundSession=session
        sessionId=randomUUID() // Local receiver label. Never expose the host session.
      }
      speaker={id:event.id,lifetime:readObject(event.id)?.lifetime??null,startOrder:order,sessionId}
      return
    }
    if(!speaker)return
    const current=speaker,stop=event.type==='npcStop'
    if(event.type==='npcInvalid'||session!==boundSession||!current.lifetime||
        readObject(current.id)?.lifetime!==current.lifetime){speaker=null;return}
    if(stop&&event.id!==current.id)return
    if(stop)speaker=null
    const choices=event.type==='npcChoices'
    if(!stop&&!choices&&event.type!=='npcText')return
    const inputs=stop?[event.prose,event.response??'']:choices?event.choices:[event.value]
    const rows=[],lines=[]
    let final=null
    try{
      if(stop){
        // Stock stringId drops the numeric index. Keep it from the original frame.
        if(packet){
          const r=new client.Reader(packet)
          r.take(26)
          if(r.id()!==current.id)return
          final={table:r.text(),index:r.u32(),key:r.text()}
          if(final.table!==event.final.table||final.key!==event.final.key||
             r.wide()!==event.prose||r.wide()!==event.response||r.pos!==packet.length)return
        }else if(event.final)final={table:event.final.table,index:null,key:event.final.key}
      }
      for(const [index,value] of inputs.entries()){
        if(typeof value!=='string'||value.length>32768)return
        const start=stop?0:value.indexOf('\0')+1
        const text=stop?'':start?value.slice(0,start-1):value
        if(!text.isWellFormed())return
        const choice=choices?index:null,parts=[]
        lines.push({choice,text,parts,source:stop?(index?'response':'prose'):event.type})
        if(!start&&!stop)continue
        const r=new client.Reader(Buffer.from(value.slice(start),'utf16le'))
        const ref=()=>({table:r.text(),index:r.u32(),key:r.text()})
        while(r.pos<r.packet.length){
          const pad=r.u16(),type=r.byte(),position=r.int()
          if(pad>1)return
          if(type===1){
            const message=ref()
            for(let i=0;i<3;i++){r.id();ref();r.take(r.u32()*2)}
            const digitInteger=r.int(),digitFloat=r.float()
            r.byte()
            parts.push({type,message,position,digitInteger,digitFloat})
            if(!stop||index===0)rows.push({message:{...message},position,digitInteger,digitFloat,choice})
          }else if(type===5)parts.push({type,position,message:ref()})
          else if(type===6)parts.push({type,position,text:r.text()})
          else return
          r.take(pad)
        }
      }
    }catch{return}
    const context={order,source:event.type,...current}
    if(session&&choices)offered={speaker:current,order,lines:structuredClone(lines)}
    if(rows.length)emit({kind:'npcProse',...context,rows})
    if(session)emit({kind:'npcDialogue',...context,lines,final})
  }
  function responded(packet,{id,life,token,index}){
    const offer=offered
    offered=null
    if(!speaker||offer?.speaker!==speaker||speaker.id!==id||boundSession!==guard().session||
      readObject(id)?.lifetime!==speaker.lifetime||!Number.isSafeInteger(token)||token<1||
      !Number.isInteger(index)||index<0||index>=offer.lines.length)return
    const text=String(index)
    if(packet.length!==46+2*text.length||packet.readUInt16LE()!==5||
      packet.readUInt32LE(2)!==client.opcode('ObjControllerMessage')||packet.readUInt32LE(6)!==35||
      packet.readUInt32LE(10)!==278||String(packet.readBigInt64LE(14))!==actor||
      packet.readUInt32LE(22)!==0||packet.readUInt32LE(30)!==client.opcode('npcconversationselect')||
      packet.readBigInt64LE(34)!==0n||packet.readUInt32LE(42)!==text.length||
      packet.toString('utf16le',46)!==text)return
    emit({kind:'npcResponseSent',...speaker,stockLifetime:life,token,index,choiceOrder:offer.order,
      sequence:packet.readUInt32LE(26),line:offer.lines[index]})
  }
  function observe(packet,order,event){
    if(speaker&&event?.id===speaker.id&&(event.type==='object'||event.type==='details'&&event.fields.visible===false))
      speaker=null
    if(onObservation&&event?.type?.startsWith('npc'))npc(packet,event,order)
    if(onObservation&&packet?.length>=22&&packet.readUInt16LE()===4&&packet[6]===0&&
       packet.readUInt32LE(2)===client.opcode('ChatSystemMessage')){
      const data=personalProse(packet,order)
      if(data){guard();emit(data)}
    }
    if(event?.type==='details'&&event.id===actor){
      for(const kind of Object.keys(targets))if(Object.hasOwn(event.fields,kind)){
        const id=event.fields[kind]
        targets[kind]={id,order,lifetime:readObject(id)?.lifetime??null}
      }
    }
    if(!onObservation||!packet||packet.length<26||packet.readUInt16LE()!==5||
      packet.readUInt32LE(2)!==client.opcode('ObjControllerMessage')||
      packet.readUInt32LE(6)!==11||packet.readUInt32LE(10)!==1089||
      String(packet.readBigInt64LE(14))!==actor||packet.readFloatLE(22)!==0)return
    guard()
    const r=new client.Reader(packet)
    r.take(26)
    const quest=r.text(),task=r.int(),source=r.wide(),value=r.int(),maximum=r.int()
    check(r.pos===packet.length)
    const crc=/^[\x20-\x7e]+$/.test(quest)?client.opcode(quest):null
    const journal=crc===null?null:readQuest(crc)
    const key=JSON.stringify([quest,task,source])
    const last=prior.get(key)
    // A new map revision may represent a reset or another activation.
    const difference=journal?.value&&last?.revision===journal.revision&&last.maximum===maximum?
      value-last.value:null
    if(journal?.value)prior.set(key,{revision:journal.revision,value,maximum})
    else prior.delete(key)
    emit({kind:'questCounter',order,quest,task,source,value,maximum,crc,journal,difference})
  }
  function equipmentNotice(packet,item){
    if(!packet||packet.length<15||packet.readUInt16LE()!==4||packet[6]!==0||
      packet.readUInt32LE(2)!==client.opcode('ChatSystemMessage'))return
    const n=packet.readUInt32LE(7)
    if(n){
      if(packet.length!==15+n*2||packet.readUInt32LE(packet.length-4)!==0)return
      const key=packet.toString('utf16le',11,11+2*n)
      if(/^@(error_message:prop_(no_prop_skill|no_dual_skill|not_in_combat)|base_player:(species_cannot_equip|bio_link_wrong_faction|bio_link_wrong_overt_faction|must_equip_from_inventory)|ep3\/cybernetic:cannot_equip|container_error_message:container(?!00)\d\d)$/.test(key))
        return {key:key.slice(1),itemMatched:false}
      return
    }
    const data=personalProse(packet,0)
    if(!data)return
    const {message,roles}=data,key=message.table+':'+message.key
    if(!['0',actor].includes(roles.actor.id))return
    const target=roles.target.id,other=roles.other.id
    if(/^error_message:prop_(no_prop_skill|no_dual_skill|not_in_combat)$/.test(key))
      return {key,target,other,itemMatched:false}
    if(['spam:armor_no_cert','spam:weapon_no_cert'].includes(key))
      return {key,target,other,itemMatched:target===item}
    if(['container_error_message:container31','container_error_message:container31_prose'].includes(key))
      return {key,target,other,itemMatched:roles.actor.id===actor&&target===item&&other==='0'}
    if(/^container_error_message:container(?!00)\d\d(_prose)?$/.test(key))
      return {key,target,other,itemMatched:roles.actor.id===actor&&key.endsWith('32_prose')&&other===item}
  }
  return {observe,responded,equipmentNotice,api:{readTargets,
    selectLookAt:(id,lifetime)=>target('lookAt',id,lifetime),
    selectIntended:(id,lifetime)=>target('intendedTarget',id,lifetime)
  }}
}
