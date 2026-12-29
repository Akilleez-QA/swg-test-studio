// Pure prefix reducer for the original authenticated W8/W8 ledger.
// No transport, authorizations, tokens, signatures, arm writes or item actions.
import {isDeepStrictEqual as same} from 'node:util'
import {keys,receipt1198} from './receipt1198.mjs'
function need(ok){if(!ok)throw Error('incomplete')}
const pin=(s,n)=>typeof s==='string'&&s.length===n&&/^[0-9a-f]+$/.test(s)&&!/^0+$/.test(s)
const id=s=>typeof s==='string'&&/^[1-9][0-9]{0,18}$/.test(s)&&BigInt(s)<2n**63n
const time=n=>Number.isSafeInteger(n)&&n>=0
export function transcript1198(input,{tradeFlow,verify}){
 let stage='binding'
 try{
  const t=structuredClone(input)
  need(verify(t)===true)
  const {attempt,generation,openedAt,expiresAt,now,events,a,b,baseline,issued,w4}=t
  need(t.ticket==='SWG-1198'&&pin(attempt,32)&&pin(generation,64)&&pin(t.build,t.build?.length)&&
   t.build.length>=12&&t.build.length<=64&&time(openedAt)&&time(expiresAt)&&time(now)&&openedAt<=now&&now<expiresAt)
  need([a,b].every(p=>p.tester==='W8'&&p.fresh===true&&p.ordinary===true&&p.approved===true&&pin(p.session,32))&&a.session!==b.session)
  const {give,receive,base}=w4
  const ids=give.units
  need(Array.isArray(ids)&&ids.length===3&&new Set([a.actor,b.actor,a.bag,b.bag,...ids]).size===7&&
    [a.actor,b.actor,a.bag,b.bag,...ids].every(id))
  function row(r,who,phase){
   need(r.status==='ready'&&r.attempt===attempt&&r.generation===generation&&r.phase===phase&&
    r.actor===who.actor&&r.recipe===(who===a?'give1198':'receive1198')&&r.from===a.bag&&r.to===b.bag&&
    r.nonce===who.session&&pin(r.request_sha,64)&&r.request_sha===(who===a?give:receive).request_sha&&
    time(r.observed_ms)&&r.observed_ms>=openedAt&&r.observed_ms<=now)
   if(phase!=='baseline')need(r.giver===a.actor&&r.receiver===b.actor&&same(r.units,ids))
  }
  row(base,a,'baseline');row(give,a,'issued');row(receive,b,'issued')
  need(give.request_sha!==receive.request_sha&&same(base.a,[])&&same(base.b,[])&&
   time(base.freeA)&&base.freeA>=3&&time(base.freeB)&&base.freeB>=4&&
   base.observed_ms<=Math.min(give.observed_ms,receive.observed_ms))
  need(baseline.at===base.observed_ms&&baseline.freeA===base.freeA&&baseline.freeB===base.freeB&&
   same(baseline.a,[])&&same(baseline.b,[])&&issued.at>=Math.max(give.observed_ms,receive.observed_ms)&&
   time(issued.at)&&issued.at<=now&&issued.normalStatic===true&&same(issued.b,[])&&issued.a.length===3)
  for(const s of [baseline,issued])need(s.complete===true&&s.attempt===attempt&&s.sender===a.bag&&s.recipient===b.bag)
  for(const [j,item] of ids.entries()){
   const o=issued.a[j]
   need(o.id===item&&o.key===keys[j]&&o.parent===a.bag&&o.arrangement===-1&&o.ready===true&&o.present===true&&
    (j<2?o.charges===1:o.unique===true&&o.temporary===true))
  }
  stage='ledger'
  need(Array.isArray(events)&&events.length<=29)
  let at=issued.at
  for(const [i,e] of events.entries()){
   need(e.attempt===attempt&&e.step===i+1&&time(e.at)&&e.at>=at&&e.at<=now)
   at=e.at
   if(i>=7&&i<=12){
    const item=ids[Math.floor((i-7)/2)]
    need(same(e,{attempt,step:i+1,at,item,...(i%2?{role:'a',kind:'sent',action:'offer'}:{role:'b',kind:'offer'})}))
   }else need(e.kind!=='offer'&&e.action!=='offer')
   if(e.kind==='custody')need(!Object.hasOwn(e,'item')&&same(e.items,e.role==='a'?ids:[])&&e.held===true)
  }
  // Every other barrier stays stock. Freeze future item views immediately
  // before their offer until the previous item was echoed by the receiver.
  const states=ids.map((item,j)=>{
   const view=[]
   for(const [i,e] of events.entries()){
    if(i>=7&&i<=12&&Math.floor((i-7)/2)!==j)continue
    const r={...e,step:view.length+1}
    if(r.action==='offer')delete r.item
    if(r.kind==='custody'){delete r.items;r.item=r.role==='a'?item:null}
    view.push(r)
   }
   const out=tradeFlow({case:'gift',attempt,openedAt,expiresAt,
    a:{actor:a.actor,item,approved:true},b:{actor:b.actor,item:null,approved:true}},view,now)
   need(['wait','send','complete'].includes(out.state))
   return out
  })
  if(events.length<13){
   const n=Math.max(0,Math.floor((events.length-7)/2))
   const next=states[n]
   if(next.kind==='offer')return {...next,item:ids[n]}
   return next
  }
  need(states.every(s=>same(s,states[0])))
  if(states[0].state!=='complete')return states[0]
  need(events.length===29)
  stage='peer'
  need(same(t.peer.departed,ids)&&same(t.peer.directB,ids)&&t.peer.bothOut===true&&
   t.peer.rows.length===3&&t.peer.rows.every((o,i)=>o.id===ids[i]&&o.parent===b.bag&&
    o.arrangement===-1&&o.ready===true&&o.present===true)&&time(t.peer.at)&&t.peer.at>=at&&t.peer.at<=now)
  if(!w4.received&&!w4.refused&&!t.received&&!t.challenge)return {state:'peer-complete'}
  stage='read.2'
  row(w4.received,b,'received')
  need(pin(t.transcriptSha,64)&&w4.received.proof===t.transcriptSha&&
   w4.received.observed_ms>=t.peer.at&&t.received.at===w4.received.observed_ms&&
   same(t.received.departed,t.peer.departed)&&same(t.received.directB,t.peer.directB))
  const project=x=>receipt1198(x,{tradeFlow,verify:v=>same(v,x)&&verify(t)===true})
  const partial=project({...t,challenge:null})
  need(partial.transfer===true)
  if(!t.challenge&&!w4.refused)return partial
  try{
   row(w4.refused,b,'refused')
   need(w4.refused.proof===t.transcriptSha&&w4.refused.denial==='unique-denied-null-three-originals'&&
    t.challenge.at===w4.refused.observed_ms)
   return project(t)
  }catch{return partial}
 }catch{return {state:'hold',stage}}
}
