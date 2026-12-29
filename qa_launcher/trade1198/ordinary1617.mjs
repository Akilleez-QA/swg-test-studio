// One existing joint1590 driver. No launcher, permission, journal or transport.
import {lifecycle1621} from './lifecycle1621.mjs'
import {joint1590} from './joint1590.mjs'
import {attach1613} from './worker1613.mjs'
import {inventory1613} from './inventory1613.mjs'
import {prefix1613} from './prefix1613.mjs'
import {isDeepStrictEqual as same} from 'node:util'

const roles=['actor','partner']
const methods=['current','boundPair','now','verifyFreshPair','verifyReceipt','originals',
  'reserve','commit','arm','retire','inspectPair','retainExit']
function requirePort(value,field){
  if(!value)throw Error('unsupported-1198-'+field)
}
function bind(obj,names){
  return Object.fromEntries(names.map(k=>{
    requirePort(typeof obj?.[k]==='function',k)
    return [k,obj[k].bind(obj)]
  }))
}
export function ordinary1617(grant,port,wire,hosts){
  const g=structuredClone(grant)
  const trusted=bind(port,methods)
  const source=Object.freeze(Object.fromEntries(['tradeEvent','tradeFlow','tradePacket'].map(k=>{
    requirePort(typeof wire?.[k]==='function',k)
    return [k,wire[k]]
  })))
  const local=roles.map(lane=>{
    const h=hosts?.[lane]
    requirePort(typeof h?.slot==='string'&&/^qa(0[1-9]|10)$/.test(h.slot),'slot')
    return Object.freeze({...bind(h,['state','resolve','leave','exit']),slot:h.slot,now:trusted.now})
  })
  requirePort(hosts.actor!==hosts.partner&&local[0].slot!==local[1].slot,'alias')
  const prefix=prefix1613(g,{originals:trusted.originals,tradeFlow:source.tradeFlow})
  const life=lifecycle1621(g)
  let inventory,issued,first
  function need(ok,field){
    if(!ok){first??=field;throw Error('gift-'+field)}
  }
  const control={...trusted,...prefix,
    verifyPrefix(t){
      return prefix.verifyPrefix(t)===true && (t.events.length!==28||life.prefix(t))
    },
    async boundPair(copy,lanes){
      if(inventory||!same(copy,g)||await trusted.boundPair(copy,lanes)!==true)return false
      inventory=inventory1613(g,lanes,{now:trusted.now,outOfTrade:life.outOfTrade})
      return true
    },
    verifyReceipt(q,r){
      if(trusted.verifyReceipt(structuredClone(q),structuredClone(r))!==true)return false
      if(q.kind==='observe'&&q.args.step===29)return life.last(q,r)
      if(q.kind==='pair-arm'){
        need(!issued&&r.inventory?.a?.length===3,'issued')
        issued=structuredClone(r.inventory.a)
      }
      return true
    },
    held:ids=>inventory.held(ids),
    settled(reservation,ids,views,valid){
      const view=life.settle(reservation,views,valid,()=>inventory.settled(reservation,ids))
      need(issued&&view.rows.length===3&&view.bothOut===true,'settled')
      // Carry only the authenticated static identity fields. Every custody
      // field comes from the new W5 observation on the recipient's own index.
      const rows=view.rows.map((row,i)=>{
        const item=issued[i]
        need(item.id===ids[i]&&row.id===item.id&&item.parent===g.a.bag&&
          row.parent===g.b.bag&&row.ready===true&&row.present===true&&row.arrangement===-1,'identity')
        const identity=i<2?{key:item.key,charges:item.charges}:
          {key:item.key,unique:item.unique,temporary:item.temporary}
        need(same({...identity,...row},{...item,parent:g.b.bag}),'static')
        return {...identity,...row}
      })
      return {...view,rows}
    }
  }
  const joint=joint1590(g,control,source)
  const workers=Object.freeze(Object.fromEntries(roles.map((lane,i)=>
    [lane,attach1613(joint.workers[lane],g,lane,local[i])])))
  return Object.freeze({workers,async run(){
    const answer=await joint.run()
    const reason=inventory?.issue()
    // Exclude arbitrary provider exception text from the diagnostic.
    answer.diagnostic.inventory1613=reason?.field==='provider'?{field:'provider',actual:null}:reason??null
    answer.diagnostic.worker1613=roles.map(k=>workers[k].diagnostic())
    answer.diagnostic.join1617=first??null
    return answer
  }})
}
