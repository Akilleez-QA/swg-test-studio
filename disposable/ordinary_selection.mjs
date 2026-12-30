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
  function observe(packet,order,event){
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
  return {observe,api:{readTargets,
    selectLookAt:(id,lifetime)=>target('lookAt',id,lifetime),
    selectIntended:(id,lifetime)=>target('intendedTarget',id,lifetime)
  }}
}
