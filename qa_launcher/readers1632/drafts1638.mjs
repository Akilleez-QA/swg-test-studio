// One authenticated ordinary World. Receive before filtering World events.
import {createHash} from 'node:crypto'
const need=(ok,msg)=>{if(!ok)throw Error(msg)}
const player='object/player/shared_player.iff'
const valid=x=>typeof x==='string'&&/^[1-9]\d{0,18}$/.test(x)&&BigInt(x)<2n**63n
const pairs=new Map([[713436630,0x4e690221],[598912059,0x6cf180ef],[1902694929,0x3e2bfec5]])
function verify(table,opcode){
  need(Buffer.isBuffer(table)&&createHash('sha256').update(table).digest('hex')===
    '2e1747528a01ab757264f9c85713b7cee8364830aa2e9f4bbbd25b54294dc20f','client-table')
  const c=table.indexOf('CRCT')+8,s=table.indexOf('STRT')+8,p=table.indexOf('STNG')+8
  const wanted=new Set(pairs.values())
  for(let i=0;i<table.readUInt32BE(c-4);i+=4){
    const shared=table.readUInt32LE(c+i)
    if(!wanted.has(shared))continue
    const start=p+table.readUInt32LE(s+i),path=table.toString('ascii',start,table.indexOf(0,start))
    need(opcode(path)===shared&&pairs.get(opcode(path.replace('/shared_','/')))===shared,'draft-key')
    wanted.delete(shared)
  }
  need(!wanted.size,'client-entries')
}
function sibling(r,f,delta){
  if([7,8,21,22,16,17].includes(f)){
    const n=r.u32()
    r.u32()
    need(n<=50000,'sibling-size')
    for(let i=0;i<n;i++){
      if(f===16){
        need(r.byte()<=(delta?2:0),'waypoint-op')
        r.take(8+28);r.take(2*r.u32());r.take(10)
      }else if(f===17){
        const op=delta?r.byte():1
        need(op<=2,'set-op')
        if(op!==2)r.take(8)
      }else if(!delta)r.take(r.u16())
      else{
        const op=r.byte()
        need(op<=4,'vector-op')
        if(op===4)continue
        const index=r.u16()
        if(op===3){
          i+=index
          need(i<n,'vector-size')
          for(let k=0;k<index;k++)r.take(r.u16())
        }else if(op)r.take(r.u16())
      }
    }
  }else if(f===23||f===24){
    const bytes=r.u32(),bits=r.u32()
    need(bytes===Math.ceil(bits/8),'bit-length')
    r.take(bytes)
  }else r.take([2,4,20,26,27].includes(f)?8:f===25?1:4)
}
function readMap(r,previous,delta){
  const n=r.u32(),revision=r.u32()
  need(n<=50000,'map-size')
  need(delta?!!previous:!previous,delta?'missing-baseline':'second-baseline')
  const rows=new Map(previous?.rows),overlap=new Map()
  const advance=delta?revision-previous.revision:n
  need(advance>=0&&advance<=n,'map-sequence')
  for(let i=0;i<n;i++){
    const op=r.byte(),server=r.u32(),shared=r.u32(),quantity=r.int()
    need(op<=(delta?2:0)&&quantity>0,'map-row')
    if(pairs.has(server)||[...pairs.values()].includes(shared))
      need(pairs.get(server)===shared,'map-pair')
    const key=server+':'+shared,old=rows.get(key)
    if(i<n-advance){
      overlap.set(key,op===1?null:quantity)
      continue
    }
    need(op===0?!old:!!old,'map-membership')
    if(op===1){
      need(old[2]===quantity,'erase-count')
      rows.delete(key)
    }else rows.set(key,[server,shared,quantity])
  }
  // The skipped prefix must end at the retained revision for every touched key.
  for(const [key,value] of overlap)
    need((previous.rows.get(key)?.[2]??null)===value,'overlap-conflict')
  need(rows.size<=50000,'map-capacity')
  return {revision,rows}
}
function unpack(packet,Reader,delta,previous){
  need(packet.length>=25&&packet.readUInt16LE(0)===5&&packet.readUInt32LE(19)===packet.length-23&&
    packet.toString('latin1',14,18)==='YALP','play-header')
  const r=new Reader(packet.subarray(23)),count=r.u16(),seen=new Set()
  need(delta?count>0&&count<=29:count===29,'field-count')
  let next=previous,stage=previous?.craftingStage
  for(let i=0;i<count;i++){
    const f=delta?r.u16():i
    need(f<29&&!seen.has(f),'field-index')
    seen.add(f)
    if(f===1){stage=r.u32();need(stage<=5,'crafting-stage')}
    else if(f===3)next=readMap(r,previous,delta)
    else sibling(r,f,delta)
  }
  need(r.pos===packet.length-23,'trailing-data')
  return next && {...next,craftingStage:stage}
}
export function drafts1638({actor,reader:{Reader,opcode},clientCRC}){
  need(valid(actor),'actor')
  verify(clientCRC,opcode)
  const base=opcode('BaselinesMessage'),change=opcode('DeltasMessage'),crc=opcode(player)
  const candidates=new Map()
  let scene=false,present=false,ready=false,owner,issue
  function stop(){issue??='stopped'}
  function event(e){
    if(e.type==='scene'){need(!scene&&e.scene,'scene');scene=true}
    else if(e.type==='logout')stop()
    else if(e.id===actor){
      if(e.type==='object'){need(scene&&!present&&e.present===true,'actor-life');present=true}
      if(e.type==='baselines'){need(present&&!ready,'actor-order');ready=true}
    }else if(e.type==='object'&&(candidates.has(e.id)||e.template===player||e.template===crc)){
      need(scene&&valid(e.id)&&owner!==e.id&&candidates.size<512,'player-life')
      candidates.set(e.id,{retired:candidates.has(e.id)||e.present!==true})
    }else if(candidates.has(e.id)){
      const p=candidates.get(e.id)
      if(e.type==='parent'){
        if(e.parent===actor){
          need(present&&!p.retired&&(!owner||owner===e.id)&&(!p.parent||p.parent===actor),'owner')
          owner=e.id
        }else need(owner!==e.id,'detached')
        p.parent=e.parent
      }else if(e.type==='baselines')p.ready=true
    }
  }
  function receive(packet,e){
    if(issue)return
    let p
    try{
      if(e)event(e)
      if(!Buffer.isBuffer(packet)||packet.length<6)return
      const op=packet.readUInt32LE(2)
      if(op!==base&&op!==change)return
      need(packet.length>=19,'short-header')
      if(packet[18]!==9)return
      p=candidates.get(String(packet.readBigInt64LE(6)))
      if(!p||p.retired||p.issue||p.parent&&p.parent!==actor)return
      p.map=unpack(packet,Reader,op===change,p.map)
    }catch(err){
      const reason=err.constructor===Error?err.message:'malformed-packet'
      if(p)p.issue=reason
      else issue=reason
    }
  }
  function read(){
    const p=candidates.get(owner)
    const why=issue||p?.issue||(!ready?'actor-loading':!p?'owner-missing':!p.ready?'play-loading':!p.map?'baseline-missing':null)
    if(why)return {complete:false,issue:why,draftMap:null}
    return {actor,complete:true,craftingStage:p.map.craftingStage,revision:p.map.revision,draftMap:Array.from(p.map.rows.values(),row=>row.slice())}
  }
  return {receive,read,stop}
}
