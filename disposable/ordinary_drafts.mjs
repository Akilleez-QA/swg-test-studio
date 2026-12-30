import {createHash} from 'node:crypto'
const need=ok=>{if(!ok)throw Error('Unavailable mounted draft')}
function chunks(buffer){
  const rows=[]
  for(let pos=0;pos<buffer.length;){
    const key=buffer.toString('latin1',pos,pos+4),end=pos+8+buffer.readUInt32BE(pos+4)
    need(end<=buffer.length&&rows.length<32768)
    rows.push({key,bytes:buffer.subarray(pos+8,end)})
    pos=end
  }
  return rows
}
function form(row,name){
  need(row.key==='FORM'&&row.bytes.toString('latin1',0,4)===name)
  return chunks(row.bytes.subarray(4))
}
function field(row,name){
  const prefix=Buffer.from(name+'\0')
  need(row.key==='XXXX'&&row.bytes.subarray(0,prefix.length).equals(prefix))
  return row.bytes.subarray(prefix.length)
}
function ref(bytes){
  if(bytes.length===1&&bytes[0]===0)return null
  const i=bytes.indexOf(0,2)
  need(bytes[0]===1&&bytes[1]===1&&i>=2&&bytes[i+1]===1&&bytes.indexOf(0,i+2)===bytes.length-1)
  return {table:bytes.toString('utf8',2,i),key:bytes.toString('utf8',i+2,bytes.length-1)}
}
function attribute(row){
  const data=form(row,'DSSA')
  need(data.length===4&&data[0].key==='PCNT'&&data[0].bytes.readInt32LE()===3)
  const name=ref(field(data[1],'name')),experiment=ref(field(data[2],'experiment'))
  const b=field(data[3],'value')
  need([0,32].includes(b[1])&&(b[0]===1&&b.length===6||b[0]===3&&b.length===10))
  return {name,experiment,min:b.readInt32LE(2),max:b.readInt32LE(b.length-4)}
}
export function mountedDraft(assets,sharedCRC){
  const sources=[]
  function read(path){
    need(typeof path==='string'&&/^object\/draft_schematic\/[a-z0-9_./-]+\.iff$/.test(path)&&
      !path.includes('..')&&sources.length<16&&!sources.some(x=>x.path===path))
    const measured=assets.measuredFile?.(path)
    const bytes=assets.measuredFile?measured?.bytes:assets.file(path)
    need(Buffer.isBuffer(bytes))
    sources.push({path,source:measured?.source??null,sha256:createHash('sha256').update(bytes).digest('hex')})
    const root=chunks(bytes)
    need(root.length===1)
    const forms=form(root[0],'SDSC')
    let base
    if(forms[0].bytes.toString('latin1',0,4)==='DERV'){
      const [file]=form(forms.shift(),'DERV')
      need(file.key==='XXXX'&&file.bytes.indexOf(0)===file.bytes.length-1)
      base=file.bytes.toString('utf8',0,file.bytes.length-1)
    }
    const rows=form(forms[0],'0003')
    need(rows[0].key==='PCNT'&&rows[0].bytes.readInt32LE()===3)
    const slots=field(rows[1],'slots').readInt32LE(1)
    need(slots>=0)
    let at=2+2*slots,b=field(rows[at++],'attributes')
    const n=b.readInt32LE(1)
    need(b[0]<=1&&n>=0&&at+n*2+1===rows.length)
    const result=b[0]&&base?read(base):[]
    b=b.subarray(5)
    for(let i=0;i<n;i++){
      need(b.length===5&&b[0]===1&&b.readUInt32LE(1)===0x44535341)
      result.push(attribute(rows[at++]))
      need(rows[at].key==='XXXX')
      b=rows[at++].bytes
    }
    need(!b.length)
    field(rows[at],'craftedSharedTemplate')
    return result
  }
  try{
    need(Number.isInteger(sharedCRC)&&sharedCRC>=0&&sharedCRC<=0xffffffff)
    const rows=read(assets.template(sharedCRC))
    return {sharedCRC,sources,rows:rows.map((row,index)=>({index,...row}))}
  }catch{return null}
}
