// Receive only. A page is identified by the complete ordered producer shape in
// noticeStream, never by callback, caption or template alone. No UI actions.
import {noticeStream} from './swg_test_studio/b_notices.mjs'
const classes=new Map([['noHandler','display'],['noHandlerNeeded','quest'],
  ['payCondemnedFees','payment'],['handleSUI','generic'],['handleRewardAnnouncement','veteran'],
  ['handleFreeCtsAnnouncement','transfer'],['msgUseTravelCouponSui','voucher']])
const templates=new Map([['Script.messageBox','message'],['Script.listBox','list'],['Script.inputBox','input']])
const max=Math.fround(3.4028234663852886e38)
export function loginPages({serverClose=false}={}){
  const stream=noticeStream(),active=new Map()
  let latest,unanswered,blocked=false,veteranSeen=false
  const unresolved=new Set()
  function receive(e,starting){
    if(e.type==='pageClose'&&Number.isInteger(e.page)&&e.page>=0){
      // Only an unsolicited server close for the exact outstanding page
      // can end a pre-issue block. A stopped action stays stopped.
      if(serverClose&&unresolved.delete(e.page)&&!unresolved.size)blocked=false
      active.delete(e.page)
      stream.receive(e,false)
      return true
    }
    if(blocked){
      unresolved.add(e.page)
      return false
    }
    const template=templates.get(e.template)??'other'
    const update=e.update===true,event=update?'update':'create'
    const rows=Array.isArray(e.commands)?e.commands:[]
    const subscriptions=rows.filter(c=>c?.code===5)
    const kinds=new Set(subscriptions.map(c=>classes.get(c.narrow?.[2])??'other'))
    const callback=kinds.size>1?'mixed':kinds.size?[...kinds][0]:update?active.get(e.page)??'none':'none'
    const fail=reason=>{
      latest={inert:false,reason,template,callback,event}
      unresolved.add(e.page)
      blocked=true
      return false
    }
    if(!starting)return fail('after-action')
    if(e.unsupported)return fail('unsupported-decode')
    if(e.type!=='page'||!Number.isInteger(e.page)||e.page<0||typeof e.update!=='boolean'||
       !Array.isArray(e.commands)||rows.some(c=>!Number.isInteger(c?.code)||
         !Array.isArray(c.wide)||!Array.isArray(c.narrow)))return fail('malformed')
    if(e.object!=='0')return fail('object-associated')
    if(e.range!==0)return fail('range-associated')
    if(!Array.isArray(e.location)||e.location.length!==3||!e.location.every(x=>x===max))
      return fail('location-associated')
    if(!update){
      if(!subscriptions.length)return fail('no-subscription')
      if(kinds.size!==1)return fail('mixed-subscriptions')
      if(subscriptions.length!==2||rows[0]!==subscriptions[0]||rows[1]!==subscriptions[1])
        return fail('subscription-shape')
      if(callback==='other')return fail('unknown-callback')
      if(!['display','quest','veteran'].includes(callback))return fail('consequential')
      if(template!==(callback==='veteran'?'list':'message'))return fail('template-mismatch')
      if(callback==='veteran'&&veteranSeen)return fail('stale-or-duplicate')
    }else if(!active.has(e.page))return fail('unbound-update')
    try{stream.receive(e,false)}
    catch{return fail(stream.fault()?.reason??'malformed')}
    active.set(e.page,callback)
    if(callback==='veteran')veteranSeen=true
    // A reminder is an unanswered, independent list. It is never an inert
    // message and never authorizes a reply, reward selection or a browser.
    latest={inert:callback!=='veteran',reason:null,template,callback,event}
    if(callback==='veteran')unanswered=latest
    return true
  }
  return {receive,diagnostic:()=>latest&&{...(!blocked&&[...active.values()].includes('veteran')?unanswered:latest)},
    pending:()=>[...active.values()].includes('veteran'),blocked:()=>blocked}
}
