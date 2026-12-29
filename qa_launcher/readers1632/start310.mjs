// Passive starting facts. No remediation commands or post-catch claims.
import {isDeepStrictEqual as same} from 'node:util'
export function start310(scope,{verified,owner310,retainPrivate}){
  const s=structuredClone(scope),w=verified()
  if(!w||!same(w.scope,s)||!['attempt','request','connection','cluster','generation','cast','species','planet']
     .every(k=>typeof s[k]==='string'&&s[k].length&&!s[k].includes('\0'))||
     typeof s.actor!=='string'||!(/^[1-9]\d{0,18}$/).test(s.actor)||BigInt(s.actor)>=2n**63n||
     !Number.isSafeInteger(s.actorLife)||s.actorLife<1||!['ordinary','sameLifetime','matchingInputs','beforeCast']
     .every(k=>w[k]===true))throw Error('310-start-scope')
  const pair=s.species+'_'+s.planet
  const snap=w.snapshot
  const slots=owner310(s.species,s.planet,snap?.reason===null?snap.field17:null)
  const unknown=[],different=[],gaps=[]
  function check(key,v,want){
    if(v==null)unknown.push(key)
    else if(v!==want)different.push({key,actual:v,expected:want})
  }
  const total=slots.fish_record_total
  check('fish_record_total',total,4)
  const totals={}
  for(const [name,prefix,n] of [['type','fish_record_type_',10],['planet','fish_record_planet_',7]]){
    const keys=Object.keys(slots).filter(k=>k.startsWith(prefix))
    if(keys.length!==n||!keys.includes(prefix+pair))throw Error('310-start-layout')
    totals[name]=keys.every(k=>[0,1].includes(slots[k]))?keys.reduce((a,k)=>a+slots[k],0):null
    for(const key of keys){
      const required=key!==prefix+pair
      check(key,slots[key],Number(required))
      if(required&&slots[key]===0)gaps.push(key)
    }
  }
  for(const key of Object.keys(slots).filter(k=>k.startsWith('bdg_')))check(key,slots[key],0)
  // Same verified scope, no direct feed from an untrusted client. Missing
  // record/claims observations remain separate from measured owner gaps.
  const prior=w.prior
  if(prior&&prior.pair!==pair)throw Error('310-start-record-pair')
  const flag=x=>x==='true'?true:x==='false'?false:null
  check('eligible',flag(prior?.eligible),true)
  check('record.present',flag(prior?.present),true)
  let record=null
  if(prior?.present==='true'){
    const bits=prior.lengthBits
    if(typeof bits==='string'&&/^[1-9]\d{0,9}$/.test(bits)&&Number(bits)<=4294967295){
      const b=new DataView(new ArrayBuffer(4));b.setUint32(0,Number(bits))
      const v=b.getFloat32(0)
      if(Number.isFinite(v)&&v>0)record=v
    }
    if(record===null)unknown.push('record.length')
    else check('record.room',flag(prior.room),true)
  }
  // W11 owns parsing, preservation and attribution. Only presence is used.
  for(const k of ['fish_record_type_'+s.species,'fish_record_planet_'+s.planet]){
    const present=w.firsts?.[k]
    check('prior.'+k,typeof present==='boolean'?present:null,true)
  }
  const result={total,...totals,gaps,unknown,different,record,ownerReason:snap?.reason??null}
  if(retainPrivate(structuredClone({scope:s,slots,prior,firsts:w.firsts,result}))!==true)
    throw Error('310-start-retain')
  return result
}
