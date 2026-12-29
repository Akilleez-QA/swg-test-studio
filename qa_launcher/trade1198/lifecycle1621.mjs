// Only internal to ordinary1617. prefix1613 authenticates the first 28
// against originals and validates the three gift flows before the last read.
import {isDeepStrictEqual as same} from 'node:util'
import {exit1615} from './out1615.mjs'
export function lifecycle1621(grant){
  const g=structuredClone(grant)
  let events,window,spent=false,invalid=false
  const fail=()=>{invalid=true;return false}
  function prefix(t){
    if(invalid||events||spent||t.attempt!==g.attempt||t.generation!==g.generation||
       t.build!==g.build||!same(t.a,g.a)||!same(t.b,g.b)||t.events.length!==28)return fail()
    events=structuredClone(t.events)
    return true
  }
  // Only after W2 consumed the actual message and Studio verified its receipt.
  function last(q,r){
    const e=r.event
    if(invalid||spent||events?.length!==28||!same(q.grant,g)||q.kind!=='observe'||
       q.key!==g.attempt+'/31/observe'||r.key!==q.key||!same(q.args,{step:29})||
       !Number.isSafeInteger(e?.at)||e.at<events[27].at||e.at>=g.expiresAt||
       !same(e,{role:e.role,kind:'complete',attempt:g.attempt,step:29,at:e.at})||
       !['a','b'].includes(e.role))return fail()
    events.push(structuredClone(e))
    const active={a:null,b:null}
    for(const x of events){
      const k=x.role
      if(!['a','b'].includes(k)||active[k]===false)return fail()
      if(x.kind==='begin'){
        if(active[k]!==null||x.partner!==g[k==='a'?'b':'a'].actor)return fail()
        active[k]=true
      }else if(x.kind==='complete'){
        if(active[k]!==true||x.step<27)return fail()
        active[k]=false
      }else if(!['requested','sent','custody','offer','accept','verification','verify'].includes(x.kind))return fail()
    }
    if(active.a!==false||active.b!==false)return fail()
    window={active}
    return true
  }
  const outOfTrade=exit1615(g,(role,v,res)=>{
    const w=window
    if(invalid||!spent||!w||w.res!==res||w.valid()!==true)return null
    const root=w.views[role]
    if(root.index!==v.index||root.clear!==true||v.clear!==true)return null
    return {...root,role,partner:g[role==='a'?'b':'a'].actor,authenticated:true,
      tradeInProgress:w.active[role],reservation:res,events}
  })
  function settle(res,views,valid,read){
    if(invalid||spent||!window||res?.key!==g.attempt+'/32/peer'||valid()!==true)
      throw Error('unconfirmed-trade-lifecycle')
    spent=true
    Object.assign(window,{res,views,valid})
    try{
      const result=read()
      if(valid()!==true)throw Error('stale-trade-lifecycle')
      return result
    }finally{window=null}
  }
  return Object.freeze({prefix,last,outOfTrade,settle})
}
