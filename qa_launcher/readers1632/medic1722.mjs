// Passive private input join. No grant expectations or presentation synthesis.
// The trusted verifier authenticates each original payload and its enclosing
// identity, ordering and continuity against the same retained source stream.
import {isDeepStrictEqual as same} from 'node:util'
const text=x=>typeof x==='string'&&!!x.trim()
const pos=x=>Number.isSafeInteger(x)&&x>0
const id=x=>text(x)&&/^[1-9]\d{0,18}$/.test(x)&&BigInt(x)>1n&&BigInt(x)<2n**63n
const roles=['field','before','wheelBefore','transition','after','wheelAfter','ledger']
function section(){return {issue:null,issues:[],inputs:{}}}
function hold(part,step,expected,actual){
  const issue={step,expected,actual:actual??null}
  part.issue??=issue
  part.issues.push(issue)
}
export function medic1722(record,authenticate){
  const field=section(),drag=section()
  const out={job:null,field405:field,drag409:drag,issue:null}
  let step='authentication'
  try{
    const {job:j,stream,plan,observations,mapping}=structuredClone(authenticate(record))
    step='one ordinary Medic'
    if(![j.attempt,j.build,j.generation,j.session].every(text)||!id(j.actor)||!(pos(j.life)||text(j.life))||j.ordinary!==true||j.profession!=='medic_1a'||
        !same(stream.job,j)||stream.ordinary!==true||stream.medic!==true||
        !text(stream.id)||!pos(stream.start)||!pos(stream.end)||stream.start>stream.end||
        !Array.isArray(observations))throw Error()
    out.job=j
    const grouped=new Map(roles.map(k=>[k,[]]))
    for(const row of observations){
      step='source identity'
      if(!grouped.has(row?.kind))throw Error()
      grouped.get(row.kind).push(row)
    }
    const orders=new Map()
    for(const kind of roles){
      const bucket=grouped.get(kind),part=kind==='field'?field:drag
      if(bucket.length!==1){hold(part,kind+' records',1,bucket.length);continue}
      const e=bucket[0]
      if(!same(e.job,j)||e.stream!==stream.id||e.authenticated!==true||
         e.continuous!==true||!pos(e.ordinal)||e.ordinal<stream.start||e.ordinal>stream.end){
        hold(part,kind+' binding','same original actor, session, lifetime and ordered stream',
          !same(e.job,j)?'subject mismatch':e.stream!==stream.id?'stream mismatch':
          e.authenticated!==true?'unverified':e.continuous!==true?'continuity unknown':'ordinal outside stream')
        continue
      }
      if(e.payload==null){hold(part,kind+' payload','original observation',null);continue}
      const p=e.payload
      if(typeof p!=='object'||Array.isArray(p)||['actor','life','attempt','build','generation','session']
         .some(k=>Object.hasOwn(p,k)&&p[k]!==j[k])){
        hold(part,kind+' source','original subject','conflicting payload')
        continue
      }
      if(!(kind==='field'?Object.entries(j).every(([k,x])=>p.binding?.[k]===x):same(p.binding,j))||(kind==='field'&&p.view!==e.view)||
          (['before','after','wheelBefore','wheelAfter'].includes(kind)&&p.ordinal!==e.ordinal)){
        hold(part,kind+' identity','original binding, view and ordinal','mismatch')
        continue
      }
      part.inputs[kind]=p
      orders.set(kind,e.ordinal)
      if(e.complete!==true)hold(part,kind+' coverage',true,e.complete)
      if(kind==='field'){
        if(!text(e.view)||e.viewCount!==1)hold(field,'Field Survival view','one original view',e.viewCount)
      }else if(!text(plan?.transition)||e.transition!==plan.transition){
        delete drag.inputs[kind]
        orders.delete(kind)
        hold(drag,kind+' transition','original promotion','unbound')
      }
    }
    step='promotion continuity'
    if(!plan||!same(plan.job,j)||plan.stream!==stream.id||!text(plan.transition)||
       plan.from!==9||plan.to!==10||plan.count!==1)
      hold(drag,'planned transition','one CL9 to CL10 on this stream',plan?.count)
    if(stream.continuous!==true)hold(drag,'promotion stream',true,stream.continuous)
    const tr=drag.inputs.transition
    if(tr){
      if(tr.path!=='dragAdvance1721'||tr.attempts!==1||tr.stock!==true)
        hold(drag,'promotion path','one stock dragAdvance1721',{path:tr.path,attempts:tr.attempts,stock:tr.stock})
      for(const flag of ['directGrant','expertiseSpend','respec','relogin']){
        if(tr[flag]!==false)hold(drag,flag,false,tr[flag])
      }
      const before=grouped.get('before')[0]
      if(!orders.has('before')||!text(before.digest)||before.digest!==tr.retainedBefore||before.digest!==j.beforeDigest)
        hold(drag,'retained before','authenticated CL9 source digest','missing or changed')
      for(const kind of ['before','wheelBefore','after','wheelAfter']){
        if(!orders.has(kind))continue
        const prior=kind==='before'||kind==='wheelBefore'
        if(prior?orders.get(kind)>=orders.get('transition'):orders.get(kind)<=orders.get('transition'))
          hold(drag,kind+' order',prior?'before transition':'after transition',orders.get(kind))
      }
      if(orders.has('ledger')){
        const e=grouped.get('ledger')[0]
        if(!pos(e.open)||!pos(e.close)||e.open<stream.start||e.close>stream.end||
           e.open>=orders.get('transition')||e.close<=orders.get('transition')||
           (orders.has('after')&&e.close<orders.get('after')))
          hold(drag,'ledger interval','covers promotion within original skill cuts',[e.open,e.close])
      }
    }
    // Retain incomplete originals. Only independently bound views may be joined.
    field.view=field.inputs.field??null
    const d=drag.inputs
    const bindingOK=stream.continuous===true&&same(plan?.job,j)&&plan?.stream===stream.id&&
      plan?.count===1&&plan?.from===9&&plan?.to===10&&text(plan?.transition)
    const w=drag.wheel={binding:j,mapping,continuous:bindingOK,expertisePurchases:tr?.expertisePurchases??null}
    for(const side of ['before','after']){
      const snapshot=d[side],wheel=d[side==='before'?'wheelBefore':'wheelAfter']
      if(!snapshot)continue
      const {wheel:embedded,...facts}=snapshot
      if(embedded!=null&&!same(embedded,wheel))hold(drag,side+' wheel','same original cut','embedded conflict')
      w[side]={...facts,wheel:wheel??null}
    }
    if(d.ledger){
      const row=grouped.get('ledger')[0]
      const n=d.ledger.awards
      const valid=row.complete===true&&pos(row.open)&&pos(row.close)&&
        row.open<orders.get('transition')&&row.close>=orders.get('after')&&
        row.open>=stream.start&&row.close<=stream.end&&row.open>=d.before?.end&&
        row.close<=d.after?.end&&Array.isArray(n?.rows)&&n.rows.length>=2&&
        n.rows.every(r=>['actor','life','attempt','generation','build','beforeDigest'].every(k=>r?.job?.[k]===j[k]))
      if(valid)w.awards=n
      else hold(drag,'native boundaries','bound original W10 ledger','unresolved')
    }
    if(tr&&(!same(plan?.job,j)||tr.stock!==true||tr.attempts!==1||tr.path!=='dragAdvance1721'||
      tr.directGrant!==false||tr.respec!==false||tr.relogin!==false||!text(tr.retainedBefore)||
      j.beforeDigest!==tr.retainedBefore||grouped.get('before')[0]?.digest!==tr.retainedBefore))w.continuous=false
    if(!tr||grouped.get('transition')[0]?.complete!==true)w.continuous=false
    const v=grouped.get('field')[0]?.expertiseView
    if(v&&field.issue===null&&field.view&&same(v.binding,j)&&v.view===field.view.view&&
       v.stage==='Field Survival'&&v.ordinal>=d.after?.ordinal&&v.ordinal<=d.after?.end)
      w.expertiseView=v
    return out
  }catch{
    out.issue={step,expected:'verified single-subject source',actual:'missing or invalid'}
    hold(field,step,out.issue.expected,out.issue.actual)
    hold(drag,step,out.issue.expected,out.issue.actual)
    return out
  }
}
