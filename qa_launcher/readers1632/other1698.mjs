// SWG-907 only. No discovery, page subscription, quantity or settlement.
// The authenticated host owns durable spend, current page identity and send.
import {isDeepStrictEqual as same} from 'node:util'
const key='eow_scavenger_collection_broken_holoshroud'
const label='@static_item_n:'+key+' (Cost: 250)'
const title='@storyteller:token_type_other'
const handler='msgStorytellerTokenPurchaseSelected'
const template='object/tangible/loot/creature_loot/collections/eow_defective_holoshroud.iff'
const pos=n=>Number.isSafeInteger(n)&&n>0
const nat=n=>Number.isInteger(n)&&n>=0&&n<=2147483647
const text=x=>typeof x==='string'&&!!x.trim()
const id=x=>text(x)&&/^[1-9]\d{0,18}$/.test(x)&&BigInt(x)>1n&&BigInt(x)<2n**63n
const vec=x=>Array.isArray(x)&&x.length===3&&x.every(Number.isFinite)
const copy=structuredClone
export function other1698({io,wire,sui}){
 let attempted=false,used=false,issue=null,stage='unentered',sent=null,distribution=null,ordinal=null
 function check(field,expected,actual){
   if(!same(expected,actual)){
     issue??={stage,field,expected,actual:actual??null}
     throw Error()
   }
 }
 function submit(){
   if(used)return false
   used=true
   try{
     stage='original'
     const original=copy(io.verified())
     const {job:j,listing:l,before:u,opened:o}=original
     const a=j.owner,b=j.theater,q=l.stock,roots=[a.actor,a.bag,b.vendor,b.building,b.entrance]
     const binding={...a,job:j}
     check('scope',true,j.ticket==='907'&&b.ticket===j.ticket&&j.endgame===true&&j.slot===22706&&
       j.template===template&&j.key===key&&roots.every(id)&&new Set(roots).size===5&&
       b.actor===a.actor&&b.actorLife===a.actorLife&&b.session===a.session&&b.trial===false&&
       b.buildout==='1105845'&&b.cellName==='entrance'&&[a.session,a.peer].every(text)&&
       [a.actorLife,a.bagLife,a.epoch,b.vendorLife,b.cellLife,b.buildingLife].every(pos)&&
       ['attempt','build','generation'].every(k=>text(j[k])&&j[k]===b[k]))
     check('theater',b,l.binding)
     check('listed',true,l.issue===null&&l.phase==='listed'&&q.handler===handler&&q.key===key&&
       q.cost===250&&nat(q.page)&&nat(q.row)&&q.index===0&&q.page!==l.category.page)
     const e=l.responses.at(-1)
     check('original page',true,e.type==='page'&&!e.unsupported&&e.update===false&&e.template==='Script.listBox'&&
       e.page===q.page&&[b.vendor,'0'].includes(e.object)&&o.vendor===b.vendor&&o.actor===a.actor&&
       o.pid===q.page&&pos(o.pageLife)&&pos(o.ordinal)&&text(o.proof)&&text(o.control)&&
       same(o.event,e)&&same(o.binding,binding)&&o.tokenType===5)
     stage='selection'
     const callbacks=e.commands.filter(c=>c.code===5)
     check('handler',true,callbacks.length===2&&callbacks.every(c=>c.narrow[2]===handler))
     const state=sui.buildPage(e,undefined,x=>x),v=state.view
     check('visible list',true,v.layout==='list'&&v.list&&!v.disabled&&v.title===title&&same(q.rows,v.rows))
     check('price row',label,v.rows[q.row])
     check('unique stock row',1,v.rows.filter(x=>x.startsWith('@static_item_n:'+key+' ')).length)
     check('row order',true,[...state.options.keys()].every((k,i)=>k===String(i)))
     const buttons=v.buttons.filter(x=>x.role==='ok'&&!x.disabled)
     check('OK',true,buttons.length===1&&buttons[0].label==='@ok')
     const r=sui.pageValues(state,{event:buttons[0].event,row:q.row})
     check('response',true,r.close&&r.index===0&&same(r.values,q.values))
     const props=state.subscriptions[r.index].props
     check('values',true,props.includes('bg.caption.lbltitle.text')&&props.filter(p=>p==='list.lstlist.selectedrow').length===1&&
       props.every((p,i)=>p==='list.lstlist.selectedrow'?r.values[i]===String(q.row):
          p==='this.otherpressed'?r.values[i]==='false':p==='bg.caption.lbltitle.text'&&r.values[i]===title))
     stage='prior'
     check('owner cut',true,same(u.binding,binding)&&u.ordinary===true&&u.exclusive===true&&u.active===true&&
       u.complete===true&&pos(u.revision)&&pos(u.ordinal)&&Array.isArray(u.slots)&&u.slots.length===6&&
       u.slots.every(nat)&&Array.isArray(u.rows)&&new Set(u.rows.map(x=>x.id)).size===u.rows.length&&
       u.rows.every(x=>id(x.id)&&!roots.includes(x.id)&&pos(x.life)&&text(x.template)&&
         (x.template!==template.replace('/eow_','/shared_eow_')||nat(x.count))))
     check('slot 22706',0,u.slots[3])
     check('funds',true,nat(u.cash)&&nat(u.bank)&&u.cash+u.bank>=250)
     const response={vendor:b.vendor,page:q.page,index:r.index,values:r.values,handler}
     const packet=wire.pageResponse(q.page,r.index,r.values)
     let last=0
     function current(){
       const c=io.current()
       check('session',true,same(binding,c.binding))
       check('buyer lifetime',true,c.actor===a.actor&&c.actorLife===a.actorLife&&c.bag===a.bag&&c.bagLife===a.bagLife)
       check('owner cut unchanged',true,same(c.before,u))
       check('same active page',true,same(c.opened,o)&&c.currentPage===true&&c.visible===true&&c.enabled===true)
       check('contact',true,
         c.current===true&&c.exclusive===true&&c.ordinary===true&&c.clear===true&&c.active===true&&
         c.combat===false&&
         c.vendor===b.vendor&&c.vendorLife===b.vendorLife&&c.parent===b.entrance&&c.vendorParent===b.entrance&&
         c.cellLife===b.cellLife&&c.buildingLife===b.buildingLife&&c.stationary===true)
       check('range',true,vec(c.position)&&vec(c.vendorPosition)&&Math.hypot(...c.position.map((x,i)=>x-c.vendorPosition[i]))<=10&&
         Number.isFinite(c.distance)&&c.distance>=0&&c.distance<=10)
       check('room',true,pos(c.room))
       check('expiry',true,pos(o.deadline)&&pos(c.now)&&last<=c.now&&c.now<o.deadline)
       last=c.now
     }
     stage='reserve'
     current()
     const order=io.spend({binding:copy(binding),opened:o.proof,control:o.control,pageLife:o.pageLife,
       before:u.ordinal,response:copy(response),packet:Buffer.from(packet)})
     check('one-use ordinal',true,pos(order)&&order>Math.max(u.ordinal,o.ordinal))
     ordinal=order
     stage='pre-send'
     current()
     stage='send'
     attempted=true
     const result=io.sendRaw(Buffer.from(packet))
     check('confirmed outbound',true,result===true)
     sent=true
     distribution={binding,ordinary:true,active:true,exclusive:true,complete:true,ordinal,
       once:true,current:true,sent,response}
     stage='sent'
     return true
   }catch{
     issue??={stage,field:'provider',expected:'authenticated current synchronous evidence',actual:null}
     return false
   }
 }
 return Object.freeze({submit,read:()=>copy({stage,issue,ordinal,attempted,sent,distribution})})
}
