// Extra PLAY views. Each depends on a complete baseline of its own.
const need=ok=>{if(!ok)throw Error('Incomplete player view')}
function bits(r){
  const bytes=r.u32(),size=r.u32()
  need(bytes===Math.ceil(size/8))
  return {size,data:Buffer.from(r.take(bytes))}
}
function series(r,delta,prior){
  const count=r.u32(),revision=r.u32()
  const advance=delta?(revision-prior.revision)>>>0:count
  need(advance<=count&&count<=r.packet.length-r.pos)
  return {count,revision,skip:count-advance}
}
export function vector(r,delta,prior,read=()=>r.text()){
  const {count,revision,skip}=series(r,delta,prior)
  const rows=prior?.rows.slice()??[]
  for(let i=0;i<count;i++){
    if(!delta){rows.push(read());continue}
    const op=r.byte(),at=op===4?0:r.u16()
    need(op<=4)
    if(op===3){
      // SETALL counts its embedded values as commands without opcodes.
      need(i+at<count&&(i>=skip||i+at<skip))
      const all=Array.from({length:at},read)
      if(i>=skip)rows.splice(0,rows.length,...all)
      i+=at
    }else{
      const value=op===1||op===2?read():null
      if(i<skip)continue
      if(op===4)rows.length=0
      else{
        need(at<rows.length||op===1&&at===rows.length)
        if(op===0)rows.splice(at,1)
        else if(op===1)rows.splice(at,0,value)
        else rows[at]=value
      }
    }
  }
  return {rows,revision}
}
function drafts(r,delta,prior){
  const {count,revision,skip}=series(r,delta,prior),rows=new Map(prior?.rows)
  for(let i=0;i<count;i++){
    const op=r.byte(),serverCRC=r.u32(),sharedCRC=r.u32(),references=r.int()
    need(op<=(delta?2:0))
    if(i<skip)continue
    const key=serverCRC+'/'+sharedCRC
    need(rows.has(key)===(op!==0))
    if(op===1)rows.delete(key)
    else rows.set(key,{serverCRC,sharedCRC,references})
  }
  return {rows,revision}
}
function owner(r,f,d,s){
  if(f===3)s.drafts=drafts(r,d,s.drafts)
  else if(f===2||f===4||f===26||f===27)r.take(8)
  else if(f===7||f===8){
    // Skip private lists without retaining names.
    const n=r.u32()
    r.u32()
    for(let i=0;i<n;i++){
      if(!d){r.text();continue}
      const op=r.byte(),at=op===4?0:r.u16()
      need(op<=4)
      if(op===3){need(i+at<n);for(let j=0;j<at;j++)r.text();i+=at}
      if(op===1||op===2)r.text()
    }
  }else if(f===16||f===17){
    const n=r.u32()
    r.u32()
    for(let i=0;i<n;i++){
      if(f===16){need(r.byte()<=2);r.take(36);r.wide();r.take(10)}
      else if(!d||r.byte()!==2)r.id()
    }
  }else if(f===20)s.petId=r.id()
  else if(f===21||f===22)s[f]=vector(r,d,s[f])
  else if(f===23||f===24)bits(r)
  else if(f===25)r.byte()
  else r.int()
}
function shared(r,f,s){
  if(f===0)r.float()
  else if(f===1){r.text();r.u32();r.text()}
  else if(f===2)r.take(2*r.u32())
  else if(f===5||f===6)r.take(4*r.u32())
  else if(f===7)s.skillTitle=r.text()
  else if(f===11)s.templateValue=r.text()
  else if(f===9)s.playedTime=r.u32()
  else if(f===12)s.points=r.int()
  else if(f===13)s.kills=r.int()
  else if(f===14)s.lifetimePoints=r.take(8).readBigInt64LE().toString()
  else if(f===15)s.lifetimeKills=r.int()
  else if(f===16||f===17)s[f]=bits(r)
  else if(f===18){const flag=r.byte();need(flag<=1);s.showBackpack=flag===1}
  else if(f===19)need(r.byte()<=1)
  else r.int()
}
function ranks(r,f,s){
  if(f===1){r.text();r.u32();r.text()}
  else if(f===2||f===9)r.byte()
  else if(f===3)s.rank=r.int()
  else if(f===4)s.progress=r.float()
  else if(f===5)s.maxImperial=r.int()
  else if(f===6)s.maxRebel=r.int()
  else if(f===7)s.actualCalcTime=r.int()
  else if(f===8||f===13||f===16)r.text()
  else if(f===10||f===11){r.text();r.take(2)}
  else if(f===12)r.id()
  else r.int()
}
export function updatePlayer(p,packet,Reader,delta,order){
  const v=packet[18],total=({3:20,6:17,9:29})[v]
  if(!total)return
  try{
    need(packet.readUInt16LE()===5&&packet.toString('latin1',14,18)==='YALP'&&
      packet.readUInt32LE(19)===packet.length-23&&(delta?!!p[v]:p[v]===undefined))
    const r=new Reader(packet.subarray(23)),s={...p[v]},seen=new Set(),n=r.u16()
    need(delta?n>0&&n<=total:n===total)
    for(let i=0;i<n;i++){
      const f=delta?r.u16():i
      need(f<total&&!seen.has(f))
      seen.add(f)
      if(v===9)owner(r,f,delta,s)
      else if(v===6)ranks(r,f,s)
      else shared(r,f,s)
    }
    need(r.pos===r.packet.length)
    // PLAY6 scalar updates carry no server revision counter.
    if(v===6)s.observedRevision=(p[v]?.observedRevision??0)+1
    if(v===3)for(const f of [16,17])if(seen.has(f)){
      s[f].order=order
      s[f].baseline=!delta
    }
    p[v]=s
  }catch{p[v]=null}
}
export function collectionCoverage(stats,slot){
  const {slotIdIndex:index,beginSlotId:a,counterTypeSlot}=slot
  need(typeof counterTypeSlot==='boolean')
  const b=counterTypeSlot?slot.endSlotId:a
  need((index===0||index===1)&&Number.isInteger(a)&&a>=0&&Number.isInteger(b)&&b>=a&&b<=0x7fffffff&&b-a<32)
  const vector=stats?.[16+index],width=b-a+1
  const range={slotIdIndex:index,beginSlotId:a,endSlotId:b,counterTypeSlot}
  if(!vector)return {...range,bitLength:null,coveredBits:null,zeroFilledBits:null,
    coverage:'missing',value:null,order:null,baseline:null}
  const {data,size,order,baseline}=vector
  const coveredBits=Math.max(0,Math.min(width,size-a))
  let value=0
  for(let i=b;i>=a;i--)value=value*2+(i<size?(data[i>>>3]>>>(i&7))&1:0)
  return {...range,bitLength:size,coveredBits,zeroFilledBits:width-coveredBits,
    coverage:coveredBits===width?'full':coveredBits?'partial':'outside',value,order,baseline}
}
export function playerFacts(p,slot){
  const stats=p[3],o=p[9]
  if(slot!==undefined)return collectionCoverage(stats,slot).value
  const gcw=stats?{points:stats.points,kills:stats.kills,lifetimePoints:stats.lifetimePoints,lifetimeKills:stats.lifetimeKills}:null
  return structuredClone({gcw,showBackpack:stats?.showBackpack??null,playedTime:stats?.playedTime??null,skillTitle:stats?.skillTitle??null,rank:p[6]??null,
    drafts:o?{revision:o.drafts.revision,rows:[...o.drafts.rows.values()]}:null,
    pet:o?{id:o.petId,commands:o[21],toggled:o[22]}:null})
}
