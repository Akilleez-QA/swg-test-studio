// Single original buyer. Studio owns authenticated inputs and all dispatch.
import {isDeepStrictEqual as same} from 'node:util'
import {validateWalk,walk,vector,distance,matches} from './theaterWalk1691.mjs'
const id=x=>typeof x==='string'&&/^[1-9]\d{0,18}$/.test(x)&&BigInt(x)>1n&&BigInt(x)<2n**63n
const pos=x=>Number.isSafeInteger(x)&&x>0
const file='conversation/storyteller_vendor'
const key='eow_scavenger_collection_broken_holoshroud'
const types=['prop','persisted_effect','immediate_effect','combat_npc','flavor_npc','other','costume'].map(x=>'@storyteller:token_type_'+x)
export function theater1691(binding,{io,wire,sui}){
 const b=structuredClone(binding),history=[]
 let phase='exterior',issue=null,prior,category,stock,ended=false
 const used=new Set(),responses=[],arrivals=[]
 function need(ok,field,expected=true,actual=null){
   if(!ok){issue??={phase,field,expected,actual};throw Error('1691-'+field)}
 }
 function live(contact=false){
   need(!issue,'held')
   const s=io.current()
   need(same(s.binding,b)&&s.current===true&&s.exclusive===true&&s.ordinary===true&&s.active===true&&
     s.combat===false&&s.clear===true&&s.actor===b.actor&&s.life===b.actorLife&&s.scene==='tatooine'&&
     s.building===b.building&&s.buildingLife===b.buildingLife&&s.entrance===b.entrance&&
     s.cellLife===b.cellLife&&vector(s.position),'current')
   if(contact){
     const v=s.vendor
     need(s.parent===b.entrance&&s.stationary===true&&v?.id===b.vendor&&v.life===b.vendorLife&&
       v.parent===s.parent&&v.visible===true&&v.ready===true&&v.combat===false&&
       v.creature==='storyteller_vendor'&&v.spawnBuilding===b.building&&vector(v.position),'seller')
     const range=distance(v.position,s.position)
     history.push({phase,id:v.id,life:v.life,parent:v.parent,position:v.position.slice(),actorPosition:s.position.slice(),range,observedRange:s.range})
     need(range<=10&&Number.isFinite(s.range)&&s.range>=0&&s.range<=10,'distance','<=10',[range,s.range])
   }
   return s
 }
 const ids=[b.actor,b.vendor,b.building,b.entrance]
 need(ids.every(id)&&new Set(ids).size===4&&[b.actorLife,b.vendorLife,b.buildingLife,b.cellLife,b.cell].every(pos)&&
   b.ticket==='907'&&b.trial===false&&b.buildout==='1105845'&&b.cellName==='entrance'&&
   ['attempt','generation','session','build'].every(k=>typeof b[k]==='string'&&b[k]),'binding')
 function seq(){
   const n=io.nextCommand()
   need(pos(n)&&n<=0xffffffff&&!used.has(n),'sequence')
   used.add(n);return n
 }
 async function approach(){
   try{
     need(phase==='exterior','spent')
     phase='approach'
     const s=live(),{building,track,links}=structuredClone(io.route())
     need(s.parent==='0'&&s.stationary===true&&building.id===b.building&&building.life===b.buildingLife&&
       vector(building.position)&&distance(building.position,[3290.75,5,-4759.32])<.1&&
       building.rotation.length===4&&building.rotation.every(Number.isFinite)&&
       Math.abs(Math.hypot(...building.rotation)-1)<.001&&Math.abs(building.rotation[0])+Math.abs(building.rotation[2])<.001,'building')
     const path=track.samples
     need(path.at(-1).cell===b.cell&&path.every((p,i)=>p.cell===b.cell||p.cell===0&&(!i||path[i-1].cell===0)),'entrance')
     const commands=validateWalk(track,{cell:0,position:s.position},building,links,'theater')
     let parent='0',revision=s.revision
     need(pos(revision),'pose')
     await walk(commands,()=>{need(live().parent===parent,'parent')},async(q,speed)=>{
       const to=q.cell?b.entrance:'0',stamp=io.stamp()
       need(Number.isInteger(stamp)&&stamp>=0&&stamp<=0xffffffff&&io.clear(q,parent,to)===true,'clearance')
       const n=io.nextMovement()
       need(pos(n)&&n<=0xffffffff&&(!prior||n>prior),'movement-sequence')
       prior=n
       const receipt=await io.move(wire.movement(b.actor,n,stamp,{...q,parent:to},speed),n)
       const a=live()
       arrivals.push({sequence:n,receipt:structuredClone(receipt),parent:a.parent,position:a.position.slice(),revision:a.revision})
       need(receipt?.sequence===n&&receipt.applied===true&&receipt.sync===false&&pos(a.revision)&&a.revision>revision&&
         a.parent===to&&distance(q.position,a.position)<=.12,'arrival',q,{parent:a.parent,position:a.position})
       parent=to;revision=a.revision
     },io.sleep)
     live(true);phase='contact'
   }catch(e){issue??={phase,field:'approach',actual:String(e.message).slice(0,64)};throw e}
 }
 function page(e,isStock){
   const handler=isStock?'msgStorytellerTokenPurchaseSelected':'msgStorytellerTokenTypeSelected'
   need(e.type==='page'&&!e.unsupported&&e.update===false&&e.template==='Script.listBox'&&
     Number.isInteger(e.page)&&e.page>=0&&e.page<=0x7fffffff&&[b.vendor,'0'].includes(e.object)&&
     e.page!==category?.page&&Array.isArray(e.commands),'page')
   // Page association may be zero. The authenticated current owner/PID is independent.
   const subs=e.commands.filter(c=>c.code===5)
   need(subs.length===2&&subs.every((c,i)=>c.narrow[2]===handler&&c.narrow[0]===''&&
     c.narrow[1]===String.fromCharCode(9+i)),'handler')
   const state=sui.buildPage(e,undefined,v=>v),v=state.view
   need(v.layout==='list'&&v.list&&!v.disabled&&v.rows.length>0&&
     e.commands.filter(c=>c.code===1).length===1&&e.commands.filter(c=>c.code===4).length===v.rows.length&&
     [...state.options.keys()].every((x,i)=>x===String(i)),'list')
   const ok=v.buttons.filter(x=>x.role==='ok'&&!x.disabled)
   need(ok.length===1&&ok[0].label==='@ok','ok')
   let row=5
   if(isStock){
     need(v.title===types[5],'other')
     const indices=v.rows.flatMap((x,i)=>x.startsWith('@static_item_n:'+key+' ')?[i]:[])
     row=indices[0]
     need(indices.length===1&&v.rows[row]==='@static_item_n:'+key+' (Cost: 250)','stock',key+' at 250',indices.map(i=>v.rows[i]))
   }else need(v.title==='@storyteller:token_purchase_type_title'&&
     v.prompt==='@storyteller:token_purchase_type_prompt'&&same(v.rows,types),'categories')
   const r=sui.pageValues(state,{event:ok[0].event,row})
   const props=state.subscriptions[r.index].props
   need(r.close&&r.index===0&&props.includes('bg.caption.lbltitle.text')&&props.filter(k=>k==='list.lstlist.selectedrow').length===1&&
     props.every((p,i)=>p==='list.lstlist.selectedrow'?r.values[i]===String(row):
       p==='bg.caption.lbltitle.text'?r.values[i]===v.title:p==='this.otherpressed'&&r.values[i]==='false'),'subscription')
   return {page:e.page,handler,row,rows:v.rows,index:r.index,values:r.values,...(isStock?{key,cost:250}:{} )}
 }
 function step(e){
   try{
     const s=live(true)
     if(phase==='contact'){
       need(!e&&pos(s.menuSequence)&&s.menuSequence<=255,'menu-sequence')
       prior=s.menuSequence;phase='menu'
       return wire.menuRequest(b.actor,b.vendor,prior,false)
     }
     need(e,'event')
     responses.push(structuredClone(e))
     if(phase==='menu'){
       const rows=e.entries?.filter(x=>x.type===26)
       need(e.type==='menu'&&e.id===b.vendor&&e.sequence===prior&&rows?.length===1&&
         rows[0].parent===0&&rows[0].flags===1&&pos(rows[0].item)&&
         new Set(e.entries.map(x=>x.item)).size===e.entries.length,'converse')
       phase='start';return wire.startConversation(b.actor,seq(),b.vendor)
     }
     if(phase==='start'){
       need(e.type==='npcStart'&&e.id===b.vendor&&['','storyteller_vendor'].includes(e.name),'speaker')
       phase='greeting'
     }else if(phase==='greeting'){
       need(e.type==='npcText'&&matches(e.value,'s_4'),'greeting')
       phase='choices'
     }else if(phase==='choices'){
       need(e.type==='npcChoices'&&e.choices?.length===2&&matches(e.choices[0],'s_6')&&matches(e.choices[1],'s_10'),'choices')
       phase='categories';return wire.answerConversation(b.actor,seq(),0)
     }else if(phase==='categories'&&e.type==='npcStop'){
       need(!ended&&e.id===b.vendor&&e.final?.table===file&&e.final.key==='s_8'&&e.prose===''&&e.response==='','end')
       ended=true
     }else if(phase==='categories'&&!category){
       category=page(e,false)
     }else if(phase==='stock'){
       stock=page(e,true)
       need(io.currentPage(stock.page,stock.handler,b.vendor)===true,'stock-owner')
       phase='listed'
     }else need(false,'unexpected')
     if(phase==='categories'&&ended&&category){
       need(io.currentPage(category.page,category.handler,b.vendor)===true,'category-owner')
       phase='stock';return wire.pageResponse(category.page,category.index,category.values)
     }
   }catch(e){issue??={phase,field:'event-format'};throw e}
 }
 return Object.freeze({approach,step,read:()=>structuredClone({phase,binding:b,arrivals,history,responses,category,stock,issue})})
}
