// Client.cpp sends a complete set only on a version mismatch. An absent
// packet has no meaning. Never decode claimant names or publish identifiers.
import {createHmac,randomBytes} from 'node:crypto'

export function collectionFirsts({actor,client,guard,keys,onObservation}){
  if(!Array.isArray(keys)||keys.length>1024||new Set(keys).size!==keys.length||
    keys.some(key=>typeof key!=='string'||!/^[-a-zA-Z0-9_./]{1,255}$/.test(key)))
    throw Error('Invalid collection keys')
  const selected=new Set(keys),opcode=client.opcode('CollectionServerFirstListResponse')
  const salt=selected.size?randomBytes(32):null
  let latest=null,previous=null,session
  function readCollectionFirsts(){
    const now=guard().session
    if(!now||!selected.size)return null
    if(session!==now||!latest)return {actor,status:'missing',order:null,version:null,rows:null}
    return structuredClone(latest)
  }
  function parse(packet,order){
    const r=new client.Reader(packet.subarray(6))
    if(packet.readUInt16LE()!==2)throw Error()
    const version=r.text(),count=r.int()
    const match=/^([^\x00-\x1f\ufffd]+)\.(-?\d+)$/.exec(version)
    if(!match||Buffer.byteLength(version)>126||count<0||count>Math.floor((r.packet.length-r.pos)/18))
      throw Error()
    const scope=match[1],found=new Map()
    for(let i=0;i<count;i++){
      const claimTime=r.int(),key=r.text(),id=r.take(8)
      r.take(2*r.u32())
      if(!selected.has(key))continue
      if(found.has(key)||claimTime<=0)throw Error()
      const marker=id.readBigInt64LE()===0n?null:
        createHmac('sha256',salt).update(key).update(id).digest('hex')
      found.set(key,{claimTime,marker})
    }
    if(r.pos!==r.packet.length)throw Error()
    const prior=previous?.scope===scope?previous:null
    const rows=[...selected].map(key=>{
      const row=found.get(key),old=prior?.found.get(key)
      return {key,discovered:!!row,claimTime:row?.claimTime??null,
        sameClaimant:row?.marker&&old?.marker?row.marker===old.marker:null}
    })
    const repeated=prior?.version===version
    if(repeated&&[...selected].some(key=>{
      const a=found.get(key),b=prior.found.get(key)
      return a?.claimTime!==b?.claimTime||a?.marker!==b?.marker
    }))throw Error()
    previous={version,scope,found,order}
    return {actor,order,version,status:repeated?'unchanged':'complete',rows,previousOrder:prior?.order??null}
  }
  function observe(packet,order){
    if(!selected.size||!packet||packet.length<6||packet.readUInt32LE(2)!==opcode)return
    let now
    try{now=guard().session}catch{return}
    if(!now)return
    if(session!==now){session=now;previous=null}
    try{latest=parse(packet,order)}
    catch{latest={actor,order,status:'partial',version:null,rows:null}}
    onObservation?.({kind:'collectionFirsts',...structuredClone(latest)})
  }
  return {observe,readCollectionFirsts}
}
