// AuctionQueryHeadersMessage, ALS_Market. No sale, bid or purchase operation.
const need=b=>{if(!b)throw Error('Invalid vendor inventory query or reply')}
const u=(n,width=4)=>{const b=Buffer.alloc(width);b.writeUIntLE(n,0,width);return b}
const wide=s=>Buffer.concat([u(s.length),Buffer.from(s,'utf16le')])
const types=Object.freeze({selling:7,stockroom:8,offers:6,myOffers:9})
const modes=['all','any','notAll','notAny']
const comparisons=['int','float','equal','notEqual','contains','notContains']
function encode(c){
  const {attributeCrc,required,comparison,min,max,value}=c
  const kind=comparisons.indexOf(comparison)
  need(kind>=0&&typeof required==='boolean'&&Number.isInteger(attributeCrc)&&
    attributeCrc>=0&&attributeCrc<=0xffffffff)
  const keys=['attributeCrc','required','comparison',...(kind<2?['min','max']:['value'])]
  need(Object.keys(c).length===keys.length&&keys.every(k=>Object.hasOwn(c,k)))
  const head=Buffer.concat([u(attributeCrc),Buffer.of(+required,kind)])
  if(kind>=2){
    need(typeof value==='string'&&/^[ -~]{1,128}$/.test(value))
    return Buffer.concat([head,u(value.length,2),Buffer.from(value)])
  }
  need(Number.isFinite(min)&&Number.isFinite(max)&&min<=max)
  const range=Buffer.alloc(kind?16:8)
  if(kind){
    range.writeDoubleLE(min)
    range.writeDoubleLE(max,8)
  }else{
    need(Number.isInteger(min)&&Number.isInteger(max)&&min>=-2147483648&&max<=2147483647)
    range.writeInt32LE(min)
    range.writeInt32LE(max,4)
  }
  return Buffer.concat([head,range])
}
export function vendorQuery(client,vendor,requestId,options){
  const f={list:'selling',category:0,exact:false,template:0,all:'',any:'',min:0,max:0,
    includesFee:false,offset:0,conditions:[],match:'all'}
  need(options&&Object.keys(options).every(k=>Object.hasOwn(f,k)))
  Object.assign(f,options)
  need(Object.hasOwn(types,f.list)&&typeof f.list==='string')
  for(const k of ['all','any'])need(typeof f[k]==='string'&&f[k].length<=128&&
    f[k].isWellFormed()&&!/[\x00-\x1f]/.test(f[k]))
  for(const k of ['min','max','category','template','offset'])
    need(Number.isInteger(f[k])&&f[k]>=0&&f[k]<=(k==='template'?0xffffffff:0x7fffffff))
  need((!f.template||f.category!==0)&&f.offset<=65535&&(!f.max||f.min<=f.max)&&typeof f.includesFee==='boolean'&&typeof f.exact==='boolean')
  need(Array.isArray(f.conditions)&&f.conditions.length<=255&&modes.includes(f.match)&&
    (f.conditions.length?f.list==='selling':f.match==='all'))
  f.conditions=Object.freeze(Array.from(f.conditions,c=>Object.freeze({...c})))
  const conditions=f.conditions.map(encode)
  const id=Buffer.alloc(8),type=types[f.list]
  id.writeBigInt64LE(BigInt(vendor))
  const packet=Buffer.concat([u(17,2),u(client.opcode('AuctionQueryHeadersMessage')),
    u(3),u(requestId),u(type),u(f.category),Buffer.of(+f.exact),u(f.template),
    wide(f.all),wide(f.any),u(f.min),u(f.max),Buffer.of(+f.includesFee),
    u(conditions.length),...conditions,Buffer.of(modes.indexOf(f.match)),id,Buffer.of(0),u(f.offset,2)])
  function response(data){
    if(!data||data.length<10||data.readUInt32LE(2)!==client.opcode('AuctionQueryHeadersResponseMessage')||
      data.readUInt32LE(6)!==requestId)return
    const r=new client.Reader(data)
    need(r.u16()===8)
    r.take(8)
    need(r.int()===type)
    const strings=r.array(()=>r.text()),names=r.array(()=>r.wide())
    function lookup(table,key){need(key<table.length);return table[key]}
    const rows=r.array(()=>({
      id:r.id(),name:lookup(names,r.byte()),highBid:r.int(),timer:r.int(),buyNow:r.int(),
      location:lookup(strings,r.u16()),owner:r.id(),ownerName:lookup(strings,r.u16()),
      bidder:r.id(),bidderName:lookup(strings,r.u16()),maxProxy:r.int(),myBid:r.int(),
      itemType:r.int(),resourceClass:r.u32(),flags:r.int(),entranceCharge:r.int()
    }))
    const offset=r.u16(),more=r.byte()
    need(offset===f.offset&&more<=1&&r.pos===data.length)
    return {vendor,requestId,filters:f,rows,offset,more:Boolean(more)}
  }
  return {packet,response,filters:Object.freeze(f)}
}

// A zero cache version requests the full server-visible vectors. There is
// no request ID on this message. Only one map reader may own this stream.
export function mapQuery(client,scene){
  const planet=/^(?:terrain\/)?([a-z0-9_]{1,64})(?:\.trn)?$/.exec(scene)?.[1]
  need(planet)
  const packet=Buffer.concat([u(5,2),u(client.opcode('GetMapLocationsMessage')),
    u(planet.length,2),Buffer.from(planet),Buffer.alloc(12)])
  function response(data){
    if(!data||data.length<6||data.readUInt32LE(2)!==client.opcode('GetMapLocationsResponseMessage'))return
    const r=new client.Reader(data)
    need(r.u16()===8)
    r.take(4)
    if(r.text()!==planet)return
    const result={planet}
    const keys=['static','dynamic','persist']
    for(const key of keys){
      const length=r.u32()
      need(length<=Math.floor((data.length-r.pos-12)/23))
      result[key]=Array.from({length},()=>{
        const id=r.id(),name=r.wide(),x=r.float(),z=r.float()
        return {id,name,x,z,category:r.byte(),subcategory:r.byte(),flags:r.byte()}
      })
    }
    result.versions=Object.fromEntries(keys.map(key=>[key,r.int()]))
    need(r.pos===data.length)
    return result
  }
  return {packet,response,planet}
}

// Pass the matching SharedObjectTemplate.h and advanced_search_attribute.tab
// as decoded text. Categories are enum values. Only attribute names use CRC.
export function vendorAttributes({opcode},header,table){
  const ids=new Map(),groups=new Map()
  let value,group
  for(const line of header.split(/\r?\n/)){
    if(!/^\s*GOT_/.test(line))continue
    const m=/^\s*GOT_(\w+)\s*(?:=\s*(0x[0-9a-f]+|\d+))?\s*,/i.exec(line)
    need(m)
    value=m[2]?Number(m[2]):value+1
    need(Number.isInteger(value)&&!ids.has(m[1]))
    ids.set(m[1],value)
  }
  need(ids.get('none')===0)
  const [fields,,...rows]=table.replace(/^\uFEFF/,'').split(/\r?\n/)
  need(fields.startsWith('Game Object Type\tSearch Attribute Name\tSearch Attribute Data Type\t'))
  for(const row of rows){
    if(!row.trim())continue
    const [name,raw='',type]=row.split('\t')
    if(name){
      const category=ids.get(name)
      need(category>0)
      if(!groups.has(category))groups.set(category,{category,name,own:[],exclude:new Set()})
      group=groups.get(category)
    }
    need(group)
    if(!raw)continue
    if(raw==='no child inherit'){group.stop=true;continue}
    if(raw.startsWith('exclude ')){group.exclude.add(raw.slice(8));continue}
    const [key,...aliases]=raw.trim().split(/\s+/)
    need(['int','float','string','enum'].includes(type)&&/^[!-~]+$/.test(key))
    group.own.push({key,type,aliases,attributeCrc:opcode(key)})
  }
  need(groups.size>0)
  return [...groups.values()].map(({name,category,own,exclude})=>{
    const parent=(category&255)?groups.get(category&0xffffff00):null
    const attributes=own.concat(parent&&!parent.stop?parent.own.filter(x=>!exclude.has(x.key)):[])
    need(new Set(attributes.map(x=>x.attributeCrc)).size===attributes.length)
    return {name,category,attributes:structuredClone(attributes)}
  })
}
