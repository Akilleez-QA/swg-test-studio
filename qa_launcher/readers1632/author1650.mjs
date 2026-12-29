// Private passive evidence only. No client input, serialization, logging or send.
// P19 sender subset of collection.tab 789e98fdc4a8bacce06cee6c1b00f672688888f8.
import {isDeepStrictEqual as same} from 'node:util'
import {createHash} from 'node:crypto'
const catalog=new Map([
  ["relic_comm_chewbacca",[21826,"Chewbacca"]],
  ["relic_comm_wedge",[22097,"Wedge Antilles"]],
  ["relic_comm_jarjar",[22103,"Jar Jar Binks"]],
  ["relic_comm_watto",[22109,"Watto"]],
  ["relic_comm_hk47",[22115,"HK-47"]],
  ["relic_comm_lando",[22121,"Lando Calrissian"]],
  ["relic_comm_bossk",[22127,"Bossk"]],
  ["relic_comm_bibfortuna",[22133,"Bib Fortuna"]],
  ["relic_comm_ackbar",[22139,"Admiral Ackbar"]],
  ["relic_comm_chirpa",[22145,"Chief Chirpa"]],
  ["relic_comm_figrin",[22151,"Figrin D'an"]],
  ["relic_comm_nym",[22157,"Nym"]],
  ["relic_comm_meatlump_king",[22163,"Meatlump King"]],
  ["relic_comm_captain_piett",[22175,"Captain Firmus Piett"]],
  ["relic_comm_4lom",[22181,"4-LOM"]],
  ["relic_comm_boss_nass",[22193,"Boss Nass"]],
  ["relic_comm_lady_valarian",[22199,"Lady Valarian"]],
  ["relic_comm_mara_jade",[22205,"Mara Jade"]],
  ["relic_comm_3p0",[22211,"C-3PO"]],
  ["relic_comm_gethzerion",[22217,"Gethzerion"]],
  ["relic_comm_max_rebo",[22223,"Max Rebo"]],
  ["relic_comm_sy_snoodles",[22229,"Sy Snoodles"]],
  ["relic_comm_salacious_crumb",[22235,"Salacious Crumb"]],
  ["relic_comm_bbp",[22241,"Ex-BBP Employee"]],
])
const sha=p=>createHash('sha256').update(p).digest('hex')
const pin=(s,n=64)=>typeof s==='string'&&s.length===n&&/^[a-f0-9]+$/.test(s)&&!/^0+$/.test(s)
const id=k=>typeof k==='string'&&/^[1-9]\d{0,18}$/.test(k)&&BigInt(k)<2n**63n
const pos=n=>Number.isSafeInteger(n)&&n>0

// verified() must authenticate a single complete observation window including
// the actual sender1642 result, outgoing frame and independent saved record.
export function author1650(binding,receipt,verified){
 const out={issue:null,submission:null,authored:null}
 let stage='scope'
 function need(ok,field,expected=true,actual=null){
   if(!ok){out.issue={stage,field,expected,actual};throw Error('partial')}
 }
 try{
   const {actor,bag,attempt,generation,session,build,dataSha}=binding
   need(id(actor)&&id(bag)&&actor!==bag&&pin(attempt,32)&&[generation,session,build,dataSha].every(v=>pin(v))&&
     binding.ordinary===true&&binding.novice===true,'ordinary-novice')
   const w=verified()
   need(w?.complete===true&&w.exclusive===true&&w.matchingInputs===true&&same(w.binding,binding)&&
     same(w.receipt,receipt),'verified-window')
   stage='add'
   const r=receipt,a=w.after
   need(r?.issue===null&&same(r.scope,{build,generation,attempt,dataSha})&&r.quality===1&&pin(r.selection)&&
     pin(r.delta?.after)&&pin(r.delta.before)&&pin(r.sender?.proof)&&a?.kind==='after'&&a.authoritative===true&&
     same(a.binding,binding)&&a.proof===r.delta.after&&a.before===r.delta.before&&pos(a.ordinal),'receipt1642')
   const {slot,key,begin,end}=r.sender,row=catalog.get(slot)
   need(row&&key==='saga_'+slot&&begin===row[0]&&end===begin+5&&a.slot===slot&&a.key===key&&
     a.collection==='saga_relic_comm_message'&&a.index===1&&a.begin===begin&&a.end===end&&
     r.raw[1]===a.raw&&Number.isInteger(a.raw)&&a.raw>=2&&a.raw<=61&&
     a.raw-r.raw[0]===r.delta.raw&&r.delta.raw===(r.raw[0]===0?2:1)&&
     r.stack[0]-r.stack[1]===1&&a.quantity===r.stack[1],'sender-slot')
   const seen=new Set([a.proof,a.before,r.sender.proof])
   need(seen.size===3,'proof-alias')
   function event(e,kind,prev){
     stage=kind
     need(e?.kind===kind,'missing-record',kind,null)
     need(same(e.binding,binding)&&pin(e.proof)&&!seen.has(e.proof)&&pos(e.ordinal)&&e.ordinal>prev.ordinal&&
       Number.isSafeInteger(e.ms)&&e.ms>=0&&(prev.ms===undefined||e.ms>=prev.ms),'continuity')
     seen.add(e.proof)
   }
   const c=w.create
   event(c,'create',a)
   need(c.after===a.proof&&c.sent===true&&c.ordinaryBuilder===true&&c.direction==='outgoing'&&
     w.createCount===1,'single-ordinary-submission',1,w.createCount??null)
   const p=c.packet
   need(Buffer.isBuffer(p)&&p.length>=26&&p.length<=65535,'controller-frame')
   need(p.readUInt16LE()===5&&p.readUInt32LE(2)===0x80ce5e46&&p.readUInt32LE(6)===0x83&&
     p.readUInt32LE(10)===1244&&String(p.readBigInt64LE(14))===actor&&p.readUInt32LE(22)===0,'createSaga-owner')
   let at=26
   function take(n){
     need(at+n<=p.length,'truncated-field',n,p.length-at)
     const v=p.subarray(at,at+n);at+=n;return v
   }
   function text(field){
     const bytes=take(take(2).readUInt16LE())
     need(bytes.length>0&&bytes.every(b=>b>=32&&b<=126)&&bytes.toString('ascii').trim().length>0,field)
     return bytes.toString('ascii')
   }
   text('quest-title');text('quest-description')
   const tasks=take(4).readInt32LE()
   need(tasks===1,'task-count',1,tasks)
   need(take(4).readInt32LE()===6&&take(4).readInt32LE()===5,'message-type-fields')
   const [selected,title,description,display,message]=['slot','title','description','display','message'].map(text)
   need([selected,title,description,display,message].every(s=>!s.includes('~')),'task-delimiter')
   need(selected===slot&&display===row[1],'selected-sender')
   need(message.length<=1024,'message-length','1..1024',message.length)
   need(text('rewards')==='0~0~0~0~0'&&take(1)[0]===0&&take(8).readBigInt64LE()===0n&&
     take(4).readInt32LE()===0&&at===p.length,'regular-unshared')
   const requestSha=sha(p)
   out.submission={actor,attempt,generation,build,session,dataSha,after:a.proof,key,slot,display,message,
     messageSha:sha(message),requestSha,ordinal:c.ordinal}
   // Only persisted server fields can attest a saved task. No reconstruction
   // from the outgoing bytes, client close, countdown or incoming playback.
   const s=w.saved
   event(s,'saved',c)
   need(s.authoritative===true&&s.create===c.proof&&s.requestSha===requestSha&&s.creator===actor&&
     id(s.holocron)&&![actor,bag,a.item].includes(s.holocron)&&pos(s.life)&&s.fresh===true&&
     s.regular===true&&s.shared===false&&s.totalTasks===1,'saved-holocron')
   need(s.phase==='phase_00'&&s.task==='task_00'&&s.task_index===0&&s.task_relic===slot&&
     s.task_type==='saga_relic_comm_message','saved-task')
   need(s.message===message,'saved-text','exact submitted text',typeof s.message==='string'?'different':null)
   out.authored={kind:'authored',binding:structuredClone(binding),ordinal:s.ordinal,ms:s.ms,proof:s.proof,
     after:a.proof,requestSha,taskType:'Message',slot,saved:true,customText:s.message,phase:s.phase,task:s.task,
     holocron:s.holocron,life:s.life}
 }catch{out.issue??={stage,field:'unavailable-input',expected:'verified '+stage,actual:null}}
 return out
}
