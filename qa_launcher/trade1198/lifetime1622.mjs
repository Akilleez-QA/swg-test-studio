// Comparison only. Studio must first authenticate this exact joint snapshot
// with check_pair and its two signed creation receipts. No identity derivation.
import {isDeepStrictEqual as same} from 'node:util'
const roles=['actor','partner']
const hex=(s,n=64)=>typeof s==='string'&&s.length===n&&/^[a-f0-9]+$/.test(s)&&!/^0+$/.test(s)
const pair=v=>v&&Object.keys(v).length===2&&roles.every(k=>Object.hasOwn(v,k))
const positive=n=>Number.isSafeInteger(n)&&n>0
export function lifetime1622(snapshot,hosts,clock){
 const {grant:g,bindings,births}=structuredClone(snapshot)
 const owners=roles.map(k=>hosts?.[k]),worlds=owners.map(h=>h?.world),inputs=owners.map(h=>h?.input)
 let state='boundPair',first=null,lanes,prior,last
 function require(ok,field){
   if(!ok){first??={phase:state,field};throw Error('gift-lifetime')}
 }
 function sample(q,l){
   require(same(q,g)&&g.ticket==='SWG-1198'&&g.scene==='tatooine'&&
     hex(g.attempt,32)&&hex(g.generation)&&hex(g.build)&&positive(g.openedAt)&&positive(g.expiresAt)&&
     new Set([g.a.actor,g.b.actor,g.a.bag,g.b.bag]).size===4&&g.a.session!==g.b.session&&
     g.a.requestSha!==g.b.requestSha,'grant')
   require(pair(bindings)&&pair(births)&&pair(l)&&l.actor!==l.partner&&
     owners[0]&&owners[1]&&owners[0]!==owners[1]&&worlds[0]!==worlds[1]&&inputs[0]!==inputs[1],'pair')
   require(clock.current(g.attempt)===true,'current')
   for(const field of ['slot','actor','account','profile','creation_receipt_sha'])
     require(births.actor?.[field]!==births.partner?.[field],'duplicate-'+field)
   const rows=roles.map((role,i)=>{
     const h=hosts[role],b=births[role],p=i?g.b:g.a
     require(h===owners[i]&&h.world&&h.world===worlds[i]&&h.input&&h.input===inputs[i]&&
       hex(p.session,32)&&hex(p.requestSha)&&p.tester==='W8'&&p.recipe===(i?'receive1198':'give1198')&&
       p.fresh===true&&p.approved===true&&p.ordinary===true&&
       h.actor===p.actor&&h.session===p.session&&h.generation===g.generation&&
       h.attempt===g.attempt&&h.slot===bindings[role],role+'-owner')
     require(b.status==='created'&&b.roster_confirmed===true&&b.attempt===g.attempt&&
       b.slot===h.slot&&typeof b.slot==='string'&&/^qa(0[1-9]|10)$/.test(b.slot)&&
       Number.isSafeInteger(b.created_ms)&&b.created_ms>=1e12&&b.created_ms<1e13&&
       hex(b.creation_receipt_sha)&&b.creation_receipt_sha===p.birthSha&&hex(b.profile)&&
       typeof b.actor==='string'&&b.actor.startsWith('actor_')&&hex(b.actor.slice(6))&&
       typeof b.account==='string'&&b.account.startsWith('account_')&&hex(b.account.slice(8)),role+'-birth')
     const lane=l[role],v=lane.view()
     require(v?.complete===true&&v.current===true&&v.clear===true&&v.ordinary===true&&
       v.actor===h.actor&&v.session===h.session&&v.generation===g.generation&&
       v.attempt===g.attempt&&v.scene===g.scene&&typeof v.peer==='string'&&v.peer.length>0&&
       positive(v.epoch)&&positive(v.revision)&&positive(v.at)&&v.at>=g.openedAt&&v.at>=b.created_ms,role+'-view')
     const life=[g.a.actor,g.b.actor,p.bag].map(id=>{
       const o=v.index.get(id)
       require(o?.id===id&&o.ready===true&&o.present===true&&o.visible!==false&&positive(o.life),role+'-root')
       return o.life
     })
     require(v.index.get(p.bag).parent===p.actor,role+'-bag')
     const old=prior?.[i]
     if(old)require(lane===old.lane&&v.index===old.index&&v.peer===old.peer&&
       v.epoch===old.epoch&&same(life,old.life)&&v.revision>=old.revision&&
       v.at>=last&&h.world===old.world&&h.input===old.input,role+'-continuity')
     return {lane,index:v.index,peer:v.peer,epoch:v.epoch,revision:v.revision,at:v.at,life,
       world:h.world,input:h.input}
   })
   require(rows[0].peer!==rows[1].peer&&rows[0].index!==rows[1].index,'aliased-views')
   last=clock.now()
   require(positive(last)&&rows.every(x=>x.at<=last)&&last<g.expiresAt&&
      clock.current(g.attempt)===true,'lifetime')
   return rows
 }
 function compare(phase,q,l){
   if(first)return false
   try{
     require(state===phase,'order')
     state='busy'
     prior=sample(q,l)
     if(first)return false
     state=phase==='boundPair'?'verifyFreshPair':'spent'
     return true
   }catch{
     first??={field:'provider'}
     first.phase=phase
     state='spent'
     return false
   }
 }
 return Object.freeze({
   boundPair(q,l){if(!lanes)lanes=l;return compare('boundPair',q,l)},
   verifyFreshPair(q){return compare('verifyFreshPair',q,lanes)},
   issue:()=>structuredClone(first)
 })
}
