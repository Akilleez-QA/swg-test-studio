// CustomizationIdManager::load_0001 and CustomizationData persistence v1/v2.
import {chunks,form} from './ordinary_drafts.mjs'
const need=ok=>{if(!ok)throw Error('Unknown item customization')}
function names(assets){
  const path='customization/customization_id_manager.iff'
  const bytes=assets?.measuredFile?assets.measuredFile(path)?.bytes:assets?.file?.(path)
  need(Buffer.isBuffer(bytes)&&bytes.length<=65536)
  const root=chunks(bytes)
  need(root.length===1)
  const versions=form(root[0],'CIDM')
  need(versions.length===1)
  const parts=form(versions[0],'0001')
  need(parts.length===1&&parts[0].key==='DATA')
  const data=parts[0].bytes,ids=new Map(),used=new Set()
  for(let pos=0;pos<data.length;){
    const id=data.readInt16LE(pos),end=data.indexOf(0,pos+2)
    need(id===ids.size+1&&id<128&&end>pos+2)
    const name=data.toString('latin1',pos+2,end).toLowerCase().replace(/^\//,'')
    need(!used.has(name)&&!['__proto__','constructor','prototype'].includes(name))
    ids.set(id,name)
    used.add(name)
    pos=end+1
  }
  return ids
}

function decode(raw,ids){
  if(!raw.length)return {}
  need(raw[0]===1||raw[0]===2)
  if(raw[0]===2){
    const text=raw.toString('utf8')
    need(Buffer.from(text).equals(raw)&&!/[^\x00-\xff]/.test(text))
    raw=Buffer.from(text,'latin1')
  }
  const bytes=[]
  for(let i=0;i<raw.length;i++){
    if(raw[i]!==255){bytes.push(raw[i]);continue}
    const code=raw[++i]
    if(code===3){need(i===raw.length-1);break}
    need(code===1||code===2)
    bytes.push(code===1?0:255)
  }
  const data=Buffer.from(bytes),pairs=new Map()
  need(data.length>=2)
  let pos=2
  for(let i=0;i<data[1];i++){
    const key=data.readUInt8(pos++),name=ids.get(key&127)
    need(name&&!pairs.has(name))
    pairs.set(name,key&128?data.readInt16LE(pos):data.readUInt8(pos))
    pos+=key&128?2:1
  }
  need(pos===data.length)
  return Object.fromEntries(pairs)
}

export function itemCustomization({actor,assets,objects,places,guard,current,owned,onObservation}){
  const received=new WeakMap(),published=new Map()
  let ids
  function record(row,raw,order,baseline){
    let values=null
    try{
      ids??=names(assets)
      values=decode(raw,ids)
    }catch{} // Replace stale values even on an unreadable replacement.
    received.set(row,{session:current()?.session,receipt:{values,order,baseline}})
  }
  function readCustomization(id){
    const s=guard(),row=objects.get(id),place=places.get(row),entry=received.get(row)
    if(!entry||!place?.visible||id===actor||!s.session||s.session!==entry.session)return null
    try{owned(id,s.inventory)}catch{return null}
    return structuredClone({actor,id,lifetime:place.lifetime,parent:row.parent,...entry.receipt})
  }
  function changed(id,order){
    if(!onObservation||!assets)return
    const before=published.get(id)??null
    if(!before&&!received.has(objects.get(id)))return
    const after=readCustomization(id)
    if(before?.order===after?.order&&before?.lifetime===after?.lifetime&&before?.parent===after?.parent)return
    if(after)published.set(id,after)
    else published.delete(id)
    onObservation(structuredClone({kind:'itemCustomization',actor,id,order,before,after}))
  }
  return {record,changed,readCustomization}
}
