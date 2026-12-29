// Private synchronous projection from the original peer. No scene subscription,
// asset fallback, draft decoding, template selection by expected result or render.
import {createHash} from 'node:crypto'
import {isDeepStrictEqual as same} from 'node:util'
const sha=b=>createHash('sha256').update(b).digest('hex')
const id=v=>typeof v==='string' && /^[1-9][0-9]{0,18}$/.test(v) && BigInt(v)<2n**63n
const crcFile='misc/object_template_crc_string_table.iff'
const validPath=/^object\/tangible\/furniture\/(?:[a-z0-9_]+\/)+shared_[a-z0-9_]+\.iff$/
function need(ok,field) { if (!ok) throw Error('1646-'+field) }
function iff(bytes,kind) {
  return Buffer.isBuffer(bytes) && bytes.length>=12 && bytes.readUInt32BE(4)===bytes.length-8 &&
    bytes.toString('latin1',0,4)==='FORM' && bytes.toString('latin1',8,12)===kind
}

function lookup(bytes,crc,path,chunks) {
  need(iff(bytes,'CSTB'),'registry')
  const parts=new Map()
  chunks(bytes,(tag,data,parent,form)=>{
    if (form || !['CRCT','STRT','STNG','DATA'].includes(tag)) return
    need(!parts.has(tag) && parent.join('/')==='CSTB/0000','registry-layout')
    parts.set(tag,data)
  })
  const {DATA,CRCT,STRT,STNG}=Object.fromEntries(parts)
  need(DATA?.length===4 && CRCT?.length===4*DATA.readUInt32LE() &&
    STRT?.length===CRCT.length && STNG?.length>0,'registry-count')
  let hits=0
  for (let p=0;p<CRCT.length;p+=4) {
    if (CRCT.readUInt32LE(p)!==crc) continue
    const at=STRT.readUInt32LE(p),end=STNG.indexOf(0,at)
    need((at===0 || STNG[at-1]===0) && end>at && STNG.toString('latin1',at,end)===path,'registry-path')
    hits++
  }
  need(hits===1,'registry-ambiguity')
}

function appearance(bytes,chunks) {
  need(iff(bytes,'STOT'),'template-bytes')
  let value
  chunks(bytes,(tag,data,parent)=>{
    if (tag!=='XXXX' || data.toString('latin1',0,data.indexOf(0))!=='appearanceFilename') return
    const pos=data.indexOf(0)+1
    need(value===undefined && /^STOT\/SHOT\/[0-9]{4}$/.test(parent.join('/')) &&
      data[pos]===1 && data.at(-1)===0,'appearance-field')
    value=data.toString('latin1',pos+1,data.length-1)
  })
  need(typeof value==='string' && /^appearance\/(?:[a-z0-9_]+\/)*[a-z0-9_]+\.(apt|msh|lod|sat)$/.test(value),'appearance-path')
  return value
}

// verified(record) binds the authenticated crafted frame to the current World,
// its effective Assets, and the original creation event with the EntityIndex
// row reference captured just after applying that event. Never clone refs.
export function resolve1646(record,{verified,chunks,opcode}) {
  const out={resolved:null,sources:{},issue:null}
  try {
    const w=verified(record)
    need(w?.current===true,'current')
    const {job,crafted:f,index,assets,creation:c}=w
    need(job?.tester==='W5' && job.recipe==='structures822' && same(job,f?.binding) &&
      f.phase==='crafted' && f.complete===true && f.settled===true && f.realPrototype===true &&
      f.success===true && [job.actor,job.bag,f.product].every(id) &&
      new Set([job.actor,job.bag,f.product]).size===3,'binding')
    const item=index.get(f.product)
    need(item && item===c?.ref && item.id===f.product && item.life===c.life &&
      Number.isSafeInteger(item.life) && item.life>0 && item.present===true && item.ready===true &&
      item.parent===job.bag && c.event?.id===item.id && c.event.type==='object' &&
      c.event.present===true,'final-life')
    const path=item.template
    need(typeof path==='string' && validPath.test(path),'entity-template')
    const crc=opcode(path)
    const encoded=c.event.template
    need(Number.isInteger(crc) && crc>=0 && crc<=0xffffffff &&
      (encoded===crc || encoded===path) && assets.template(crc)===path,'creation-lookup')
    const bytes=assets.file(crcFile)
    lookup(bytes,crc,path,chunks)
    out.sources={registry:sha(bytes),creation:typeof encoded==='string'?'name':'crc'}
    out.resolved={product:item.id,life:item.life,crc,template:path,appearance:null}
    const template=assets.file(path)
    const model=appearance(template,chunks)
    out.sources.template=sha(template)
    out.resolved.appearance=model
    const art=assets.file(model)
    need(Buffer.isBuffer(art) && art.length>0,'appearance-asset')
    out.sources.asset=sha(art)
  } catch(e) {
    out.issue=/^1646-[a-z-]+$/.test(e?.message) ? e.message : '1646-incomplete-source'
  }
  return out
}
