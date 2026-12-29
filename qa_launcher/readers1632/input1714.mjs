// Private pre-drag projection. Host authenticates the snapshot and supplies a
// separately trusted build manifest. No input events, reads, timers or writes.
import {isDeepStrictEqual as same} from 'node:util'
const token=x=>typeof x==='string'&&x.trim().length>0
const pin=x=>token(x)&&/^[a-f0-9]{64}$/.test(x)
const id=x=>token(x)&&/^[1-9]\d{0,18}$/.test(x)&&BigInt(x)>1n&&BigInt(x)<2n**63n
const f=Math.fround, seconds=n=>f(n*f(.001))
const launcher='object/tangible/item/ground_air_rocket.iff'
const key='item_ground_air_launcher'
const sources={
 sender:'fe57c05492336cd884098345cb5efd379ebe3c8e5c5b11d3bcdc3fe38b8a5b6f',
 receiver:'f15d5b00aa233df5e5c6c67f0cdca4dd626b1683be57d50a0a8d9def3cbe9112',
 loader:'d66eb76b28a9c840e55b07c8080a01f3771d16a98ad04f3950c81a26029837e4',
 setup915:'4c56ea12a52f38038250c5d89ed8a091f8f8e76b09d49b9b7eb3c5c993d6b9ae',
 supply995:'c1b4b4f1a4c6aab1284898d53f16fecbdfebbd881c7bf1920a0e35a8a7f63fd3'
}
const packs=[
 ['concussion_missile_mk1',0,9,16,508,943,853,1584,5058,9393],
 ['imagerec_missile_mk2',4,4,8,1671,3104,3446,6399,3570,6630]
]
export function input1714(record,authenticate,approved){
 const stop=Symbol()
 let stage='authentication',issue
 function need(field,expected,actual){
   if(!same(expected,actual)){
     issue={stage,field,expected,actual:actual??null,kind:actual==null?'missing':'mismatch'}
     throw stop
   }
 }
 function valid(field,value,test){need(field,true,value==null?null:test(value))}
 try{
   const {binding:b,pairs915,icons,inputs:x}=structuredClone(authenticate(record))
   stage='scope'
   for(const k of ['attempt','generation','build','ownerLife','session','window','gesture','inventoryLife'])
     valid(k,b?.[k],token)
   valid('setup',b.setup,pin)
   valid('index',b.index,i=>i===1||i===2)
   need('ordinary',true,b.ordinary);need('owner.warmup',false,x?.warmup)
   need('current binding',b,x?.binding)
   for(const k of ['current','connected','bagOwned','gearUnchanged','complete915','settled995'])
     need(k,true,x[k])
   stage='package'
   for(const k of ['generation','build'])need(k,b[k],approved?.[k])
   for(const [k,v] of Object.entries(sources))need(k,v,approved.sources?.[k])
   for(const k of ['native','client','loaderClass','setupClass','master_item','item_stats']){
     valid('approved.'+k,approved.pins?.[k],pin)
     need(k,approved.pins[k],x.loaded?.[k])
   }
   for(const [table,row] of Object.entries({
     master_item:{name:key,template_name:launcher,type:3,unique:0,required_level:0,required_skill:'',creation_objvars:'',charges:0,scripts:'',version:1},
     item_stats:{name:key,objvars:'',skill_mods:'',attribute_bonus:'',buff_name:''}
   })){
     const rows=x.rows?.[table]
     valid(table+'.matches',rows,Array.isArray)
     need(table+'.count',1,rows.length)
     for(const [k,v] of Object.entries(row))need(table+'.'+k,v,rows[0]?.[k])
   }
   stage='custody'
   for(const [k,a,n] of [['pairs915',pairs915,2],['icons',icons,4],['objects',x.objects,4]]){
     valid(k,a,Array.isArray)
     need(k+'.length',n,a.length)
   }
   const ids=new Set()
   function unique(k,v){valid(k,v,id);need(k+'.duplicate',false,ids.has(v));ids.add(v)}
   unique('owner',b.owner);unique('bag',b.bag)
   for(let i=0;i<2;i++){
     stage='pair'+(i+1)
     const pair=pairs915[i]
     valid('pair',pair,Array.isArray);need('shape',4,pair.length)
     const [l,p,state,t]=pair
     const [suffix,type,n0,n1,a0,a1,z0,z1,r0,r1]=packs[i]
     for(const [role,item] of [['launcher',l],['pack',p]]){
       stage=role+(i+1)
       unique('id',item)
       const o=x.objects.find(v=>v?.id===item), icon=icons.find(v=>v?.id===item)
       need('object',item,o?.id);need('icon',item,icon?.id)
       valid('life',icon.life,token);need('life',icon.life,o.life)
       need('resolved',true,icon.resolved);need('parent',b.bag,o.parent);need('icon.parent',b.bag,icon.parent)
       need('authoritative',true,o.authoritative);need('trade',false,o.trade)
       const gun=role==='launcher', path=gun?launcher:'object/tangible/ship/crafted/weapon/missile/wpn_'+suffix+'.iff'
       const got=gun?'GOT_misc_item_usable':'GOT_ship_component_missilepack'
       need('template',path,o.template);need('shared',path.replace(/([^/]+)$/,'shared_$1'),o.shared)
       need('got',got,o.got);need('clientGot',got,o.clientGot)
       if(gun){
         need('staticItem',key,o.staticItem);need('loader',true,o.loader)
         valid('empty',state,v=>v==='absent'||v==='zero')
         need('empty',state,o.empty);need('oldStatsAbsent',true,o.oldStatsAbsent)
       }else{
         for(const [k,a] of [['tuple',t],['component',o.component]]){
           valid(k,a,Array.isArray);need(k+'.length',5,a.length)
           valid(k+'.count',a[0],Number.isSafeInteger)
           need(k+'.type',type,a[1])
           for(const j of [2,3,4])valid(k+'.'+j,a[j],Number.isFinite)
         }
         for(const [j,k,lo,hi] of [[0,'count',n0,n1],[2,'fltMinDamage',a0,a1],[3,'fltMaxDamage',Math.max(z0,f(t[2])),z1],[4,'fltRefireRate',seconds(r0),seconds(r1)]]){
           const v=j===0?t[j]:f(t[j])
           if(v<lo||v>hi)need(k,[lo,hi],v)
           need(k,v,j===0?o.component[j]:f(o.component[j]))
         }
       }
     }
   }
   const [l,p]=pairs915[b.index-1]
   return {ready:true,binding:b,pairs915,icons,selection:{index:b.index,launcher:l,pack:p},issues:[]}
 }catch(e){
   if(e!==stop)issue={stage,field:'authenticated record',expected:'complete',actual:null,kind:'unavailable'}
   return {ready:false,selection:null,issues:[issue]}
 }
}
