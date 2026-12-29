// Passive only. The authenticated W9 pickup is the sole source of ticket,
// model, actor, slot and unit identity. No extra item or fresh-page request.
import {isDeepStrictEqual as same} from 'node:util'
const pos=n=>Number.isSafeInteger(n)&&n>0
const nat=n=>Number.isSafeInteger(n)&&n>=0
const units=n=>n===0?1:n
const handler='handlerSuiAddToCollection'
export function add1691(record,{authenticate,hunt1691}){
  const out={issue:null,custody:null,selected:null,confirmed:null,slots:null,debit:null,receipt:null}
  let stage='authentication'
  function check(field,expected,actual){
    if(!same(expected,actual)){
      out.issue={stage,field,expected,actual:actual??null}
      throw Error('hold')
    }
  }
  try{
    const {pickup,prior,before,add,confirm,yes,settled}=authenticate(record)
    stage='pickup'
    const c=out.custody=hunt1691(pickup,x=>x)
    check('custody',null,c.issue)
    const r=c.received,j=r.job,i=r.item,k=r.slot-22703
    const binding={...j.owner,job:j}
    let last=0
    function bound(e,name){
      stage=name
      check('binding',binding,e?.binding)
      check('ordinal',true,pos(e.ordinal)&&e.ordinal>last)
      last=e.ordinal
      check('coverage',true,e.complete===true&&e.ordinary===true&&e.active===true&&e.exclusive===true)
    }
    function progress(e,name){
      bound(e,name)
      check('six hunt slots',true,Array.isArray(e.slots)&&e.slots.length===6&&[...e.slots].every(nat))
      out.slots[name]=e.slots.slice()
    }
    function inventory(e){
      check('bag',true,pos(e.revision)&&Array.isArray(e.rows)&&
        new Set(e.rows.map(x=>x.id)).size===e.rows.length)
      const item=e.rows.find(x=>x.id===i.id)
      if(item){
        for(const key of ['parent','life','template'])check(key,i[key],item[key])
        check('raw count',true,nat(item.count))
      }
      return item
    }
    function peers(e){
      return new Map(e.rows.filter(x=>x.id!==i.id&&x.template===i.template).map(x=>[x.id,x]))
    }
    function held(e){
      check('slots before credit',prior.slots,e.slots)
      check('receiving count',i.count,inventory(e)?.count)
      check('other units',peers(pickup.lane.after),peers(e))
    }
    out.slots={}
    progress(prior,'prior')
    check('before transfer',true,prior.ordinal<pickup.distribution.ordinal)
    check('empty target',0,prior.slots[k])
    last=r.ordinal
    progress(before,'before')
    held(before)
    check('current owner cut',true,before.revision>=r.revision)
    function action(e,name){
      bound(e,name)
      check('unit',i.id,e.unit)
      check('life',i.life,e.life)
      check('once',true,e.once)
      check('sent',true,e.sent)
    }
    action(add,'add')
    const rows=add.entries.filter(x=>x.type===113||x.label==='@collection:consume_item')
    check('root count',1,rows.length)
    const row=rows[0]
    check('root',true,row.type===113&&row.parent===0&&row.flags===3&&row.label==='@collection:consume_item'&&
      pos(row.item)&&row.item<=255&&add.entries.filter(x=>x.item===row.item).length===1)
    check('selection',113,add.type)
    out.selected=true
    progress(confirm,'confirm')
    held(confirm)
    check('revision',true,confirm.revision>=before.revision)
    check('pid',true,pos(confirm.page?.pid)&&confirm.page.pid<=0x7fffffff)
    check('server binding',{pid:confirm.page.pid,unit:i.id,name:'collectionConsume',handler},confirm.page)
    action(yes,'yes')
    check('original page',confirm.page.pid,yes.pid)
    check('choice','@yes',yes.choice)
    out.confirmed=true
    progress(settled,'settled')
    check('revision',true,settled.revision>confirm.revision)
    const end=inventory(settled)
    if(!end)check('retired lifetime',{id:i.id,life:i.life},settled.retired)
    else check('unexpected retirement',null,settled.retired??null)
    out.debit=units(i.count)-(end?units(end.count):0)
    check('consumed',1,out.debit)
    check('other units',peers(before),peers(settled))
    const expected=prior.slots.slice()
    expected[k]=1
    check('only target slot',expected,settled.slots)
    out.receipt={ticket:j.ticket,actor:r.actor,source:r.source,unit:i.id,life:i.life,
      key:r.key,slot:r.slot,from:prior.slots[k],to:settled.slots[k],rawBefore:i.count,rawAfter:end?.count??null}
  }catch{out.issue??={stage,field:'input',expected:'complete authenticated '+stage,actual:null}}
  return out
}
