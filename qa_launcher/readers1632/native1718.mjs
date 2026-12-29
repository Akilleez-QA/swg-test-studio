// No rendering inference. Read only W11's release identity and the UI cut.
import {isDeepStrictEqual as same} from 'node:util'
export function native1718(raw,authenticate){
 const result={native:null,visible:null,issues:[]}
 function hold(field,expected,actual){
   result.issues.push({field,expected,actual:actual??null})
   return result
 }
 let v
 try{v=structuredClone(authenticate(raw))}catch{}
 const b=v?.binding,c=v?.cut,l=v?.logical,h=v?.frames?.hover,r=v?.frames?.release
 if(!b||!c||!h||!r||!l||!b.gesture||v.complete!==true||v.current!==true||
    ![h.binding,r.binding,c.binding,l.binding].every(x=>same(x,b))||
    ![b.ordinary,b.continuous,b.foreground,b.exclusive].every(x=>x===true))
   return hold('scope','same current authenticated gesture',null)
 for(const k of ['started','heartbeat','rendered','sameTarget','released','linked','closed'])
   if(c[k]!==true)return hold(k,true,c[k])
 if(c.interrupted!==false)return hold('interrupted',false,c.interrupted)
 if(!Number.isSafeInteger(c.drag)||c.drag<=0||c.drag!==v.drag)
   return hold('drag',v.drag,c.drag)
 if(!Number.isSafeInteger(c.releaseOrdinal)||!Number.isSafeInteger(h.ordinal)||h.ordinal<0||
    h.ordinal>=c.releaseOrdinal||c.releaseOrdinal!==l.releaseOrdinal||c.releaseOrdinal!==r.ordinal)
   return hold('releaseOrdinal',[l.releaseOrdinal,r.ordinal],c.releaseOrdinal)
 if(!Number.isSafeInteger(c.x)||!Number.isSafeInteger(c.y)||h.held!==true||r.held!==false||
    r.event!=='DragEnd'||r.releaseCount!==1||h.hoverUpdated!==true)
   return hold('gesture','updated hover and one real release',null)
 for(const f of [h,r]){
   if(!same(f.hotspot,[c.x,c.y]))return hold('hotspot',f.hotspot,[c.x,c.y])
   if(f.view!=='icons'||!f.viewer||f.viewer!==c.viewer||f.context!==c.viewer||!f.life||
      f.life!==c.life||!f.dragLife||f.dragLife!==c.dragLife||!l.pack||!l.launcher||
      l.pack===l.launcher||f.dragged!==l.pack||f.target!==l.launcher)
     return hold('viewer','bound icon, source and destination lifetimes',null)
 }
 if(typeof c.hoverGood!=='boolean'||c.releaseGood!==true||
    typeof c.dedicated!=='boolean'||typeof c.normalAlias!=='boolean')
   return hold('cursor','measured hover, release and cursor branch',null)
 result.native={drag:c.drag,releaseOrdinal:c.releaseOrdinal,hoverGood:c.hoverGood,
   releaseGood:c.releaseGood,dedicated:c.dedicated,normalAlias:c.normalAlias}
 if(!c.hoverGood)return hold('hoverGood',true,false)
 if(!c.dedicated||c.normalAlias)return hold('cursor branch','distinct drag cursor',[c.dedicated,c.normalAlias])
 if(h.pointerVisible!==true||h.distinguishable!==true||h.unobscured!==true||
    h.foreground!==true||h.current!==true||h.inventoryVisible!==true||
    typeof h.evidence!=='string'||!/^[a-f0-9]{64}$/.test(h.evidence)||
    !['accepted','rejected'].includes(h.cursor))
   return hold('appearance','independent A1714 visible pointer evidence',null)
 result.visible=h.cursor
 if(result.visible!=='accepted')hold('appearance','accepted',result.visible)
 return result
}
