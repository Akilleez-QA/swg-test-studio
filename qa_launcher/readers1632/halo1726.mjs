// Authenticated passive evidence only. A1638 supplies the two complete PLAY9 snapshots.
import {isDeepStrictEqual as same} from 'node:util'
const draft='object/draft_schematic/clothing/shared_clothing_hat_loveday_halo_02.iff'
const product='object/tangible/wearables/hat/shared_hat_loveday_halo_02.iff'
const keys=[0x33845528,0x5685fe23]
const models=new Map([[1,'hue_s01_m'],[2,'hue_s01_f'],[17,'s01_ith_m'],[18,'s01_ith_f']])
const tag=x=>typeof x==='string'&&!!x.trim()
const hash=x=>tag(x)&&/^[0-9a-f]{64}$/.test(x)
const id=x=>tag(x)&&/^[1-9]\d{0,18}$/.test(x)&&BigInt(x)>1n&&BigInt(x)<2n**63n
const pos=x=>Number.isSafeInteger(x)&&x>0
export function halo1726(raw,authenticate){
 const out={index:null,learn:null,preview:null,craft:null,equip:null,appearance:null,render:null,issues:[]}
 let stage='scope'
 const stop=Symbol()
 function need(field,ok,expected=true,actual=null){
   if(!ok){out.issues.push({stage,field,expected,actual:actual??null});throw stop}
 }
 function read(name,f){
   stage=name
   try{f()}catch(e){if(e!==stop)out.issues.push({stage,field:'missing or malformed observation'})}
 }
 let r,b,choice
 read('scope',()=>{
   r=authenticate(raw)
   const x=r.binding
   need('original',id(x.actor)&&id(x.bag)&&x.actor!==x.bag&&pos(x.actorLife)&&pos(x.bagLife)&&
     ['attempt','session','build','generation','window','recipeSession'].every(k=>tag(x[k]))&&
     x.ordinary===true&&x.continuous===true)
   b=x
 })
 if(!b)return out
 function cut(x,after){
   need('binding',same(x?.binding,b)&&x.current===true&&x.complete===true)
   need('order',pos(x.ordinal)&&x.ordinal>after)
   return x
 }
 function quantity(s){
   need('PLAY9',s.actor===b.actor&&s.complete===true&&Array.isArray(s.draftMap)&&
     Number.isInteger(s.revision)&&s.revision>=0&&s.revision<=0xffffffff)
   const hits=s.draftMap.filter(row=>row[0]===keys[0]||row[1]===keys[1])
   need('paired identity',!hits.length||(hits.length===1&&same(hits[0].slice(0,2),keys)&&
     hits[0].length===3&&pos(hits[0][2])))
   return hits[0]?.[2]??0
 }
 read('index',()=>{
   const h=r.registry.halo_02
   const {effective,provenance}=r.registry
   need('effective client',effective.client==='client'&&hash(b.indexSha)&&provenance.client.sha256===b.indexSha)
   need('effective server',['generated','fallback'].includes(effective.server)&&hash(b.serverIndexSha)&&
     provenance[effective.server].sha256===b.serverIndexSha)
   const actual=[h.draftCrc,h.draft,h.craftedCrc,h.crafted]
   const expected=['0x5685fe23',draft,'0xc7c939ef',product]
   out.index={sha:b.indexSha,server:effective.server,serverSha:b.serverIndexSha,actual,matched:same(expected,actual)}
   need('halo_02',out.index.matched,expected,actual)
 })
 read('learn',()=>{
   const before=cut(r.before,0),grant=cut(r.grant,before.ordinal),after=cut(r.after,grant.ordinal)
   need('original limited grant',grant.limited===true&&grant.applied===true&&grant.count===1&&
     tag(grant.receipt)&&pos(grant.uses)&&same(grant.key,keys))
   const a=quantity(before),z=quantity(after)
   const delta=(after.revision-before.revision)>>>0
   out.learn={before:a,after:z,uses:grant.uses,revisionDelta:delta,matched:null}
   need('new limited draft',a===0,0,a)
   need('updated map',delta>0&&delta<0x80000000)
   out.learn.matched=z>0
   need('learned',z>0,'positive paired quantity',z)
 })
 read('choice',()=>{
   const x=cut(r.choice,r.after.ordinal)
   need('learned key',out.learn?.matched===true&&same(x.key,keys)&&tag(x.selection)&&tag(x.toolSession))
   choice=x
 })
 if(!choice)return out
 function selected(x){
   const v=cut(x,choice.ordinal)
   need('selected draft',same(v.key,keys)&&v.selection===choice.selection&&v.toolSession===choice.toolSession)
   return v
 }
 read('preview',()=>{
   const p=selected(r.preview)
   need('visible preview',p.source==='crafting-preview'&&p.visible===true&&p.unobscured===true&&
     hash(p.captureSha)&&tag(p.template)&&typeof p.modelVisible==='boolean')
   out.preview={template:p.template,modelVisible:p.modelVisible,captureSha:p.captureSha,
     matched:p.template===product&&p.modelVisible,ordinal:p.ordinal}
   need('observed product',out.preview.matched,[product,true],[p.template,p.modelVisible])
 })
 read('craft',()=>{
   const c=selected(r.craft)
   need('one actual craft',c.count===1&&c.applied===true&&tag(c.receipt)&&c.receipt!==r.grant.receipt)
   const x=c.item
   need('new direct output',id(x.id)&&![b.actor,b.bag].includes(x.id)&&pos(x.life)&&
     x.parent===b.bag&&x.created===true&&x.present===true&&x.ready===true&&tag(x.template))
   out.craft={id:x.id,life:x.life,template:x.template,matched:x.template===product,ordinal:c.ordinal}
   need('product',out.craft.matched,product,x.template)
   if(out.preview&&out.preview.ordinal>=c.ordinal){
     out.preview.matched=null
     need('preview before craft',false,'earlier preview',out.preview.ordinal)
   }
 })
 if(!out.craft?.matched)return out
 read('equip',()=>{
   const e=cut(r.equip,out.craft.ordinal),x=e.item
   need('same item',x.id===out.craft.id&&x.life===out.craft.life&&x.template===product&&x.ready===true&&x.present===true)
   need('observed equipment',typeof x.equipped==='boolean'&&id(x.parent)&&Number.isInteger(x.arrangement))
   out.equip={id:x.id,life:x.life,parent:x.parent,arrangement:x.arrangement,ordinal:e.ordinal,
     matched:x.equipped&&x.parent===b.actor&&x.arrangement>=0}
   need('worn by owner',out.equip.matched,b.actor,x.parent)
 })
 if(!out.equip?.matched)return out
 function worn(x){
   cut(x,out.equip.ordinal)
   need('equipped lifetime',x.id===out.equip.id&&x.life===out.equip.life&&x.worn===true&&x.equipOrdinal===out.equip.ordinal)
   return x
 }
 read('appearance',()=>{
   const a=worn(r.appearance)
   need('effective loose table',a.effectiveLoose===true&&hash(a.tableSha)&&pos(a.column)&&tag(a.selectedSat))
   const suffix=models.get(a.column)
   const expected=suffix?'appearance/loveday_halo_'+suffix+'.sat':null
   out.appearance={column:a.column,tableSha:a.tableSha,actual:a.selectedSat,expected,
     matched:expected?expected===a.selectedSat:null}
   need('mapped wearer',!!expected)
   need('selected SAT',out.appearance.matched,expected,a.selectedSat)
 })
 read('render',()=>{
   const x=worn(r.render)
   need('actual wearer view',x.source==='equipped-view'&&x.unobscured===true&&hash(x.captureSha)&&
     typeof x.haloVisible==='boolean'&&typeof x.defect==='boolean')
   out.render={captureSha:x.captureSha,haloVisible:x.haloVisible,defect:x.defect}
   need('visible without defect',x.haloVisible&&!x.defect,[true,false],[x.haloVisible,x.defect])
 })
 return out
}
