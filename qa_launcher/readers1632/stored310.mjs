import {isDeepStrictEqual as same} from 'node:util'
// Private only. Lifetime and cast are supplied by the trusted retrieval witness,
// never manufactured from the fish id, current inventory, name or Examine.
export function stored310(scope,{verified,retainPrivate}){
  const s=structuredClone(scope)
  const w=verified()
  const id=v=>typeof v==='string'&&/^[1-9][0-9]{0,18}$/.test(v)&&BigInt(v)<2n**63n
  const pos=v=>Number.isSafeInteger(v)&&v>0
  const hold=reason=>({reason,stored:null})
  if(!w||!same(w.scope,s)||!id(s.actor)||!id(s.fish)||s.actor===s.fish||
     !pos(s.actorLife)||!pos(s.fishLife)||!['attempt','request','generation','connection','cluster','cast','species','planet']
       .every(k=>typeof s[k]==='string'&&s[k].length&&!s[k].includes('\0'))||
     !['ordinary','matchingInputs','sameLifetime','singleRetrieval','direct','retrieved','atRetrieval']
       .every(k=>w[k]===true)||!pos(w.order)||!pos(w.ms))return hold('retrieval-scope')
  if(retainPrivate(structuredClone(w))!==true)return hold('retention')
  const r=w.row
  if(!r)return hold(['310-ordinary-owner','310-owner-inventory','310-original-fish'].includes(w.error)?w.error:'observation')
  if(w.error!=null)return hold('ambiguous-observation')
  for(const [k,v] of Object.entries({actor:s.actor,fish:s.fish,pair:s.species+'_'+s.planet,planet:s.planet,area:s.planet})){
    if(!Object.hasOwn(r,k)||r[k]==null)return hold('missing-'+k)
    if(r[k]!==v)return hold('crossed-'+k)
  }
  const lengthBits=typeof r.lengthBits==='string'&&/^(0|[1-9][0-9]{0,9})$/.test(r.lengthBits)&&
    Number(r.lengthBits)<=4294967295?Number(r.lengthBits):null
  const eligible=r.tableError==null&&['true','false'].includes(r.eligible)?r.eligible==='true':null
  const stored={fish:r.fish,fishLife:s.fishLife,pair:r.pair,planet:r.planet,lengthBits,eligible}
  return {reason:lengthBits===null?'lengthBits':eligible===null?'eligible':null,stored}
}
