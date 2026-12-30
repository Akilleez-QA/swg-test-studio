// AuctionQueryHeadersMessage, ALS_Market. No sale, bid or purchase operation.
const need=b=>{if(!b)throw Error('Invalid vendor inventory query or reply')}
const u=(n,width=4)=>{const b=Buffer.alloc(width);b.writeUIntLE(n,0,width);return b}
const wide=s=>Buffer.concat([u(s.length),Buffer.from(s,'utf16le')])
const types=Object.freeze({selling:7,stockroom:8,offers:6,myOffers:9})
export function vendorQuery(client,vendor,requestId,options){
  const f={list:'selling',category:0,exact:false,template:0,all:'',any:'',min:0,max:0,
    includesFee:false,offset:0}
  need(options&&Object.keys(options).every(k=>Object.hasOwn(f,k)))
  Object.assign(f,options)
  need(Object.hasOwn(types,f.list)&&typeof f.list==='string')
  for(const k of ['all','any'])need(typeof f[k]==='string'&&f[k].length<=128&&
    f[k].isWellFormed()&&!/[\x00-\x1f]/.test(f[k]))
  for(const k of ['min','max','category','template','offset'])
    need(Number.isInteger(f[k])&&f[k]>=0&&f[k]<=(k==='template'?0xffffffff:0x7fffffff))
  need((!f.template||f.category!==0)&&f.offset<=65535&&(!f.max||f.min<=f.max)&&typeof f.includesFee==='boolean'&&typeof f.exact==='boolean')
  const id=Buffer.alloc(8),type=types[f.list]
  id.writeBigInt64LE(BigInt(vendor))
  const packet=Buffer.concat([u(17,2),u(client.opcode('AuctionQueryHeadersMessage')),
    u(3),u(requestId),u(type),u(f.category),Buffer.of(+f.exact),u(f.template),
    wide(f.all),wide(f.any),u(f.min),u(f.max),Buffer.of(+f.includesFee),
    u(0),Buffer.of(0),id,Buffer.of(0),u(f.offset,2)])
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
