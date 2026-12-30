import {skipEquipment484,equipment484} from './equipment484.mjs'
const need=ok=>{if(!ok)throw Error('Incomplete creature data')}
const end=r=>need(r.pos===r.packet.length)
const flag=r=>need(r.byte()<=1)
const ref=r=>{r.text();r.u32();r.text()}
// Native CREO6 through both pool vectors, including the ADD tag in the effects map.
export function pools(r,delta,client,base,state,withBuffs=false){
  const count=r.u16(),seen=new Set()
  need(count>0&&count<=35&&(delta||count>=23))
  for(let i=0;i<(delta||withBuffs?count:23);i++){
    const f=delta?r.u16():i
    need(f<=34&&!seen.has(f));seen.add(f)
    if(f===1)ref(r)
    else if(f===2)flag(r)
    else if([3,5,6,7].includes(f)){
      const n=r.u32();r.u32();need(n<=1024)
      for(let j=0;j<n;j++){
        const op=delta||f===7?r.byte():0
        need(op<=(delta?2:0))
        if(f===7){r.text();r.text();r.text();r.take(16)}
        else if(op!==2)r.take(f===6?4:8)
      }
    }else if(f===8)r.u16()
    else if([0,4,9,15,19,20,29].includes(f))r.u32()
    else if([10,11,24].includes(f))r.text()
    else if(f===12)state.weapon=r.id()
    else if([13,16,17,34].includes(f))r.take(8)
    else if(f===14){r.take(8);r.text();r.take(8)}
    else if([18,25,27,28,30,31,32].includes(f))r.byte()
    else if(f===21||f===22){
      const next=client.readPool(r,delta),prior=state[f]
      need(delta?prior&&((next.revision-prior.revision)>>>0)<=next.count:!prior)
      state[f]=client.mergePool(prior,next)
      need(state[f].values?.length>=3)
    }else if(withBuffs&&f===26){
      const n=r.u32(),revision=r.u32()
      const rows=new Map(state.buffs?.rows)
      const advance=delta?(revision-state.buffs.revision)>>>0:n
      need(advance<=n&&n*29<=r.packet.length-r.pos)
      for(let j=0;j<n;j++){
        const op=r.byte(),crc=r.u32()
        const row={crc,endtime:r.u32(),value:r.float(),duration:r.u32(),caster:r.id(),stackCount:r.u32()}
        need(op<=(delta?2:0))
        if(j<n-advance)continue
        need(rows.has(crc)===(op!==0))
        if(op===1)rows.delete(crc)
        else rows.set(crc,row)
      }
      state.buffs={revision,rows}
    }else if(withBuffs&&!delta&&(f===23||f===33)){
      equipment484(r,base,null)
    }else if(delta&&(f===23||f===33)){
      const n=r.u32()
      if(n)skipEquipment484(r,base,n);else r.u32()
    }else if(!withBuffs&&delta&&i===count-1&&r.pos<r.packet.length)r.take(r.packet.length-r.pos)
    else need(false)
  }
  if(delta||count===23||withBuffs)end(r)
}

export function ownerBuffs(actor,client,guard,onObservation){
  const {opcode,Reader}=client,base=opcode('BaselinesMessage'),delta=opcode('DeltasMessage')
  let state={}
  function readBuffs(){
    guard()
    const b=state?.buffs
    return b?{revision:b.revision,rows:structuredClone([...b.rows.values()])}:null
  }
  function observe(packet,order){
    if(!state||!packet||packet.length<23||packet[18]!==6||String(packet.readBigInt64LE(6))!==actor)return
    const op=packet.readUInt32LE(2)
    if(op!==base&&op!==delta)return
    const before=state.buffs?.revision
    try{
      need(packet.readUInt16LE()===5&&packet.readUInt32LE(19)===packet.length-23&&
        packet.toString('ascii',14,18)==='OERC')
      pools(new Reader(packet.subarray(23)),op===delta,client,base,state,true)
    }catch{state=null}
    if(before!==state?.buffs?.revision)onObservation?.({actor,kind:'buffs',order,current:readBuffs()})
  }
  return {readBuffs,observe}
}

// Baselines can precede PLAY's pet link. Never return a different creature
// or carry fields forward when an object ID is reused.
export function companions({actor,client,guard,objects,readObject,petId}){
  const records=new WeakMap(),base=client.opcode('BaselinesMessage'),delta=client.opcode('DeltasMessage')
  let clock=null
  function observe(packet,e,order){
    if(packet?.length===14&&packet.readUInt16LE()===2&&packet.readUInt32LE(2)===client.opcode('ServerTimeMessage'))
      clock={seconds:String(packet.readBigInt64LE(6)),order,at:performance.now()}
    const frame=packet?.length>=25&&packet[18]===6&&packet.toString('latin1',14,18)==='OERC'&&
      [base,delta].includes(packet.readUInt32LE(2))
    const id=frame?String(packet.readBigInt64LE(6)):e?.type==='details'?e.id:null
    const obj=objects.get(id)
    if(!obj||id===actor)return
    let record=records.get(obj)
    if(!record){record={};records.set(obj,record)}
    if(e?.type==='details'&&e.id===id){
      for(const k of ['posture','pvpFaction','pvpType','level'])if(Number.isInteger(e.fields[k]))record[k]=e.fields[k]
    }
    if(frame){
      try{
        need(packet.readUInt16LE()===5&&packet.readUInt32LE(19)===packet.length-23)
        const d=packet.readUInt32LE(2)===delta
        if(!d)record.state={}
        need(record.state)
        const revision=record.state.buffs?.revision
        pools(new client.Reader(packet.subarray(23)),d,client,base,record.state,true)
        if(record.state[21]&&!record.firstHealth)
          record.firstHealth={value:record.state[21].values[0],revision:record.state[21].revision,order}
        if(revision!==record.state.buffs?.revision)record.buffSample={order,at:performance.now()}
      }catch{record.state=null}
    }
  }
  function readCompanion(){
    guard()
    const id=petId()
    if(!id||id==='0')return null
    const object=readObject(id),r=records.get(objects.get(id))
    if(!object||!r)return null
    const now=performance.now(),b=r.state?.buffs
    return {actor,id,object,source:'PLAY.petId',lifetime:object.lifetime,
      level:r.level??null,firstHealth:r.firstHealth?{...r.firstHealth}:null,
      posture:r.posture??null,dead:r.posture==null?null:r.posture===14,
      pvpFaction:r.pvpFaction??null,pvpType:r.pvpType??null,
      health:r.state?.[21]?.values?.[0]??null,maxHealth:r.state?.[22]?.values?.[0]??null,
      buffs:b?{revision:b.revision,rows:structuredClone([...b.rows.values()]),
        order:r.buffSample.order,ageMs:now-r.buffSample.at}:null,
      serverClock:clock?{seconds:clock.seconds,order:clock.order,ageMs:now-clock.at}:null}
  }
  return {observe,readCompanion}
}
