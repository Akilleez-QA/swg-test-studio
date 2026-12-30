// Replicated mission data and passive crafting responses on one owner World.
const check=v=>{if(!v)throw Error('Incomplete ordinary work observation')}
function mission(r,delta,prior){
  const n=r.u16(),seen=new Set(),data={...prior}
  check(delta?n>0&&n<=17&&prior:!prior&&n===17)
  const ref=()=>({table:r.text(),index:r.u32(),key:r.text()})
  const location=()=>({position:[r.float(),r.float(),r.float()],cell:r.id(),sceneCRC:r.u32()})
  for(let i=0;i<n;i++){
    const f=delta?r.u16():i
    check(f<=16&&!seen.has(f))
    seen.add(f)
    if(f===0||f===3||f===4)r.take(4)
    else if(f===1)data.label=ref()
    else if(f===2)data.customLabel=r.wide()
    else if(f===7)r.wide()
    else if(f===5)data.difficulty=r.int()
    else if(f===6)data.end=location()
    else if(f===8)data.reward=r.int()
    else if(f===9)data.start=location()
    else if(f===10)data.targetAppearance=r.u32()
    else if(f===11)data.description=ref()
    else if(f===12)data.title=ref()
    else if(f===13)data.status=r.int()
    else if(f===14)data.missionType=r.u32()
    else if(f===15)data.targetName=r.text()
    else data.waypoint={appearance:r.u32(),...location(),name:r.wide(),id:r.id(),color:r.byte(),active:r.byte()}
  }
  check(r.pos===r.packet.length)
  return data
}
export function ordinaryWork({actor,guard,objects,owned,client,onObservation,readObject}){
  const missions=new WeakMap()
  const {Reader,opcode}=client
  function readMission(id){
    const bag=guard().inventory,data=missions.get(objects.get(id))
    if(!data)return null
    try{owned(id,bag)}catch{return null}
    const target=readObject(id)
    return target?structuredClone({actor,id,lifetime:target.lifetime,parent:target.parent,...data}):null
  }
  function readMissionSubmission(packet){
    guard()
    const r=new Reader(packet)
    check(r.u16()===5&&r.u32()===opcode('ObjControllerMessage')&&r.u32()===35)
    const code=r.u32()
    check(r.id()===actor&&r.float()===0&&[245,249].includes(code))
    const data=code===245?{flags:r.byte(),sequence:r.byte(),terminal:r.id()}:
      {id:r.id(),terminal:r.id(),sequence:r.byte()}
    check(r.pos===packet.length)
    return {actor,code,...data}
  }
  function observe(packet,order){
    if(!packet||packet.length<25||packet.readUInt16LE()!==5)return
    const op=packet.readUInt32LE(2)
    if(onObservation&&op===opcode('ObjControllerMessage')&&packet.length===36&&
      packet.readUInt32LE(6)===11&&packet.readUInt32LE(10)===250&&
      String(packet.readBigInt64LE(14))===actor&&packet.readFloatLE(22)===0&&packet[34]<=1){
      guard()
      const id=String(packet.readBigInt64LE(26))
      onObservation({kind:'missionAcceptResponse',actor,order,id,success:!!packet[34],sequence:packet[35],current:readMission(id)})
      return
    }
    if(op===opcode('ObjControllerMessage')&&packet.length===35&&packet.readUInt32LE(6)===11&&
       String(packet.readBigInt64LE(14))===actor&&packet.readFloatLE(22)===0){
      const code=packet.readUInt32LE(10)
      if(![268,275,446].includes(code)||!onObservation)return
      guard()
      onObservation({actor,order,kind:'craftResponse',code,request:packet.readInt32LE(26),
        result:packet.readInt32LE(30),sequence:packet[34]})
      return
    }
    const delta=op===opcode('DeltasMessage')
    if((!delta&&op!==opcode('BaselinesMessage'))||packet[18]!==3||
       packet.toString('latin1',14,18)!=='OSIM')return
    const row=objects.get(String(packet.readBigInt64LE(6)))
    if(!row)return
    const before=onObservation&&delta?readMission(row.id):null
    try{
      check(packet.readUInt32LE(19)===packet.length-23)
      missions.set(row,mission(new Reader(packet.subarray(23)),delta,missions.get(row)))
    }catch{missions.delete(row)}
    if(onObservation&&delta){
      const after=readMission(row.id)
      if(JSON.stringify(before)!==JSON.stringify(after))onObservation({kind:'missionChange',actor,order,before,after})
    }
  }
  function readCraftSubmission(packet){
    guard()
    check(Buffer.isBuffer(packet)&&packet.length>=26&&packet.readUInt16LE()===5&&
      packet.readUInt32LE(2)===opcode('ObjControllerMessage')&&packet.readUInt32LE(6)===35&&
      String(packet.readBigInt64LE(14))===actor&&packet.readFloatLE(22)===0)
    const request=packet.readUInt32LE(10)
    check(request===263&&packet.length===43||request===264&&packet.length===39)
    const r=new Reader(packet)
    r.take(26)
    const selection=request===263?{ingredient:r.id(),slot:r.int(),option:r.int()}:
      {slot:r.int(),targetContainer:r.id()}
    return {actor,request,...selection,sequence:r.byte()}
  }
  return {observe,api:{readMission,readMissionSubmission,readCraftSubmission}}
}
