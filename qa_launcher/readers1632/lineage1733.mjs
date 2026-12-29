// Read-only Singing Mountain comparison. Studio authenticates each original cut.
import {isDeepStrictEqual as same} from 'node:util'
const root='object/tangible/wearables/hat/'
const clothing='object/draft_schematic/clothing/'
const drafts=new Map([['hat_s01','01'],['hat_s02','02'],['mask_s01','mask_01']])
const tag=v=>typeof v==='string'&&v.trim().length>0
const id=v=>tag(v)&&/^[1-9]\d{0,18}$/.test(v)&&BigInt(v)>1n&&BigInt(v)<2n**63n
const pos=v=>Number.isSafeInteger(v)&&v>0
const sha=v=>tag(v)&&/^[a-f0-9]{64}$/.test(v)
const err=Symbol()

// Use inside Studio's already authenticated owner callback before the index changes.
export function containment1733(index,{actor,bag,object}){
  const read=k=>{
    const o=index.get(k)
    if(!o||o.id!==k)return null
    const {id,life,ready,present,parent,arrangement,template}=o
    return {id,life,ready,present,parent,arrangement:arrangement??null,template,
      linked:[...index.children(parent)].filter(x=>x===o).length===1}
  }
  return {wearer:read(actor),inventory:read(bag),item:read(object)}
}

export function lineage1733(raw,authenticate){
 const out={binding:null,instance:null,server:null,client:null,key:null,column:null,template:null,
   object:null,life:null,actor:null,actorLife:null,origin:null,before:null,after:null,equipped:null,issues:[]}
 let r,scope,alias,stem,suffix
 function read(stage,fn){
   const need=(ok,field,expected=true,actual=null)=>{
     if(!ok){out.issues.push({stage,field,expected,actual:actual??null});throw err}
   }
   try{return fn(need)}catch(e){
     if(e!==err)out.issues.push({stage,field:'missing or malformed evidence'})
     return null
   }
 }
 const ok=read('scope',need=>{
   r=structuredClone(authenticate(raw))
   scope=r.scope
   const {binding,instance,server,client,key,column,object,life,actor,actorLife,bag,bagLife}=scope
   need(tag(binding.attempt)&&tag(binding.build)&&tag(binding.generation)&&tag(scope.action)&&tag(scope.session)&&tag(instance)&&
     tag(column)&&scope.ordinary===true&&scope.continuous===true,'binding')
   need([object,actor,bag].every(id)&&new Set([object,actor,bag]).size===3&&
     [life,actorLife,bagLife].every(pos),'identities')
   const m=tag(key)&&/^shared_(wod_)?singing_mountain_clan_(hat_s01|hat_s02|mask_s01)$/.exec(key)
   need(!!m&&m[0]===key,'shared key')
   alias=!!m[1];suffix=drafts.get(m[2]);stem=key.slice(7)
   Object.assign(out,{binding,action:scope.action,session:scope.session,instance,server,client,key,column,object,life,actor,actorLife,template:root+key+'.iff'})
   return true
 })
 if(!ok)return out
 read('precedence',need=>{
   const p=r.precedence
   need(p?.verified===true&&same(p.binding,scope.binding)&&p.instance===scope.instance&&
     same(p.server,scope.server)&&same(p.client,scope.client)&&
     ['serverdata','shared'].includes(p.server.role)&&p.client.role==='client'&&
     [p.server,p.client].every(x=>sha(x.sha256)&&tag(x.origin)&&x.path==='datatables/appearance/appearance_table.iff'),'winning tables')
 })
 out.origin=read('origin',need=>{
   const o=r.origin
   need(same(o.scope,scope)&&o.verified===true&&o.continuous===true&&sha(o.receiptSha)&&
     o.object===scope.object&&o.life===scope.life,'receipt linkage')
   const expected=alias?'crafted':'saved'
   need(o.kind===expected,'source',expected,o.kind)
   need(o.serverTemplate===root+stem+'.iff','server template',root+stem+'.iff',o.serverTemplate)
   if(alias){
     const path=clothing+'clothing_hat_singing_mtn_'+suffix+'.iff'
     need(o.draft===path,'craft draft',path,o.draft)
     need(o.applied===true&&o.output===scope.object,'actual craft output')
   }else need(o.persisted===true&&o.savedId===scope.object,'persisted original')
   return {kind:o.kind,receiptSha:o.receiptSha,serverTemplate:o.serverTemplate,draft:alias?o.draft:null}
 })
 for(const stage of ['before','after']){
   out[stage]=read(stage,need=>{
     const x=r[stage]
     need(same(x.scope,scope)&&x.current===true&&x.complete===true&&pos(x.ordinal),'current owner cut')
     const {wearer,inventory,item}=x
     for(const [row,k] of [[wearer,'actor'],[inventory,'bag'],[item,'object']]){
       need(row?.present===true&&row.ready===true&&row.id===scope[k]&&
          row.life===(k==='object'?scope.life:scope[k+'Life']),k+' lifetime')
     }
     need(inventory.parent===scope.actor&&inventory.linked===true&&
       inventory.template==='object/tangible/inventory/shared_character_inventory.iff','direct inventory')
     need(item.template===out.template,'resolved shared template',out.template,item.template)
     need(item.linked===true&&id(item.parent),'direct parent')
     return {ordinal:x.ordinal,parent:item.parent,arrangement:item.arrangement??null,
       id:item.id,life:item.life,template:item.template}
   })
 }
 read('containment',need=>{
   const a=out.before,z=out.after,e=r.equip
   need(a&&z&&a.parent===scope.bag,'initial inventory',scope.bag,a?.parent)
   need(same(e?.scope,scope)&&e.settled===true&&e.count===1&&e.request===scope.action&&
      pos(e.ordinal)&&a.ordinal<e.ordinal&&e.ordinal<z.ordinal&&e.target===scope.object&&
      r.after.request===e.request,'one correlated settled equip')
   if(z.parent===scope.bag){out.equipped=false;return}
   need(z.parent===scope.actor,'wearer parent',scope.actor,z.parent)
   need(Number.isSafeInteger(z.arrangement)&&z.arrangement>=0&&z.arrangement<64,
     'slotted arrangement','0..63',z.arrangement)
   out.equipped=true
 })
 return out
}
