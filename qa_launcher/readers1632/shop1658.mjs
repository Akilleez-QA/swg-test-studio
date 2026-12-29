// One preflighted buyer. No page opening, dialog navigation or event operations.
import {createHash} from 'node:crypto'
import {isDeepStrictEqual as same} from 'node:util'
const sha=b=>createHash('sha256').update(b).digest('hex')
const pin=v=>typeof v==='string'&&/^[a-f0-9]{64}$/.test(v)&&!/^0+$/.test(v)
const pos=v=>Number.isSafeInteger(v)&&v>0
const fountain='st_pr_eqp_loveday_ewok_fountain'
const categories=['prop','persisted_effect','immediate_effect','combat_npc','flavor_npc']
const tags=['pr','pe','ie','cn','fn']
const byId=items=>items.slice().sort((a,b)=>a.id.localeCompare(b.id))
export function shop1658(preflight,{wire,sui,localize,fountain1655,pricesTab,io}){
 const {binding:g,buyer}=structuredClone(preflight)
 const attempts=[]
 let page,issue,busy=false,last=buyer.observed_ms,stage='binding'
 function need(ok,field,expected=true,actual=null){
   if(!ok){issue??={stage,field,expected,actual,at:last};throw Error('shop1658-'+field)}
 }
 need(g.ordinary===true&&pin(g.dataSha)&&pin(g.session)&&pin(g.generation)&&pin(g.build)&&typeof g.attempt==='string'&&/^[a-f0-9]{32}$/.test(g.attempt)&&buyer.actor===g.actor&&buyer.vendor===g.vendor&&buyer.bag===g.bag&&
   buyer.active===true&&pos(last)&&sha(pricesTab)==='3afda391d34d0595cde2ab59feb76320b82d0bb628cd61b02e0c9a090da0af95','setup')
 const prices=new Map(pricesTab.toString('utf8').trim().split(/\r?\n/).map(x=>x.split('\t')))
 need(prices.size===20&&Number(prices.get(buyer.staleKey))===buyer.staleCost,'catalog')
 function once(name,fn){
   if(issue)return false
   if(busy){issue={stage,field:'reentry',at:last};return false}
   busy=true;stage=name
   try{fn();return !issue}catch{issue??={stage,field:'provider-or-format',at:last};return false}
   finally{busy=false}
 }
 function current(stale,held){
   const c=io.current(),t=io.now()
   need(same(c.binding,g)&&c.current===true&&c.ordinary===true&&c.clear===true&&c.exclusive===true&&
     c.contact===true&&c.vendorLife===held.vendorLife&&c.actorLife===held.actorLife&&c.bagLife===held.bagLife&&
     Number.isFinite(c.distance)&&c.distance>=0&&c.distance<=10,'contact')
   need(c.pid===held.pid&&c.opened===held.opened&&c.pageLife===held.pageLife&&c.currentPage===true&&
     c.control===held.control&&c.enabled===true&&c.visible===true&&c.shots===1&&c.active===!stale,'current-control')
   need(pos(t)&&t>=last&&t<held.deadline&&c.deadline===held.deadline,'deadline',held.deadline,t)
   last=t
   return c
 }
 function open(){
   return once('open',()=>{
     const n=attempts.length
     need(n<2&&!page&&(!n||attempts[0].sent===true),'order')
     const o=io.listing(),c=io.current(),key=n?buyer.staleKey:fountain
     need(same(o.binding,g)&&o.kind==='page'&&o.complete===true&&o.active===true&&pin(o.proof)&&
       pos(o.ordinal)&&pos(o.pid)&&Buffer.isBuffer(o.packet)&&(!n||o.ordinal>attempts[0].ordinal&&
       o.proof!==attempts[0].opened&&o.pid!==attempts[0].pid&&c.control!==attempts[0].control),'original-page')
     const e=wire.parseWorld(o.packet,{id:g.actor})
     need(e?.type==='page'&&e.page===o.pid&&!e.update&&!e.unsupported&&e.template==='Script.listBox'&&
       [g.vendor,'0'].includes(e.object),'page')
     const subs=e.commands.filter(x=>x.code===5)
     need(subs.length&&subs.every(x=>x.narrow[2]==='msgStorytellerTokenPurchaseSelected'),'handler')
     const type=tags.indexOf(key.split('_')[1]),ref=o.references
     const raw=sui.buildPage(e,undefined,x=>x),v=raw.view
     need(type>=0&&type===o.tokenType&&v.title==='@storyteller:token_type_'+categories[type]&&
       v.list&&v.layout==='list'&&!v.disabled&&Array.isArray(ref)&&ref.length===v.rows.length&&
       new Set(ref).size===ref.length&&e.commands.filter(x=>x.code===4).length===ref.length&&
       e.commands.filter(x=>x.code===1).length===1&&raw.options.size===ref.length&&
       ref.every((k,i)=>raw.options.has(String(i))&&typeof k==='string'&&v.rows[i].startsWith('@static_item_n:'+k+' (Cost: ')),'row-map')
     const row=ref.indexOf(key),suffix=type===0?' per prop':type>=3?' per npc':''
     need(row>=0&&v.rows[row]==='@static_item_n:'+key+' (Cost: '+prices.get(key)+suffix+')','offer',key,row)
     const state=sui.buildPage(e,undefined,localize)
     const ok=state.view.buttons.filter(x=>x.role==='ok'&&!x.disabled)
     need(ok.length===1&&!state.view.disabled&&state.options.get(String(row))!==undefined,'ok')
     const r=sui.pageValues(state,{row,event:ok[0].event}),props=state.subscriptions[r.index].props
     need(r.close&&new Set(props).size===props.length&&r.values[props.indexOf('list.lstlist.selectedrow')]===String(row)&&
       (!props.includes('this.otherpressed')||r.values[props.indexOf('this.otherpressed')]==='false'),'selected-row')
     const {actorLife,bagLife,vendorLife,pageLife,control,deadline}=c
     need([actorLife,bagLife,vendorLife,pageLife,deadline].every(pos)&&pin(control),'lifetime')
     if(n)need(['actorLife','bagLife','vendorLife'].every(k=>c[k]===attempts[0][k]),'owner-life')
     page={actorLife,bagLife,vendorLife,pageLife,control,deadline,pid:o.pid,opened:o.proof,
       ordinal:o.ordinal,row,reference:key,source:sha(o.packet),packet:wire.pageResponse(o.pid,r.index,r.values)}
     current(false,page)
   })
 }
 function submit(){
   return once('submit',()=>{
     need(page&&attempts.length<2,'order')
     const stale=attempts.length===1,c=current(stale,page),w=io.verified()
     const o=w.pages.at(-1)
     need(same(w.binding,g)&&w.matchingInputs===true&&w.exclusive===true&&w.ordinaryVendor===true&&
       w.event==='loveday'&&w.enabled===true&&w.running===true&&w.year===buyer.year&&
       same(o.binding,g)&&o.proof===page.opened&&o.ordinal===page.ordinal&&o.pid===page.pid&&
       sha(o.packet)===page.source&&o.references[page.row]===page.reference,'listing-continuity')
     const before=stale?w.stale?.before:w.sale?.before
     need(before?.kind==='snapshot'&&before.complete===true&&same(before.binding,g)&&pin(before.proof)&&
       before.proof===c.before&&pos(before.ordinal)&&Number.isSafeInteger(before.cash)&&before.cash>=0&&
       Number.isSafeInteger(before.bank)&&before.bank>=0&&Array.isArray(before.items)&&
       before.cash+before.bank>=(stale?buyer.staleCost:950+buyer.staleCost)&&pos(c.room)&&c.room>=(stale?1:2),'preselection')
     if(stale){
       need(w.stop?.independent===true&&pin(w.stop.approval)&&w.stop.proof===c.stop,'stop-approval')
       const evidence=fountain1655(g,{verified:()=>w,wire,sui,localize})
       const a=w.sale.selection,b=w.sale.after,s=w.stop,h=attempts[0]
       need(!w.stale.selection&&evidence.sale?.confirmed===true&&evidence.prices.length===20&&
         evidence.issue?.stage==='stale'&&a.ordinal===h.ordinal&&a.opened===h.opened&&
         a.before===h.before&&a.packet.equals(h.packet)&&a.reference===fountain,'settled-sale')
       need(s.kind==='stop'&&same(s.binding,g)&&pin(s.proof)&&pos(s.ordinal)&&s.independent===true&&s.running===false&&s.event==='loveday'&&pin(s.approval)&&
         s.proof===c.stop&&s.ordinal>page.ordinal&&s.ordinal>b.ordinal&&c.heldOpen===true&&
         before.ordinal>b.ordinal&&same(byId(before.items),byId(b.items))&&
         before.cash===b.cash&&before.bank===b.bank,'approved-stop')
     }else need(!w.stop&&!w.sale.selection&&!c.stop,'active-sale')
     const intent={...page,before:before.proof,active:!stale,heldOpen:stale,stop:stale?w.stop.proof:null}
     stage='reservation'
     const order=io.spend({...intent,packet:Buffer.from(intent.packet)})
     need(pos(order)&&order>Math.max(page.ordinal,before.ordinal,stale?w.stop.ordinal:0),'reservation')
     const final=current(stale,page)
     need(!issue&&final.before===before.proof&&pos(final.room)&&final.room>=(stale?1:2)&&
       (stale?final.stop===intent.stop&&final.heldOpen===true:!final.stop),'control-changed')
     const a={...intent,ordinal:order,distance:final.distance,selected_ms:last,sent:null}
     attempts.push(a);page=null;stage='dispatch'
     need(io.sendRaw(Buffer.from(a.packet))===true,'send')
     a.sent=true
   })
 }
 return Object.freeze({open,submit,stop(){issue??={stage,field:'invalidated',at:last}},
   read:()=>({issue:structuredClone(issue),attempts:attempts.map(a=>({...a,packet:Buffer.from(a.packet)})),
     pending:page?{pid:page.pid,row:page.row,opened:page.opened,deadline:page.deadline}:null})})
}
