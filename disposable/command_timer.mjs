// MessageQueueCommandTimer payload after the controller header.
const need=ok=>{if(!ok)throw Error('Invalid command timer')}
export function timer(r,opcode,entry){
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
  need(r.pos===r.packet.length)
  return {sequence,crc,flags,values}
}
