// Studio authenticates W9's original transcript once, including the W3 retained
// strings, W2 presentations, ledger.payload.awards and the shared Field view.
import {createHash} from 'node:crypto'
const sha=s=>createHash('sha256').update(s,'utf8').digest('hex')
export function link409(record,authenticate,{wheelViews1722,medic1722,wheel1721}){
 const issues=[],out={issues,medic:null,views:null,wheel:null,promotion:null,calls:null,writes:null}
 function note(field,expected,actual){issues.push({field,expected,actual:actual??null})}
 let r
 try{r=structuredClone(authenticate(record))}catch{}
 if(!Array.isArray(r?.observations)||!r.job){
   note('transcript','authenticated original observations')
   return out
 }
 const one=k=>{
   const rows=r.observations.filter(e=>e?.kind===k)
   return rows.length===1?rows[0]:null
 }
 const client={binding:r.job,continuous:r.stream?.continuous,clientBuild:r.clientBuild}
 for(const stage of ['before','after']){
   const e=one(stage),ui=one(stage==='before'?'wheelBefore':'wheelAfter')
   if(!e)continue
   const p=e.payload,raw=p?.retained
   let data
   try{if(typeof raw==='string')data=JSON.parse(raw)}catch{}
   if(!data||!Number.isSafeInteger(data.ms)||!Number.isSafeInteger(data.level)||
      !['skills','commands','working','bank','total','cap'].every(k=>Object.hasOwn(data,k))||
      (stage==='before'&&sha(raw)!==r.job.beforeDigest)){
     note(stage,'original W3 settled cut with matching retained identity')
     e.payload=null
     continue
   }
   // Never accept lists or level from an independently reconstructed summary.
   const {binding,ordinal,end,current}=p
   e.payload={binding,ordinal,end,current,stage,level:data.level,skills:data.skills,
     commands:data.commands,ms:data.ms,total:data.total,working:data.working,bank:data.bank,cap:data.cap}
   if(ui)client[stage]={...e.payload,presentation:ui.payload}
 }
 const views=out.views=wheelViews1722(client,x=>x)
 for(const stage of ['before','after']){
   const ui=one(stage==='before'?'wheelBefore':'wheelAfter')
   if(ui)ui.payload=views[stage]
 }
 const medic=out.medic=medic1722(r,x=>x)
 const d=medic.drag409,w=d?.wheel
 if(medic.issue||!w)return out
 const tr=d.inputs.transition
 const ordered=x=>Number.isSafeInteger(x?.ordinal)&&Number.isSafeInteger(x?.end)&&x.ordinal<=x.end
 const continuous=w.continuous===true&&tr!=null&&ordered(w.before)&&ordered(w.after)&&
   w.before.end<one('transition')?.ordinal&&one('transition')?.ordinal<w.after.ordinal&&
   !d.issues.some(i=>['before order','after order','before coverage','after coverage',
     'promotion path','retained before','promotion stream','planned transition'].includes(i.step))
 if(continuous&&w.before?.current===true&&w.after?.current===true&&
    w.before.end<w.after.ordinal&&w.before.ms<=w.after.ms){
   out.promotion=w.before.level===9&&w.after.level===10
 }
 // Preserve original native evidence even when not attributable to a promotion.
 const attributable=out.promotion===true&&
   !d.issues.some(i=>i.step==='ledger interval'||i.step==='native boundaries')
 const input={...w,awards:attributable?w.awards:null}
 if(out.promotion!==true)note('promotion','observed CL9 to CL10',out.promotion)
 out.wheel=wheel1721(input,x=>x)
 if(attributable&&w.awards?.counts){
   out.calls=w.awards.counts.commandCall??null
   out.writes=out.wheel.grantCount
 }
 return out
}
