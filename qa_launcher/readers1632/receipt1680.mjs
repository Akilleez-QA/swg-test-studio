// One observed selection. No menu, send, state change, simulated draw or retry.
import {isDeepStrictEqual as same} from 'node:util'
const id=x=>typeof x==='string'&&/^[1-9]\d{0,18}$/.test(x)&&BigInt(x)>1n&&BigInt(x)<2n**63n
const nat=x=>Number.isSafeInteger(x)&&x>=0
const shared=t=>t.replace(/\/([^/]+)$/,'/shared_$1')
export function receipt1680(record,authenticate){
  const out={issue:null,selection:null,trace:null,before:null,after:null,ran:null,
    debit:null,product:null,balancesSame:null,othersSame:null,outcome:null}
  let stage='authentication'
  function check(field,expected,actual){
    if(!same(expected,actual)){
      out.issue={stage,field,expected,actual:actual??null}
      throw Error('hold')
    }
  }
  try{
    const {job:j,selection:s,callback,before,after}=authenticate(record)
    Object.assign(out,{selection:s,trace:callback?.data??null,before,after})
    stage='selection'
    const d=j.disk,f=j.faction
    check('family',true,['imperial','rebel'].includes(f)&&/^trader_0[a-d]$/.test(j.skillTemplate))
    check('owner',true,id(j.actor)&&id(j.bag)&&id(d.id)&&id(d.parent)&&d.trade===false&&nat(d.count)&&d.count<=1&&j.ordinary===true&&j.fresh===true)
    check('disk template','object/tangible/content/eow/final_data_disk'+(f==='rebel'?'_rebel':'')+'.iff',d.template)
    check('disk key',true,[null,'','item_eow_'+f+'_data_disk_combined'].includes(d.key))
    for(const [k,v] of Object.entries({actor:j.actor,actorLife:j.actorLife,id:d.id,life:d.life,key:d.key,
      template:d.template,faction:f,type:111,parent:0,flags:3,label:'@treasure_map/treasure_map:decode',once:true,sent:true}))
      check(k,v,s?.[k])
    check('ordinal',true,nat(s.order)&&s.order>0)
    stage='handler'
    check('job',j,callback?.job)
    check('selection',s,callback.selection)
    const t=callback.data
    for(const [k,v] of Object.entries({actor:j.actor,disk:d.id,key:d.key,template:d.template}))check(k,v,t?.[k])
    out.ran=true
    const key='item_eow_'+f+'_battle_plans',template='object/tangible/space/story_loot/loot_'+f+'_battle_plans.iff'
    check('eligible result',key,t.result)
    check('observed roll',true,Number.isInteger(t.roll)&&t.roll>=1&&t.roll<=100)
    const success=t.roll<=75
    if(success)check('creation',true,id(t.created))
    else check('unexpected creation',false,Object.hasOwn(t,'created'))
    check('count',d.count,t.count)
    check('consumed',true,t.consumed)
    check('rollback',false,Object.hasOwn(t,'rollbackAttempted'))
    check('capture issue',null,t.issue??null)
    check('finished',true,t.finished)
    stage='settlement'
    function cut(c){
      check('job',j,c?.job)
      check('selection',s,c.selection)
      check('coverage',true,c.complete===true&&c.current===true&&c.ordinary===true&&c.exclusive===true)
      check('balances',true,nat(c.cash)&&nat(c.bank)&&c.resources!==null&&
        typeof c.resources==='object'&&!Array.isArray(c.resources)&&Object.values(c.resources).every(nat))
      const m=new Map()
      for(const x of c.children){
        check('direct child',true,id(x.id)&&!m.has(x.id)&&nat(x.life)&&x.life>0&&nat(x.count)&&
          typeof x.template==='string'&&x.template.length>0)
        m.set(x.id,x)
      }
      for(const x of m.values()){
        const seen=new Set([x.id])
        let parent=x.parent
        while(parent!==j.bag){
          check('inventory chain',true,!seen.has(parent)&&m.has(parent))
          seen.add(parent)
          parent=m.get(parent).parent
        }
      }
      return m
    }
    const a=cut(before),b=cut(after)
    check('order',true,nat(before.order)&&before.order<s.order&&nat(after.order)&&after.order>s.order)
    out.balancesSame=before.cash===after.cash&&before.bank===after.bank&&same(before.resources,after.resources)
    const prior=a.get(d.id),now=b.get(d.id)
    check('original life',d.life,prior?.life)
    check('original parent',d.parent,prior.parent)
    check('original count',d.count,prior.count)
    check('original model',shared(d.template),prior.template)
    if(now)check('current life',prior.life,now.life)
    out.debit=Math.max(1,prior.count)-(now?Math.max(1,now.count):0)
    check('remaining count',null,now?.count??null)
    a.delete(d.id);b.delete(d.id)
    if(success){
      check('fresh product',true,t.created!==d.id&&!a.has(t.created)&&b.has(t.created))
      out.product=b.get(t.created)
      check('key',key,t.productKey)
      check('server model',template,t.productTemplate)
      check('parent',j.bag,t.productParent)
      check('recipient parent',j.bag,out.product.parent)
      check('recipient model',shared(template),out.product.template)
      check('product count',t.productCount,out.product.count)
      check('one product',1,Math.max(1,out.product.count))
      b.delete(t.created)
    }
    out.othersSame=same(a,b)
    check('other items',true,out.othersSame)
    check('other balances',true,out.balancesSame)
    out.outcome=success?'product':'failed-roll'
  }catch{out.issue??={stage,field:'input',expected:'authenticated '+stage,actual:null}}
  return out
}
