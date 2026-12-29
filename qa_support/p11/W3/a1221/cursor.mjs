// Offline adapter. Only authenticated, complete synchronous snapshots from the
// single game-thread Window may be supplied. No IO, gameplay, or authority.
import {isDeepStrictEqual as same} from 'node:util'
const need = v => {if(!v) throw Error('unverified-award-stream')}
const hex = (s,n)=>typeof s==='string'&&s.length===n&&/^[a-f0-9]+$/.test(s)&&!/^0+$/.test(s)
const decimal = s=>typeof s==='string'&&/^(0|-?[1-9][0-9]{0,18})$/.test(s)&&
  BigInt.asIntN(64,BigInt(s))===BigInt(s)
const sources=[null,null,'grantGcwPointsToRegion','FactionalPresence']
export function award247(binding){
  const b=structuredClone(binding)
  const {attempt,generation,build,authorization_sha,actor,region}=b
  const scope={attempt,generation,build,authorization_sha,actor,region}
  need(b.recipe==='gcw247pad248'&&b.scene==='tatooine'&&hex(attempt,32)&&
    [generation,build,authorization_sha].every(s=>hex(s,64))&&
    typeof actor==='string'&&/^[1-9][0-9]{0,18}$/.test(actor)&&BigInt(actor)<2n**63n&&
    typeof region==='string'&&/^[a-zA-Z0-9_.-]{1,96}$/.test(region))
  let phase='outside', serial=0, prefix=[], cut=null
  function sample(x,mark='frame'){
    try {
      need(phase!=='held'&&phase!=='closed'&&same(x.scope,scope)&&
        x.complete===true&&x.serial===serial+1&&x.serial<=4096&&
        Number.isSafeInteger(x.used)&&x.used>=prefix.length&&x.used<=64&&
        Array.isArray(x.rows)&&x.rows.length===x.used)
      for(let i=0;i<x.used;i++){
        const r=x.rows[i]
        need(Array.isArray(r)&&r.length===7&&r[0]===i+1&&[0,1,2,3].includes(r[1]))
        if(i<prefix.length){need(same(r,prefix[i]));continue}
        for(let j=2;j<7;j++) need(decimal(r[j]))
        if(r[1]<2) need(r.slice(2).every(s=>s==='0'))
        else need(BigInt(r[2])>0n&&BigInt(r[2])<2147483648n&&
          BigInt(r[4])>=0n&&BigInt(r[4])<2147483648n&&
          BigInt(r[2])+BigInt(r[3])+BigInt(r[5])===BigInt(r[6]))
      }
      if(phase==='pad') need(x.used===cut)
      if(mark==='outside-select'){need(phase==='outside');cut=x.used;phase='pad'}
      else if(mark==='inside-page'){need(phase==='pad');phase='inside'}
      else if(mark==='end'){need(phase==='inside');phase='closed'}
      else need(mark==='frame')
      prefix=structuredClone(x.rows)
      serial=x.serial
      return x.used
    }catch(e){phase='held';throw e}
  }
  function window(rows,first,last){
    const records=[]
    let complete=true
    for(const [n,k,...fields] of rows){
      if(k===0) complete=false
      if(k>=2) records.push([n,['QA247','imperial',region,sources[k],actor,...fields].join(' ')])
    }
    need(records.length<=32)
    return {first,last,complete,records}
  }
  function stream(){
    need(phase==='closed')
    const outside=window(prefix.slice(0,cut),0,cut)
    // A zero-length tail has no actual inclusive inside bounds.
    const inside=prefix.length===cut?null:window(prefix.slice(cut),cut+1,prefix.length)
    return {binding:structuredClone(b),mode:'qa',outside,inside}
  }
  return Object.freeze({sample,stream})
}
