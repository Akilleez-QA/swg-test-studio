// Passive SWG-409 projection. Studio authenticates one ordinary, continuous
// transition. No source table substitutes for a learned command or rendered view.
import {isDeepStrictEqual as same} from 'node:util'
const skill='class_medic_phase1_04', command='me_drag_1', box='expertise_me_drag'
const nat=x=>Number.isSafeInteger(x)&&x>=0
const pin=x=>typeof x==='string'&&/^[0-9a-f]{64}$/.test(x)
const text=x=>typeof x==='string'&&x.trim().length>0
const keys=x=>Array.isArray(x)&&Array.from(x).every(text)&&new Set(x).size===x.length
const diff=(b,a)=>nat(a)&&nat(b)?a-b:null

export function wheel1721(record,authenticate){
 const out={before:null,after:null,issues:[],grantCount:null,grantSources:null,
   commandDelta:null,pointDelta:null,netCost:null,expertiseView:null}
 const note=(stage,field,expected,actual)=>out.issues.push({stage,field,expected,actual:actual??null})
 const check=(stage,k,want,got)=>{if(want!==got)note(stage,k,want,got)}
 let r
 try{r=authenticate(record)}catch{}
 const b=r?.binding
 if(!['actor','attempt','build','generation','session','beforeDigest'].every(k=>text(b?.[k]))||
    !(text(b.life)||nat(b.life))||b.ordinary!==true||b.profession!=='medic_1a'||r.continuous!==true){
   note('binding','actor','one authenticated continuous ordinary Medic')
   return out
 }
 out.binding=b
 out.reference=r.mapping?.identities?.['409']??null
 if(out.reference){
   check('mapping','grant',skill,out.reference.grant)
   check('mapping','command',command,out.reference.command)
   check('mapping','dragExpertise',false,out.reference.dragExpertise)
 }
 const n=r.awards
 const bound=Array.isArray(n?.rows)&&n.rows.length>=2&&n.rows.every(row=>['actor','attempt','build','generation','life','beforeDigest'].every(k=>row?.job?.[k]===b[k]))
 const native=bound&&n.counts!=null
 if(!native)note('native','awards1721','bound W10 counts',n?.missing)
 else {
   out.nativeIssues=n.issues
   out.grantCount=n.counts.written
   out.grantSources=n.rows.filter(e=>e.phase==='provided'&&e.command===command).map(e=>e.skill)
   check('native','grantCount',1,out.grantCount)
   check('native','matched',true,n.matched)
 }
 function view(x,stage,start,end){
   if(!same(x?.binding,b)||x.rendered!==true||!pin(x.evidence)||!nat(x.ordinal)||
      x.ordinal<start||x.ordinal>end||x.stage!==stage){
     note(stage,'rendered','direct current client observation')
     return null
   }
   return x
 }
 for(const [stage,level,want,earned] of [['before',9,false,0],['after',10,true,5]]){
   const x=r[stage]
   if(!same(x?.binding,b)||x.stage!==stage||x.current!==true||!nat(x.ordinal)||
      !nat(x.end)||x.end<x.ordinal){
     note(stage,'snapshot','bound current observation')
     continue
   }
   const m=out[stage]={level:x.level,ordinal:x.ordinal,end:x.end,skill:null,dragBox:null,
     learned:null,hasCommand:x.hasCommand??null,refs:null,points:{},wheel:null}
   check(stage,'level',level,x.level)
   if(keys(x.skills)){
     m.skill=x.skills.includes(skill)
     m.dragBox=x.skills.includes(box)
     check(stage,'skill',want,m.skill)
     check(stage,'dragBox',false,m.dragBox)
   }else note(stage,'skills','complete unique skill keys')
   if(keys(x.commands)){
     m.learned=x.commands.includes(command)
     check(stage,'learned',want,m.learned)
   }else note(stage,'commands','complete unique command keys')
   if(m.hasCommand!==null)check(stage,'hasCommand',want,m.hasCommand)
   const c=native?n.rows.at(want?-1:0):null
   if(c){
     m.refs=c.count
     m.mapPresent=c.present
     check(stage,'nativePresence',m.learned,c.present)
   }
   const ledger=c?.ledger
   const ranks=ledger?.allocated
   m.points={earned:nat(ledger?.earned)?ledger.earned:null,
     allocated:keys(ranks)?ranks.filter(x=>x!=='expertise').length:null,
     free:nat(ledger?.freePoints)?ledger.freePoints:null}
   for(const [k,v] of Object.entries({earned,allocated:0,free:earned}))check(stage,k,v,m.points[k])
   const w=m.wheel=view(x.wheel,stage,x.ordinal,x.end)
   if(w){
     check(stage,'wheelLevel',level,w.level)
     check(stage,'wheelNode',skill,w.node)
     check(stage,'wheelLearned',want,w.learned)
     check(stage,'wheelLabel','Drag Corpse',w.label)
   }
 }
 const a=out.before,z=out.after
 if(!a||!z||a.end>=z.ordinal){
   note('transition','order','CL9 observation before CL10 observation')
   return out
 }
 out.commandDelta=diff(a.refs,z.refs)
 out.pointDelta=Object.fromEntries(['earned','allocated','free'].map(k=>[k,diff(a.points[k],z.points[k])]))
 const d=out.pointDelta
 if(d.earned!==null&&d.free!==null)out.netCost=d.earned-d.free
 check('transition','netCost',0,out.netCost)
 check('transition','allocatedDelta',0,d.allocated)
 const v=out.expertiseView=view(r.expertiseView,'Field Survival',z.ordinal,z.end)
 if(v)check('Field Survival','dragBoxVisible',false,v.dragBoxVisible)
 if(r.expertisePurchases!=null)check('transition','expertisePurchases',0,r.expertisePurchases)
 return out
}
