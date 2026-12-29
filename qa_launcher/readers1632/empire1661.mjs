// SWG-801 / SWG-798. Passive reduction of A1655 shop evidence on one buyer.
// No controls, authorization, payment request, placement or event change.
import {isDeepStrictEqual as same} from 'node:util'
import {createHash} from 'node:crypto'
const props=new Map([
  ['st_pr_eqp_emperor_statue',[950,'object/tangible/storyteller/prop/pr_emperor_statue.iff']],
  ['st_pr_eqp_kiosk_imperial_defaced',[365,'object/tangible/storyteller/prop/pr_eqp_imperial_defaced_kiosk.iff']],
  ['st_pr_eqp_kiosk_imperial',[365,'object/tangible/storyteller/prop/pr_eqp_imperial_kiosk.iff']],
  ['st_pr_eqp_poster_imperial',[315,'object/tangible/storyteller/prop/pr_eqp_imperial_recruitment_poster.iff']],
  ['st_pr_eqp_poster_imperial_defaced',[315,'object/tangible/storyteller/prop/pr_eqp_imperial_recruitment_poster_defaced.iff']],
  ['st_pr_eqp_kiosk_rebel_defaced',[365,'object/tangible/storyteller/prop/pr_eqp_rebel_defaced_kiosk.iff']],
  ['st_pr_eqp_kiosk_rebel',[365,'object/tangible/storyteller/prop/pr_eqp_rebel_kiosk.iff']],
  ['st_pr_eqp_poster_rebel',[315,'object/tangible/storyteller/prop/pr_eqp_rebel_resistance_poster.iff']],
  ['st_pr_eqp_poster_rebel_defaced',[315,'object/tangible/storyteller/prop/pr_eqp_rebel_resistance_poster_defaced.iff']],
  ['st_pr_eqp_yoda_fountain',[950,'object/tangible/storyteller/prop/pr_yoda_fountain.iff']],
])
const pin=(s,n=64)=>typeof s==='string'&&s.length===n&&/^[a-f0-9]+$/.test(s)&&!/^0+$/.test(s)
const id=x=>typeof x==='string'&&/^[1-9]\d{0,18}$/.test(x)&&BigInt(x)<2n**63n
const pos=n=>Number.isSafeInteger(n)&&n>0
const money=n=>Number.isInteger(n)&&n>=0&&n<=2147483647
const sha=p=>createHash('sha256').update(p).digest('hex')
export function empire1661(preflight,{verified,wire,sui,localize}){
 const out={offers:[],confirmed:[],debit:0,issue:null}
 let stage='binding',pending=null
 function need(ok,field,expected=true,actual=null){
   if(!ok){out.issue={stage,field,expected,actual};throw Error('incomplete')}
 }
 try{
   const {binding:g,buyer}=preflight
   const {actor,bag,vendor}=g
   need(g.ordinary===true&&[actor,bag,vendor].every(id)&&new Set([actor,bag,vendor]).size===3&&
     pin(g.attempt,32)&&[g.session,g.generation,g.build,g.dataSha].every(x=>pin(x))&&
     buyer.actor===actor&&buyer.bag===bag&&buyer.vendor===vendor&&buyer.active===true&&buyer.year==='2011'&&
     money(buyer.cash)&&money(buyer.bank)&&buyer.cash+buyer.bank>=4620&&buyer.room>=10,'buyer')
   const w=verified()
   need(same(w.binding,g)&&w.matchingInputs===true&&w.exclusive===true&&w.ordinaryVendor===true&&
     w.event==='empireday_ceremony'&&w.running===true&&w.enabled===true&&w.year==='2011','active-2011')
   const used=new Set(),pages=new Set(),sold=new Set()
   let prior=null,last=0,previousChoice=0
   const ordinals=new Set()
   function record(e,kind){
     stage=kind
     need(e?.kind===kind,'required-record',kind,e?'other':null)
     need(same(e.binding,g)&&pin(e.proof)&&!used.has(e.proof)&&pos(e.ordinal)&&!ordinals.has(e.ordinal)&&e.ordinal>(kind==='page'?previousChoice:last),'continuity')
     used.add(e.proof);ordinals.add(e.ordinal)
     if(kind!=='page')last=e.ordinal
     return e
   }
   function page(o,input){
     const e=wire.parseWorld(o.packet,{id:actor})
     const handler=input?'msgStorytellerChargesSelected':'msgStorytellerTokenPurchaseSelected'
     need(e?.type==='page'&&!e.unsupported&&!e.update&&e.template===(input?'Script.inputBox':'Script.listBox')&&
       pos(e.page)&&e.page===o.pid&&!pages.has(e.page)&&[vendor,'0'].includes(e.object)&&
       o.active===true&&o.complete===true,'page-id')
     pages.add(e.page)
     const subs=e.commands.filter(c=>c.code===5)
     need(subs.length&&subs.every(c=>c.narrow[2]===handler),'shop-handler')
     return e
   }
   function listing(o){
     const e=page(o,false),state=sui.buildPage(e,undefined,t=>t),v=state.view
     need(o.tokenType===0&&v.title==='@storyteller:token_type_prop'&&v.layout==='list'&&v.list&&!v.disabled&&
       Array.isArray(o.references)&&o.references.length===v.rows.length&&new Set(o.references).size===v.rows.length&&
       [...state.options.keys()].every((k,i)=>k===String(i))&&e.commands.filter(c=>c.code===4).length===v.rows.length&&
       e.commands.filter(c=>c.code===1).length===1,'prop-page')
     const matches=[]
     for(const [i,k] of o.references.entries()){
       const text=v.rows[i]
       need(typeof k==='string'&&text.startsWith('@static_item_n:'+k+' (Cost: '),'row-binding')
       if(!props.has(k))continue
       const [price]=props.get(k)
       need(text==='@static_item_n:'+k+' (Cost: '+price+' per prop)','price-'+k,price,Number(/Cost: (\d+)/.exec(text)?.[1])||null)
       matches.push({key:k,price,page:o.pid,row:i})
     }
     need(matches.length===10,'ten-offers',10,matches.length)
     if(!out.offers.length)out.offers=matches
     return e
   }
   function response(e,s,action,field,value){
     need(s.sent===true&&s.currentPage===true&&s.acceptedCallback===true&&s.active===true&&
       Number.isFinite(s.distance)&&s.distance>=0&&s.distance<=10&&s.pid===e.page,'current-callback')
     const state=sui.buildPage(e,undefined,localize)
     const buttons=state.view.buttons?.filter(b=>b.role==='ok'&&!b.disabled)
     need(buttons?.length===1&&!state.view.disabled,'enabled-ok')
     const r=sui.pageValues(state,{...action,event:buttons[0].event}),p=state.subscriptions[r.index].props
     need(r.close&&new Set(p).size===p.length&&r.values[p.indexOf(field)]===value&&
       (!p.includes('this.otherpressed')||r.values[p.indexOf('this.otherpressed')]==='false')&&
       Buffer.isBuffer(s.packet)&&s.packet.equals(wire.pageResponse(s.pid,r.index,r.values)),'response-'+field)
   }
   function snapshot(e){
     need(e.complete===true&&money(e.bank)&&money(e.cash)&&Array.isArray(e.items),'wallet-inventory')
     const m=new Map()
     for(const i of e.items){
       need(id(i.id)&&![actor,bag,vendor].includes(i.id)&&!m.has(i.id)&&pos(i.life)&&
         money(i.count)&&i.parent===bag,'direct-object')
       const {fresh,...stable}=i
       m.set(i.id,stable)
     }
     return m
   }
   need(Array.isArray(w.pages)&&Array.isArray(w.sales),'projected-observations')
   for(let i=0;i<10;i++){
     const o=record(w.pages[i],'page'),e=listing(o),t=w.sales[i]
     // The automatic next list can arrive before the preceding debit settles.
     const a=record(t?.before,'snapshot'),before=snapshot(a)
     need(prior?prior.cash===a.cash&&prior.bank===a.bank&&same(prior.items,before):
        buyer.cash===a.cash&&buyer.bank===a.bank,'opening-reconciliation')
     const s=record(t.selection,'selection'),k=o.references[s.row]
     need(s.ordinal>o.ordinal&&Number.isInteger(s.row)&&props.has(k)&&!sold.has(k)&&s.opened===o.proof&&
       s.before===a.proof&&s.reference===k,'distinct-selection')
     const [price,prop]=props.get(k)
     pending={key:k,price,selection:s.proof}
     response(e,s,{row:s.row},'list.lstlist.selectedrow',String(s.row))
     const prompt=record(t.prompt,'prompt'),dialog=page(prompt,true)
     const view=sui.buildPage(dialog,undefined,x=>x).view
     need(prompt.selection===s.proof&&prompt.tokenChosen===k&&view.input&&
       view.title==='@static_item_n:'+k,'charge-dialog')
     const q=record(t.quantity,'quantity')
     need(q.opened===prompt.proof&&q.reference===k&&q.charges===1,'one-charge',1,q.charges)
     response(dialog,q,{value:'1'},'txtinput.localtext','1')
     previousChoice=q.ordinal
     const b=record(t.after,'snapshot'),after=snapshot(b)
     const debit=a.bank+a.cash-b.bank-b.cash,added=[...after.values()].filter(v=>!before.has(v.id))
     Object.assign(pending,{credits:[[a.cash,a.bank],[b.cash,b.bank]],debit,added:added.length})
     need(b.selection===s.proof&&b.quantity===q.proof&&b.settled===true&&b.completeCallbacks===true&&
       b.paymentRequests===1&&b.paymentSettled===true&&b.grants===1,'settlement')
     need(debit===price,'debit',price,debit)
     need([...before].every(([id,v])=>same(after.get(id),v))&&added.length===1,'one-new-object',1,added.length)
     const item=added[0]
     need(b.items.find(x=>x.id===item.id)?.fresh===true&&item.key===k&&item.template==='object/tangible/storyteller/story_token_prop.iff'&&
       item.prop===prop&&item.count===1,'token-mapping',k,item.key)
     out.confirmed.push({...pending,id:item.id,life:item.life,proof:b.proof,quantity:sha(q.packet)})
     sold.add(k);out.debit+=debit;pending=null
     prior={cash:b.cash,bank:b.bank,items:after}
   }
   stage='total'
   need(w.sales.length===10&&out.debit===4620&&buyer.bank+buyer.cash-prior.bank-prior.cash===4620,
     'settled-total',4620,out.debit)
 }catch{out.issue??={stage,field:'unsupported-input',expected:'verified '+stage,actual:null}}
 if(pending)out.pending=pending
 return out
}
