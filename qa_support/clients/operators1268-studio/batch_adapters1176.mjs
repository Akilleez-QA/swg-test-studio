// Pinned, in-memory editions only. No source files are changed. Keep the
// original admission, packet validation, ordering, send and result checks.
// The supervisor must see each exact decision BEFORE authorizing the action.
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
import {registerHooks} from 'node:module'
const sources=new Map()
function adapt(file,hash,edits){
  const url=new URL(file,import.meta.url)
  let text=readFileSync(url,'utf8')
  if(createHash('sha256').update(text).digest('hex')!==hash)throw Error('Changed P13 dependency')
  for(const [from,to] of edits){
    if(text.split(from).length!==2)throw Error('Changed P13 adapter')
    text=text.replace(from,()=>to)
  }
  url.search='?p13only'
  sources.set(url.href,text)
  return url
}

// Import the pinned C766 worker generator only. No Hunt code or runtime.
const generator=adapt('./hunt_worker1077.mjs','da2d9678219e093cd31b45892ac8c6c1e3149f2ab52fba55c9f70374759588f6',[
  ["import {extendAdd1049} from '../draft1049/add1049.mjs'",''],
  ["import {pending1049,world1049} from '../draft1049/birth1049.mjs'",''],
  ["import {bindHunt1077} from './hunt_host1077.mjs'",'']
])
// One observer for each actual scene, with no inherited role, pose, combat
// or health defaults. The host separately enforces the only legal sequence.
const observer=adapt('./quest_world541.mjs','080e870dd15d176b095121be887ee3c91e3d97d9d0c27d32ef3d7c90e42e0bf4',[
  ['epoch<(trip?3:1)&&e.scene===(epoch===1?away:home)','epoch===0&&e.scene===(trip?away:home)']
])
const board=adapt('./mission1192.mjs','4f3715dbcf94237ee4db2653d23dff53ad1a962578bac1542ca6c192b0e5afa5',[
  // Mirror combat6, pools6 and equipment484 on final unrelated fields
  // only. Do not discard any following data, especially a group change.
  ["else if(change&&f===23){",`else if(change&&i===n-1&&[3,5,6,7].includes(f)){
      const count=r.u32();r.u32();need(count<=1024)
      for(let j=0;j<count;j++){
        const tag=r.byte();need(tag<=2)
        if(f===7){r.text();r.text();r.text();r.take(16)}
        else if(tag!==2)r.take(f===6?4:8)
      }
    }else if(change&&i===n-1&&f===26){
      need(r.packet.length-r.pos>=9)
      r.take(r.packet.length-r.pos)
    }else if(change&&(f===23||i===n-1&&f===33)){`],
  ['  return Object.freeze({receive,status,request,finish})',`
  function inspect1176(){
    const w=live()
    need(!issue&&!finished&&!attempted&&!issued.has(owner)&&typeof w!=='string')
    return createHash('sha256').update(JSON.stringify([t.digest,w])).update(list(actor,w.terminal)).digest('hex')
  }
  function observed1176(){
    // Timing hint only. finish() still selects and validates both rows.
    return sent&&Object.values(crc).every(type=>order.some(key=>{
      const row=missions.get(key)
      return row?.type===type&&row.fresh&&!row.invalid&&row.reward>0
    }))
  }
  return Object.freeze({receive,status,request,finish,inspect1176,observed1176})`]
])
const shop=adapt('../draft1162/vendor219.mjs','0ec402bfae39afc411367bd94d560020ab4985a8324eb9ae6ae2d3830eca9400',[
  ['function decide(step,target,packet,check){','function intent1176(step,target,packet){'],
  ['    spent.add(step)',`    return request
  }
  function inspect1176(step){
    guard()
    need(!busy,'decision-pending')
    if(step==='purchase'){
      need(phase==='catalogued'&&attrs.size===10,'purchase-order')
      catalog()
      need(same(snapshots.before,inventory('before')),'balance-changed')
      return intent1176(step,preview,select(preview,69))
    }
    need(step==='use'&&phase==='usable'&&same(snapshots.bought,inventory('bought')),'use-order')
    return intent1176(step,unit[0],wire.notifyMenu(unit[0],21))
  }
  function decide(step,target,packet,check){
    const request=intent1176(step,target,packet)
    spent.add(step)`],
  ['settle:one(settle),progress,status,finish','settle:one(settle),progress,status,finish,inspect1176']
])
const hooks=registerHooks({load(url,context,next){
  return sources.has(url)?{format:'module',source:sources.get(url),shortCircuit:true}:next(url,context)
}})
async function adapters(){
  try{return await Promise.all([generator,observer,board,shop].map(url=>import(url.href)))}
  finally{hooks.deregister();sources.clear()}
}
const [entry,self,missions,vendor]=await adapters()
export const edition1077=entry.edition1077
export {pending766 as pending1176,world766 as world1176} from './fresh_input.mjs'
export const observe1176=self.observe541,mission367=missions.mission367,vendor219=vendor.vendor219
