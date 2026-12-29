// Passive ordinary client view only. No subscription, transport or server state claim.
// current is Studio's synchronous authenticated snapshot at the existing peer
// reservation, from the same verified W2 prefix and W8 lane. Never pass a draft.
import {isDeepStrictEqual as same} from 'node:util'
export function exit1615(grant,current){
  const g=structuredClone(grant)
  return function outOfTrade(role,view,reservation){
    try{
      if(!['a','b'].includes(role)||g.ticket!=='SWG-1198'||g.scene!=='tatooine'||
         g.a.actor===g.b.actor||g.a.session===g.b.session||
         reservation?.key!==g.attempt+'/32/peer')return null
      const p=g[role],other=g[role==='a'?'b':'a']
      if(p.tester!=='W8'||p.approved!==true||p.ordinary!==true||p.fresh!==true||
         p.recipe!==(role==='a'?'give1198':'receive1198')||
         view.actor!==p.actor||view.session!==p.session||view.generation!==g.generation||
         view.attempt!==g.attempt||view.scene!==g.scene||view.ordinary!==true||
         view.current!==true||view.epoch!==1||!Number.isSafeInteger(view.revision)||view.revision<1||
         typeof view.peer!=='string'||!view.peer)return null
      const snap=current(role,view,reservation)
      if(!snap||!same(snap.reservation,reservation)||snap.index!==view.index||!view.index||
         snap.peer!==view.peer||snap.epoch!==view.epoch||snap.revision!==view.revision||
         snap.actor!==p.actor||snap.session!==p.session||snap.attempt!==g.attempt||
         snap.generation!==g.generation||snap.role!==role||snap.partner!==other.actor||
         snap.current!==true||snap.authenticated!==true)return null
      // Only a positive observed trade is a known negative. Missing evidence,
      // failed/aborted trades and incomplete processing cannot certify exit.
      if(snap.tradeInProgress===true)return false
      if(snap.tradeInProgress!==false||!Array.isArray(snap.events)||snap.events.length!==29)return null
      let active=null
      for(let i=0;i<snap.events.length;i++){
        const e=snap.events[i]
        if(e.attempt!==g.attempt||e.step!==i+1||!['a','b'].includes(e.role))return null
        if(e.role!==role)continue
        if(active===false)return null
        if(e.kind==='begin'){
          if(active!==null||![4,5].includes(e.step)||e.partner!==other.actor)return null
          active=true
        }else if(e.kind==='complete'){
          if(active!==true||e.step<27)return null
          active=false
        }else if(!['sent','requested','offer','accept','verification','verify','custody'].includes(e.kind))return null
      }
      return active===false?true:null
    }catch{return null}
  }
}
