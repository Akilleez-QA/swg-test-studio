import {createHash} from 'node:crypto'
const check=b=>{if(!b)throw Error('Unavailable incubator selection')}
const gauge=n=>Number.isInteger(n)&&n>=0&&n<=10
// Load stock client distributions only for a requested commit.
function allocation(source,purity,nutrient){
  check(createHash('sha256').update(source).digest('hex')==='f8697b168c0c80961ba2b1eafc4deb986e92253a9a3da42a1de2599ebce24ed3')
  const table=source.toString().matchAll(/sPregeneratedCombos\[std::make_pair\((\d+),(\d+)\)\] = std::make_pair\((\d+), std::make_pair\((\d+),(\d+)\)\);/g)
  for(const [,points,gauge,a,b,c] of table)
    if(+points===purity&&+gauge===nutrient)return [+a,+b,+c]
  throw Error('Unknown stock point distribution')
}
export function incubator({actor,client,guard,owned,readObject,submit,onObservation,requestAttributes}){
  let active
  function observe(packet,event,order){
    if(active&&event?.id){
      if(event.id===active.station&&['object','parent'].includes(event.type))active=null
      else if(['object','parent','details'].includes(event.type)){
        const i=active.slots.findIndex(x=>x?.id===event.id)
        if(i>=0)active.slots[i]=null
      }
      if(active&&event.type==='attributes'&&active.slots[3]?.id===event.id){
        active.slots[3].purity=null
      }
    }
    if(!packet||packet.length<26||packet.readUInt32LE(2)!==client.opcode('ObjControllerMessage')||
      packet.readUInt32LE(10)!==605||String(packet.readBigInt64LE(14))!==actor)return
    active=null
    try{
      const r=new client.Reader(packet)
      check(r.u16()===5&&r.u32()===client.opcode('ObjControllerMessage')&&r.u32()===11)
      r.take(16)
      check(packet.readFloatLE(22)===0)
      const sessionNumber=r.int()
      check(r.id()===actor&&sessionNumber>=1&&sessionNumber<=3)
      const station=r.id(),object=readObject(station),power=r.int()
      const initial=Array.from({length:6},()=>r.int())
      const temperature=r.int(),nutrient=r.int(),color=r.int(),template=r.text()
      check(object&&station!==actor&&guard().session&&r.pos===packet.length&&initial.every(gauge))
      active={actor,station,lifetime:object.lifetime,sessionNumber,order,power,initial,temperature,nutrient,
        color,template,slots:Array(4).fill(null),session:guard().session}
    }catch{return}
    onObservation?.({kind:'incubatorStart',...readIncubator()})
  }
  function readIncubator(){
    const state=guard()
    if(!active||active.session!==state.session||readObject(active.station)?.lifetime!==active.lifetime)return null
    const {session,...data}=active
    return structuredClone(data)
  }
  function current(order){
    check(readIncubator()?.order===order&&active)
    return active
  }
  function slot(index,id){
    const o=readObject(id)
    check(o&&id!==actor&&id!==guard().inventory&&
      o.template==='object/tangible/loot/beast/shared_enzyme_'+[1,2,1,3][index]+'.iff')
    owned(id,guard().inventory)
    return {id,lifetime:o.lifetime}
  }
  function selectEnzyme(order,number,id){
    const s=current(order)
    check(Number.isInteger(number)&&number>=1&&number<=4)
    check(id===null||!s.slots.some(x=>x?.id===id))
    s.slots[number-1]=id===null?null:slot(number-1,id)
    return readIncubator()
  }
  async function measurePurity(order){
    const s=current(order),selected=s.slots[3]
    check(selected&&slot(3,selected.id).lifetime===selected.lifetime)
    selected.purity=null
    const result=await requestAttributes(selected.id)
    check(current(order)===s&&s.slots[3]===selected&&slot(3,selected.id).lifetime===selected.lifetime)
    const rows=result.sample?.rows.filter(([key])=>key==='enzyme_purity')??[]
    const raw=rows.length===1?rows[0][1].trim():''
    selected.purity=/^\d+(\.\d+)?$/.test(raw)?Math.trunc(Number(raw)):null
    return {result,purity:selected.purity}
  }
  function finish(order,options){
    const s=current(order),commit=options!==null,offer=readIncubator()
    const packet=Buffer.alloc(127)
    packet.writeUInt16LE(5)
    packet.writeUInt32LE(client.opcode('ObjControllerMessage'),2)
    packet.writeUInt32LE(35,6)
    packet.writeUInt32LE(commit?606:607,10)
    packet.writeBigInt64LE(BigInt(actor),14)
    packet[26]=Number(commit)
    packet.writeBigInt64LE(BigInt(s.station),27)
    function verify(){
      check(current(order)===s&&JSON.stringify(readIncubator())===JSON.stringify(offer))
      if(commit)s.slots.forEach((x,i)=>check(x&&slot(i,x.id).lifetime===x.lifetime))
    }
    verify()
    let settings=null
    if(commit){
      const {totals,temperature,nutrient,palette,source}=options
      check(gauge(temperature)&&gauge(nutrient)&&Array.isArray(totals)&&totals.length===6&&
        s.initial.every((v,i)=>gauge(totals[i])&&totals[i]>=v)&&Number.isInteger(s.slots[3].purity))
      const points=allocation(source,s.slots[3].purity,nutrient)
      for(const [i,n] of points.entries()){
        const j=i*2
        check(totals[j]+totals[j+1]-s.initial[j]-s.initial[j+1]===n)
      }
      check(palette?.template===s.template&&s.template&&Number.isInteger(palette.min)&&
        Number.isInteger(palette.max)&&palette.min>=0&&palette.max>palette.min&&palette.max<=2147483647)
      const max=palette.max,min=max>=20?max-20:palette.min
      const base=s.sessionNumber===1||s.color<min||s.color>=max?Math.floor((min+max)/2):s.color
      const color=Math.max(min,Math.min(max-1,base+temperature-5))
      s.slots.forEach((x,i)=>packet.writeBigInt64LE(BigInt(x.id),35+8*i))
      ;[...s.initial,...totals,temperature,nutrient,color].forEach((n,i)=>packet.writeInt32LE(n,67+4*i))
      settings={totals:[...totals],temperature,nutrient,color}
    }
    return submit({kind:commit?'commitIncubator':'cancelIncubator',actor,offer:structuredClone(offer),settings},
      packet,()=>{verify();active=null})
  }
  return {observe,api:{readIncubator,measurePurity,selectEnzyme,cancelIncubator:order=>finish(order,null),
    commitIncubator:(order,options)=>{check(options);return finish(order,options)}}}
}
