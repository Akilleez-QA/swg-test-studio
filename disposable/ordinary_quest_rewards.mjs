// The owner completion request contains only a CRC. Stock reward names
// and counts are local Quest summary data, never a server delivery record.
import {createHash} from 'node:crypto'
import {chunks,form} from './ordinary_drafts.mjs'
const need=ok=>{if(!ok)throw Error('Incomplete quest summary')}

function summary(bytes){
  need(Buffer.isBuffer(bytes)&&bytes.length<=1024*1024)
  const root=chunks(bytes)
  need(root.length===1)
  const versions=form(root[0],'DTII')
  need(versions.length===1)
  const parts=form(versions[0],'0001')
  need(parts.map(x=>x.key).join(',')==='COLS,TYPE,ROWS')
  const [cols,types,rows]=parts.map(({bytes})=>{
    let pos=0
    return {
      int(){const value=bytes.readInt32LE(pos);pos+=4;return value},
      string(){
        const end=bytes.indexOf(0,pos)
        need(end>=pos&&end-pos<16384)
        const value=bytes.toString('latin1',pos,end)
        pos=end+1
        return value
      },
      end(){need(pos===bytes.length)}
    }
  })
  const count=cols.int(),fields=new Map()
  need(count>0&&count<=512&&rows.int()===1)
  for(let i=0;i<count;i++){
    const key=cols.string(),type=types.string()[0]?.toLowerCase()
    need(key&&!fields.has(key)&&['s','p','i','b','e','h','f'].includes(type))
    fields.set(key,{type,value:type==='s'||type==='p'?rows.string():rows.int()})
  }
  cols.end();types.end();rows.end()
  need(fields.has('JOURNAL_ENTRY_TITLE'))
  function items(prefix,max){
    const result=[]
    for(let slot=1;slot<=max;slot++){
      const suffix=slot===1?'':'_'+slot
      const name=fields.get(prefix+'NAME'+suffix),count=fields.get(prefix+'COUNT'+suffix)
      if(!name&&!count)continue
      need(name?.type==='s'&&count?.type==='i')
      if(name.value)result.push({slot,name:name.value,count:count.value})
    }
    return result
  }
  const inclusive=items('QUEST_REWARD_LOOT_',3),exclusive=items('QUEST_REWARD_EXCLUSIVE_LOOT_',10)
  need(!inclusive.length||!exclusive.length)
  return {inclusive,exclusive}
}

export function questRewards({actor,assets,client,readQuest,guard,onObservation}){
  function readQuestRewards(name){
    need(typeof name==='string'&&/^[a-z0-9_-]+(?:\/[a-z0-9_-]+)*$/.test(name))
    const crc=client.opcode(name),journal=readQuest(crc)
    if(!journal?.value)return null
    const path='datatables/questlist/'+name+'.iff'
    let definition=null
    try{
      const bytes=assets?.measuredFile?assets.measuredFile(path)?.bytes:assets?.file(path)
      definition={...summary(bytes),path,sha256:createHash('sha256').update(bytes).digest('hex')}
    }catch{} // No partial lists or guessed defaults.
    return {actor,name,crc,journal,definition}
  }
  function sent(packet){
    if(!onObservation||!Buffer.isBuffer(packet)||packet.length<50||packet.length>4096||
      packet.readUInt16LE()!==5||packet.readUInt32LE(2)!==client.opcode('ObjControllerMessage')||
      packet.readUInt32LE(6)!==35||packet.readUInt32LE(10)!==278||
      String(packet.readBigInt64LE(14))!==actor||packet.readUInt32LE(22)!==0||
      packet.readUInt32LE(30)!==client.opcode('completequest')||packet.readBigInt64LE(34)!==0n||
      packet.readUInt32LE(42)*2!==packet.length-46)return
    const params=packet.toString('utf16le',46)
    const match=/^(-?[0-9]{1,10}) ([a-zA-Z0-9_./-]*)$/.exec(params)
    if(!match)return
    const number=Number(match[1])
    if(number< -2147483648||number>4294967295||String(number)!==match[1])return
    const crc=number>>>0
    let journal
    try{
      if(!guard().session)return
      journal=readQuest(crc)
    }catch{return} // A stale observer cannot invalidate an accepted send.
    if(!journal?.value?.completed)return
    onObservation({kind:'questCompletionSent',actor,crc,sequence:packet.readUInt32LE(26),
      selection:match[2],journal})
  }
  return {readQuestRewards,sent}
}
