// One outstanding stock getAttributesBatch on an exclusive owner receiver.
// Object replies have a revision but no command sequence or incarnation ID.
export function ownerAttributes({actor,client,guard,objects,owned,valid,pathFor,sequence,send,complete}){
  const {opcode,Reader}=client
  const check=b=>{if(!b)throw Error('Invalid owner attribute selection')}
  const lives=new WeakMap()
  const revisions=new WeakMap(),names=new WeakMap()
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
    return request(id,select,'requestItemAttributes')
  }
  function request(id,select,kind){
    const s=guard()
    check(s.session&&(!session||s.session===session))
    session=s.session
    const item=select(id),life=objects.get(id),n=sequence(),last=revisions.get(life)
    if(kind==='requestItemAttributes')names.delete(life)
    const request={kind,actor,sequence:n,item:Object.freeze(item)}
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
        else if(last!==undefined&&revision<last)invalid='older-revision'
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
      const result={...request,reply,status,sample:status==='observed'?sample:null}
      if(status==='observed'&&kind==='requestItemAttributes'){
        if(sample.staticName)names.set(life,{key:sample.staticName,revision:sample.revision,parent:item.parent})
        const value=key=>{
          const matches=sample.rows.filter(([k])=>k===key)
          return matches.length===1?matches[0][1]:null
        }
        // TangibleObject display attributes can have several server-side causes.
        const link=value('bio_link')
        result.restrictions={
          noTradeLabel:value('no_trade')===''?true:null,
          removableLabel:value('no_trade_removable')===''?true:null,
          sharedLabel:value('no_trade_shared')===''?true:null,
          bioLink:link==='@obj_attr_n:bio_link_pending'?{state:'pending'}:
            link==='@obj_attr_n:bio_link_unknown'?{state:'unknown'}:
            link&&!link.startsWith('@')?{state:'named',name:link}:null}
        result.crafting={qualityBonus:value('quality_bonus'),stationModifier:value('@obj_attr_n:experiment_bonus_eff'),
          powerBitPower:value('@crafting:power_bit_power')}
      }
      if(status==='observed'&&kind==='requestItemAttributes'&&sample.staticName){
        if(sample.staticName==='item_heroic_token_box_01_01'){
          const counts=new Map()
          for(const [name,value] of sample.rows){
            const key=/^@static_item_n:([a-zA-Z0-9_]+)$/.exec(name)?.[1]
            if(!key)continue
            counts.set(key,!counts.has(key)&&/^\d+$/.test(value)&&Number.isSafeInteger(+value)?+value:null)
          }
          result.boxCounts=[...counts].map(([key,count])=>({key,count}))
        }else result.stack={key:sample.staticName,count:item.quantity??null}
      }
      complete(result)
    },()=>check(same()))
  }
  function staticIdentity(row){
    const entry=names.get(row)
    if(entry&&entry.parent===row.parent&&guard().session===session&&revisions.get(row)===entry.revision)
      return {...entry}
    return null
  }
  return {clock,readServerTime,requestItemAttributes,staticIdentity,vendor:(id,select)=>request(id,select,'requestTokenQuote')}
}
