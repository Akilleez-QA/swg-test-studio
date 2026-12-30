import {vector} from './ordinary_player.mjs'
const need=b=>{if(!b)throw Error('Incomplete replicated record')}

function common(r,f){
  if(f===0)r.u32()
  if(f===1){r.text();r.u32();r.text()}
}
function quest(r,f,d,s){
  if(f<2)common(r,f)
  else if(f===2||f===14||f===15)s[f]=!!r.byte()
  else if(f===4)r.u32()
  else if([3,5,6,7].includes(f)){
    const n=r.u32()
    r.u32()
    for(let j=0;j<n;j++){
      const op=d||f===7?r.byte():0
      need(op<=2)
      if(f===7){r.text();r.text();r.text();r.take(16)}
      else if(op!==2)r.take(f===6?4:8)
    }
  }else if(f===8)s[f]=vector(r,d,s[f],()=>r.wide())
  else if(f===9)s[f]=vector(r,d,s[f],()=>({current:r.int(),maximum:r.int()}))
  else if(f===10)s[f]=vector(r,d,s[f],()=>r.int())
  else if(f===11)s[f]=vector(r,d,s[f])
  else r.text()
}
function score(r,f,d,s){
  if(f<2)return common(r,f)
  const n=r.u32(),revision=r.u32(),advance=d?(revision-s[f].revision)>>>0:n
  need(advance<=n)
  const rows=new Map(s[f]?.rows)
  for(let i=0;i<n;i++){
    const op=r.byte(),name=r.text(),time=f===4||f===5?r.int():null
    if(f>=6)r.text()
    const value=r.int()
    need(op<=(d?2:0))
    if(f>=6||i<n-advance)continue
    const key=JSON.stringify([name,time])
    need(rows.has(key)===(op!==0))
    if(op===1)rows.delete(key)
    else rows.set(key,{name,time,value})
  }
  s[f]={rows,revision}
}
export function records({actor,guard,client,objects,readObject,owned,waypoints,buffs,attributes}){
  const quests=new WeakMap(),scores=new Map()
  const base=client.opcode('BaselinesMessage'),delta=client.opcode('DeltasMessage')
  function observe(packet,event){
    if(event?.type==='object')scores.delete(event.id)
    if(!packet||packet.length<23||packet[18]!==6)return
    const op=packet.readUInt32LE(2),tag=packet.toString('latin1',14,18)
    if((op!==base&&op!==delta)||!['SOQP','DLIG'].includes(tag))return
    const id=String(packet.readBigInt64LE(6)),q=tag==='SOQP',key=q?objects.get(id):id
    if(!key)return
    const table=q?quests:scores,d=op===delta,total=q?16:8
    try{
      const r=new client.Reader(packet.subarray(23)),n=r.u16(),seen=new Set()
      need(packet.readUInt16LE()===5&&packet.readUInt32LE(19)===packet.length-23)
      need(d?n>0&&n<=total&&table.get(key):n===total)
      const state=d?{...table.get(key)}:{}
      for(let i=0;i<n;i++){
        const f=d?r.u16():i
        need(f<total&&!seen.has(f))
        seen.add(f)
        if(q)quest(r,f,d,state)
        else score(r,f,d,state)
      }
      need(r.pos===r.packet.length)
      table.set(key,state)
    }catch{table.set(key,null)}
  }
  function readPlayerQuest(id){
    const {inventory}=guard(),s=quests.get(objects.get(id))
    if(!s)return null
    try{owned(id,inventory)}catch{return null}
    const target=readObject(id)
    if(!target||s[8].rows.length!==s[9].rows.length||s[8].rows.length!==s[10].rows.length)return null
    const tasks=s[8].rows.map((task,index)=>({index,task,...s[9].rows[index],status:s[10].rows[index]}))
    return {actor,id,lifetime:target.lifetime,template:target.template,completed:s[14],recipe:s[15],tasks}
  }
  function readGcwCategory(category){
    guard()
    if(typeof category!=='string'||!category||scores.size!==1)return null
    const [[id,state]]=scores
    const field=state?.[2],row=field?.rows.get(JSON.stringify([category,null]))
    if(!row||row.value<0||row.value>100)return null
    return {id,category,revision:field.revision,imperialPercent:row.value}
  }
  function readGcwShare(group){
    guard()
    if(typeof group!=='string'||!group||scores.size!==1)return null
    const [[id,s]]=scores
    const current=s?.[3].rows.get(JSON.stringify([group,null]))
    if(!current||current.value<0||current.value>100)return null
    const latest=[...s[5].rows.values()].filter(x=>x.name===group).sort((a,b)=>b.time-a.time)[0]
    return {id,group,imperialPercent:current.value,revision:s[3].revision,
      historyTime:latest?.value===current.value?latest.time:null}
  }
  function readBuffTime(crc,celestial){
    const row=buffs.readBuffs()?.rows.find(x=>x.crc===crc)
    if(!row)return null
    const server=attributes.readServerTime()
    const sample=celestial===true&&server?.source==='ServerTimeMessage'?Number(server.seconds):
      celestial===false?waypoints.facts()?.playedTime:null
    const permanent=row.endtime===0xffffffff
    const seconds=permanent?null:row.endtime===0?0:Number.isSafeInteger(sample)?row.endtime-sample:null
    return {...row,permanent,clock:celestial===true?'server':celestial===false?'played':null,
      sampledTime:sample??null,secondsAtSample:seconds}
  }
  return {observe,api:{readPlayerQuest,readGcwCategory,readGcwShare,readBuffTime}}
}
