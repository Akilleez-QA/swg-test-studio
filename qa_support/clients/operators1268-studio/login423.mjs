// Receive only. A page is identified by the complete ordered producer shape in
// noticeStream or the opt-in producer below. No UI actions.
import {noticeStream} from './swg_test_studio/b_notices.mjs'
const classes=new Map([['noHandler','display'],['noHandlerNeeded','quest'],
  ['payCondemnedFees','payment'],['handleSUI','generic'],['handleRewardAnnouncement','veteran'],
  ['ChroniclesTermsOfServiceCompleted','chronicles'],['handleFreeCtsAnnouncement','transfer'],['msgUseTravelCouponSui','voucher']])
const templates=new Map([['Script.messageBox','message'],['Script.listBox','list'],['Script.inputBox','input']])
const max=Math.fround(3.4028234663852886e38)
// player/live_conversions.java expertise version notice. The server schedules
// the change independently. No choice or acknowledgement is sent here.
const resetRows=[
  ...[9,10].map(n=>[5,['',String.fromCharCode(n),'handleSUI'],[]]),
  [3,['Prompt.lblPrompt','Text'],['@spam:expertise_reset_from_changes']],
  [3,['bg.caption.lblTitle','Text'],['@base_player:swg']],
  ...['btnCancel','btnRevert'].flatMap(button=>['Enabled','Visible'].map(
    property=>[3,[button,property],['False']]))
]
const same=(row,values)=>row.length===values.length&&values.every((s,i)=>row[i]===s)
function resetNotice(rows){
  return rows.length===resetRows.length&&resetRows.every(([code,narrow,wide],i)=>
    rows[i]?.code===code&&same(rows[i].narrow,narrow)&&same(rows[i].wide,wide))
}
// player/player_saga_quest.java, handleChroniclesTermsOfService. The
// OK-only page is marked shown on display. This client never acknowledges
// or accepts anything. Match every producer field and retain the page ID.
const chroniclesRows=[
  ...[9,10].map(n=>[5,['',String.fromCharCode(n),'ChroniclesTermsOfServiceCompleted'],[]]),
  [3,['this','autosave'],['false']],[3,['this','Size'],['484,312']],
  [3,['this','Location'],['320,256']],
  [3,['bg.caption.lblTitle','Text'],['@saga_system:pgc_terms_of_service_title']],
  [3,['Prompt.lblPrompt','Text'],['@saga_system:pgc_terms_of_service_text']],
  ...['btnRevert','btnCancel'].flatMap(button=>['Enabled','Visible'].map(
    property=>[3,[button,property],['False']])),
  [3,['btnOk','Text'],['@ok']]
]
function chroniclesNotice(rows){
  return rows.length===chroniclesRows.length&&chroniclesRows.every(([code,narrow,wide],i)=>
    rows[i]?.code===code&&same(rows[i].narrow,narrow)&&same(rows[i].wide,wide))
}
// expertise.displayIntroductionToExpertise uses sui.msgbox, then sets the
// geometry and flushes once. The first update starts at command index zero
// (SuiPageDataServer) and omits subscriptions (SuiPageData.getPageUpdate).
const introProperties=[
  ['Prompt.lblPrompt','Text','@expertise_d:sui_expertise_introduction_body'],
  ['bg.caption.lblTitle','Text','@expertise_d:sui_expertise_introduction_title'],
  ...['btnRevert','btnCancel'].flatMap(k=>['Enabled','Visible'].map(v=>[k,v,'False'])),
  ['btnOk','Text','@ok']
]
const flushedProperties=[...introProperties,['this','autosave','false'],
  ['this','Size','400,225'],['this','Location','200,200']]
function introduction(rows,update){
  const offset=update?0:2,props=update?flushedProperties:introProperties
  return rows.length===props.length+offset&&
    (update||[9,10].every((v,i)=>rows[i].code===5&&rows[i].wide.length===0&&
      same(rows[i].narrow,['',String.fromCharCode(v),'introToExpertise'])))&&
    props.every(([k,v,text],i)=>{
      const row=rows[i+offset]
      return row.code===3&&same(row.narrow,[k,v])&&same(row.wide,[text])
    })
}
export function loginPages({serverClose=false,expertiseReset=false,training915=false}={}){
  const stream=noticeStream(),active=new Map()
  // The extra producer never enters noticeStream's travel receipt path.
  // Reserve its IDs together with all other startup pages, including closes.
  const seen=expertiseReset===true?new Set():null
  const allowIntro=training915===true&&!!seen&&!serverClose
  let introSeen=false,settling=false
  let latest,unanswered,blocked=false,veteranSeen=false,chroniclesSeen=false
  const unresolved=new Set()
  function receive(e,starting){
    const prior=seen?.has(e.page)
    if(seen&&seen.size<=1024)seen.add(e.page)
    if(e.type==='pageClose'&&Number.isInteger(e.page)&&e.page>=0){
      if(settling&&active.get(e.page)==='intro')blocked=true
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
    const kinds=new Set(subscriptions.map(c=>allowIntro&&c.narrow?.[2]==='introToExpertise'
      ?'intro':classes.get(c.narrow?.[2])??'other'))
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
       (seen&&e.page>0x7fffffff)||
       !Array.isArray(e.commands)||rows.some(c=>!Number.isInteger(c?.code)||
         !Array.isArray(c.wide)||!Array.isArray(c.narrow)))return fail('malformed')
    if(e.object!=='0')return fail('object-associated')
    if(e.range!==0)return fail('range-associated')
    if(!Array.isArray(e.location)||!same(e.location,[max,max,max]))
      return fail('location-associated')
    if(seen&&(seen.size>1024||(!update&&prior)))return fail('stale-or-duplicate')
    if(update&&active.get(e.page)==='intro'){
      if(!settling||template!=='message'||!introduction(rows,true))return fail('changed-page')
      settling=false
      latest={inert:true,reason:null,template,callback,event}
      return true
    }
    if(update&&['generic','chronicles'].includes(active.get(e.page)))return fail('changed-page')
    if(!update){
      if(!subscriptions.length)return fail('no-subscription')
      if(kinds.size!==1)return fail('mixed-subscriptions')
      if(subscriptions.length!==2||rows[0]!==subscriptions[0]||rows[1]!==subscriptions[1])
        return fail('subscription-shape')
      if(callback==='other')return fail('unknown-callback')
      if(callback==='intro'){
        if(introSeen)return fail('stale-or-duplicate')
        if(template!=='message'||!introduction(rows,false))return fail('producer-mismatch')
        introSeen=settling=true
        active.set(e.page,callback)
        latest={inert:false,reason:'incomplete',template,callback,event}
        return false
      }
      if(seen&&callback==='chronicles'){
        if(chroniclesSeen)return fail('stale-or-duplicate')
        if(template!=='message'||!chroniclesNotice(rows))return fail('producer-mismatch')
        chroniclesSeen=true
        active.set(e.page,callback)
        latest={inert:true,reason:null,template,callback,event}
        return true
      }
      if(seen&&callback==='generic'&&template==='message'&&resetNotice(rows)){
        active.set(e.page,callback)
        latest={inert:true,reason:null,template,callback,event}
        return true
      }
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
  // This projection contains fixed categories only. Never copy UI data,
  // identifiers, callback text or exception details to the case report.
  function summary(){
    if(!blocked||!latest?.reason)return
    const {reason,template,callback,event}=latest
    return {reason,template,callback,event}
  }
  return {receive,summary,diagnostic:()=>latest&&{...(!blocked&&[...active.values()].includes('veteran')?unanswered:latest)},
    pending:()=>[...active.values()].includes('veteran'),blocked:()=>blocked||settling,
    settling:()=>settling&&!blocked}
}
