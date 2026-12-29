// Passive W9 empire1661 receipt extension. Studio authenticates the purchase
// and original placement callback, token retirement and World association.
// Private evidence only. No request, control, asset fallback or render verdict.
import {isDeepStrictEqual as same} from 'node:util'
import {createHash} from 'node:crypto'
const sha=b=>createHash('sha256').update(b).digest('hex')
const id=x=>typeof x==='string' && /^[1-9][0-9]{0,18}$/.test(x) && BigInt(x)<2n**63n
const pos=x=>Number.isSafeInteger(x) && x>0
const pin=x=>typeof x==='string' && /^[a-f0-9]{64}$/.test(x) && !/^0+$/.test(x)
const dir='object/tangible/storyteller/prop/'
const selected=new Map([
 ['st_pr_eqp_poster_rebel_defaced',['pr_eqp_rebel_resistance_poster_defaced','frn_all_gcw_kiosk_reb_deface_poster']],
 ['st_pr_eqp_kiosk_imperial',['pr_eqp_imperial_kiosk','frn_all_gcw_kiosk_imp','f84479f16f70442997d3b454a109e30bc0e07f4ae6bc2c92cb5111533efe9373']],
 ['st_pr_eqp_kiosk_rebel',['pr_eqp_rebel_kiosk','frn_all_gcw_kiosk_reb']],
 ['st_pr_eqp_emperor_statue',['pr_emperor_statue','palpatine_statue','5fe59075220d69f1f2719a35d9ecd6acaf992793e69e4e80eef2abb5101a8605']],
 ['st_pr_eqp_yoda_fountain',['pr_yoda_fountain','mun_yoda_fountain','4ce3e8d0f353f45d838270b0ae03b02107e7ffd2ac5d9940f4b42116099e4f9f']]
])
function appearance(bytes,chunks) {
  if(!Buffer.isBuffer(bytes)||bytes.length<12||bytes.readUInt32BE(4)!==bytes.length-8||
    bytes.toString('latin1',0,4)!=='FORM'||bytes.toString('latin1',8,12)!=='STOT')return null
  const fields=[]
  chunks(bytes,(tag,data,parent)=>{
    if(tag!=='XXXX'||data.toString('latin1',0,data.indexOf(0))!=='appearanceFilename')return
    const p=data.indexOf(0)+1
    fields.push(/^STOT\/SHOT\/[0-9]{4}$/.test(parent.join('/'))&&data[p]===1&&data.at(-1)===0?
      data.toString('latin1',p+1,data.length-1):null)
  })
  return fields.length===1 && /^appearance\/[a-z0-9_/]+\.(apt|lod|msh|sat)$/.test(fields[0])?fields[0]:null
}

export function placement1664(purchase,{authenticate,observe,chunks,opcode}) {
  const ledger={rows:[],pending:[...selected.keys()],first:null}
  const evidence=()=>structuredClone(ledger)
  const seen=new Set(),proofs=new Set()
  let job,sales,last
  function issue(field,expected,actual=null) {
    ledger.first??={field,expected,actual:actual??null}
  }
  try {
    const w=structuredClone(authenticate(purchase))
    job=w.binding
    const p=w.shop
    if(!pos(w.ordinal)||job.ordinary!==true||!id(job.actor)||!id(job.bag)||
       p.issue!==null||p.debit!==4620||p.confirmed.length!==10)throw Error()
    last=w.ordinal
    sales=new Map()
    for(const x of p.confirmed) {
      if(!id(x.id)||[job.actor,job.bag,job.vendor].includes(x.id)||!pos(x.life)||
        seen.has(x.id)||sales.has(x.key)||!pin(x.proof)||proofs.has(x.proof))throw Error()
      sales.set(x.key,x);seen.add(x.id);proofs.add(x.proof)
    }
    if(ledger.pending.some(k=>!sales.has(k)))throw Error()
    ledger.binding=job
  } catch {issue('purchase','authenticated complete W9 sale')}
  const stop=Symbol()
  function need(ok,...args){if(!ok){issue(...args);throw stop}}
  function accept(record) {
    if(ledger.first||!ledger.pending.length)throw Error('1664-closed')
    let stage='placement'
    try {
      const w=observe(record)
      need(w?.current===true && same(w.binding,job) && pos(w.ordinal) && w.ordinal>last &&
        pin(w.proof) && !proofs.has(w.proof),'continuity','same actor, attempt and ordered placement')
      const {token:t,consumption:c,prop:p,creation,index,assets}=w
      need(ledger.pending.includes(t?.key),'scope','unique selected token',t?.key)
      const sale=sales.get(t.key)
      const [base,art,digest]=selected.get(t.key)
      const row={key:t.key,original:{id:sale.id,life:sale.life,proof:sale.proof},
        token:structuredClone(t),consumption:structuredClone(c??null),prop:structuredClone(p??null),
        ordinal:w.ordinal,proof:w.proof,actionRan:typeof w.sent==='boolean'?w.sent:null,
        peer:null,model:null,rendered:null}
      ledger.rows.push(row)
      need(w.sent===true && w.sale===sale.proof && t.id===sale.id && t.life===sale.life &&
        t.parent===job.bag && t.count===1,'original-token',row.original,t)
      stage='stock-callback'
      need(w.complete===true && w.once===true && w.actor===job.actor && w.settled===true &&
        c?.id===t.id && c.life===t.life && c.key===t.key && c.units===1 &&
        c.destroyed===true && !index.get(t.id),'consumption','one confirmed original retirement',c)
      need(id(p?.id) && !seen.has(p.id) && ![job.actor,job.bag,job.vendor].includes(p.id) &&
        p.storytellerid===job.actor && p.key===t.key && p.storytellerTokenName===t.key &&
        c.result===p.id,'created-prop','unique result of same token callback',p)
      if(p.template!==dir+base+'.iff')issue('server-template',dir+base+'.iff',p.template)
      stage='peer-life'
      const x=index.get(p.id)
      need(x && x===creation?.ref && x.id===p.id && x.present===true && x.ready===true &&
        pos(x.life)&&x.life===creation.life && creation.event?.type==='object' &&
        creation.event.present===true && creation.event.id===p.id,'peer-life','current original created prop',x?.life)
      row.peer={id:x.id,life:x.life,template:x.template,wire:creation.event.template}
      const path=x.template
      need(typeof path==='string' && /^object\/tangible\/storyteller\/prop\/shared_[a-z0-9_]+\.iff$/.test(path),
        'peer-template',dir+'shared_'+base+'.iff',path)
      if(path!==dir+'shared_'+base+'.iff')issue('peer-template',dir+'shared_'+base+'.iff',path)
      stage='effective-lookup'
      const crc=opcode(path)
      need([path,crc].includes(row.peer.wire)&&assets?.template(crc)===path,'lookup',path,assets?.template(crc))
      const bytes=assets.file(path)
      need(Buffer.isBuffer(bytes),'effective-template',path)
      const model=row.model={crc,templateSha:sha(bytes),appearance:null,assetSha:null,
        source:['loose','archive'].includes(w.source)?w.source:null}
      model.appearance=appearance(bytes,chunks)
      if(digest && digest!==model.templateSha)issue('published-template',digest,model.templateSha)
      need(model.appearance==='appearance/'+art+'.apt','appearance','appearance/'+art+'.apt',model.appearance)
      const file=assets.file(model.appearance)
      need(Buffer.isBuffer(file)&&file.length,'appearance-asset',model.appearance)
      model.assetSha=sha(file)
      if(digest && model.source!=='loose')issue('effective-source','loose',model.source)
      if(!ledger.first){
        seen.add(p.id);proofs.add(w.proof);last=w.ordinal
        ledger.pending.splice(ledger.pending.indexOf(t.key),1)
      }
    }catch(e){if(e!==stop)issue(stage,'authenticated same-callback evidence')}
    return evidence()
  }
  return Object.freeze({accept,evidence})
}
