// SWG-801 / SWG-798, one authenticated 2011 buyer. A1658 synchronous
// control contract. Only the supervisor can reserve and dispatch a control.
import {isDeepStrictEqual as same} from 'node:util'
import {createHash} from 'node:crypto'
const sha=p=>createHash('sha256').update(p).digest('hex')
const pin=s=>typeof s==='string'&&/^[a-f0-9]{64}$/.test(s)&&!/^0+$/.test(s)
const pos=n=>Number.isSafeInteger(n)&&n>0
const copy=a=>({...a,packet:Buffer.from(a.packet)})
export function shop1669(preflight,{io,wire,sui,localize,empire1661}){
 const pre=structuredClone(preflight),{binding:g,buyer}=pre
 const attempts=[],controls=new Set()
 let stage='setup',busy=false,issue=null,held=null,lives,confirmed=[],debit=0
 let kind='selection',last=buyer.observed_ms,started=false
 function need(ok,field,expected=true,actual=null){
   if(!ok){issue??={stage,kind,field,expected,actual,at:last};throw Error('shop1669-'+field)}
 }
 need(g.ordinary===true&&buyer.active===true&&buyer.year==='2011'&&pos(last)&&
   buyer.room>=10&&buyer.total>=4620&&buyer.actor===g.actor&&buyer.bag===g.bag&&buyer.vendor===g.vendor,'buyer')
 function run(step,fn){
   if(issue)return false
   if(busy){issue={stage,kind,field:'reentry',at:last};return false}
   stage=step;busy=true
   try{fn();return !issue}catch{issue??={stage,kind,field:'provider-or-format',at:last};return false}
   finally{busy=false}
 }
 function reduce(w){
   const r=empire1661(pre,{verified:()=>w,wire,sui,localize})
   need(same(r.confirmed.slice(0,confirmed.length),confirmed),'changed-settlement')
   return r
 }
 function match(record,a){
   need(a?.sent===true&&record?.kind===a.kind&&record.ordinal===a.ordinal&&
     record.pid===a.pid&&record.opened===a.opened&&record.reference===a.reference&&
     a.packet.equals(record.packet),'unmatched-'+a?.kind)
 }
 function retain(r){
   confirmed=structuredClone(r.confirmed)
   debit=r.debit
 }
 function intent(){
   const w=io.verified(),r=reduce(w)
   if(!started){retain(r);started=true}
   const i=confirmed.length
   need(i<10&&r.confirmed.length===i&&r.issue?.stage===kind&&r.issue?.field==='required-record'&&
     r.issue.actual===null&&w.pages.length===i+1&&w.sales.length===i+1,'prefix',kind,r.issue?.field??null)
   const t=w.sales[i],q=kind==='quantity',page=q?t.prompt:w.pages[i]
   need(!Object.hasOwn(t,'quantity')&&!Object.hasOwn(t,'after')&&
     (q||(!Object.hasOwn(t,'selection')&&!Object.hasOwn(t,'prompt'))),'unspent')
   if(q)match(t.selection,attempts.findLast(a=>a.kind==='selection'))
   const c=io.current(),now=io.now()
   need(c.uncertain===false,'unresolved-submission')
   need(pos(now)&&now>=last,'clock')
   last=now
   const roots=[c.actorLife,c.vendorLife,c.bagLife]
   lives??=roots
   need(same(c.binding,g)&&c.current===true&&c.ordinary===true&&c.clear===true&&c.exclusive===true&&
     c.contact===true&&roots.every(pos)&&same(roots,lives)&&Number.isFinite(c.distance)&&
     c.distance>=0&&c.distance<=10&&c.active===true&&c.year==='2011','contact')
   need(pos(c.pageLife)&&c.pid===page.pid&&c.opened===page.proof&&c.currentPage===true&&
     c.enabled===true&&c.visible===true&&c.shots===1&&pin(c.control)&&!controls.has(c.control)&&
     c.before===t.before.proof&&pos(c.deadline)&&last<c.deadline&&pos(c.room)&&c.room>=10-i,'control')
   const reference=c.reference
   need(r.offers.some(o=>o.key===reference)&&!confirmed.some(a=>a.key===reference)&&
     t.before.cash+t.before.bank>=4620-debit,'remaining-offer')
   const e=wire.parseWorld(page.packet,{id:g.actor}),state=sui.buildPage(e,undefined,localize)
   const ok=state.view.buttons?.filter(b=>b.role==='ok'&&!b.disabled)
   need(ok?.length===1&&!state.view.disabled,'ok')
   const row=q?undefined:page.references.indexOf(reference)
   if(q)need(reference===t.selection.reference&&page.tokenChosen===reference&&
     page.selection===t.selection.proof&&state.view.input,'charge-target')
   else need(row>=0&&state.view.list&&state.options.has(String(row)),'row')
   const a=sui.pageValues(state,q?{event:ok[0].event,value:'1'}:{event:ok[0].event,row})
   const p=state.subscriptions[a.index].props
   need(a.close&&new Set(p).size===p.length&&a.values[p.indexOf(q?'txtinput.localtext':'list.lstlist.selectedrow')]===
     (q?'1':String(row))&&(!p.includes('this.otherpressed')||a.values[p.indexOf('this.otherpressed')]==='false'),'choice')
   return {kind,reference,opened:page.proof,pid:page.pid,source:sha(page.packet),pageLife:c.pageLife,
     actorLife:c.actorLife,bagLife:c.bagLife,vendorLife:c.vendorLife,control:c.control,deadline:c.deadline,
     before:t.before.proof,active:true,...(q?{selection:t.selection.proof,charges:1}:{row}),
     floor:Math.max(page.ordinal,t.before.ordinal),packet:wire.pageResponse(page.pid,a.index,a.values)}
 }
 function open(){
   return run('open',()=>{
     need(!held&&['selection','quantity'].includes(kind),'order')
     held=intent()
   })
 }
 function submit(){
   return run('submit',()=>{
     need(held&&same(intent(),held)&&!issue,'changed-control')
     stage='reservation'
     const a={...held,ordinal:null,sent:null}
     attempts.push(a)
     const order=io.spend(copy(a))
     need(pos(order)&&order>held.floor,'reservation')
     a.ordinal=order
     need(!issue&&same(intent(),held)&&!issue,'changed-after-reserve')
     controls.add(held.control);held=null
     stage='dispatch';a.selected_ms=last
     need(io.sendRaw(Buffer.from(a.packet))===true,'dispatch-uncertain')
     a.sent=true
     kind=kind==='selection'?'quantity':'settlement'
   })
 }
 function settle(){
   return run('settle',()=>{
     need(!held&&kind==='settlement','order')
     const w=io.verified(),i=confirmed.length,r=reduce(w)
     if(r.confirmed.length!==i+1&&r.issue)need(false,'receipt-'+r.issue.field,r.issue.expected,r.issue.actual)
     need(w.sales.length===i+1&&w.pages.length>=i+1&&w.pages.length<=i+2&&r.confirmed.length===i+1&&
       (i===9?r.issue===null:['page','snapshot'].includes(r.issue?.stage)&&r.issue.field==='required-record'),
       'settled-prefix',i+1,r.confirmed.length)
     match(w.sales[i].selection,attempts.at(-2));match(w.sales[i].quantity,attempts.at(-1))
     retain(r)
     kind=confirmed.length===10?'complete':'selection'
   })
 }
 return Object.freeze({open,submit,settle,stop(){issue??={stage,kind,field:'invalidated',at:last}},
   read:()=>({kind,issue:structuredClone(issue),confirmed:structuredClone(confirmed),debit,
     attempts:attempts.map(copy),pending:held?{pid:held.pid,opened:held.opened,deadline:held.deadline}:null})})
}
