// Pure A298 intersection. Inputs are matched local CSTB bytes and the
// verified client login.js opcode function. No filesystem or live access.
import {createHash} from 'node:crypto'
const pins={
  server:[2151506,29899,'caa263e7bab697e22a49ac185b1b1e6c693bb80129e52bc231ab337a90298bd1'],
  client:[2169785,30137,'ec758bc163fa7fe3edb9843f5fbae56bebedf42784b32acff99cd617246abb94']
}
const shared=/^object\/(?:[a-z0-9_-]+\/)+shared_[a-z0-9_-]+\.iff$/
const need=(ok,k)=>{if(!ok)throw Error('template-'+k)}
const hash=b=>createHash('sha256').update(b).digest('hex')
function readTable(side,input,opcode){
  const [size,count,digest]=pins[side]
  need(Buffer.isBuffer(input)&&input.length===size,side+'-size')
  const b=Buffer.from(input)
  need(hash(b)===digest,side+'-pin')
  let at=0
  function field(tag,n){
    need(at+8<=size&&b.toString('latin1',at,at+4)===tag&&b.readUInt32BE(at+4)===n&&at+8+n<=size,side+'-layout')
    at+=8
  }
  function form(tag){
    field('FORM',size-at-8)
    need(b.toString('latin1',at,at+4)===tag,side+'-form')
    at+=4
  }
  form('CSTB');form('0000')
  field('DATA',4);need(b.readUInt32LE(at)===count,side+'-count');at+=4
  field('CRCT',count*4);const codes=at;at+=count*4
  field('STRT',count*4);const offsets=at;at+=count*4
  field('STNG',size-at-8)
  const rows=new Map(),names=new Set()
  for(let i=0;i<count;i++){
    const id=b.readUInt32LE(codes+4*i),start=at+b.readUInt32LE(offsets+4*i)
    const end=b.indexOf(0,start)
    need(start<size&&end>start,side+'-offset')
    const name=b.toString('latin1',start,end)
    need(!rows.has(id)&&!names.has(name),side+'-ambiguous')
    need(opcode(name)===id,side+'-crc')
    rows.set(id,name);names.add(name)
  }
  return rows
}

export function resolver1627({server,client,opcode}){
  need(typeof opcode==='function','opcode')
  const a=readTable('server',server,opcode),b=readTable('client',client,opcode)
  const matches=new Map(),byName=new Map()
  for(const [crc,path] of a){
    if(!b.has(crc))continue
    need(b.get(crc)===path,'disagreement')
    if(shared.test(path)){matches.set(crc,path);byName.set(path,crc)}
  }
  need(matches.size===29848,'intersection')
  // Same canonical sorted string keys as templates292.projection.
  const canonical='{'+[...matches.keys()].map(String).sort().map(k=>
    JSON.stringify(k)+':'+JSON.stringify(matches.get(Number(k)))).join(',')+'}'
  need(hash(canonical)==='72b7a4b21849db81507623386517921795830b39968d139cf08998285f3977df','projection')
  function inspect(value){
    const literal=typeof value==='string'
    if(literal&&!shared.test(value))return {issue:'not-shared'}
    if(!literal&&(!Number.isInteger(value)||value<0||value>0xffffffff||Object.is(value,-0)))
      return {issue:'invalid-crc'}
    const id=literal?byName.get(value)??opcode(value):value
    if(!a.has(id)&&!b.has(id))return {issue:'missing-both'}
    if(!a.has(id))return {issue:'missing-server'}
    if(!b.has(id))return {issue:'missing-client'}
    if(!matches.has(id))return {issue:'not-shared'}
    if(literal&&matches.get(id)!==value)return {issue:'name-mismatch'}
    return {template:matches.get(id)}
  }
  return Object.freeze({size:matches.size,inspect,resolve:value=>inspect(value).template})
}
