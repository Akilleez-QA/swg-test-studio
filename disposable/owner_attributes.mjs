// One outstanding stock getAttributesBatch on an exclusive owner receiver.
// Object replies have a revision but no command sequence or incarnation ID.
export function ownerAttributes({actor,client,guard,objects,owned,valid,pathFor,sequence,send,complete}){
  const {opcode,Reader}=client
  const check=b=>{if(!b)throw Error('Invalid owner attribute selection')}
  const lives=new WeakMap()
  const revisions=new WeakMap()
  let next=0,time=null,epoch=null,session
  function clock(packet,event){
    if(!packet||packet.length<6)return
    const op=packet.readUInt32LE(2)
    if(op===opcode('CmdStartScene')&&event?.type==='scene'&&packet.readUInt16LE()===9){
      const r=new Reader(packet)
      r.take(7)
      check(r.id()===actor&&r.text()===event.scene)
      r.take(16)
      r.text()
      const seconds=r.id()
      epoch=r.int()
      check(r.pos===packet.length)
      time={source:'CmdStartScene',seconds,epoch}
    }
    if(op===opcode('ServerTimeMessage')&&packet.length===14&&packet.readUInt16LE()===2)
      time={source:'ServerTimeMessage',seconds:String(packet.readBigInt64LE(6)),epoch}
  }
  function readServerTime(){
    guard()
    return time&&{...time}
  }
  function select(id){
    const s=guard()
    check(s.session&&(!session||s.session===session)&&valid(s.inventory)&&valid(id)&&
      id!==actor&&id!==s.inventory)
    session=s.session
    owned(id,s.inventory)
    const row=objects.get(id)
    if(!lives.has(row))lives.set(row,++next)
    return {id,lifetime:lives.get(row),template:row.template,templatePath:pathFor(row)??null,
      parent:row.parent,arrangement:row.arrangement,quantity:row.quantity,
      revision:revisions.get(row)??null}
  }
  function requestItemAttributes(id){
    const item=select(id),life=objects.get(id),n=sequence()
    const request={kind:'requestItemAttributes',actor,sequence:n,item:Object.freeze(item)}
    let reply=null,sample=null,invalid=null
    const same=()=>JSON.stringify(select(id))===JSON.stringify(item)
    return send(request,client.attributeRequest(actor,id,n),(event,changes,notice,packet)=>{
      check(guard().session===session)
      if(!invalid){
        if(objects.get(id)!==life)invalid='disappeared'
        else {
          try{if(!same())invalid='changed'}catch{invalid='ownership-lost'}
        }
      }
      if(packet?.length>=14&&packet.readUInt32LE(2)===opcode('AttributeListMessage')&&
          String(packet.readBigInt64LE(6))===id&&!invalid){
        const r=new Reader(packet)
        check(r.u16()===5)
        r.take(12)
        const staticName=r.text()||null
        const rows=r.array(()=>[r.text(),r.wide()])
        const revision=r.int()
        check(r.pos===packet.length)
        if(sample)invalid='ambiguous'
        else if(item.revision!==null&&revision<item.revision)invalid='older-revision'
        else sample={staticName,rows,revision,serverTime:readServerTime()}
      }
      if(packet?.length>=30&&packet.readUInt32LE(2)===opcode('ObjControllerMessage')&&
         packet.readUInt32LE(10)===279&&String(packet.readBigInt64LE(14))===actor&&
         packet.readUInt32LE(26)===n){
        check(!reply&&packet.length===42&&packet.readUInt16LE()===5&&
          packet.readUInt32LE(6)===11&&packet.readFloatLE(22)===0)
        const r=new Reader(packet)
        r.take(30)
        reply={wait:r.float(),result:r.int(),detail:r.int()}
      }
      if(!reply||(!reply.result&&!sample&&!invalid))return
      const status=reply.result?'rejected':invalid??'observed'
      if(status==='observed')revisions.set(life,sample.revision)
      complete({...request,reply,status,sample:status==='observed'?sample:null})
    },()=>check(same()))
  }
  return {clock,readServerTime,requestItemAttributes}
}
