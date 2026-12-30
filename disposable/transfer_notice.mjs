// ContainerInterface::sendContainerMessageToClient -> Chat::sendSystemMessageSimple.
// A personal ProsePackage identifies its actor but carries no command sequence.
export function containerNotice(packet,{Reader,opcode},actor){
  if(!packet||packet.length<22||packet.readUInt32LE(2)!==opcode('ChatSystemMessage'))return
  try{
    const r=new Reader(packet)
    if(r.u16()!==4)return
    r.u32()
    if(r.byte()!==0||r.u32()!==0||r.u32()*2!==packet.length-15)return
    const pad=r.u16()
    if(pad>1||r.byte()!==1||r.int()!==-1||r.text()!=='container_error_message'||r.u32()!==0)return
    const key=r.text()
    if(!/^container[0-9]{2}(_prose)?$/.test(key))return
    const participant=()=>({id:r.id(),table:r.text(),index:r.u32(),name:r.text(),text:r.wide()})
    const owner=participant(),target=participant(),other=participant()
    const empty=p=>!p.table&&!p.index&&!p.name&&!p.text
    if(owner.id!==actor||!empty(owner)||other.id!=='0'||!empty(other)||
      r.u32()||r.u32()||r.byte()||(pad&&r.byte())||r.pos!==packet.length)return
    return {key:'container_error_message:'+key,target:target.id,
      full:(key==='container03'&&empty(target))||key==='container03_prose'&&target.id!=='0'}
  }catch{return}
}
