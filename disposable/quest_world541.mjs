// Current actor movement, state and owner observations only.
import {bMode} from './swg_test_studio/b_mode.mjs'
import {combat6} from './comm_client289.mjs'
import {skipEquipment484} from './equipment484.mjs'

const home='terrain/tatooine.trn',away='terrain/corellia.trn'
const need=ok=>{if(!ok)throw Error('unverified-W2-quest-World')}
// base_class.java (States.def) 1286,1312–1318. Do not infer on-foot from a
// location string or assume pilot, combat or normal mode during a transfer.
const pilots=1n<<29n|1n<<33n
const ground=[16,17,18,19,27,28,30,31,32].reduce((s,b)=>s|1n<<BigInt(b),0n)
const vector=v=>Array.isArray(v)&&v.length===3&&v.every(Number.isFinite)

// Parse all delta fields or invalidate the pose. A partially parsed CREO3
// could otherwise leave a stale ship or combat state at the end of the frame.
export function complete3(r){
  const n=r.u16(),seen=new Set()
  need(n&&n<=19)
  for(let i=0;i<n;i++){
    const k=r.u16()
    need(k<19&&!seen.has(k));seen.add(k)
    if(k===1){r.text();r.take(4);r.text()}
    else if(k===2)r.take(2*r.u32())
    else if(k===6)r.take(r.u16())
    else if(k===7)throw Error('incomplete-CREO3')
    else r.take(k>=12&&k<=14?1:k===15||k===18?8:4)
  }
  need(r.pos===r.packet.length)
}

export function observe541(actor,trip,{EntityIndex,reader,messages},palace=false){
  need(typeof actor==='string'&&/^[1-9]\d{0,18}$/.test(actor)&&BigInt(actor)<2n**63n)
  const peer=Object.freeze({}),index=new EntityIndex(),me=()=>index.get(actor)
  const base=reader.opcode('BaselinesMessage'),delta=reader.opcode('DeltasMessage')
  let epoch=0,scene,phase,mode={},combat,states,elevated=false,stopped=false
  let fault
  const stop=(reason='self-ended')=>{fault??=reason;stopped=true;index.clear();mode={};combat=states=undefined}
  function receive(packet){
    if(stopped)return
    let stage='self-frame'
    try{
      const e=messages.parseWorld(packet,{id:actor})
      if(e?.type==='logout')return stop()
      if(e?.type==='scene'){
        stage='self-scene'
        need(epoch<(trip?3:1)&&e.scene===(epoch===1?away:home))
        scene=e.scene;epoch++;phase='loading'
        index.clear();mode={};combat=states=undefined
        return
      }
      if(e?.id===actor&&['object','baselines','parent','motion','transform'].includes(e.type)){
        need(scene)
        if(e.type==='object')need(e.present&&!me()?.present)
        index.apply(e)
      }
      const op=packet.readUInt32LE(2)
      if(op!==base&&op!==delta||String(packet.readBigInt64LE(6))!==actor)return
      need(scene&&me()?.present&&packet.length>=25&&packet.toString('ascii',14,18)==='OERC'&&
           packet.readUInt16LE(0)===5&&packet.readUInt32LE(19)===packet.length-23)
      if(packet[18]===4){
        stage='role-frame'
        const issue=bMode(packet,reader,!!mode.current,mode)
        elevated=issue==='owner-admin'
        if(elevated)stage='role-elevated'
        need(!issue)
      }else if(packet[18]===6){
        stage='combat-frame'
        need((op===delta)===(combat!==undefined))
        // Consume a mixed equipment delta only to align the next combat field.
        // No inventory facts come from this vector.
        const value=combat6(new reader.Reader(packet.subarray(23)),op===delta,
          palace?(r,count)=>skipEquipment484(r,base,count):undefined)
        if(value!==undefined)combat=value
        if(e?.fields?.inCombat!==undefined)need(e.fields.inCombat===combat)
      }else if(packet[18]===3){
        stage='posture-frame'
        need((op===delta)===(states!==undefined))
        if(op===delta)complete3(new reader.Reader(packet.subarray(23)))
        const fields=e?.fields
        if(op===base)need(fields?.states!==undefined&&fields.posture!==undefined)
        if(fields?.states!==undefined)states=BigInt(fields.states)
        if(fields?.posture!==undefined)me().posture=fields.posture
      }
    }catch{stop(stage)}
  }
  function state(e){
    if(e.type!=='state'||stopped)return
    if(e.phase==='leaving')return stop()
    if(e.phase==='ready'&&e.scene!==scene)return stop('self-scene')
    phase=e.phase
  }
  function current(){
    const owner=me(),connected=!stopped&&['loading','ready'].includes(phase)
    const observed=connected&&owner?.present&&owner.ready
    const ordinary=elevated?false:observed&&mode.current?!mode.current.entries.has('admin'):null
    const fight=observed&&states!==undefined&&combat!==undefined?!!(states&2n)||combat:null
    const piloting=observed&&states!==undefined?!!(states&pilots):null
    const position=observed&&vector(owner.position)?Object.freeze([...owner.position]):null
    const parent=observed?owner.parent:null,posture=observed?owner.posture??null:null
    const ready=phase==='ready'&&ordinary===true&&fight===false&&piloting===false&&
      !(states&ground)&&[0,8].includes(posture)
    return Object.freeze({peer,actor,scene,epoch,connected,ordinary,combat:fight,piloting,ready,
      parent,posture,position,exterior:ready&&parent==='0'&&position!==null})
  }
  // The palace may wait for missing baseline fields only at first approach.
  // Preserve the original current() shape for all quest consumers.
  function hazard(){
    if(stopped)return fault
    if(elevated||mode.current?.entries.has('admin'))return 'role-elevated'
    if(combat===true||states!==undefined&&(states&2n))return 'combat-active'
    if(states!==undefined){
      if(states&pilots)return 'piloting'
      if(states&ground)return 'ground-unsafe'
      if(me()?.posture!=null&&![0,8].includes(me().posture))return 'posture-unsafe'
    }
    return null
  }
  return Object.freeze({receive,state,stop,current,...(palace?{hazard}:{})})
}
