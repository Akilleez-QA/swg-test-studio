import {createHash} from 'node:crypto'
const need=ok=>{if(!ok)throw Error('Unavailable mounted draft')}
export function chunks(buffer){
  const rows=[]
  for(let pos=0;pos<buffer.length;){
    const key=buffer.toString('latin1',pos,pos+4),end=pos+8+buffer.readUInt32BE(pos+4)
    need(end<=buffer.length&&rows.length<32768)
    rows.push({key,bytes:buffer.subarray(pos+8,end)})
    pos=end
  }
  return rows
}
export function form(row,name){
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
function slot(row){
  const data=form(row,'SISS')
  need(data.length===3&&data[0].key==='PCNT'&&data[0].bytes.readInt32LE()===2)
  const name=ref(field(data[1],'name')),b=field(data[2],'hardpoint')
  if(b.length===1&&b[0]===0)return {name,hardpoint:null}
  need(b[0]===1&&b.indexOf(0,1)===b.length-1)
  return {name,hardpoint:b.toString('utf8',1,b.length-1)}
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
    const header=field(rows[1],'slots'),slots=header.readInt32LE(1)
    need(header[0]<=1&&slots>=0&&slots*2<rows.length)
    let at=2,marker=header.subarray(5)
    const own=[]
    for(let i=0;i<slots;i++){
      need(marker.length===5&&marker[0]===1&&marker.readUInt32LE(1)===0x53495353)
      own.push(slot(rows[at++]))
      need(rows[at].key==='XXXX')
      marker=rows[at++].bytes
    }
    need(!marker.length)
    let b=field(rows[at++],'attributes')
    const n=b.readInt32LE(1)
    need(b[0]<=1&&n>=0&&at+n*2+1===rows.length)
    const prior=(b[0]||header[0])&&base?read(base):{rows:[],slots:[]}
    const result=b[0]?prior.rows:[]
    b=b.subarray(5)
    for(let i=0;i<n;i++){
      need(b.length===5&&b[0]===1&&b.readUInt32LE(1)===0x44535341)
      result.push(attribute(rows[at++]))
      need(rows[at].key==='XXXX')
      b=rows[at++].bytes
    }
    need(!b.length)
    field(rows[at],'craftedSharedTemplate')
    return {rows:result,slots:header[0]?prior.slots.concat(own):own}
  }
  try{
    need(Number.isInteger(sharedCRC)&&sharedCRC>=0&&sharedCRC<=0xffffffff)
    const {rows,slots}=read(assets.template(sharedCRC))
    return {sharedCRC,sources,slots:slots.map((row,index)=>({index,...row})),rows:rows.map((row,index)=>({index,...row}))}
  }catch{return null}
}

// The stock query response echoes both CRCs but has no queue sequence.
export function draftQuery({actor,client,guard,sequence,send,complete,commandPacket,preview,order}){
  return function requestDraftSlots(serverCRC,sharedCRC){
    const session=guard().session
    const draft=preview(serverCRC,sharedCRC)
    need(session&&draft)
    const current=()=>need(guard().session===session&&
      JSON.stringify(preview(serverCRC,sharedCRC))===JSON.stringify(draft))
    const n=sequence(),params=serverCRC+' '+sharedCRC
    const command=commandPacket(actor,n,'0',params,'requestdraftslots',client.opcode)
    const request={kind:'requestDraftSlots',actor,sequence:n,serverCRC,sharedCRC}
    let queue,response
    return send(request,command,(_e,_changes,_notice,packet)=>{
      if(!packet||packet.length<30||packet.readUInt32LE(2)!==client.opcode('ObjControllerMessage')||
        String(packet.readBigInt64LE(14))!==actor)return
      const code=packet.readUInt32LE(10)
      if(code===279?packet.readUInt32LE(26)!==n:code!==447)return
      need(packet.readUInt16LE()===5&&packet.readUInt32LE(6)===11&&packet.readFloatLE(22)===0)
      const r=new client.Reader(packet)
      r.take(26)
      if(code===279){
        need(!queue&&r.u32()===n)
        queue={wait:r.float(),result:r.int(),detail:r.int(),order:order()}
      }else{
        if(r.u32()!==serverCRC||r.u32()!==sharedCRC)return
        need(!response)
        const ref=()=>({table:r.text(),index:r.u32(),key:r.text()})
        const flag=()=>{const b=r.byte();need(b<2);return !!b}
        const list=read=>{
          const n=r.int()
          need(n>=0&&n<=4096)
          return Array.from({length:n},(_,index)=>read(index))
        }
        const complexity=r.int(),volume=r.int(),canManufacture=flag()
        const slots=list(index=>{
          const name=ref(),optional=flag()
          const options=list(index=>({index,name:ref(),ingredient:r.wide(),type:r.byte(),amountNeeded:r.int()}))
          const hardpoint=options.some(o=>o.type===1||o.type===2)?r.text():null
          return {index,name,optional,options,hardpoint}
        })
        response={complexity,volume,canManufacture,slots,order:order()}
      }
      need(r.pos===packet.length)
      current()
      if(queue&&(queue.result||response))complete({...request,queue,response:queue.result?null:response})
    },current)
  }
}
