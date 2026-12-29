// SWG-1204. Passive private projection only. No page interaction or event change.
import {isDeepStrictEqual as same} from 'node:util'
import {createHash} from 'node:crypto'
const prices=new Map([
  ['st_fn_loveday_protocol_droid',[4,250]],
  ['st_fn_loveday_ewok_herald',[4,250]],
  ['st_cn_loveday_mister_hate',[3,250]],
  ['st_fn_loveday_mister_love',[4,250]],
  ['st_fn_loveday_ewok_chief',[4,250]],
  ['st_fn_loveday_ewok_logray',[4,250]],
  ['st_pr_eqp_loveday_card_01',[0,315]],
  ['st_pr_eqp_loveday_card_02',[0,315]],
  ['st_pr_eqp_loveday_card_03',[0,315]],
  ['st_pr_eqp_loveday_card_04',[0,315]],
  ['st_pr_eqp_loveday_card_05',[0,315]],
  ['st_pr_eqp_loveday_card_06',[0,315]],
  ['st_pr_eqp_loveday_card_07',[0,315]],
  ['st_pr_eqp_loveday_ewok_fountain',[0,950]],
  ['st_pr_eqp_loveday_flowers',[0,325]],
  ['st_pr_eqp_loveday_bouquet',[0,325]],
  ['st_pe_loveday_hearts_01',[1,6000]],
  ['st_pe_loveday_hearts_02',[1,6000]],
  ['st_ie_loveday_hearts_03',[2,1750]],
  ['st_pe_loveday_present',[1,6000]],
])
const names=['prop','persisted_effect','immediate_effect','combat_npc','flavor_npc']
const key='st_pr_eqp_loveday_ewok_fountain'
const handler='msgStorytellerTokenPurchaseSelected'
const pin=(s,n=64)=>typeof s==='string'&&s.length===n&&/^[a-f0-9]+$/.test(s)&&!/^0+$/.test(s)
const id=x=>typeof x==='string'&&/^[1-9]\d{0,18}$/.test(x)&&BigInt(x)<2n**63n
const pos=n=>Number.isSafeInteger(n)&&n>0
const money=n=>Number.isInteger(n)&&n>=0&&n<=2147483647
const sha=p=>createHash('sha256').update(p).digest('hex')
// verified() provides existing ordered host observations from one authenticated
// window. Page mappings, settled transactions and stop approval are external.
export function fountain1655(binding,{verified,wire,sui,localize}){
 const out={prices:[],sale:null,stale:null,refresh:null,issue:null}
 let stage='scope'
 function need(ok,field,expected=true,actual=null){
   if(!ok){out.issue={stage,field,expected,actual};throw Error('incomplete')}
 }
 try{
   const {actor,bag,vendor,attempt,session,generation,build,dataSha}=binding
   need([actor,bag,vendor].every(id)&&new Set([actor,bag,vendor]).size===3&&pin(attempt,32)&&
     [session,generation,build,dataSha].every(v=>pin(v))&&binding.ordinary===true,'ordinary-shop')
   const w=verified()
   need(same(w.binding,binding)&&w.matchingInputs===true&&w.exclusive===true&&w.ordinaryVendor===true&&
     w.event==='loveday'&&['2011','all'].includes(w.year)&&w.enabled===true&&w.running===true,'active-window')
   const pages=new Map(),orders=new Set(),proofs=new Set(),seen=new Map()
   function record(e,kind){
     need(e?.kind===kind,'required-record',kind,e?'other':null)
     need(same(e.binding,binding)&&pos(e.ordinal)&&!orders.has(e.ordinal)&&pin(e.proof)&&!proofs.has(e.proof),'continuity')
     orders.add(e.ordinal);proofs.add(e.proof)
     return e
   }
   function listing(o,active){
     record(o,'page')
     need(o.active===active&&o.complete===true&&Buffer.isBuffer(o.packet)&&o.packet.length>=6,'listing-source')
     const e=wire.parseWorld(o.packet,{id:actor})
     need(e?.type==='page'&&!e.unsupported&&!e.update&&e.template==='Script.listBox'&&
       pos(e.page)&&e.page===o.pid&&!pages.has(e.page)&&[vendor,'0'].includes(e.object),'page-id')
     const sub=e.commands.filter(c=>c.code===5)
     need(sub.length>0&&sub.every(c=>c.narrow[2]===handler),'vendor-handler')
     const state=sui.buildPage(e,undefined,v=>v),v=state.view
     const type=names.findIndex(n=>v.title==='@storyteller:token_type_'+n)
     need(type>=0&&type===o.tokenType&&v.layout==='list'&&v.list&&!v.disabled&&
       v.rows.length>0&&Array.isArray(o.references)&&o.references.length===v.rows.length&&
       new Set(o.references).size===v.rows.length,'page-map')
     const keys=[...state.options.keys()]
     need(keys.every((k,i)=>k===String(i)),'row-index')
     const namesAdded=e.commands.filter(c=>c.code===4).length
     need(namesAdded===keys.length&&e.commands.filter(c=>c.code===1).length===1,'ambiguous-list')
     const batch=[]
     for(const [i,k] of o.references.entries()){
       const row=v.rows[i]
       need(typeof k==='string'&&k.length>0&&row.startsWith('@static_item_n:'+k+' (Cost: '),'row-binding')
       const spec=prices.get(k)
       if(!spec)continue
       need(active,'stale-listed',false,k)
       const suffix=type===0?' per prop':type>=3?' per npc':''
       const expected='@static_item_n:'+k+' (Cost: '+spec[1]+suffix+')'
       need(type===spec[0]&&row===expected,'listing-'+k,spec[1],Number(/Cost: (\d+)/.exec(row)?.[1])||null)
       batch.push({key:k,price:spec[1],category:type,page:e.page,row:i})
     }
     for(const entry of batch)if(!seen.has(entry.key)){
       seen.set(entry.key,entry);out.prices.push(entry)
     }
     pages.set(o.pid,{o,e,type})
   }
   function selection(s,stale){
     record(s,'selection')
     const page=pages.get(s.pid)
     need(page?.o.active&&s.ordinal>page.o.ordinal&&s.sent===true&&s.currentPage===true&&
       s.opened===page.o.proof&&s.acceptedCallback===true&&Number.isFinite(s.distance)&&
       s.distance>=0&&s.distance<=10&&s.active===!stale,'current-selection')
     need(![...pages.values()].some(({o})=>o.ordinal>page.o.ordinal&&o.ordinal<s.ordinal),'replaced-page')
     const k=page.o.references[s.row]
     need(Number.isInteger(s.row)&&prices.has(k)&&s.reference===k&&(stale||k===key),'selection-key')
     const state=sui.buildPage(page.e,undefined,localize)
     const ok=state.view.buttons.filter(b=>b.role==='ok'&&!b.disabled)
     need(ok.length===1,'ok-button')
     const r=sui.pageValues(state,{event:ok[0].event,row:s.row})
     const props=state.subscriptions[r.index].props
     need(new Set(props).size===props.length,'duplicate-subscription')
     need(r.close&&r.values[props.indexOf('list.lstlist.selectedrow')]===String(s.row)&&
       (!props.includes('this.otherpressed')||r.values[props.indexOf('this.otherpressed')]==='false')&&
       Buffer.isBuffer(s.packet)&&s.packet.equals(wire.pageResponse(s.pid,r.index,r.values)),'response')
     return {key:k,page:s.pid,row:s.row,packetSha:sha(s.packet)}
   }
   function inventory(e){
     record(e,'snapshot')
     need(e.complete===true&&money(e.cash)&&money(e.bank)&&Array.isArray(e.items),'wallet-inventory')
     const items=new Map()
     for(const item of e.items){
       need(id(item.id)&&![actor,bag,vendor].includes(item.id)&&!items.has(item.id)&&
         pos(item.life)&&money(item.count)&&item.parent===bag,'direct-object')
       items.set(item.id,item)
     }
     return items
   }
   function transaction(t,stale){
     const before=inventory(t?.before)
     need(t.selection?.kind==='selection','selection-record')
     const data=selection(t.selection,stale)
     const after=inventory(t.after),a=t.before,b=t.after,s=t.selection
     need(a.ordinal<s.ordinal&&s.ordinal<b.ordinal&&b.selection===s.proof&&s.before===a.proof&&
       b.settled===true&&b.quantityPrompt===false&&b.completeCallbacks===true,'transaction-boundary')
     const debit=a.cash+a.bank-b.cash-b.bank
     const added=[...after.values()].filter(i=>!before.has(i.id))
     const facts={...data,credits:[[a.cash,a.bank],[b.cash,b.bank]],debit,added:added.length,proof:b.proof}
     if(stale)out.stale=facts
     else out.sale=facts
     need([...before].every(([k,v])=>same(after.get(k),v)),'inventory-drift')
     if(stale){
       need(a.cash===b.cash&&a.bank===b.bank&&added.length===0&&b.paymentRequests===0&&
         b.grants===0,'stale-rejection',[0,0],[debit,added.length])
     }else{
       need(debit===950&&b.paymentRequests===1&&b.paymentSettled===true,'settled-debit',950,debit)
       need(added.length===1&&b.grants===1,'single-delivery',1,added.length)
       const item=added[0]
       need(item.fresh===true&&item.key===key&&item.template==='object/tangible/storyteller/story_token_prop.iff'&&
         item.prop==='object/tangible/storyteller/prop/pr_loveday_fountain.iff','fountain-token')
       need(item.count===1&&item.maxCharges===1&&item.dailyUses===0&&item.dailyFlag===false,
         'uses',[1,1,0,false],[item.count,item.maxCharges,item.dailyUses,item.dailyFlag])
       facts.item={id:item.id,life:item.life,count:item.count,maxCharges:item.maxCharges,dailyUses:item.dailyUses}
     }
     facts.confirmed=true
   }
   stage='listing'
   need(Array.isArray(w.pages),'pages')
   for(const page of w.pages)listing(page,true)
   stage='sale'
   transaction(w.sale,false)
   stage='listing'
   need(seen.size===20,'missing-prices',20,seen.size)
   stage='stop'
   const stop=record(w.stop,'stop')
   need(stop.independent===true&&pin(stop.approval)&&stop.event==='loveday'&&stop.running===false&&
     stop.ordinal>w.sale.after.ordinal&&w.pages.every(p=>p.ordinal<stop.ordinal),'approved-stop')
   stage='stale'
   const stale=w.stale,held=pages.get(stale?.selection?.pid)
   const byId=rows=>Array.isArray(rows)&&[...rows].sort((a,b)=>a.id.localeCompare(b.id))
   need(held&&held.o.ordinal>w.sale.selection.ordinal&&held.o.ordinal<stop.ordinal&&
     stop.ordinal<stale.selection.ordinal&&stale.selection.stop===stop.proof&&stale.selection.heldOpen===true&&
     stale.before?.ordinal>w.sale.after.ordinal&&same(byId(stale.before?.items),byId(w.sale.after.items))&&
     stale.before.cash===w.sale.after.cash&&stale.before.bank===w.sale.after.bank,'held-across-stop')
   transaction(stale,true)
   stage='refresh'
   listing(w.refresh,false)
   need(w.refresh.ordinal>stale.selection.ordinal&&w.refresh.tokenType===held.type&&
     w.refresh.stop===stop.proof,'refreshed-category')
   out.refresh={page:w.refresh.pid,category:held.type,festivalOffers:0}
 }catch{out.issue??={stage,field:'unsupported-input',expected:'verified '+stage+' evidence',actual:null}}
 return out
}
