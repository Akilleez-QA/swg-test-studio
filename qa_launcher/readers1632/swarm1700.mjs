// Single archived craft/use slice. No menu, action, event or acquisition.
import {isDeepStrictEqual as same} from 'node:util'
const id=x=>typeof x==='string'&&/^[1-9]\d{0,18}$/.test(x)&&BigInt(x)>1n&&BigInt(x)<2n**63n
const pos=x=>Number.isSafeInteger(x)&&x>0
const text=x=>typeof x==='string'&&!!x.trim()
const base='object/tangible/event_perk/'
export function swarm1700(record,authenticate){
  const out={issue:null,stack:null,sent:null,effect:null,debit:null,receipt:null}
  let stage='authentication'
  function check(field,expected,actual){
    if(!same(expected,actual)){
      out.issue={stage,field,expected,actual:actual??null}
      throw Error()
    }
  }
  try{
    const {job:j,craft:c,initial,before,use:u,result:r,after}=structuredClone(authenticate(record))
    stage='binding'
    const v=j.variant,a=j.owner
    check('job',true,['bat','spider'].includes(v)&&[j.attempt,j.generation,j.build,a.peer,a.session].every(text)&&
      id(a.actor)&&id(a.bag)&&a.bag!==a.actor&&[a.epoch,a.actorLife,a.bagLife].every(pos))
    const name='gmf_crafted_'+v+'_pheromone.iff',buff='event_halloween_'+v+'_swarm'
    const draft='object/draft_schematic/item/theme_park/item_'+v+'_pheromone.iff'
    const binding={...a,job:j}
    function bound(e){
      check('binding',binding,e.binding)
      check('coverage',true,e.complete===true&&e.ordinary===true&&pos(e.ordinal))
    }
    stage='craft'
    bound(c)
    check('transaction',true,text(c.craft)&&c.craft===initial.craft)
    check('actual draft',draft,c.draft)
    check('crafted output',base+name,c.template)
    check('prototype',true,c.factory===false&&c.crafter===a.actor&&id(c.id)&&
      ![a.actor,a.bag].includes(c.id)&&pos(c.life)&&c.attribute==='charges'&&
      Number.isFinite(c.currentValue)&&c.currentValue>=50&&c.currentValue<=100)
    check('server count',Math.trunc(c.currentValue),c.count)
    function cut(e){
      bound(e)
      check('inventory',true,pos(e.revision)&&Array.isArray(e.rows)&&new Set(e.rows.map(x=>x.id)).size===e.rows.length)
      const item=e.rows.find(x=>x.id===c.id)
      if(item){
        check('shared model',base+'shared_'+name,item.template)
        check('owner and lifetime',true,item.parent===a.bag&&item.life===c.life&&item.ready===true&&
          item.present===true&&item.arrangement===-1&&pos(item.count)&&item.count===e.serverCount)
      }
      return item
    }
    stage='initial'
    const first=cut(initial)
    check('post-craft order',true,c.ordinal<initial.ordinal)
    check('actual stack',c.count,first?.count)
    check('displayed charges',c.count,initial.displayed)
    out.stack={variant:v,craft:c.craft,id:c.id,life:c.life,actor:a.actor,bag:a.bag,count:c.count}
    if(!before)return {...out,issue:{stage:'use',field:'before',expected:'original cut',actual:null}}
    stage='before'
    const x=cut(before)
    check('same stack',true,!!x&&before.ordinal>=initial.ordinal&&before.revision>=initial.revision&&
      x.count<=first.count&&(before.ordinal!==initial.ordinal||same(before,initial))&&
      (x.count===first.count||before.revision>initial.revision))
    stage='use'
    bound(u)
    check('outbound',true,u.ordinal>before.ordinal&&u.type===21&&u.id===c.id&&u.life===c.life&&
      u.actor===a.actor&&u.once===true&&u.sent===true&&text(u.invocation))
    out.sent=true
    stage='result'
    bound(r)
    check('handler',true,r.ordinal>u.ordinal&&r.invocation===u.invocation&&r.actor===a.actor&&
      r.id===c.id&&r.life===c.life&&r.type===21&&r.handler==='item.target_buff')
    check('resolved buff',buff,r.buff)
    check('result',true,typeof r.applied==='boolean')
    out.effect={target:r.target,buff:r.buff,applied:r.applied}
    if(r.applied){
      check('actual target',true,id(r.target)&&r.target!==a.bag&&r.target!==c.id&&r.player===true&&
        pos(r.targetLife)&&(r.target!==a.actor||r.targetLife===a.actorLife))
      check('new effect',true,r.preexisting===false&&r.added===true&&r.appliedBuff===buff&&
        r.appliedTarget===r.target&&r.appliedLife===r.targetLife)
    }else check('failed use',true,text(r.reason)&&r.added===false)
    stage='settlement'
    const y=cut(after)
    check('ordered',true,after.ordinal>r.ordinal&&after.revision>=before.revision)
    if(!y){
      check('positive retirement',{id:c.id,life:c.life,destroyed:true},after.retired)
      check('no surviving count',null,after.serverCount)
    }else check('no retirement',null,after.retired??null)
    out.debit=x.count-(y?.count??0)
    check('charge delta',r.applied?1:0,out.debit)
    if(r.applied)check('new revision',true,after.revision>before.revision)
    out.receipt={...out.stack,from:x.count,to:y?.count??0,retired:!y,outcome:r.applied?'effect':'refused'}
  }catch{out.issue??={stage,field:'input',expected:'authenticated '+stage,actual:null}}
  return out
}

// Existing independent stock evidence only. Never use trade setup as a sale.
export function vendor1700(record,authenticate){
  try{
    const {job:j,row,price,quantity}=authenticate(record)
    const v=j.variant
    return ['bat','spider'].includes(v)&&[j.attempt,j.generation,j.build].every(text)&&price===5000&&
      quantity===1&&row.key==='item_event_halloween_'+v+'_pheromone_01_01'&&row.charges===1&&
      row.template===base+'shared_halloween_'+v+'_pheromone.iff'
      ?{variant:v,key:row.key,price,quantity}:null
  }catch{return null}
}
