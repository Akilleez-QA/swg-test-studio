// Passive only. Studio authenticates the complete one-visit slice and keeps raw
// packets and identities private. No purchase, price request or event control.
import {isDeepStrictEqual as same} from 'node:util'
const products=new Map([
 ['item_lifeday_bar_01_01',[250,'furniture/tatooine/shared_uber_kash_bar']],
 ['item_lifeday_bar_shelf_01_01',[250,'furniture/tatooine/shared_uber_kash_bar_shelf']],
 ['item_lifeday_bar_table_01_01',[250,'furniture/tatooine/shared_uber_kash_bar_table']],
 ['st_pr_lifeday_tree',[25,'storyteller/shared_story_token_prop']],
 ['item_schematic_lifeday_figrin_dan_jacket',[75,'loot/loot_schematic/shared_generic_limited_use']]
])
const token='item_event_lifeday_imperial_token',tree='st_pr_lifeday_tree'
const id=x=>typeof x==='string'&&/^[1-9]\d{0,18}$/.test(x)&&BigInt(x)>1n&&BigInt(x)<2n**63n
const pos=n=>Number.isSafeInteger(n)&&n>0
const money=n=>Number.isInteger(n)&&n>=0&&n<=0x7fffffff
const live=x=>id(x?.id)&&pos(x.life)&&x.ready===true&&x.present===true&&x.visible!==false
const path=k=>'object/tangible/'+(k===token?'event_perk/shared_lifeday_imperial_token':products.get(k)[1])+'.iff'
export function vendor666(scope,{verified,owner219,reader,wire}){
 const result={status:'incomplete',offers:[],purchases:[],issues:[],elapsedMs:null}
 let phase='scope',product=null,prior=0,started,last,tracking=true,stopped=false
 function issue(field,expected,actual){result.issues.push({phase,product,field,expected,actual})}
 function need(v,k){if(!v){stopped=true;issue(k,true,false);throw Error('hold')}}
 function compare(k,want,got){if(!same(want,got))issue(k,want,got)}
 function template(o,t){return o.template===t||o.template===reader.opcode(t)}
 function identity(o){
  const key=o.nameRef?.key
  need(o.nameRef?.table==='static_item_n'&&typeof key==='string'&&key&&
   (!o.descriptionRef?.key||o.descriptionRef.table==='static_item_d'&&o.descriptionRef.key===key),'static-identity')
  return key
 }
 try{
  const s=structuredClone(scope)
  const roots=[s.actor,s.bag,s.vendor,s.parent,s.box]
  need(roots.every(id)&&new Set(roots).size===5&&['actor','bag','vendor','parent','box'].every(k=>pos(s[k+'Life']))&&
   ['attempt','build','generation','session','visit'].every(k=>typeof s[k]==='string'&&s[k].trim())&&
   s.scene==='talus'&&s.city==='dearic'&&s.creature==='lifeday_imperial_vendor'&&s.year==='2011'&&
   s.table==='life_day_faction_vendor'&&s.token===token,'2011-imperial')
  const w=verified()
  need(same(w.scope,s)&&w.ordinary===true&&w.active===true&&w.compatible===true&&w.oneVisit===true,'visit')
  const credits=owner219(s.actor,reader)
  function step(r){
   need(same(r.scope,s)&&pos(r.order)&&r.order>prior&&Number.isSafeInteger(r.ms)&&r.ms>=0&&
    (last===undefined||r.ms>=last),'order')
   prior=r.order;started??=r.ms;last=r.ms;result.elapsedMs=last-started
  }
  function wallet(r){
   need(r.complete===true&&r.exclusive===true&&r.creditCoverage===true&&r.noBox===true&&Array.isArray(r.inventory)&&
    Array.isArray(r.ownerFrames)&&money(r.bank)&&money(r.cash),'wallet-coverage')
   const items=new Map(),ids=new Set(roots)
   let tokens=0
   for(const o of r.inventory){
    need(live(o)&&!ids.has(o.id)&&o.parent===s.bag&&o.arrangement===-1&&money(o.count),'direct-inventory')
    ids.add(o.id)
    const k=identity(o)
    need(k===token||products.has(k),'wallet-scope')
    need(template(o,path(k)),'wallet-template')
    if(k===token){need(pos(o.count),'token-count');tokens+=o.count}
    items.set(o.id,{life:o.life,key:k,count:o.count})
   }
   need(money(tokens),'balance')
   const balance={tokens,bank:r.bank,cash:r.cash}
   if(tracking){
    try{for(const p of r.ownerFrames)credits.receive(p)}
    catch(e){
     need(e.message==='credits-changed','owner-frame')
     tracking=false;issue('continuous-credits','unchanged','changed')
    }
    if(tracking){
     const c=credits.read()
     need(c.bank===r.bank&&c.cash===r.cash,'credit-baseline')
    }
   }
   return {balance,items}
  }
  phase='catalog'
  const c=w.catalog
  step(c)
  need(c.complete===true&&live(c.box)&&c.box.id===s.box&&c.box.life===s.boxLife&&
   c.box.parent===s.parent&&live(c.parent)&&c.parent.id===s.parent&&c.parent.life===s.parentLife&&
   c.parent.parent===s.vendor&&template(c.box,'object/tangible/container/vendor/shared_npc_only.iff')&&
   c.box.nameRef?.table==='container_name'&&c.box.nameRef.key==='npc_only_buy_box','container')
  const offers=new Map(),ids=new Set(roots)
  need(Array.isArray(c.offers),'catalog-rows')
  for(const o of c.offers){
   need(live(o)&&o.parent===s.box&&!ids.has(o.id),'preview-life')
   ids.add(o.id)
   const key=identity(o)
   need(products.has(key),'offer-key')
   product=key
   const rec={key,expected:products.get(key)[0],templateMatches:template(o,path(key)),quotedTokens:null}
   result.offers.push(rec)
   need(!offers.has(key),'duplicate-offer')
   offers.set(key,o)
   compare('preview-template',true,rec.templateMatches)
   if(o.quote!=null){
    const q=o.quote
    need(q.fresh===true&&q.life===o.life&&Buffer.isBuffer(q.packet)&&q.packet.readUInt16LE()===5,'quote-life')
    const ev=wire.parseWorld(q.packet,{id:s.actor})
    need(ev?.type==='attributes'&&ev.id===o.id,'quote-item')
    const name=new reader.Reader(q.packet.subarray(14)).text()
    const rows=ev.rows.filter(([k])=>k==='@set_bonus:vendor_cost')
    need((name===''||name===key)&&rows.length===1,'quote-row')
    const m=/^[^\[\]\0\ufffd]*\[(\d+)\] Imperial Propaganda Token\n$/.exec(rows[0][1])
    if(m&&money(+m[1])&&!/credits?/i.test(rows[0][1])){rec.quotedTokens=+m[1];compare('quotedTokens',rec.expected,rec.quotedTokens)}
    else issue('quote-format','Imperial Propaganda Token only','unresolved')
   }
  }
  for(const k of products.keys())if(!offers.has(k)){product=k;issue('offer-count',1,0)}
  product=null;phase='before'
  step(w.before)
  let prev=wallet(w.before)
  result.before=prev.balance
  const seen=new Set(),retired=new Set()
  need(Array.isArray(w.purchases),'purchase-rows')
  for(const row of w.purchases){
   phase='selection';product=null
   const {selection:a,settled:b}=row
   step(a)
   const o=offers.get(a.key)
   need(o&&!seen.has(a.key)&&a.life===o.life&&a.id===o.id&&a.current===true&&a.sent===true,'single-current-preview')
   product=a.key
   const p=a.packet
   need(Buffer.isBuffer(p)&&p.length===16&&p.readUInt16LE()===3&&p.readUInt32LE(2)===0x7ca18726&&
    String(p.readBigInt64LE(6))===o.id&&p.readUInt16LE(14)===69,'stock-buy')
   seen.add(product)
   const expected=products.get(product)[0]
   const record={key:product,expected,sent:true,before:prev.balance,after:null,received:null,elapsedMs:null}
   result.purchases.push(record)
   phase='settlement'
   need(b&&b.selection===a.order&&b.settled===true,'matched-settlement')
   step(b)
   const post=wallet(b)
   record.elapsedMs=b.ms-a.ms
   record.after=post.balance
   for(const [k,want] of [['tokens',expected],['bank',0],['cash',0]]){
    const value=prev.balance[k]-post.balance[k]
    record[k+'Spent']=value;compare(k+'Spent',want,value)
   }
   const received=[]
   for(const [key,old] of prev.items){
    const now=post.items.get(key)
    if(!now){need(old.key===token&&Array.isArray(b.destroyed)&&b.destroyed.includes(key),'unconfirmed-retirement');retired.add(key)}
    else need(now.life===old.life&&now.key===old.key,'replaced')
   }
   for(const [key,now] of post.items){
    const old=prev.items.get(key)
    need(!ids.has(key)&&!retired.has(key),'reused-id')
    if(now.key===token){need(old&&now.count<=old.count,'token-inflow');continue}
    if(!old){
     need(Array.isArray(b.created)&&Array.isArray(b.newToWorld)&&b.created.includes(key)&&b.newToWorld.includes(key),'fresh-product')
     received.push({key:now.key,quantity:now.key===tree?now.count:Math.max(1,now.count)})
    }else if(old.count!==now.count){
     need(now.key===tree&&old.count>0&&now.count>old.count,'unrelated-mutation')
     received.push({key:now.key,quantity:now.count-old.count})
    }
   }
   record.received=received
   compare('received',[{key:product,quantity:1}],received)
   prev=post
  }
  product=null;phase='coverage'
  for(const key of products.keys())if(!seen.has(key)){product=key;issue('settled-purchase',1,0)}
  product=null
  if(seen.size!==5||w.complete!==true){issue('visit-coverage',5,seen.size);return result}
  result.status=result.issues.some(x=>x.field==='quote-format')?'incomplete':result.issues.length?'difference':'matched'
 }catch{if(!stopped)issue('unreadable-or-missing',true,false)}
 return result
}
