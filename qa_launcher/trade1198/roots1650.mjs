// Bind the original two live indexes once their inventory baselines arrive.
// No second World, packet injection, movement, connection or inventory prediction.
import {resolver1627} from './resolver1627.mjs'
const need=(v,f)=>{if(!v)throw Error('gift-roots-'+f)}
const template='object/tangible/inventory/shared_character_inventory.iff'
const pending=new WeakMap()
export function prepare1650(host,inputs,valid){
 const {world,actor,input}=host
 const resolver=resolver1627(inputs)
 need(!pending.has(world)&&typeof valid==='function'&&typeof input.connect==='function','binding')
 const original=host.observe.bind(host)
 const fail=(ok,f)=>{if(!ok){stop=true;throw Error('gift-roots-'+f)}}
 const events=[],ends=new Set()
 let index,target,connected=false,stop=false,bytes=0,seal
 function guard(){
   if(stop||valid()!==true){stop=true;throw Error('gift-roots-current')}
 }
 function defer(name,...args){
   if(target)return target.game[name](...args)
   guard()
   fail(events.length<100000,'overflow')
   events.push([name,args])
 }
 const game=Object.freeze({
   template1613:v=>resolver.resolve(v),
   raw(packet){
     if(!target){bytes+=packet.length;fail(bytes<=16777216,'bytes')}
     return defer('raw',Buffer.from(packet))
   },
   receive:e=>defer('receive',structuredClone(e)),
   applied1613(e,source,accepted){
     fail(!index||source===index,'index')
     index=source
     if(!target&&accepted){
       if(e.type==='object')ends.delete(e.id)
       if(e.type==='baselines')ends.add(e.id)
     }
     defer('applied1613',structuredClone(e),source,accepted)
   },
   ready1613(id,scene,source){
     fail(index===source&&id===actor,'ready')
     defer('ready1613',id,scene,source)
   },
   bind:api=>defer('bind',api),
   stop(){stop=true;target?.game.stop()},
   disconnect(){stop=true;target?.game.disconnect()}
 })
 const ready=world.attach1619(actor,Object.freeze({game,trace:host.trace,active:()=>!!target&&target.active(),
   input:{connect(w,...args){
     guard()
     fail(!connected&&w===world&&args[0]==='terrain/tatooine.trn','entry')
     connected=true
     return input.connect(w,...args)
   }},
   observe(packet,e){
     if(target)return target.observe(packet,e)
     guard()
     fail(original(Buffer.from(packet),structuredClone(e))===true,'veto')
     defer('observe',Buffer.from(packet),structuredClone(e))
   }
 }))
 function root(){
   guard()
   if(!connected||!ready()||!index){fail(!seal,"lost");return null}
   const bags=[...index.children(actor)].filter(o=>o.template===template)
   fail(bags.length<=1,'alias')
   const bag=bags[0]
   if(!bag||!ends.has(bag.id)||!ends.has(actor)){fail(!seal,"missing");return null}
   fail(index.get(bag.id)===bag&&bag.parent===actor&&bag.present===true&&bag.ready===true&&
     bag.visible!==false&&Number.isSafeInteger(bag.life)&&bag.life>0&&
     Number.isInteger(bag.arrangement)&&bag.arrangement>=0&&bag.arrangement<64,'inventory')
   const key=[bag.id,bag.life,index.get(actor)?.life]
   fail(!seal||seal.every((v,i)=>v===key[i]),'changed')
   seal=key
   return bag.id
 }
 root.measured=ids=>{
   const parent=root()
   fail(target&&parent&&ready()&&host.owner()?.clear===true,'baseline')
   return ids.filter(id=>{
     const row=index.get(id)
     return row?.parent===parent&&row.ready===true&&row.present===true&&row.visible!==false&&
       row.arrangement===-1&&Number.isSafeInteger(row.life)&&row.life>0
   })
 }
 let draining=false
 host.observe=(...args)=>draining||original(...args)
 pending.set(world,{host,actor,root,adopt(link,id){
   need(!target&&seal&&root()===id&&host.input===input&&host.actor===actor,'adopt')
   draining=true
   try{
     for(const [name,args] of events){
       if(name==='observe')link.observe(...args)
       else link.game[name](...args)
     }
     target=link
     events.length=0
     return ready
   }catch(e){stop=true;throw e}finally{draining=false}
 }})
 return root
}
export function adopt1650(host,p,link){
 const slot=pending.get(host.world)
 if(!slot)return null
 need(slot.host===host&&slot.actor===p.actor,'owner')
 return slot.adopt(link,p.bag)
}
