// Called only on the two authenticated client cuts, with independently measured presentation.
import {isDeepStrictEqual as same} from 'node:util'
const text=x=>typeof x==='string'&&x.trim().length>0
const nat=n=>Number.isSafeInteger(n)&&n>=0
const tri=x=>typeof x==='boolean'?x:null
const node='class_medic_phase1_04'
export function clientCuts1730(record,authenticate){
 const out={before:null,after:null,observations:{},issues:[]}
 const fail=(stage,field,expected,actual=null)=>out.issues.push({stage,field,expected,actual})
 let r
 try{r=authenticate(record)}catch{}
 const b=r?.binding
 if(r?.continuous!==true||!text(r.clientBuild)||!['actor','attempt','build','generation','session','beforeDigest'].every(k=>text(b?.[k]))||
    !(nat(b.life)||text(b.life))||b.ordinary!==true||b.profession!=='medic_1a'){
   fail('binding','continuity','authenticated original Medic')
   return out
 }
 for(const stage of ['before','after']){
   const cut=r[stage],s=cut?.sample,p=cut?.presentation
   if(!same(cut?.binding,b)||cut.current!==true||cut.stage!==stage||
      !same(s?.binding,b)||s.stage!==stage||s.clientBuild!==r.clientBuild||
      !nat(cut.ordinal)||!nat(cut.end)||cut.ordinal>cut.end||
      !text(s.frame)||!text(s.revision)||s.fault!==0||s.nodeSeen!==true||s.modelSeen!==true||
      !nat(s.level)||typeof s.learned!=='boolean'||!nat(s.rows)||s.rows>256||
      typeof s.commandSeen!=='boolean'||typeof s.drawSeen!=='boolean'){
     fail(stage,'sink','one settled bound node and model',s?.fault)
     continue
   }
   const o=out.observations[stage]={level:s.level,learned:s.learned,commandSeen:s.commandSeen,drawSeen:s.drawSeen,
     presented:null,nodeVisible:null,nodeClipped:null,visible:null,clipped:null}
   if(!same(p?.binding,b)||p.clientBuild!==s.clientBuild||p.stage!==stage||
      p.frame!==s.frame||p.revision!==s.revision||!nat(p.ordinal)||p.ordinal<cut.ordinal||p.ordinal>cut.end||
      !text(p.evidence)||!/^[a-f0-9]{64}$/.test(p.evidence)){
     fail(stage,'presentation','same frame, revision, actor and measured evidence')
     continue
   }
   for(const k of ['presented','nodeVisible','nodeClipped'])o[k]=tri(p[k])
   if(s.commandSeen&&s.drawSeen&&nat(s.visualRow)&&s.visualRow<s.rows&&s.visualRow===p.visualRow){
     o.visible=tri(p.visible);o.clipped=tri(p.clipped)
   }
   if(o.presented!==true||o.nodeVisible!==true||o.nodeClipped!==false||p.stable!==true||
      p.context!==node||p.node!==node||p.level!==s.level||cut.level!==s.level){
     fail(stage,'node','stable presented unobscured node at observed level',o)
     continue
   }
   if(s.commandSeen){
     if(!s.drawSeen||o.visible!==true||o.clipped!==false||!text(s.label)||s.label.length>128||
        s.drawn!==s.label||p.label!==s.drawn||p.command!=='me_drag_1'||p.dragAbsent===true){
       fail(stage,'reward','matched unclipped text cell',o)
       continue
     }
   }else if(s.drawSeen||p.fullCoverage!==true||p.dragAbsent!==true||p.command!=null||p.label!=null||p.visible===true){
     fail(stage,'absence','independent complete visible coverage')
     continue
   }
   out[stage]={binding:b,stage,ordinal:p.ordinal,rendered:true,evidence:p.evidence,level:s.level,
      node,learned:s.learned,label:s.commandSeen?s.drawn:null,commandVisible:s.commandSeen}
 }
 if(out.before&&out.after&&(r.before.end>=r.after.ordinal||r.before.sample.frame===r.after.sample.frame||
    out.before.evidence===out.after.evidence)){
   fail('after','continuity','distinct later presentation')
   out.after=null
 }
 return out
}
