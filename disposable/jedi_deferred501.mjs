// Beta only. The host binds the private setup receipt to this very login,
// then authorizes each current J442 action independently of that receipt.
import {bMode} from './swg_test_studio/b_mode.mjs'
import {combatEvent} from './swg_test_studio/combat_event.mjs'
import {tradeEvent} from './swg_test_studio/trade_wire.mjs'
import {loginPages} from './login423.mjs'
import {combat6} from './comm_client289.mjs'

const need=ok=>{if(!ok)throw Error('Invalid deferred Jedi operation')}
const digest=(v,n=64)=>typeof v==='string'&&v.length===n&&/^[a-f0-9]+$/.test(v)&&!/^0+$/.test(v)
const validId=v=>typeof v==='string'&&/^[1-9][0-9]{0,18}$/.test(v)&&BigInt(v)<2n**63n
const exact=(v,names)=>v&&Object.keys(v).length===names.length&&names.every(k=>Object.hasOwn(v,k))
const keys='kind mode id tester slot attempt scope build generation expires action'.split(' ')
// Same States.def ground restrictions as flight166, separating combat.
const offFoot=[16,17,18,19,27,28,29,30,31,32,33].reduce((a,n)=>a|(1n<<BigInt(n)),0n)

// Only the lifetime, containment and visibility fields consumed by peer442.
// Do not cache positions, customization, messages, names or arbitrary details.
function project(e){
  if(!validId(e?.id))return
  const {type,id,parent,sequence}=e
  if(type==='object')return {type,id,present:e.present,...(parent!=null?{parent}:{})}
  if(type==='baselines')return {type,id}
  if(['parent','motion','transform'].includes(type))return {type,id,parent,sequence}
  if(type==='details'&&typeof e.fields?.visible==='boolean')return {type,id,fields:{visible:e.fields.visible}}
}

export function deferred501(input,profile,Index,reader,peer442,arrival){
  const {comparisonScope,...baseTask}=input
  const task=Object.freeze(baseTask),actor=profile.characterId
  if(Object.hasOwn(input,'comparisonScope'))need(digest(comparisonScope)&&comparisonScope!==task.scope&&
    task.id==='P02-89-saber-flurry'&&task.action==='fs_dm_1')
  need(exact(task,keys)&&task.kind==='ordinary'&&task.mode==='jedi442'&&task.tester==='W3'&&
    task.slot==='beta'&&profile.scene==='tatooine'&&validId(actor)&&digest(task.attempt,32)&&
    digest(task.scope)&&digest(task.generation)&&digest(task.build)&&Number.isSafeInteger(task.expires)&&
    Date.now()<task.expires*1000&&typeof task.action==='string'&&(
      task.id==='P02-89-saber-flurry'&&/^fs_(flurry|dm)_[1-7]$/.test(task.action)||
      task.id==='P03-90-jedi-threat'&&/^(fs_dm_[1-7]|fs_dm_cc_crit_[1-5]|fs_saber_reflect_buff)$/.test(task.action)))
  const base=reader.opcode('BaselinesMessage'),delta=reader.opcode('DeltasMessage')
  const own=new Index(),mode={},notices=loginPages({serverClose:true}),startup=[]
  let size=0,scene,bus,stopped=false,modeError,combat,states,posture,opponent,npc,peer,issued=false,sent=false
  let current3=false,current6=false,second=false
  function engagement(){current3=false;current6=false}
  function clear(){
    for(const row of startup)row.packet.fill(0)
    startup.length=0
    delete mode.current
  }
  function stop(){stopped=true;peer?.stop();clear()}
  function keep(packet,event,id,n){
    const bytes=packet.subarray(0,n)
    need(startup.length<32768&&(size+=bytes.length)<=2**21)
    startup.push({packet:Buffer.from(bytes),event,id})
  }
  function ready501(){
    const current=peer?.status(),me=own.get(actor)
    const ordinary=current?current.ordinary:modeError==='owner-admin'?false:mode.current?true:null
    const ended=stopped||current?.stopped===true||Date.now()>=task.expires*1000
    const ready=!!(!ended&&!arrival?.blocked()&&scene&&bus&&!notices.blocked()&&ordinary&&me?.present&&me.ready&&
      me.visible!==false&&me.parent==='0'&&posture===0&&states!==undefined&&!(states&offFoot))
    return {ordinary,stopped:ended,ready}
  }
  // This read cannot authorize any game input. A command or combat display
  // invalidates both initial readings until new values arrive on this actor.
  function clear501(){
    const {ordinary,stopped,ready}=ready501()
    return {ordinary,stopped,clear:!!(ready&&current3&&current6&&combat===false&&
      !(states&2n)&&(!opponent||opponent===npc))}
  }
  function status(){
    // After submission the original peer still verifies the identities and
    // command while displays arrive. Its eligibility is not a retry grant.
    if(sent)return peer.status()
    const self=ready501(),s=peer?.status()
    if(!s)return {...self,eligible:false,bound:false}
    // An engagement during setup is not an action receipt. Only the same
    // measured opponent can account for an already-active combat state.
    const safe=second?clear501().clear:combat!==undefined&&(!(combat||states&2n)||opponent===npc)
    return {...s,stopped:self.stopped,eligible:!!(s.eligible&&self.ready&&safe&&!issued)}
  }
  function raw(packet,event){
    if(stopped)return
    try{
      // Give the original peer the actual post-dispatch receipts first,
      // including any conflicting participant. Keep tracking our own actor.
      if(sent)peer.raw(packet,event)
      need(!tradeEvent(packet))
      const op=packet.readUInt32LE(2),row=combatEvent(packet,actor)
      if(row?.kind==='combat'){
        engagement()
        const other=row.attacker===actor?row.defender:row.attacker
        need((!opponent||other===opponent)&&(!npc||other===npc))
        opponent=other
      }else if(row?.kind==='unsupported')return stop()
      if(event?.type==='logout')return stop()
      if(event?.type==='page'||event?.type==='pageClose'){
        notices.receive(event,!issued&&!second)
        if((issued||second)&&notices.blocked())stop()
        return
      }
      if(event?.type==='scene'){
        if(arrival?.scene(event)){
          // Keep outstanding page protection. Rebuild the entire actor,
          // command map and candidate set from this scene only.
          need(!peer&&!issued&&!sent&&!opponent&&!modeError&&!combat&&(states===undefined||!(states&2n)))
          clear()
          own.clear()
          size=0
          scene=bus=posture=states=combat=undefined
          engagement()
        }
        need(!scene&&event.scene==='terrain/tatooine.trn')
        scene=event.scene
        keep(packet,{type:'scene',scene},actor,6)
      }
      arrival?.event(event)
      const entity=project(event)
      if(entity?.id===actor){
        need(scene&&!arrival?.retired())
        if(arrival&&entity.type==='object'&&entity.present===false){
          need(!peer&&!issued&&own.get(actor)?.present)
          arrival.retire()
          own.apply(entity)
          return
        }
        if(entity.type==='object')need(entity.present&&!own.get(actor)?.present)
        own.apply(entity)
      }
      if((op===base||op===delta)&&String(packet.readBigInt64LE(6))===actor){
        need(scene&&own.get(actor)?.present&&packet.length>=25&&packet.toString('latin1',14,18)==='OERC'&&
          packet.readUInt16LE()===5&&packet.readUInt32LE(19)===packet.length-23)
        if(packet[18]===4&&!peer){
          modeError=bMode(packet,reader,!!mode.current,mode)
          need(!modeError)
          keep(packet,undefined,actor)
        }else if(packet[18]===6){
          const value=combat6(new reader.Reader(packet.subarray(23)),op===delta)
          need((op===base)===(combat===undefined))
          if(value!==undefined){
            if(value)current3=false
            combat=value
            current6=true
          }
        }else if(packet[18]===3){
          if(event?.type!=='details'||event.id!==actor)current3=false
          else{
            const fields=event.fields
            if(fields.posture!==undefined)posture=fields.posture
            if(fields.states!==undefined){
              need(typeof fields.states==='string'&&/^\d{1,20}$/.test(fields.states)&&BigInt(fields.states)<2n**64n)
              states=BigInt(fields.states)
              if(states&2n)current6=false
              current3=true
            }
          }
        }
      }
      if(peer){
        if(!sent)peer.raw(packet,event)
        return
      }
      if(row?.kind==='pvp')keep(packet,undefined,row.target)
      // The stock peer consumes the parsed event and checks only its envelope
      // here. Full packet bytes are needed only for own CREO4 and PvP.
      if(entity)keep(packet,entity,entity.id,op===base||op===delta?19:op===0x80ce5e46?14:6)
    }catch{stop()}
  }
  function target501(receipt){
    try{
      need(!peer&&ready501().ready&&exact(receipt,['npc','weapon']))
      const ids=[actor,receipt.npc,receipt.weapon]
      need(ids.every(validId)&&new Set(ids).size===3&&(!opponent||opponent===receipt.npc))
      npc=receipt.npc
      peer=peer442({...task,npc,weapon:receipt.weapon},{characterId:actor,scene:'tatooine'},Index,reader,comparisonScope)
      for(const r of startup)if(ids.includes(r.id))peer.raw(r.packet,r.event)
      clear()
      peer.bind(bus)
      need(!peer.status().stopped)
      return {bound:true}
    }catch{stop();return {bound:false}}
  }
  return {raw,ready501,target501,clear501,status,stop,
    ...(arrival?{arrival,boarding:arrival.retired,clockPending:arrival.blocked}:{}),
    bind(ops){need(!bus&&typeof ops?.next==='function'&&typeof ops.send==='function');bus=ops},
    pair501(scope){
      // Read only. The command map may be briefly missing the supplied ranks
      // between removal and reapplication. No switch or dispatch on a poll.
      if(!comparisonScope||second||scope!==comparisonScope||!sent||!clear501().clear)
        return {pair:null}
      try{return {pair:peer.pair501(scope)}}catch{return {pair:null}}
    },
    compare501(scope){
      if(!comparisonScope||second||scope!==comparisonScope||!sent||!clear501().clear)return {bound:false}
      try{peer.compare501(scope)}catch{return {bound:false}}
      second=true
      issued=sent=false
      return {bound:true}
    },
    begin(){
      if(issued)return null
      if(!status().eligible){stop();return null}
      issued=true
      return peer.begin()
    },
    send(reply){
      if(sent)return {sent:false,sequence:null}
      if(!issued||!ready501().ready||combat===undefined||((combat||states&2n)&&opponent!==npc)||
         (second&&!clear501().clear)){
        stop();return {sent:false,sequence:null}
      }
      engagement()
      sent=true
      return peer.send(reply)
    },
    observe(offset){need(peer);return peer.observe(offset)}
  }
}
