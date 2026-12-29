// SWG-910 site and identity only. No search, placement, kill, roll or loot.
import {createHash} from 'node:crypto'
import {isDeepStrictEqual as same} from 'node:util'
const key='warren_huurton_hostile',scene='dantooine'
const building='object/building/general/bunker_warren_01.iff'
const shared='object/building/general/shared_bunker_warren_01.iff'
const portal='appearance/poi_all_impl_bunker_warren_s01.pob'
const cell='object/cell/cell.iff',egg='object/tangible/poi/spawnegg/interior_spawnegg.iff'
const pins={
 'datatables/mob/creatures.tab':'218f8ee1bda71e455969ecb79e16b1683ce02e0fc74c2775da71f7b37514441e',
 'datatables/spawning/poi_spawner/dantooine.tab':'fc55c8ebc5682b742f466159691a47c78b111b66a987492f4900523ca27c3ff7',
 'datatables/buildout/dantooine/dantooine_4_3_ws.tab':'a634b1b61fe2a79380379b97875b52524b9990e15ef6aa095d38d9ffcd354ee4',
 'object/tangible/poi/spawnegg/interior_spawnegg.tpf':'87ff09a9ad8718afbc2452e8228e8706c45a34d3ea923e2337196d49b1ed7478',
 'script/poi/interior_spawner/interior_spawner.java':'d59cb9a9271b3a1638436cd4470b8aa0557de2a55104c6ba04b5af50e7fdd371',
 'object/building/general/bunker_warren_01.tpf':'29e528cf2e8d0ccbb9f469de55d1c1d72b50c6b281c9360495391fd33714607b',
 [shared]:'02c2a5585854df97259dc53fa1bb853665709bf21ac9176f5ef57115b739e67a',
 [portal]:'30d54e33f56dbeacd3f2a41d1b65c720e2ddbd0c2f150fcd1811f14a363c627d'}
const text=x=>typeof x==='string'&&x.trim().length>0
const pos=x=>Number.isSafeInteger(x)&&x>0
const id=x=>typeof x==='string'&&/^[1-9][0-9]{0,18}$/.test(x)&&BigInt(x)>1n&&BigInt(x)<2n**63n
function requireIt(ok,field){if(!ok)throw Error('910-'+field)}
function table(raw){
 const [header,,...rows]=raw.toString('latin1').split(/\r?\n/).map(x=>x.split('\t'))
 return rows.map(row=>Object.fromEntries(header.map((k,i)=>[k,row[i]])))
}
export function warren1691({source,assets,portalCells}){
 const bytes=Object.keys(pins).map(k=>{
   const b=k===shared||k===portal?assets.file(k):source(k)
   requireIt(Buffer.isBuffer(b)&&createHash('sha256').update(b).digest('hex')===pins[k],k)
   return b
 })
 const [mob,poi,build]=bytes.slice(0,3).map(table)
 const creatures=mob.filter(r=>r.creatureName===key)
 requireIt(creatures.length===1&&creatures[0].where===scene,'creature')
 const roots=build.filter(r=>r.server_template_crc===building&&r.container==='0')
 requireIt(roots.length===1&&bytes[6].includes(portal),'building')
 const root=roots[0].objid,cells=new Map(),names=portalCells(bytes[7])
 for(const r of build.filter(r=>r.container===root&&r.server_template_crc===cell)){
   const index=Number(r.cell_index),name=names[index]?.name
   requireIt(pos(index)&&name&&!cells.has(r.objid),'cell')
   cells.set(r.objid,{buildout:r.objid,index,name})
 }
 requireIt(cells.size===87&&new Set([...cells.values()].map(r=>r.name)).size===87,'cells')
 const anchors=[]
 for(const p of poi.filter(r=>r.TYPE===key)){
   const matches=build.filter(r=>r.objid===p.OBJ_ID)
   const a=matches[0], room=cells.get(p.BUILDING)
   requireIt(matches.length===1&&p.PLANET===scene&&a.server_template_crc===egg&&
     a.container===p.BUILDING&&room&&Number(a.cell_index)===room.index&&
     ['x','y','z'].every(k=>Number(a['p'+k])===Number(p['LOC_'+k.toUpperCase()])),'anchor')
   anchors.push({egg:a.objid,...room})
 }
 requireIt(anchors.length===11&&new Set(anchors.map(r=>r.egg)).size===11,'anchors')

 function resolve(job,record,authenticate){
   const out={sceneAvailable:null,target:null,corpse:null,issue:null}
   let stage='authentication'
   function need(ok,field,expected,actual){
     if(!ok){out.issue={stage,field,expected,actual:actual??null};throw Error()}
   }
   try{
     const w=authenticate(record),actor=job.owner.actor
     need(w&&same(w.job,job)&&job.ticket==='910'&&id(actor)&&id(job.corpse)&&actor!==job.corpse&&
       [job.attempt,job.generation,job.build,job.encounter,job.corpseLife,job.owner.session,job.owner.peer].every(text)&&
       pos(job.owner.actorLife)&&
       w.matchedData===true,'binding','authenticated matching winner and job',null)
     out.sceneAvailable=typeof w.sceneAvailable==='boolean'?w.sceneAvailable:null
     need(out.sceneAvailable===true,'dantooine available',true,out.sceneAvailable)
     let first
     for(stage of ['target','corpse']){
       const r=w[stage]
       need(r&&same(r.job,job)&&r.authoritative===true&&r.loaded===true&&pos(r.ordinal),
         'observation','original authoritative loaded '+stage,null)
       const observed=out[stage]={id:r.id,life:r.life,ordinal:r.ordinal,key:r.key,scene:r.scene,cell:r.cell,
         building:r.building,top:r.top,eligible:null}
       need(r.id===job.corpse&&r.life===job.corpseLife,'identity',[job.corpse,job.corpseLife],[r.id,r.life])
       if(first) need(first.id===r.id&&first.life===r.life&&first.ordinal<r.ordinal,
           'continuity',[first.id,first.life],[r.id,r.life])
       for(const k of ['story','denied'])need(r[k]===false,k,false,r[k])
       need(r.dead===(stage==='corpse'),'dead',stage==='corpse',r.dead)
       for(const [field,actual,want] of [['key',r.key,key],['scene',r.scene,scene],
            ['topTemplate',r.building?.template,building]]){
         if(actual!==undefined&&actual!==null&&actual!==want)observed.eligible=false
         need(actual===want,field,want,actual)
       }
       const b=r.building,c=r.cell
       need(id(b.id)&&b.id===r.top&&b.buildout===root&&b.loaded===true&&pos(b.life),
         'building','actual topmost Warren '+root,b)
       if(first)need(b.id===first.building.id&&b.life===first.building.life,'building-life',
          [first.building.id,first.building.life],[b.id,b.life])
       need(c&&id(c.id)&&new Set([actor,r.id,b.id,c.id]).size===4&&c.loaded===true&&
          c.template===cell&&c.id===r.locationCell&&c.id===r.parent&&c.parent===b.id&&
          c.id===r.cellByName,'containment','location and parent cell in actual Warren',c)
       const room=cells.get(c.buildout)
       need(room&&room.name===c.name&&(c.index===undefined||room.index===c.index),'room',room??'mapped Warren cell',c)
       observed.referenceIndex=room.index
       observed.eligible=true
       if(!first)first=r
     }
   }catch{out.issue??={stage,field:'source',expected:'verified observation',actual:null}}
   return structuredClone(out)
 }
 return {reference:structuredClone({key,scene,building,root,anchors,rooms:[...cells.values()],pins}),resolve}
}
