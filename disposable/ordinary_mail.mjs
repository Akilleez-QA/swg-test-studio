// Shared archive for addressed messages. Call only after verifying the recipient.
export function unpackAddressed(client,bytes){
  const r=new client.Reader(bytes),rows=[]
  const ref=()=>({table:r.text(),index:r.u32(),key:r.text()})
  try{
    while(r.pos<bytes.length){
      const pad=r.u16(),type=r.byte(),position=r.int()
      if(pad>1)return null
      if(type===1){
        const message=ref(),roles={}
        for(const key of ['actor','target','other'])roles[key]={id:r.id(),label:ref(),text:r.wide()}
        rows.push({position,type,message,roles,integer:r.int(),decimal:r.float(),complex:r.byte()})
      }else if(type===5)rows.push({position,type,message:ref()})
      else if(type===6)rows.push({position,type,text:r.text()})
      else return null
      r.take(pad)
    }
    return rows
  }catch{return null}
}
export function recipientMail(actor,client,guard,onMail){
  const headers=new Map(),sessions=new WeakMap()
  let selected
  function selectMail(header){
    const session=guard().session
    if(!session||!onMail||selected||!header||headers.get(header.id)!==header||
        sessions.get(header)!==session)throw Error('Unavailable mail header')
    selected=header
  }
  function observe(packet,order){
    if(!onMail||!packet||packet.length<6||packet.readUInt32LE(2)!==client.opcode('ChatPersistentMessageToClient'))return
    const r=new client.Reader(packet)
    let data,header,body,raw,status
    try{
      if(r.u16()!==2)throw Error()
      r.u32()
      const from=r.text(),game=r.text(),server=r.text(),id=r.u32()
      header=r.byte()
      body=r.wide()
      const subject=r.wide()
      raw=r.take(r.u32()*2)
      status=r.byte()
      data={actor,id,from,game,server,subject,time:r.u32()}
      if(header>1||r.pos!==packet.length)throw Error()
    }catch{headers.clear();selected=null;return}
    const session=guard().session
    if(!session)return
    if(header){
      if(selected?.id===data.id)selected=null
      const original=Object.freeze({...data,header:true,order,status})
      sessions.set(original,session)
      headers.set(data.id,original)
      onMail(original)
    }else if(selected?.id===data.id){
      const original=selected
      selected=null
      headers.delete(data.id)
      if(sessions.get(original)!==session||Object.keys(data).some(k=>data[k]!==original[k]))return
      onMail({...data,header:false,order,original,status,body,raw:Buffer.from(raw),rows:unpackAddressed(client,raw)})
    }
  }
  return {selectMail,observe}
}
