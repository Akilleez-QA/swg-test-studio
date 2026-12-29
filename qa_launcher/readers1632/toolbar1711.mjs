// SWG-930/932. Read already authenticated Windows frames, never operate the UI.
// Timestamps are ordered integer microseconds on the host's correlated clock.
import {isDeepStrictEqual as same} from 'node:util'
const families=['ampule','grenade']
const natural=n=>Number.isSafeInteger(n)&&n>=0
const tag=x=>typeof x==='string'&&x.trim().length>0
const digest=x=>tag(x)&&/^[a-f0-9]{64}$/.test(x)
const actor=x=>tag(x)&&/^[1-9]\d{0,18}$/.test(x)&&BigInt(x)>1n&&BigInt(x)<2n**63n
export function toolbar1711(raw,authenticate){
 const out={binding:null,observations:{},issues:[]}
 let stage='binding'
 const issue=(field,expected,actual)=>out.issues.push({stage,field,expected,actual:actual??null})
 const fail=Symbol()
 function need(field,want,got){
   if(!same(want,got)){issue(field,want,got);throw fail}
 }
 const guard=fn=>{try{fn()}catch(e){if(e!==fail)issue('provider','authenticated complete record',null)}}
 const seen=new Set(),casts=new Set()
 guard(()=>{
   const {binding:b,windows}=structuredClone(authenticate(raw))
   for(const k of ['attempt','generation','build','scene','session','medicLife','allyLife','clock','pane'])
     need(k,true,tag(b[k]))
   need('pair',true,actor(b.medic)&&actor(b.ally)&&b.medic!==b.ally)
   need('swift bonus',true,Number.isFinite(b.swiftBonus)&&b.swiftBonus>0)
   for(const k of ['clientTable','serverTable'])need(k,true,digest(b[k]))
   for(const k of ['effective','ordinary','continuous','windows'])need(k,true,b[k])
   for(const f of families){
     const s=b[f]
     need(f+' learned',true,s.learned)
     need(f+' command',true,typeof s.command==='string'&&
       (f==='ampule'?/^me_bacta_ampule_[1-6]$/:/^me_bacta_grenade_[1-5]$/).test(s.command))
     need(f+' slot',true,natural(s.slot))
     for(const side of ['client','server']){
       const row=s[side]
       for(const [k,v] of Object.entries({command:s.command,cooldownGroup:f==='ampule'?'amp_gre_link':'me_heal',
           cooldownTime:f==='ampule'?2:8,cooldownGroup2:'',cooldownTime2:0,executionMs:250}))
         need(f+' '+side+' '+k,v,row?.[k])
     }
   }
   need('distinct slots',true,b.ampule.slot!==b.grenade.slot)
   out.binding=b
   for(const f of families)guard(()=>{
     stage=f
     const w=windows?.[f],s=b[f],other=f==='ampule'?'grenade':'ampule'
     const r=out.observations[f]={execution:null,frames:[],reuse:null,firstReadyUs:null,
       lastBlockedUs:null,otherAtFirstReady:null,prior:null,
       retained:w??null}
     function execution(e){
       need('execution binding',b,e?.binding)
       need('command',s.command,e.command)
       need('recipient',b.ally,e.target)
       need('caster',b.medic,e.caster)
       need('execution source','server-execution',e.kind)
       need('applied',true,e.applied)
       need('identity',true,tag(e.id)&&!casts.has(e.id))
       need('time',true,natural(e.startUs)&&natural(e.endUs)&&e.endUs>=e.startUs)
       casts.add(e.id)
     }
     const e=w?.execution
     execution(e)
     r.execution=e
     r.executionUs=e.endUs-e.startUs
     need('injured ally',true,e.injuredEligible)
     if(e.swiftProc!==true)issue('Swift Heal','observed proc required for reset comparison',e.swiftProc)
     if(w.reuse!=null)guard(()=>{
       stage=f+' reuse'
       execution(w.reuse)
       need('later execution',true,w.reuse.startUs>=e.endUs)
       r.reuse=w.reuse
       r.reuseDelayUs=w.reuse.startUs-e.endUs
     })
     stage=f+' frames'
     need('frames',true,Array.isArray(w.frames)&&w.frames.length>0)
     let last=-1,prior=false,gap=false
     for(const frame of w.frames){
       const count=r.frames.length
       guard(()=>{
         need('frame binding',b,frame.binding)
         need('cast',e.id,frame.cast)
         need('source','windows-toolbar',frame.source)
         need('frame identity',true,tag(frame.id)&&!seen.has(frame.id)&&digest(frame.captureSha256))
         need('time order',true,natural(frame.us)&&frame.us>last)
         need('current',true,frame.current)
         need('visible pane',b.pane,frame.pane)
         need('target',b.ally,frame.target)
         for(const k of families){
           const x=frame[k]
           need(k+' slot',b[k].slot,x?.slot)
           need(k+' command',b[k].command,x.command)
           need(k+' visible',true,x.visible)
         }
         seen.add(frame.id);last=frame.us
         const row={frame,relativeUs:frame.us-e.endUs,available:{ampule:null,grenade:null}}
         r.frames.push(row)
         if(frame.us<e.startUs)prior=true
         // Keep transition frames, without interpreting the execution overlay.
         if(frame.us>=e.startUs&&frame.us<e.endUs)return
         if(r.reuse&&frame.us>=r.reuse.startUs)return
         for(const k of families){
           const x=frame[k]
           if(frame.unobscured!==true||frame.executing!==false||frame.warming!==false||
              x.override!==false||x.queued!==false||x.ambiguous!==false||
              !['ready','cooldown','disabled'].includes(x.observed)){
             issue(k+' '+frame.id,'direct unambiguous slot observation',x.observed)
             continue
           }
           row.available[k]=x.observed==='ready'
         }
         if(frame.us<e.startUs){
           r.prior={id:frame.id,available:row.available}
           return
         }
         if(gap||r.firstReadyUs!==null)return
         if(row.available[f]===true){
           r.firstReadyUs=row.relativeUs
           r.otherAtFirstReady=row.available[other]
         }else if(row.available[f]===false)r.lastBlockedUs=row.relativeUs
       })
       if(count===r.frames.length)gap=true
     }
     if(!prior||r.prior?.available[f]!==true)
       issue('before','selected slot observed ready before execution',r.prior)
     if(r.firstReadyUs!==null&&r.otherAtFirstReady!==true)
       issue(other+' availability','other slot ready in same frame',r.otherAtFirstReady)
     if(r.firstReadyUs===null)issue('availability','observed ready after execution before reuse',null)
     if(!r.reuse)issue('reuse','matching later server execution',null)
   })
 })
 return out
}
