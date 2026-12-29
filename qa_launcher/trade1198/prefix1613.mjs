// Pure, synchronous W2 pair1574 callbacks. Studio owns authentication, current
// lifetime and the committed snapshot. No new store, sends or inferred receipts.
import {isDeepStrictEqual as same} from 'node:util'
import {createHash} from 'node:crypto'
import {transcript1198} from './transcript1198.mjs'

const need = ok => { if (!ok) throw Error('unconfirmed-prefix') }
const sha = data => createHash('sha256').update(data).digest('hex')
const tick = n => Number.isSafeInteger(n) && n >= 0

function sealMatches(bytes, frozen) {
  need(bytes instanceof Uint8Array && bytes.length > 0)
  const text = new TextDecoder('utf-8',{fatal:true,ignoreBOM:true}).decode(bytes)
  const decoded = JSON.parse(text)
  need(same(decoded,frozen))
  // JSON.parse collapses duplicate names. Count object members outside string
  // literals as well, preserving original order, whitespace and octets.
  const count = s => (s.match(/"(?:[^"\\]|\\.)*"|:/g) || []).filter(x=>x===':').length
  need(count(text)===count(JSON.stringify(decoded)))
}

export function prefix1613(grant,{originals,tradeFlow}) {
  const g = structuredClone(grant)
  const {ticket,attempt,generation,build,openedAt,expiresAt,a,b} = g
  const tag = ['T1198',attempt,generation,a.requestSha,b.requestSha].join('|')+'|'
  function check(candidate, sealing, supplied) {
    try {
      const records = originals()
      need(Array.isArray(records))
      const n = records.length
      // Host reduces before each of 29 operations, after peer, after the
      // original cast and after refusal. Nothing at pending/checkpoint edges.
      need(sealing ? n===33 : (n>=2 && n<=30) || [32,34,36].includes(n))
      let i=0, at=openedAt
      function take(kind,args={}) {
        const {reservation,request,reply}=records[i++]
        const key=attempt+'/'+i+'/'+kind
        need(reservation.key===key && reply.key===key && same(request,{key,grant:g,kind,args}))
        need(tick(reservation.at) && at<=reservation.at && reservation.at<expiresAt)
        at=reservation.at
        return reply
      }
      const setup=take('setup-used')
      need(setup.bothCurrent===true && setup.give===a.requestSha && setup.receive===b.requestSha)
      const supply=tag+'supply'
      const pair=take('pair-arm',{roles:['a','b'],text:supply})
      need(pair.usedA===supply && pair.usedB===supply)
      const {base,give,receive,baseline,inventory:issued}=pair
      need(give.request_sha===a.requestSha && receive.request_sha===b.requestSha)
      const t={ticket,attempt,generation,build,openedAt,expiresAt,a,b,
               w4:{base,give,receive},baseline,issued,events:[],now:candidate.now}
      for(let step=1;step<=Math.min(n-2,29);step++) {
        const event=records[i].reply.event
        if(event.kind==='sent') {
          const {role,action}=event
          need(role==='a'||role==='b')
          const actor=g[role].actor,target=(role==='a'?b:a).actor
          const args={step,role,actor,target,action,...(action==='offer'?{item:event.item}:{})}
          const sent=take('dispatch',args)
          need(sent.sender===actor && sent.target===target && sent.stockEnabled===true && sent.money===false)
        } else take('observe',{step})
        t.events.push(event)
      }
      function reduce(snapshot) {
        return transcript1198(snapshot,{tradeFlow,verify:x=>same(x,snapshot)})
      }
      if(n>=32) {
        t.peer=take('peer').view
        need(same(t.peer.rows,issued.a.map(item=>({...item,parent:b.bag}))))
      }
      if(n>=33) {
        const frozen={...t,now:records[i].request.args.transcript.now}
        need(at<=frozen.now && frozen.now<=records[i].reservation.at && frozen.now<=candidate.now)
        const {bytes}=take('seal',{transcript:frozen})
        sealMatches(bytes,frozen)
        if(sealing) return supplied instanceof Uint8Array && Buffer.from(bytes).equals(supplied)
            && same(candidate,frozen) && reduce(frozen).state==='peer-complete'
        const proof=sha(bytes)
        const text=tag+[sha(pair.rawA),sha(pair.rawB),proof].join('|')
        const cast=take('cast-arm',{role:'b',text,proof})
        need(cast.onlyReceiver===true && cast.used===text)
        t.transcriptSha=proof
        t.w4.received=cast.row
        t.received=cast.inventory
        if(n===36) {
          need(take('checkpoint-transfer',{proof,receipt:t.received,row:cast.row}).saved===true)
          const later=take('read-refusal',{role:'b',proof})
          t.w4.refused=later.row
          t.challenge=later.challenge
        }
      }
      need(i===n && at<=t.now && same(candidate,t))
      const result=reduce(t)
      if(n===36) return result.transfer===true && result.duplicate===true
      if(n===34) return result.transfer===true && result.duplicate!==true
      if(n===32) return result.state==='peer-complete'
      return result.state==='send'||result.state==='wait'
    } catch { return false }
  }
  return {verifyPrefix:t=>check(t,false),verifyTranscript:(t,bytes)=>check(t,true,bytes)}
}
