// In-process ordinary callbacks only. Studio owns the authenticated lane,
// complete-inventory witness, clearance, terminal evidence and authorization.
const need=(ok,field)=>{if(!ok)throw Error('gift-worker-'+field)}
const scene='terrain/tatooine.trn'
const inventory='object/tangible/inventory/shared_character_inventory.iff'
const live=o=>o?.present===true&&o.ready===true&&o.visible!==false&&
 Number.isSafeInteger(o.life)&&o.life>0&&typeof o.template==='string'&&o.template.length>0

// Only the pair-specific verified assetless World, after install1596, before
// parity_worker's ordinary raw/receive/typed injection. No parallel EntityIndex.
export function install1613(src){
 const once=(a,b)=>{need(src.split(a).length===2,'source');src=src.replace(a,b)}
 need(src.includes('const sync1596')&&!src.includes('ready1613('),'sync')
 once('new EntityIndex(value => assets?.template(value))',
      'new EntityIndex(value => assets ? assets.template(value) : globalThis.studioGame.template1613(value))')
 const ready="this.#phaseChange('ready', this.#scene);"
 once(ready,'globalThis.studioGame.ready1613(this.#actor.id,this.#scene.scene,this.#objects); '+ready)
 once('else this.#objects.apply(event);',
      'else globalThis.studioGame.applied1613(event,this.#objects,this.#objects.apply(event));')
 return src
}

export function attach1613(worker,grant,lane,host){
 const g=structuredClone(grant),r=lane==='actor'?'a':lane==='partner'?'b':null
 need(r&&g.ticket==='SWG-1198'&&g.scene==='tatooine','grant')
 const p=g[r],other=g[r==='a'?'b':'a']
 need(p.tester==='W8'&&p.approved===true&&p.fresh===true&&p.ordinary===true&&
   p.recipe===(r==='a'?'give1198':'receive1198')&&p.actor!==other.actor&&p.session!==other.session,'role')
 for(const k of ['now','state','resolve','leave','exit'])need(typeof host[k]==='function','host-'+k)
 let epoch=0,index,revision=0,ready=false,bound=false,stopped=false,ended=false,requested=false
 let last=null,lastPacket=null,lastUpdate=null,first=null,identity,firstRoots
 const check=(ok,field)=>{if(!ok)first??={field,epoch,revision,at:last};need(!first,first?.field)}
 function stamp(){
   const at=host.now()
   check(Number.isSafeInteger(at)&&at>=(last??g.openedAt)&&at<g.expiresAt,'clock')
   return last=at
 }
 function receive(event){
   if(stopped||ended||first)return
   if(event.type==='scene'){
     check(++epoch===1&&event.scene===scene,'scene')
   }
   if(event.type==='logout')stopped=true
 }
 function applied1613(e,source,accepted){
   if(stopped||ended||first)return
   check(epoch===1&&(!index||source===index),'index')
   index=source
   if(!accepted){
     // EntityIndex intentionally ignores reordered motion. Never invent a sample.
     check(e.type==='motion'&&e.id!==p.actor&&e.id!==other.actor,'index-declined')
     return
   }
   lastUpdate=stamp();revision++
 }
 function view(probe=false){
   check(ready&&bound&&!stopped&&!ended&&!requested&&index,'phase')
   const at=stamp()
   const s=host.state(index,epoch,revision,at)
   check(s?.actor===p.actor&&s.attempt===g.attempt&&s.session===p.session&&
     s.generation===g.generation&&s.ordinary===true&&s.current===true&&s.clear===true&&
     s.phase==='ready'&&s.scene===scene&&typeof s.peer==='string'&&s.peer.length>0,'owner')
   identity??=s.peer
   check(identity===s.peer,'peer-change')
   const a=index.get(p.actor),b=index.get(other.actor),bag=index.get(p.bag)
   if(probe&&!firstRoots&&![a,b,bag].every(live))return null
   check([a,b,bag].every(live)&&a.id===p.actor&&b.id===other.actor&&bag.id===p.bag,'roots')
   const roots=[a.life,b.life,bag.life]
   firstRoots??=roots
   check(roots.every((n,i)=>n===firstRoots[i]),'lifetimes')
   check([a,b].every(o=>o.parent==='0'&&Array.isArray(o.position)&&o.position.length===3&&
       [0,1,2].every(i=>Number.isFinite(o.position[i]))&&Number.isFinite(o.sampleAt)),'ground')
   check(bag.parent===p.actor&&bag.template===inventory&&Number.isInteger(bag.arrangement)&&
     bag.arrangement>=0&&bag.arrangement<64,'inventory')
   const children=new Set()
   let loaded=true
   for(const o of index.children(p.bag)){
     if(!live(o))loaded=false
     check(o.parent===p.bag&&index.get(o.id)===o&&!children.has(o.id),'child')
     children.add(o.id)
   }
   for(const o of index.values()){
     if(o.parent===p.bag)check(children.has(o.id),'child-missing')
     if(o.parent===p.actor&&o.template===inventory)check(o===bag,'inventory-alias')
   }
   return {attempt:s.attempt,generation:s.generation,session:s.session,actor:s.actor,
     ordinary:s.ordinary,current:s.current,clear:s.clear,scene:g.scene,peer:identity,epoch,index,
     complete:loaded&&s.complete===true&&s.revision===revision&&s.epoch===epoch,revision,at,lastPacket,lastUpdate}
 }
 async function leave(){
   need(!requested,'duplicate-leave');requested=true
   try{if(!ended&&!stopped)host.leave()}catch{first??={field:'leave',at:last}}
   // No self-certification from a logout frame or a fulfilled stop request.
   const x=await host.exit()
   if(!x)return null
   need(x.actor===p.actor&&x.slot===host.slot&&typeof x.slot==='string'&&/^qa(0[1-9]|10)$/.test(x.slot)&&
     x.generation===g.generation&&x.attempt===g.attempt&&x.nonce===p.session&&
     x.request_sha===p.requestSha&&x.creation_receipt_sha===p.birthSha&&
     typeof x.process_ended==='boolean'&&[x.ordinary_logout,x.world_entered].every(y=>y===null||typeof y==='boolean')&&
     (x.ordinary_logout!==true||(x.process_ended&&x.world_entered===true)),'exit')
   return structuredClone(x)
 }
 worker.attach(Object.freeze({view,leave}))
 function available(){
   if(!ready||!bound||stopped||ended||first||requested)return false
   try{return view(true)?.complete===true}
   catch{first??={field:'view-provider',epoch,revision,at:last};return false}
 }
 return Object.freeze({
   ready:available,valid:available,
   template1613:value=>host.resolve(value),
   raw(packet){if(!stopped&&!ended&&!first){lastPacket=stamp();worker.raw(packet)}},
   receive,applied1613,
   ready1613(actor,where,source){
     check(!ready&&epoch===1&&actor===p.actor&&where===scene&&source===index&&index,'ready')
     ready=true
   },
   bind(api){check(ready&&!bound&&!stopped&&!ended,'bind');worker.bind({typed:api.typed});bound=true},
   stop(){stopped=true},disconnect(){ended=true},
   diagnostic(){return {first,epoch,revision,lastPacket,lastUpdate,requested,stopped,ended}}
 })
}
