// Private, passive projection only. Studio authenticates the entire scoped window,
// including every logical LoadGroundMissileLauncher transport dispatch in order.
// No connection log, UI result or deferred queue entry constitutes dispatch.
import {isDeepStrictEqual as same} from 'node:util'
const validId=x=>typeof x==='string'&&/^[1-9]\d{0,18}$/.test(x)&&BigInt(x)>1n&&BigInt(x)<2n**63n
const ordinal=x=>Number.isSafeInteger(x)&&x>=0
const tag=x=>typeof x==='string'&&x.length>0&&x.length<=256
const fields=['attempt','owner','session','gesture','build','generation']

export function send1714(record,authenticate){
  const issues=[], sends=[]
  const out={complete:false,rows:[],issues,sends,count:null,join:null}
  const note=(field,expected,actual)=>issues.push({field,expected,actual:actual??null})
  let r
  try { r=authenticate(record) } catch { /* unknown */ }
  const s=r?.binding, pairs=r?.pairs915
  if(!fields.every(k=>tag(s?.[k]))||!validId(s.owner)||!validId(s.bag)||
     !['ownerLife','inventoryLife','window'].every(k=>tag(s[k]))||
     !['ordinary','foreground','exclusive','continuous'].every(k=>s[k]===true)||
     !tag(s.setup)||!/^[a-f0-9]{64}$/.test(s.setup)||!Array.isArray(pairs)||
     pairs.length!==2||![0,1].every(i=>{
       const p=pairs[i]
       return Array.isArray(p)&&p.length===4&&validId(p[0])&&validId(p[1])&&
         ['zero','absent'].includes(p[2])&&Array.isArray(p[3])&&p[3].length===5&&
         Number.isSafeInteger(p[3][0])&&p[3][0]>0&&p[3][1]===[0,4][i]&&
         [2,3,4].every(k=>Number.isFinite(p[3][k]))&&p[3][2]>=0&&p[3][3]>=p[3][2]
     })||new Set([s.owner,s.bag,...pairs.flatMap(p=>p.slice(0,2))]).size!==6||
     ![1,2].includes(s.index)){
    note('setup','authenticated original owner and distinct pairs915 selection',null)
    return out
  }
  const [launcher,pack]=pairs[s.index-1]
  const scope=Object.fromEntries(fields.map(k=>[k,s[k]]))
  out.binding=s
  out.selection={...scope,launcher,pack,index:s.index}
  const rows=r.rows
  if(!Array.isArray(rows)){note('rows','ordered original observations');return out}
  let last=-1,logical=-1,releaseOrdinal=null,complete=true
  function gap(k,want,got){complete=false;note(k,want,got)}
  if(r.complete!==true||r.current!==true)gap('coverage','complete current drag through settlement')
  const kinds=rows.map(x=>x?.kind)
  if(kinds[0]!=='begin'||kinds.at(-1)!=='settled'||kinds.filter(k=>k==='release').length!==1)
    gap('window','begin, one release, settlement',kinds)
  for(const [i,row] of rows.entries()){
    const key='rows.'+i+'.'
    if(!same(row?.binding,s)){gap(key+'scope','original scope');continue}
    if(!ordinal(row.ordinal)||row.ordinal<=last)gap(key+'ordinal','strictly increasing',row.ordinal)
    else last=row.ordinal
    if(row.kind==='begin'&&i===0||row.kind==='settled'&&i===rows.length-1)continue
    if(row.kind==='release'){
      releaseOrdinal=row.ordinal
      if(row.dest!==launcher||row.source!==pack)note(key+'drop',[launcher,pack],[row.dest,row.source])
      continue
    }
    if(row.kind!=='send'){gap(key+'kind','logical send',row.kind);continue}
    const b=row.packet
    const send={sendOrdinal:row.ordinal,outboundOrdinal:row.outboundOrdinal,reliable:row.reliable,
      transport:row.transport,launcher:null,pack:null}
    sends.push(send)
    if(!ordinal(row.outboundOrdinal)||row.outboundOrdinal<=logical)
      gap(key+'outboundOrdinal','distinct increasing logical sends',row.outboundOrdinal)
    else logical=row.outboundOrdinal
    if(releaseOrdinal===null)note(key+'order','after release','before release')
    if(!['tcpClient.send','udpConnection.Send'].includes(row.transport)||row.dispatched!==true)
      gap(key+'dispatch','actual connection transport dispatch',row.transport)
    if(row.reliable!==true)note(key+'reliable',true,row.reliable)
    if(!Buffer.isBuffer(b)||b.length<6||b.readUInt32LE(2)!==0x738a17b5){
      gap(key+'command','original LoadGroundMissileLauncher archive',b?.length)
      continue
    }
    if(b.length!==22||b.readUInt16LE()!==2){
      note(key+'archive',[22,2],[b.length,b.readUInt16LE()])
      continue
    }
    send.launcher=b.readBigInt64LE(6).toString()
    send.pack=b.readBigInt64LE(14).toString()
    if(send.launcher!==launcher||send.pack!==pack)
      note(key+'pair',[launcher,pack],[send.launcher,send.pack])
  }
  out.start=rows[0]?.ordinal
  out.end=rows.at(-1)?.ordinal
  out.settled=kinds.at(-1)==='settled'
  if(complete){
    out.count=sends.length
    if(out.count!==1)note('count',1,out.count)
    if(!issues.length){
      out.complete=true
      out.join={...out.selection,releaseOrdinal,...sends[0]}
      Object.assign(out,out.join)
      out.rows=[{source:'logical-outbound',name:'LoadGroundMissileLauncher',reliable:true,
        ids:[out.launcher,out.pack],release:releaseOrdinal,ordinal:out.sendOrdinal,
        outboundOrdinal:out.outboundOrdinal}]
    }
  }
  return out
}
