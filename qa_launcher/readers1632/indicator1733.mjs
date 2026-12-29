// One retained Windows inventory-info indication. Never evaluates table cells.
import {isDeepStrictEqual as same} from 'node:util'
const tag=x=>typeof x==='string'&&!!x.trim()
const pos=x=>Number.isSafeInteger(x)&&x>0
const id=x=>tag(x)&&/^[1-9]\d{0,18}$/.test(x)&&BigInt(x)>1n&&BigInt(x)<2n**63n
const sha=x=>tag(x)&&/^[a-f0-9]{64}$/.test(x)&&x!=='0'.repeat(64)
const labels=['object_usability:can_not_wear_desc','object_usability:can_wear_desc']
export function indicator1733(raw,authenticate){
 const out={binding:null,instance:null,client:null,server:null,key:null,column:null,template:null,
   object:null,life:null,actor:null,actorLife:null,session:null,action:null,frame:null,
   indicator:null,eligible:null,issues:[]}
 const stop=Symbol()
 let stage='scope'
 const need=(field,expected,actual)=>{
   if(!same(expected,actual)){
     out.issues.push({stage,field,expected,actual:actual??null})
     throw stop
   }
 }
 try{
   const {scope:s,precedence:p,line:l,assigned:a,draw:d}=structuredClone(authenticate(raw))
   const {binding:b,instance,client,server,key,column,object,life,actor,actorLife,session,action,bag,bagLife}=s
   need('original',true,[b.attempt,b.generation,b.build,instance,session,action].every(tag)&&
     s.ordinary===true&&s.continuous===true&&[object,actor,bag].every(id)&&
     new Set([object,actor,bag]).size===3&&[life,actorLife,bagLife].every(pos))
   need('row',true,tag(key)&&/^shared_(wod_)?singing_mountain_clan_(hat_s01|hat_s02|mask_s01)$/.test(key))
   need('column',true,tag(column)&&/^(Male|Female) (Human|Rodian|MonCal|Wookiee|Twi'lek|Trandoshan|Zabrak|Bothan|Ithorian|Sullustan)$/.test(column))
   const template='object/tangible/wearables/hat/'+key+'.iff'
   Object.assign(out,{binding:b,instance,client,server,key,column,template,object,life,actor,actorLife,session,action})
   stage='precedence'
   need('matched instance',true,p.verified===true&&same(p.binding,b)&&p.instance===instance&&
     same(p.client,client)&&same(p.server,server)&&['serverdata','shared'].includes(server.role)&&
     (!Object.hasOwn(s,'role')||s.role===server.role)&&client.role==='client'&&
     [client,server].every(t=>sha(t.sha256)&&tag(t.origin)&&t.path==='datatables/appearance/appearance_table.iff'))
   let last=-1
   for(const [phase,x] of [['description',l],['assignment',a],['presentation',d]]){
     stage=phase
     need('same source',true,same(x.scope,s))
     need('ordinal',true,pos(x.ordinal)&&x.ordinal>last)
     last=x.ordinal
     need('panel revision',true,tag(x.panel)&&x.panel===l.panel&&pos(x.revision)&&x.revision===l.revision)
     need('current selection',true,x.current===true&&x.watched===object&&x.life===life&&x.template===template)
     need('wearer',true,x.player===actor&&x.actorLife===actorLife&&x.column===column)
     need('attribute text',true,sha(x.textSha)&&x.textSha===l.textSha)
     need('span',true,same(x.span,l.span)&&Array.isArray(x.span)&&x.span.length===2&&
       Number.isSafeInteger(x.span[0])&&x.span[0]>=0&&pos(x.span[1])&&x.span[1]>x.span[0])
     need('line content',true,sha(x.lineSha)&&x.lineSha===l.lineSha)
     if(phase==='description'){
       need('verbose branch',true,x.verbose===true&&x.lineCount===1&&labels.includes(x.label))
       need('resolved localization',true,x.localized===true&&x.lineSha===x.localizedSha)
     }else{
       need('attribute widget',true,tag(x.widget)&&x.widget===a.widget&&x.widgetLife===a.widgetLife&&pos(x.widgetLife))
       if(phase==='assignment')need('description succeeded',true,x.formatted)
     }
   }
   need('frame',true,tag(d.frame)&&d.windows===true&&d.foreground===true&&d.presented===true&&
     d.textRendered===true&&d.unobscured===true&&d.spanVisible===true&&d.complete===true)
   out.frame=d.frame
   out.indicator=l.label
   out.eligible=l.label===labels[1]
 }catch(e){
   if(e!==stop)out.issues.push({stage,field:'provider',expected:'authenticated original observation',actual:null})
 }
 return out
}
