// Passive, one World, one W3 progression. No command or acknowledgment.
import {createHash} from 'node:crypto'
import {drafts1638} from './drafts1638.mjs'
const hash=b=>createHash('sha256').update(b).digest('hex')
const need=(x,k)=>{if(!x)throw Error(k)}
const phases=['m915-settle','structure70','structure85','structure86']
const levels=[69,70,85,86]
const binding=['attempt','generation','actor','session','build','request_sha']
const groupHashes=new Set([
 'e97bbd953f9003bfd55a31ae1f9b5f75ad3d715c49c5bbfc5e72dfeeaf5c8f36',
 'acb5070b865fb7fc8220e6ea502a9bfd1d585df9324a858efffc4ab637879fab',
 'a840336bf5cfd0fee4e0a4354ea4a97e961b5888240210eba4324e979ea9c687'])
function resolve(group,table,opcode){
  need(groupHashes.has(hash(group)),'group-pin')
  const off=group.indexOf('ROWS')+8
  const fields=group.subarray(off+4).toString('ascii').replace(/\x00+$/,'').split('\0')
  need(fields.length===2*group.readUInt32LE(off),'group-size')
  const c=table.indexOf('CRCT')+8,s=table.indexOf('STRT')+8,p=table.indexOf('STNG')+8
  const out=[]
  for(let i=0;i<fields.length;i+=2){
    const path=fields[i+1],name=path.split('/').at(-1)
    if(!/^furniture_(tapestry_pole|(chair|table)_jedi_(dark|light)_s0[12]|chair_jedi_(dark|light)_throne)\.iff$/.test(name))continue
    const pole=name==='furniture_tapestry_pole.iff'
    need(path==='object/draft_schematic/furniture/'+name&&fields[i]==='craftFurnitureGroup'+(pole?'D':'E'),'group-row')
    const sharedPath=path.replace('/furniture_','/shared_furniture_')
    const server=opcode(path),shared=opcode(sharedPath)
    let hits=0
    for(let j=0;j<table.readUInt32BE(c-4);j+=4){
      if(table.readUInt32LE(c+j)!==shared)continue
      const a=p+table.readUInt32LE(s+j)
      need(table.toString('ascii',a,table.indexOf(0,a))===sharedPath,'shared-key')
      hits++
    }
    need(hits===1&&!out.some(x=>x.server===server||x.shared===shared),'ambiguous-key')
    out.push({path,server,shared,threshold:pole?70:86,ticket:name.includes('chair')?822:638})
  }
  need(out.length===11,'catalog')
  return out
}
export function structures1642({job,reader,clientCRC,group,authenticate,now}){
  job=structuredClone(job)
  need(job.tester==='W5'&&job.recipe==='structures822'&&binding.every(k=>typeof job[k]==='string'&&job[k])&&
    /^[a-f0-9]{64}$/.test(job.request_sha)&&Number.isSafeInteger(job.opened_ms)&&
    Number.isSafeInteger(job.expires_ms)&&job.opened_ms>0&&job.opened_ms<job.expires_ms,'job')
  const stream=drafts1638({actor:job.actor,reader,clientCRC})
  const keys=resolve(group,clientCRC,reader.opcode)
  const frames=[]
  let failure
  function checkpoint(original){
    if(failure)return {issue:failure}
    const index=frames.length,prev=frames.at(-1)
    try{
      need(index<4,'already-complete')
      const r=authenticate(original)
      need(r&&binding.every(k=>r[k]===job[k])&&r.index===index&&r.phase===phases[index],'binding')
      const prior=prev?.receipt??job.request_sha
      need(typeof r.raw==='string'&&r.raw.length<=4096&&hash([job.request_sha,prior,index,r.raw].join('|'))===r.receipt,'chain')
      const raw=JSON.parse(r.raw)
      need(raw.template==='trader_0b'&&raw.level===levels[index],'road')
      const snap=stream.read(),observed_ms=now()
      need(snap.complete&&snap.actor===job.actor,snap.issue??'peer')
      need(Number.isSafeInteger(raw.observed_ms)&&Number.isSafeInteger(observed_ms)&&
        raw.observed_ms>=job.opened_ms&&(!prev||prev.observed_ms<raw.observed_ms)&&
        raw.observed_ms<observed_ms&&observed_ms<job.expires_ms,'clock')
      const rows=keys.map(k=>{
        const matched=snap.draftMap.filter(([a,b])=>a===k.server||b===k.shared)
        const ambiguous=matched.length>1||matched.some(([a,b])=>a!==k.server||b!==k.shared)
        const actual=ambiguous?null:(matched[0]?.[2]??0)
        const expected=Number(raw.level>=k.threshold)
        return {...k,actual,expected,issue:ambiguous?'key-mismatch':actual===expected?null:'count-difference'}
      })
      const frame={...Object.fromEntries(binding.map(k=>[k,job[k]])),...snap,index,phase:r.phase,
        receipt:r.receipt,observed_ms,level:raw.level,template:raw.template,rows}
      frames.push(frame)
      return structuredClone(frame)
    }catch(e){
      failure=e.constructor===Error?e.message:'invalid-checkpoint'
      stream.stop()
      return {issue:failure,index}
    }
  }
  return {receive:stream.receive,stop:stream.stop,checkpoint,retained:()=>structuredClone(frames)}
}
