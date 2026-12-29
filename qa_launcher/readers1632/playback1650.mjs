// Passive private SWG-1200 join. No renderer, packet generation, send or logging.
// Studio binds the original W9 result to its verified after record and supplies
// an exclusive same-connection Message task window. Never populate from playback.
import {createHash} from 'node:crypto'
import {isDeepStrictEqual as same} from 'node:util'
const id=x=>typeof x==='string'&&/^[1-9][0-9]{0,18}$/.test(x)&&BigInt(x)<2n**63n
const pin=(x,n=64)=>typeof x==='string'&&x.length===n&&/^[a-f0-9]+$/.test(x)&&!/^0+$/.test(x)
const pos=n=>Number.isSafeInteger(n)&&n>0
const str=x=>typeof x==='string'&&x.isWellFormed()&&x.trim().length>0&&!x.includes('\0')
// Slot -> category appearance, resolved sharedTemplate, first collection bit.
// Paths relative to object/mobile, .iff implicit. See checkPlayback1650.
const catalog=new Map([
 ['relic_comm_chewbacca',['chewbacca','shared_chewbacca',21826]],
 ['relic_comm_wedge',['wedge_antilles','shared_wedge_antilles',22097]],
 ['relic_comm_jarjar',['gungan_male','shared_gungan_male',22103]],
 ['relic_comm_watto',['watto','shared_watto',22109]],
 ['relic_comm_hk47',['som/hk47','som/shared_hk47',22115]],
 ['relic_comm_lando',['lando','shared_lando',22121]],
 ['relic_comm_bossk',['bossk','shared_bossk',22127]],
 ['relic_comm_bibfortuna',['bib_fortuna','shared_bib_fortuna',22133]],
 ['relic_comm_ackbar',['dressed_ackbar','shared_dressed_ackbar',22139]],
 ['relic_comm_chirpa',['ewok_loveday_chief','shared_ewok_loveday_chief',22145]],
 ['relic_comm_figrin',['dressed_tatooine_figrin_dan','shared_dressed_tatooine_figrin_dan',22151]],
 ['relic_comm_nym',['nym','shared_nym',22157]],
 ['relic_comm_meatlump_king',['meatlump_king_static','shared_meatlump_king_static',22163]],
 ['relic_comm_captain_piett',['dressed_imperial_officer_firmus_piett','shared_dressed_imperial_officer_firmus_piett',22175]],
 ['relic_comm_4lom',['4lom','shared_4lom',22181]],
 ['relic_comm_boss_nass',['boss_nass','shared_boss_nass',22193]],
 ['relic_comm_lady_valarian',['lady_valarian','shared_lady_valarian',22199]],
 ['relic_comm_mara_jade',['mara_jade_empire_day','shared_mara_jade_empire_day',22205]],
 ['relic_comm_3p0',['3po_protocol_droid','shared_3po_protocol_droid',22211]],
 ['relic_comm_gethzerion',['gethzerion','shared_gethzerion',22217]],
 ['relic_comm_max_rebo',['max_rebo','shared_max_rebo',22223]],
 ['relic_comm_sy_snoodles',['sy_snootles','shared_sy_snootles',22229]],
 ['relic_comm_salacious_crumb',['salacious_crumb','shared_salacious_crumb',22235]],
 ['relic_comm_bbp',['incubator_mutation_comm_03','shared_incubator_mutation_comm_03',22241]],
])
const path=name=>'object/mobile/'+name+'.iff'
export function playback1650(binding,{verified,decodeComm,opcode}){
 const out={status:'incomplete',issue:null,elapsedMs:null,chronicles:null,speakerMatches:null,textMatches:null}
 let phase='scope'
 function need(ok,field){
  if(!ok){out.issue={phase,field};throw Error('incomplete')}
 }
 try{
  const {actor,bag,attempt,session,generation,build,dataSha}=binding
  need(id(actor)&&id(bag)&&actor!==bag&&pin(attempt,32)&&[session,generation,build,dataSha].every(x=>pin(x))&&
   binding.ordinary===true&&binding.novice===true,'binding')
  const w=verified()
  need(same(w.binding,binding)&&w.complete===true&&w.matchingInputs===true&&w.exclusive===true,'verified-window')
  phase='acquisition'
  const {receipt:r,after}=w
  need(r.issue===null&&same(r.scope,{attempt,generation,build,dataSha})&&r.quality===1&&pin(r.selection)&&
   pin(r.delta?.after)&&after.proof===r.delta.after&&after.kind==='after'&&same(after.binding,binding)&&
   pos(after.ordinal)&&pin(r.sender?.proof)&&pin(r.delta.before),'receipt1642')
  const {slot,key,begin,end}=r.sender, row=catalog.get(slot)
  need(row&&key==='saga_'+slot&&row[2]===begin&&end===begin+5&&after.slot===slot&&after.key===key&&
   after.raw===r.raw[1]&&after.before===r.delta.before&&after.authoritative===true,'sender-slot')
  const proofs=new Set([r.sender.proof,r.delta.before,r.delta.after])
  need(proofs.size===3,'receipt-proof')
  let last=after.ordinal,time=-1
  function take(e,kind){
   phase=kind
   need(e?.kind===kind&&same(e.binding,binding)&&pin(e.proof)&&!proofs.has(e.proof)&&
    pos(e.ordinal)&&e.ordinal>last&&Number.isSafeInteger(e.ms)&&e.ms>=time,'continuity')
   proofs.add(e.proof);last=e.ordinal;time=e.ms
  }
  phase='submission'
  const t=w.author?.submission
  need(w.author?.issue===null&&t&&['actor','attempt','generation','build','session','dataSha'].every(k=>t[k]===binding[k])&&
   t.after===after.proof&&t.key===key&&t.slot===slot&&pin(t.requestSha)&&pos(t.ordinal)&&t.ordinal>last,'author1650')
  need(str(t.message)&&/^[\x01-\x7f]+$/.test(t.message)&&
   createHash('sha256').update(t.message,'ascii').digest('hex')===t.messageSha,'submitted-text')
  last=t.ordinal
  const {authored:a,activated:b}=w
  take(a,'authored')
  need(a.after===after.proof&&a.taskType==='Message'&&a.slot===slot&&a.saved===true&&
   a.requestSha===t.requestSha&&str(a.phase)&&str(a.task)&&id(a.holocron)&&![actor,bag].includes(a.holocron)&&pos(a.life),'saved-message')
  take(b,'activated')
  need(b.authored===a.proof&&b.phase===a.phase&&b.task===a.task&&b.holocron===a.holocron&&
   b.life===a.life&&b.recipient===actor&&b.slot===slot,'same-task')
  need(b.appearance===path(row[0])&&b.sharedTemplate===path(row[1]),'effective-appearance')
  const expected=opcode(path(row[1]))
  need(pos(expected)&&expected<=0xffffffff,'appearance-crc')
  phase='delivery'
  need(Array.isArray(w.messages)&&w.messages.length===1,'single-comm')
  const e=w.messages[0]
  take(e,'delivery')
  need(e.activated===b.proof&&e.holocron===b.holocron&&e.life===b.life&&e.recipient===actor&&
   Buffer.isBuffer(e.packet),'inbound-binding')
  out.elapsedMs=e.ms-b.ms
  let decoded
  try{decoded=decodeComm(e.packet,{holocron:b.holocron,recipient:actor})}catch{need(false,'unsupported-or-unbound-comm')}
  need(typeof decoded?.chronicles==='boolean'&&Number.isInteger(decoded.appearance)&&
   decoded.appearance>=0&&decoded.appearance<=0xffffffff&&typeof decoded.text==='string','comm-fields')
  out.chronicles=decoded.chronicles
  out.speakerMatches=decoded.appearance===expected
  out.textMatches=decoded.text===t.message
  const failed=['chronicles','speakerMatches','textMatches'].find(k=>!out[k])
  if(failed){out.status='difference';out.issue={phase,field:failed}}
  else out.status='delivery-matched'
 }catch{out.issue??={phase,field:'missing-or-unreadable'}}
 return out
}
