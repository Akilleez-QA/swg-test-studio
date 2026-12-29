// Passive projection for W6 catch310.after.examine. No request, cache or inventory mutation.
// Studio supplies a verified slice of the original connection, including the live
// pending task at receive time. AttributeListMessage has no echoed request sequence.
import {isDeepStrictEqual as same} from 'node:util'
const positive=n=>Number.isSafeInteger(n)&&n>0
const id=s=>typeof s==='string'&&/^[1-9][0-9]{0,18}$/.test(s)&&BigInt(s)<2n**63n
function need(ok,reason){if(!ok)throw Error('310-examine-'+reason)}
export function examine310(scope,{verified,attributes,slots310}){
 const s=structuredClone(scope)
 need(s&&id(s.actor)&&id(s.fish)&&s.actor!==s.fish&&positive(s.actorLife)&&positive(s.fishLife)&&
  ['attempt','generation','request','connection','cluster','cast','species','planet'].every(k=>
   typeof s[k]==='string'&&s[k].trim()&&!s[k].includes('\0')),'scope')
 const pair=s.species+'_'+s.planet
 need(Object.hasOwn(slots310(s.species,s.planet),'fish_record_type_'+pair),'pair')
 const w=verified()
 need(w?.ordinary===true&&w.matchingInputs===true&&w.complete===true&&w.singleRetrieval===true&&
  w.sameLifetime===true&&same(w.scope,s),'coverage')
 const c=w.caught
 need(c?.kind==='catch'&&same(c.scope,s)&&c.direct===true&&c.retrieved===true&&
  c.actor===s.actor&&c.actorLife===s.actorLife&&c.cast===s.cast&&positive(c.order)&&positive(c.ms),'delivery')
 need(Array.isArray(w.rows)&&w.rows.length===2,'request-count')
 const [request,reply]=w.rows
 let previous=c
 for(const r of w.rows){
  need(r&&positive(r.order)&&r.order>previous.order&&Number.isFinite(r.ms)&&r.ms>=previous.ms,'order')
  need(r.actor===s.actor&&r.actorLife===s.actorLife&&r.fish===s.fish&&r.fishLife===s.fishLife&&
    r.cast===s.cast&&r.direct===true&&r.connection===s.connection,'lifetime')
  previous=r
 }
 need(request.kind==='examine'&&request.sent===true&&request.unique===true&&request.quarantined===false&&
  positive(request.seq)&&request.seq<=0xffffffff&&Number.isFinite(request.due)&&
  request.due===request.ms+5500,'request')
 const p=reply.pending,e=reply.event
 need(reply.kind==='receive'&&reply.ms<request.due&&p?.id===s.fish&&p.life===s.fishLife&&
  p.seq===request.seq&&p.due===request.due&&reply.unique===true,'pending')
 need(e?.type==='attributes'&&e.id===s.fish&&Number.isInteger(e.revision)&&
  e.revision>=-2147483648&&e.revision<=2147483647,'reply')
 const type='@fish_n:'+pair,planet='@planet_n:'+s.planet
 const match=attributes(e.rows,[{key:'type',value:type},{key:'planet',value:planet}])
 need(match==='match'||match==='mismatch','invalid-or-duplicate-rows')
 const rows=new Map(e.rows)
 const out={fish:s.fish,fishLife:s.fishLife,fresh:true,revision:e.revision,
  order:reply.order,elapsedMs:reply.ms-request.ms,geneticsAbsentAnchored:false}
 for(const key of ['type','length','length_genetics','planet']){
  if(rows.has(key))out[key]=rows.get(key)
 }
 // Stock fish.java emits type, length, [length_genetics], planet in sequence.
 // A truncated reply before planet cannot establish absence. Never infer a
 // label from length, records, stored data, or the collection transition.
 const i=e.rows.findIndex(([k])=>k==='type')
 if(!rows.has('length_genetics')&&match==='match'&&e.rows[i+1]?.[0]==='length'&&
  e.rows[i+2]?.[0]==='planet'&&/^[0-9]+[.][0-9]+m$/.test(out.length)){
  const metres=Math.fround(Number(out.length.slice(0,-1)))
  out.geneticsAbsentAnchored=Number.isFinite(metres)&&metres>0&&
   attributes(e.rows,[{key:'length',value:out.length},{key:'length_genetics',absent:true}])==='match'
 }
 return Object.freeze(out)
}
