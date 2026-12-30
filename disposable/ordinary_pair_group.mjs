// GRUP shared_np. The first member is the leader. Do not retain names.
import {vector} from './ordinary_player.mjs'
const need=ok=>{if(!ok)throw Error('Unverified ordinary pair group')}

function roster(packet,client,delta,prior){
  need(packet.readUInt16LE()===5&&packet.readUInt32LE(19)===packet.length-23&&delta===!!prior)
  const r=new client.Reader(packet.subarray(23)),n=r.u16(),seen=new Set()
  need(delta?n>0&&n<=11:n===11)
  const state={...prior}
  for(let i=0;i<n;i++){
    const f=delta?r.u16():i
    need(f<11&&!seen.has(f))
    seen.add(f)
    if(f===0||f===6||f===8)r.u32()
    if(f===1){r.text();r.u32();r.text()}
    if(f===2){
      if(delta){
        const op=r.packet.subarray(r.pos)
        need(op.readUInt32LE()===1&&op[8]===1&&op.readUInt16LE(9)===1)
      }
      const members=vector(r,delta,state.members,()=>{
        const id=r.id()
        r.text()
        return id
      })
      // Only a single addition to an initial solo leader may finish formation.
      if(delta)need(prior.members.rows.length===1&&members.rows.length===2&&
        members.rows[0]===prior.members.rows[0]&&((members.revision-prior.members.revision)>>>0)===1)
      state.members=members
    }
    if(f===3)state.ships=vector(r,delta,state.ships,()=>{r.take(12);return null})
    if(f===4)r.text()
    if(f===5)r.u16()
    if(f===7||f===9)r.take(8)
    if(f===10){r.text();r.take(12)}
  }
  need(r.pos===r.packet.length)
  return state
}

export function pairGroup({actor,partner,client,guard,readStatus,readPeer,objects,sequence,send,complete,commandPacket,valid}){
  let intent,spent=false,busy=false
  function forming(request){
    if(!partner||intent||spent)return
    if(!(request.kind==='invite'&&request.target===partner||request.kind==='join'&&request.inviter===partner))return
    const session=guard().session
    if(session&&readStatus().group==='0'&&readPeer(partner)?.group==='0')
      intent={session,sequence:request.sequence,peer:objects.get(partner),leader:request.kind==='invite'?actor:partner}
  }
  function observe(packet,event,order){
    if(!intent||spent)return
    try{
      need(guard().session===intent.session&&objects.get(partner)===intent.peer)
      if(event?.type==='result'&&event.kind==='say'&&event.sequence===intent.sequence){
        need(!intent.accepted&&event.result===0)
        intent.accepted=true
      }
      for(const [name,id] of [['self',actor],['other',partner]]){
        if(event?.type==='details'&&event.id===id&&event.fields.visible===false)throw Error()
        const group=name==='self'?readStatus().group:readPeer(partner)?.group
        if(group==='0'){need(!intent[name]);continue}
        need(valid(group)&&(!intent.id||group===intent.id))
        intent.id=group
        intent[name]=true
      }
      if(event?.type==='object'&&event.id===intent.id&&(!event.present||intent.roster))throw Error()
      if(!packet||packet.length<19||packet[18]!==6||packet.toString('ascii',14,18)!=='PURG')return
      const op=packet.readUInt32LE(2),delta=op===client.opcode('DeltasMessage')
      if(!delta&&op!==client.opcode('BaselinesMessage'))return
      const id=String(packet.readBigInt64LE(6))
      need(valid(id)&&(!intent.id||intent.id===id))
      intent.id=id
      const state=roster(packet,client,delta,intent.roster)
      const members=state.members.rows
      need(members.length>=1&&members.length<=2&&members[0]===intent.leader&&
        (members.length===1||members[1]===(intent.leader===actor?partner:actor)))
      if(state.members!==intent.roster?.members)intent.order=order
      intent.roster=state
    }catch{spent=true}
  }
  function readPairGroup(){
    const s=guard()
    if(spent||!intent?.accepted||intent.session!==s.session||!intent.self||!intent.other||
       intent.peer!==objects.get(partner)||!objects.get(intent.id)?.ready||
       readStatus().group!==intent.id||readPeer(partner)?.group!==intent.id||
       intent.roster?.members.rows.length!==2)return null
    return Object.freeze({actor,partner,group:intent.id,leader:intent.leader,
      revision:intent.roster.members.revision,order:intent.order})
  }
  function end(kind,selection){
    const current=readPairGroup()
    need(!busy&&current&&selection===intent.selection&&selection&&
      (kind==='disband')===(current.leader===actor))
    busy=true
    try{
      const n=sequence()
      return send({...current,kind,sequence:n,target:'0',params:'',exclusive:true},
        commandPacket(actor,n,'0','',kind.toLowerCase(),client.opcode),e=>{
          if(e?.type==='result'&&e.kind==='say'&&e.sequence===n)
            complete({kind,sequence:n,result:e.result,detail:e.detail??null,wait:e.wait??null})
        },()=>{
          need(readPairGroup()&&intent.selection===selection)
          spent=true
        })
    }finally{busy=false}
  }
  return {forming,observe,api:{
    readPairGroup(){
      const current=readPairGroup()
      if(!current)return null
      return intent.selection??=current
    },
    disband:selection=>end('disband',selection),
    leaveGroup:selection=>end('leaveGroup',selection)
  }}
}
