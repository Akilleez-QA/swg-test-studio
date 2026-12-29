// One authenticated Other purchase, ending at the pre-Add boundary.
// W7 owns current page selection. W5 owns all manual collection evidence.
import {isDeepStrictEqual as same} from 'node:util'
const key='eow_scavenger_collection_broken_holoshroud'
const template='object/tangible/loot/creature_loot/collections/eow_defective_holoshroud.iff'
const shared=template.replace('/eow_','/shared_eow_')
const label='@static_item_n:'+key+' (Cost: 250)'
const pos=x=>Number.isSafeInteger(x)&&x>0
const nat=x=>Number.isInteger(x)&&x>=0&&x<=2147483647
const id=x=>typeof x==='string'&&/^[1-9]\d{0,18}$/.test(x)&&BigInt(x)>1n&&BigInt(x)<2n**63n
const text=x=>typeof x==='string'&&!!x.trim()
const units=x=>x===0?1:x
export function purchase1694(record,authenticate){
  const out={issue:null,sent:null,debit:null,source:null,received:null}
  let stage='authentication'
  function check(field,expected,actual){
    if(!same(expected,actual)){
      out.issue={stage,field,expected,actual:actual??null}
      throw Error()
    }
  }
  try{
    const {job:j,listing:l,lane,distribution:s,payment:p}=structuredClone(authenticate(record))
    stage='buyer'
    const a=j.owner,b=j.theater,roots=[a.actor,a.bag,b.vendor,b.building,b.entrance]
    check('scope',true,j.ticket==='907'&&b.ticket===j.ticket&&b.trial===false&&j.key===key&&
      j.slot===22706&&j.template===template&&j.endgame===true&&b.buildout==='1105845'&&
      b.actor===a.actor&&b.actorLife===a.actorLife&&b.session===a.session&&
      roots.every(id)&&new Set(roots).size===roots.length&&[a.peer,a.session].every(text)&&
      [a.actorLife,a.bagLife,a.epoch,b.vendorLife,b.buildingLife,b.cellLife].every(pos)&&
      ['attempt','generation','build'].every(k=>text(j[k])&&b[k]===j[k]))
    check('theater',b,l.binding)
    check('phase','listed',l.phase)
    check('listing issue',null,l.issue)
    const q=l.stock
    stage='Other'
    check('row',true,q.handler==='msgStorytellerTokenPurchaseSelected'&&q.key===key&&
      q.cost===250&&nat(q.page)&&nat(q.row)&&q.rows[q.row]===label&&q.index===0&&
      q.rows.filter(x=>x.startsWith('@static_item_n:'+key+' ')).length===1&&
      Array.isArray(q.values)&&q.values.includes(String(q.row)))
    const {before:u,after:v}=lane
    const binding={...a,job:j}
    function bound(e){
      check('binding',binding,e.binding)
      check('coverage',true,e.complete===true&&e.active===true&&e.ordinary===true&&
        e.exclusive===true&&pos(e.ordinal))
    }
    function cut(e){
      bound(e)
      check('wallet',true,nat(e.cash)&&nat(e.bank))
      check('hunt slots',true,e.slots.length===6&&e.slots.every(nat))
      check('inventory',true,pos(e.revision)&&Array.isArray(e.rows)&&
        new Set(e.rows.map(x=>x.id)).size===e.rows.length&&e.rows.every(x=>id(x.id)&&
          !roots.includes(x.id)&&pos(x.life)&&text(x.template)&&(x.template!==shared||nat(x.count))))
    }
    stage='prior'
    cut(u)
    check('slot 22706',0,u.slots[3])
    stage='selection'
    bound(s)
    check('current response',{vendor:b.vendor,page:q.page,index:q.index,values:q.values,handler:q.handler},
      s.response)
    check('one current send',true,u.ordinal<s.ordinal&&s.current===true&&s.once===true&&s.sent===true)
    out.sent=true
    stage='issuance'
    bound(p)
    check('sale',true,s.ordinal<p.ordinal&&p.page===q.page&&p.vendor===b.vendor&&p.key===key&&
      p.cost===250&&p.numCharges===0&&p.promptCount===0&&p.created===1&&p.parent===a.bag&&
      p.template===template&&id(p.source)&&!roots.includes(p.source)&&!u.rows.some(x=>x.id===p.source))
    out.source=p.source
    stage='settlement'
    cut(v)
    check('settled cut',true,v.ordinal>p.ordinal&&v.revision>u.revision)
    out.debit=u.cash+u.bank-v.cash-v.bank
    check('requests',1,p.requests)
    check('payment settled',true,p.settled)
    check('credits',250,out.debit)
    check('no offsetting inflow',true,u.cash>=v.cash&&u.bank>=v.bank)
    check('no automatic credit',u.slots,v.slots)
    stage='custody'
    const z=p.merge,dest=z==null?p.source:z.destination
    const item=v.rows.find(x=>x.id===dest)
    check('direct item',true,item?.template===shared&&item.parent===a.bag)
    let previous=dest
    if(z!=null){
      // Coronet permits either survivor. Only an explicit destroyed-source
      // edge can link a prior stack to a newly issued survivor.
      previous=dest===p.source?z.source:dest
      const old=u.rows.find(x=>x.id===previous)
      check('merge edge',true,z.source!==dest&&(dest===p.source||z.source===p.source)&&
        z.destroyed===true&&!v.rows.some(x=>x.id===z.source)&&z.key===key&&z.destinationKey===key&&
        old?.template===shared&&old.parent===a.bag&&
        (dest===p.source?!u.rows.some(x=>x.life===item.life):old.life===item.life))
      check('one merged unit',units(old.count)+1,item.count)
    }else check('one unit',1,units(item.count))
    const others=(e,skip)=>new Map(e.rows.filter(x=>x.id!==skip).map(x=>[x.id,x]))
    check('other inventory unchanged',true,same(others(u,previous),others(v,dest)))
    out.received={job:j,actor:a.actor,bag:a.bag,item,source:p.source,key,slot:22706,
      revision:v.revision,ordinal:v.ordinal}
  }catch{out.issue??={stage,field:'input',expected:'complete authenticated '+stage,actual:null}}
  return out
}
