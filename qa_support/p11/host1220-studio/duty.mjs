// Observe the existing single ordinary duty transition. No command or placement transport.
import {isDeepStrictEqual as same} from 'node:util'
import {distance} from '../walk.mjs'
import {crossing} from './crossing.mjs'
const need=(v,msg)=>{if(!v)throw Error(msg)}
export function bind247(host){
  const b=structuredClone(host.binding)
  const route=crossing({...host,binding:b})
  let stage=0,last=-1
  function observe(row){
    const seq=['combatant','pvp','declared','landing']
    try{
      need(host.guard()===true&&stage>=0&&stage<seq.length&&row.type===seq[stage]&&
        same(row.binding,b)&&row.current===true&&row.ordinary===true&&
        Number.isSafeInteger(row.cursor)&&row.cursor>last,'scope-or-order')
      need(row.level===90&&row.rank===1&&row.faction==='imperial'&&row.pad===b.pad&&
        row.treePlusPadOnly===true&&row.scriptVerified===true&&row.siteVerified===true&&
        row.duty===(stage<2?'combatant':'declared'),'duty-or-pad')
      if(stage===1)need(row.observedSend===true&&row.command==='pvp','duty-send')
      if(stage>=2)need(row.presenceEligible===true,'presence')
      if(stage===3)need(row.serverObserved===true&&row.parent==='0'&&row.placementCount===1&&
        row.position?.length===3&&row.position.every(Number.isFinite)&&distance(b.path[0],row.position)<.12&&
        b.hqs.every(h=>distance(h.position,row.position)>1500),'arrival')
      last=row.cursor
      stage++
      if(stage===4)return route
    }catch(e){stage=-1;throw e}
  }
  return Object.freeze({observe})
}

// Same exterior movement arguments as palace_peer723. The injected host owns
// the verified peer, pinned message encoder, ordinary emission and observations.
export function bindMeasured247({peer,messages,emit, ...host}){
  const {actor,peer:key,epoch}=host.binding
  let sequence=-1
  function move(q,speed){
    need(host.guard()===true&&peer.key===key&&peer.epoch===epoch&&peer.actor===actor&&
      Number.isFinite(speed)&&speed>=0&&speed<=1.35&&q.cell===0&&Number.isFinite(q.yaw),'motion-owner')
    const stamp=peer.stamp,n=peer.nextCommand()
    need(Number.isInteger(stamp)&&stamp>=0&&stamp<=0xffffffff&&Number.isInteger(n)&&
      n>sequence&&n<=0xffffffff,'motion-clock')
    sequence=n
    const packet=messages.movement(actor,n,stamp,{parent:'0',position:q.position.slice(),yaw:q.yaw},speed)
    need(host.guard()===true&&peer.key===key&&peer.epoch===epoch&&peer.actor===actor,'peer-drift')
    return emit(packet)
  }
  return bind247({...host,move})
}
