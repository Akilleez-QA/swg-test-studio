// Survey resource choice is a client selection. The game receives the
// selected name and tool ID, not the resource ID or an offer revision.
const check=v=>{if(!v)throw Error('Unavailable survey selection')}
export function sampling({actor,client,guard,send,sequence,commandPacket,complete,owned,readObject,onObservation}){
  let offer,sample,pool,posture=null
  const emit=data=>onObservation?.({actor,...data})
  function tool(id){
    const bag=guard().inventory
    check(bag&&id!==bag&&id!==actor)
    owned(id,bag)
    const object=readObject(id)
    check(object&&object.parent!==actor)
    return object.lifetime
  }
  function readSurvey(){
    guard()
    if(!offer)return null
    try{if(tool(offer.tool)===offer.lifetime)return structuredClone(offer)}catch{}
    offer=null
    return null
  }
  function readPools(){
    guard()
    return {revision:pool?.revision??null,action:pool?.values?.[2]??null,mind:pool?.values?.[4]??null}
  }
  function readSampling(){
    guard()
    return structuredClone({sample,posture,pools:readPools()})
  }
  function request(toolId,order,resourceId,kind){
    const current=readSurvey()
    check(current&&current.order===order&&current.tool===toolId&&!sample)
    const rows=current.rows.filter(x=>x.resourceId===resourceId)
    check(rows.length===1&&BigInt(resourceId)>0n)
    const row=rows[0]
    check(/^[A-Za-z0-9_-]+$/.test(row.resourceName)&&
      current.rows.filter(x=>x.resourceName.toLowerCase()===row.resourceName.toLowerCase()).length===1)
    const n=sequence(),selected={kind,actor,tool:toolId,lifetime:current.lifetime,order,sequence:n,...row}
    return send({...selected},commandPacket(actor,n,toolId,row.resourceName,kind.toLowerCase(),client.opcode),e=>{
      if(e?.type!=='result'||e.kind!=='say'||e.sequence!==n)return
      if(kind==='requestCoreSample')sample.result=e.result
      complete({kind,sequence:n,result:e.result,detail:e.detail??null})
    },()=>{
      check(readSurvey()?.order===order&&!sample)
      offer=null
      if(kind==='requestCoreSample')sample={...selected,before:readPools(),result:null,stop:null,cancel:null}
    })
  }
  function stopSampling(){
    const prior=sample
    check(prior&&prior.result===0&&!prior.stop&&!prior.cancel&&posture===1)
    const n=sequence()
    return send({kind:'stopSampling',actor,tool:prior.tool,resourceId:prior.resourceId,sequence:n},
      commandPacket(actor,n,'0','','stand',client.opcode),e=>{
        if(e?.type!=='result'||e.kind!=='say'||e.sequence!==n)return
        prior.stop.result=e.result
        complete({sequence:n,result:e.result,detail:e.detail??null})
      },()=>{
        check(sample===prior&&posture===1&&!prior.stop&&!prior.cancel)
        prior.stop={sequence:n,result:null}
      })
  }
  function observe(packet,event,order){
    if(event?.type==='details'&&event.id===actor){
      const {attributes,posture:next}=event.fields
      if(attributes){
        const before=readPools()
        pool=client.mergePool(pool,attributes)
        const after=readPools()
        if(before.revision!==after.revision)emit({kind:'pools',order,before,after})
      }
      if(next!==undefined){
        posture=next
        if(sample?.stop&&next!==1)sample.stop.leftCrouch=order
      }
    }
    if(offer&&event?.id===offer.tool&&['parent','object'].includes(event.type))offer=null
    if(!packet||packet.length<6)return
    const op=packet.readUInt32LE(2)
    if(op===client.opcode('ResourceListForSurveyMessage')){
      offer=null
      const r=new client.Reader(packet)
      check(r.u16()===4)
      r.take(4)
      const rows=r.array(()=>({resourceName:r.text(),resourceId:r.id(),parentClass:r.text()}))
      const surveyType=r.text(),id=r.id()
      check(r.pos===packet.length)
      let lifetime
      try{lifetime=tool(id)}catch{return}
      offer={tool:id,lifetime,order,surveyType,rows}
      emit({kind:'surveyOffer',...structuredClone(offer)})
    }
    if(sample&&op===client.opcode('ChatSystemMessage')&&packet.readUInt16LE()===4&&packet[6]===0){
      const r=new client.Reader(packet)
      r.take(7)
      const key=r.wide()
      if(!sample.cancel&&['@survey:sample_cancel','@survey:sample_cancel_attack'].includes(key)&&
        r.u32()===0&&r.pos===packet.length){
        sample.cancel={order,key}
        emit({kind:'samplingCancelled',order,key})
      }
    }
  }
  return {observe,api:{readSurvey,readPools,readSampling,stopSampling,
    requestSurvey:(id,order,resource)=>request(id,order,resource,'requestSurvey'),
    requestCoreSample:(id,order,resource)=>request(id,order,resource,'requestCoreSample')}}
}

// RCNO view 3 extends TangibleObject. Resource units differ from stack count.
export function resourceFields(packet,client,row,appearance=()=>{}){
  const r=new client.Reader(packet.subarray(23)),delta=packet.readUInt32LE(2)===client.opcode('DeltasMessage')
  const count=r.u16(),seen=new Set()
  check(packet.readUInt16LE()===5&&packet.readUInt32LE(19)===packet.length-23&&
    (delta?count>0&&count<=15:count===15))
  for(let i=0;i<count;i++){
    const f=delta?r.u16():i
    check(f<15&&!seen.has(f))
    seen.add(f)
    if(f===1){r.text();r.u32();r.text()}
    else if(f===2)r.wide()
    else if(f===6)appearance(r.take(r.u16()),!delta)
    else if(f===7){
      const n=r.u32()
      r.u32()
      for(let j=0;j<n;j++){
        const op=delta?r.byte():0
        check(op<=2)
        if(op!==2)r.u32()
      }
    }else if(f===9)row.quantity=r.int()
    else if(f===12)r.byte()
    else if(f===13)row.resourceQuantity=r.int()
    else if(f===14)row.resourceType=r.id()
    else r.u32()
  }
  check(r.pos===r.packet.length)
}
