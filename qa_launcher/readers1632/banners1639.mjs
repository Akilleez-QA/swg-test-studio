// Evidence only. One verified ordinary vendor stream, no transport or approvals.
// Attach before owner CREO1. Feed every inbound frame after existing index.apply.
import {isDeepStrictEqual as same} from 'node:util'
import {createHash} from 'node:crypto'
const hash=b=>createHash('sha256').update(b).digest('hex')
const table='1c41487d8eeb74ae2cb3a2d1eb32c6f2e7000777cb4dde0f4640429336562fce'
const banners=['jedi','sith'].map(k=>['item_pgc_'+k+'_banner','object/tangible/furniture/decorative/shared_banner_'+k+'.iff'])
const silver=['item_pgc_token_02','object/tangible/saga_system/shared_pgc_chronicles_token_02.iff']
const id=x=>typeof x==='string'&&/^[1-9]\d{0,18}$/.test(x)&&BigInt(x)>1n&&BigInt(x)<2n**63n
const pos=x=>Number.isSafeInteger(x)&&x>0
const other=/^item_(?:heroic_token_|battlefield_(?:imperial|rebel)_token_|pgc_token_|gcw_(?:rebel|imperial)_token|token_duty_space_|(?:imperial|rebel)_station_token_|wod_token_)/
export function banners1639(setup,{peer,current,owner219,reader,wire}){
 const g=structuredClone(setup),{actor,bag,target}=g
 let issue=null,box,index,roots,stock,waiting,pending,prior,opening
 const quotes=[],sales=[],early=new Set(),removed=new Set(),history=new Set(),seqs=new Set()
 const need=(ok,field,expected=true,actual=null)=>{
   if(!ok){issue??={field,expected,actual,quotes:quotes.length,sales:sales.length};throw Error('636-'+field)}
 }
 const guard=fn=>(...args)=>{
   if(issue)throw Error('636-stopped')
   try{return fn(...args)}catch(e){issue??={field:'input-'+fn.name,expected:'verified frame or current owner view',actual:null};throw e}
 }
 need(peer&&id(actor)&&id(bag)&&id(target)&&new Set([actor,bag,target,g.parent,g.building]).size===5&&
   g.scene==='corellia'&&g.table==='chronicle_reward_items'&&g.creature==='chronicles_reward_vendor'&&
   g.cell===1&&g.posture===0&&pos(g.room)&&g.room>=2&&g.silver===1000&&g.tableSha===table&&g.spring===false&&g.box===false&&g.other_tokens===false&&
   Array.isArray(g.stacks)&&g.stacks.every(s=>id(s.id)&&pos(s.count))&&g.stacks.reduce((n,o)=>n+o.count,0)===1000,'setup')
 const owner=owner219(actor,reader)
 const match=(o,k)=>o.template===k||o.template===reader.opcode(k)
 function view(){
   const s=current(peer)
   need(s.peer===peer&&s.actor===actor&&s.ordinary===true&&s.clear===true&&s.ready===true&&
     s.scene==='terrain/corellia.trn'&&s.connected===true&&s.alive===true&&s.combat===false&&
     s.piloting===false&&s.no_transfer===true&&s.complete===true&&s.contact===true&&s.retired instanceof Set,'current')
   index??=s.index
   need(index===s.index,'index')
   function live(k){
     const o=index.get(k)
     need(o?.id===k&&o.present===true&&o.ready===true&&pos(o.life)&&o.visible!==false&&!s.retired.has(k),'lifetime')
     return o
   }
   const a=[actor,bag,target,g.parent,g.building,box].map(live)
   const [me,inv,npc,room,tent,sale]=a
   const parent=live(sale.parent)
   need(me.parent===room.id&&npc.parent===room.id&&room.parent===tent.id&&room.index===1&&
     npc.nameRef?.key==='chronicles_reward_vendor'&&match(npc,'object/mobile/shared_loveday_protocol_droid.iff')&&
     inv.parent===actor&&match(inv,'object/tangible/inventory/shared_character_inventory.iff')&&
     parent.parent===target&&sale.nameRef?.table==='container_name'&&sale.nameRef.key==='npc_only_buy_box'&&
     match(sale,'object/tangible/container/vendor/shared_npc_only.iff'),'vendor')
   a.push(parent)
   const dist=(a,b)=>Array.isArray(a)&&Array.isArray(b)&&a.length===3&&b.length===3&&
     [...a,...b].every(Number.isFinite)?Math.hypot(...a.map((n,i)=>n-b[i])):NaN
   const world=v=>v.map((n,i)=>n+tent.position[i])
   const r=dist(me.position,npc.position)
   need(me.posture===0&&me.inCombat===false&&npc.inCombat===false&&tent.parent==='0'&&
     match(tent,'object/building/player/shared_player_pgc_merchant_tent_s01.iff')&&
     dist(tent.position,[-152.08,28.1363,-4810.92])<.5&&dist(npc.position,[.108892,.267105,-1.03995])<.5&&
     r>0&&r<4&&Number.isFinite(g.range)&&g.range>0&&g.range<4&&Math.abs(r-g.range)<=.12&&
     dist(me.position,g.actor_xyz)<=.12&&dist(npc.position,g.target_xyz)<=.12&&
     dist(world(g.actor_xyz),g.world_xyz)<=.12&&dist(world(g.target_xyz),g.target_world_xyz)<=.12,'placement')
   const lives=a.map(o=>[o.id,o.life])
   roots??=lives
   need(same(roots,lives),'replaced')
   function children(k){
     const rows=[...index.children(k)]
     need(rows.every(o=>live(o.id)===o&&o.parent===k)&&new Set(rows.map(o=>o.id)).size===rows.length&&
       [...index.values()].every(o=>o.parent!==k||rows.includes(o)),'direct')
     return rows
   }
   const offers=children(box)
   const mapping=banners.map(([key,t])=>{
     const rows=offers.filter(o=>o.nameRef?.key===key||o.descriptionRef?.key===key||match(o,t))
     const [o]=rows
     need(rows.length===1&&id(o.id)&&match(o,t)&&o.nameRef?.table==='static_item_n'&&o.nameRef.key===key&&
       (!o.descriptionRef?.key||o.descriptionRef.key===key),'offer-'+key,1,rows.length)
     return {key,id:o.id,life:o.life}
   })
   stock??=mapping
   need(same(stock,mapping)&&mapping[0].id!==mapping[1].id,'stock-drift')
   const {cash,bank}=owner.read()
   need([cash,bank].every(x=>Number.isSafeInteger(x)&&x>=0),'credits')
   const tokens=[],owned=[]
   for(const o of [...children(actor),...children(bag)]){
     const k=o.nameRef?.key,d=o.descriptionRef?.key
     const spec=[silver,...banners].find(([name,t])=>name===k||name===d||match(o,t))
     if(!spec){need(!other.test(k)&&!other.test(d),'other-currency');continue}
     need(o.parent===bag&&o.arrangement===-1&&id(o.id)&&match(o,spec[1])&&spec[0]===k&&k===d&&
       o.nameRef.table==='static_item_n'&&o.descriptionRef.table==='static_item_d','identity')
     if(k===silver[0]){
       need(pos(o.count),'stack')
       tokens.push([o.id,o.count,o.life])
     }else{
       need([0,1].includes(o.count),'singleton')
       owned.push([k,o.id,o.life])
     }
   }
   tokens.sort();owned.sort()
   const total=tokens.reduce((x,v)=>x+v[1],0)
   need(Number.isSafeInteger(total),'balance')
   return {cash,bank,tokens,silver:total,owned}
 }
 function receive(origin,p){
   need(origin===peer&&Buffer.isBuffer(p)&&p.length>=6,'peer')
   try{owner.receive(p)}catch(err){
     if(err.message==='credits-changed'){
       const e=wire.parseWorld(p,{id:actor})
       const seen=e?.type==='details'&&e.id===actor?e.fields:{}
       need(false,'credits-changed','unchanged',{bank:seen?.bank??null,cash:seen?.cash??null})
     }
     need(false,'owner-frame','valid owner balance frame',null)
   }
   const e=wire.parseWorld(p,{id:actor}),op=p.readUInt32LE(2)
   need(!['logout','scene'].includes(e?.type),'scene')
   if(e?.type==='object'){
     if(!e.present)removed.add(e.id)
     else if(pending&&!history.has(e.id)&&!removed.has(e.id)){
       const added=index.get(e.id)
       need(added?.present===true&&pos(added.life),'create-index')
       pending.newIds.set(e.id,added.life)
     }
     history.add(e.id);need(history.size<=50000,'objects-bound')
   }
   if(op===0x2e11e4ab){
     need(!box&&p.length===20&&p.readUInt16LE()===2&&p.readInt32LE(6)===-1&&p.readUInt16LE(18)===0,'sale-open')
     box=String(p.readBigInt64LE(10));need(id(box),'sale-id');opening=hash(p)
   }
   if(op!==0xf3f12f2a)return
   need(e?.type==='attributes'&&p.readUInt16LE()===5,'attributes')
   need(!quotes.some(q=>q.id===e.id),'duplicate-price')
   if(!waiting||waiting.id!==e.id){early.add(e.id);need(early.size<=50000,'attributes-bound');return}
   const price=e.rows.filter(([k])=>k==='@set_bonus:vendor_cost')
   const name=new reader.Reader(p.subarray(14)).text()
   need(!name||name===waiting.key,'static-name')
   need(price.length===1&&/^[^\[\]\0\ufffd\n]*\[500\] Silver Chronicles Token\n$/.test(price[0][1])&&
     !/credits?/i.test(price[0][1]),'price',500,price.length===1?Number(/\[(\d+)\]/.exec(price[0][1])?.[1])||null:null)
   view()
   quotes.push({...waiting,silver:500,receipt:hash(p)});waiting=null
 }
 function requested(origin,p,sequence){
   need(origin===peer&&box&&!waiting&&!pending&&quotes.length<2&&pos(sequence)&&!seqs.has(sequence),'quote-order')
   view()
   const q=stock[quotes.length]
   need(!early.has(q.id)&&Buffer.isBuffer(p)&&p.equals(wire.attributeRequest(actor,q.id,sequence)),'quote-target')
   seqs.add(sequence);waiting={...q,request:hash(p)}
 }
 // Called on the existing supervisor's authorized outgoing selection only.
 function selected(origin,p){
   need(origin===peer&&quotes.length===2&&!pending&&sales.length<2,'sale-order')
   const q=stock[sales.length]
   need(Buffer.isBuffer(p)&&p.length===16&&p.readUInt16LE()===3&&p.readUInt32LE(2)===0x7ca18726&&
     String(p.readBigInt64LE(6))===q.id&&p.readUInt16LE(14)===69,'selection')
   const before=view()
   need(before.silver>=500&&before.owned.length===sales.length,'before')
   if(prior)need(same(prior,before),'continuity')
   else need(same(before.tokens.map(([k,n])=>[k,n]),g.stacks.map(x=>[x.id,x.count]).sort()),'setup-stacks')
   for(const o of index.values())history.add(o.id)
   pending={q,before,newIds:new Map(),selection:hash(p),after:null}
 }
 function settled(){
   need(pending,'no-selection')
   const {q,before,newIds,selection}=pending
   const after=pending.after=view()
   need(before.cash===after.cash&&before.bank===after.bank,'credits-changed',[before.cash,before.bank],[after.cash,after.bank])
   const debit=before.silver-after.silver
   need(debit===500,'debit',500,debit)
   need(after.tokens.every(([k,n,l])=>before.tokens.some(([i,m,r])=>i===k&&l===r&&m>=n))&&
     before.tokens.every(([k])=>after.tokens.some(([i])=>i===k)||removed.has(k)&&!index.get(k)),'stack-continuity')
   const fresh=after.owned.filter(([k])=>k===q.key)
   need(fresh.length===1&&newIds.get(fresh[0][1])===fresh[0][2]&&!removed.has(fresh[0][1])&&
     same(after.owned.filter(([k])=>k!==q.key),before.owned),'delivery',q.key,after.owned.map(o=>o[0]))
   sales.push({offer:q,selection,before,after,debit,received:fresh[0]})
   prior=after;pending=null
 }
 return Object.freeze({receive:guard(receive),requested:guard(requested),selected:guard(selected),settled:guard(settled),
   evidence:()=>structuredClone({opening,quotes,sales,issue,pending:pending&&{offer:pending.q,before:pending.before,
     selection:pending.selection,after:pending.after}})})
}
