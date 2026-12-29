// Passive QA source seams. Studio supplies a bounded nonthrowing presentation sink.
import {createHash} from 'node:crypto'
import {isDeepStrictEqual as same} from 'node:util'
const skill='class_medic_phase1_04', command='me_drag_1'
const text=x=>typeof x==='string'&&x.trim().length>0
export function wheelViews1722(record,authenticate){
 const out={before:null,after:null,issues:[]}
 const issue=(stage,field,expected,actual=null)=>out.issues.push({stage,field,expected,actual})
 let r
 try{r=authenticate(record)}catch{}
 const b=r?.binding
 if(r?.continuous!==true||!['actor','attempt','build','generation','session','beforeDigest'].every(k=>text(b?.[k]))||
    !(text(b.life)||(Number.isSafeInteger(b.life)&&b.life>0))||
    b.profession!=='medic_1a'||b.ordinary!==true||!text(r.clientBuild)){
   issue('binding','identity','one continuous ordinary Medic and verified client')
   return out
 }
 for(const stage of ['before','after']){
   const s=r[stage], v=s?.presentation
   const nat=n=>Number.isSafeInteger(n)&&n>=0
   if(!same(s?.binding,b)||s.stage!==stage||s.current!==true||!same(v?.binding,b)||
      v.stage!==stage||v.clientBuild!==r.clientBuild||!nat(s.ordinal)||!nat(s.end)||!nat(v.ordinal)||
      v.ordinal<s.ordinal||v.ordinal>s.end||!text(v.frame)||!text(v.evidence)||!/^[a-f0-9]{64}$/.test(v.evidence)){
     issue(stage,'frame','bound current frame within snapshot')
     continue
   }
   if(v.presented!==true||v.nodeVisible!==true||v.node!==skill||v.context!==skill||
      !nat(v.level)||typeof v.learned!=='boolean'||v.level!==s.level||!text(v.revision)||
      v.stable!==true||v.complete!==true||!Array.isArray(v.matches)){
     issue(stage,'wheel','stable ground node and complete current presentation',v.level)
     continue
   }
   const m=v.matches[0]
   if(v.matches.length>1||v.matches.length===1&&(!m||m.command!==command||!text(m.cell)||
       m.cell!==m.visualCell||m.revision!==v.revision||m.frame!==v.frame||m.visible!==true||
       !text(m.label)||m.label!==m.drawnText)){
     issue(stage,'reward','unique visible original text cell in this frame',v.matches.length)
     continue
   }
   if(!m&&v.fullCoverage!==true){
     issue(stage,'absence','complete visible reward coverage')
     continue
   }
   out[stage]={binding:b,stage,ordinal:v.ordinal,rendered:true,evidence:v.evidence,level:v.level,
       node:v.node,learned:v.learned,label:m?.drawnText??null,commandVisible:!!m}
 }
 if(out.before&&out.after&&(r.before.end>=r.after.ordinal||
    r.before.presentation.frame===r.after.presentation.frame||out.before.evidence===out.after.evidence)){
    issue('after','order','distinct later frame of the same transition')
    out.after=null
 }
 return out
}
