// Only narrow effect fields. Studio verifies a contiguous, unique original
// invocation and binds actor/cube/selection plus each live reference at emission.
import {isDeepStrictEqual as same} from 'node:util'
const slots={22761:'eow_chugon_cube_rebel_disk',22762:'eow_chugon_cube_imperial_disk'}
const keys=['item_eow_imperial_chugon_disk_4','item_eow_rebel_chugon_disk_4']
const valid=x=>typeof x?.id==='string'&&/^[1-9]\d{0,18}$/.test(x.id)&&BigInt(x.id)>1n&&BigInt(x.id)<2n**63n&&Number.isSafeInteger(x.life)&&x.life>0
const ref=x=>({id:x.id,life:x.life})
const num=x=>typeof x==='string'&&/^(0|[1-9]\d*)$/.test(x)&&Number.isSafeInteger(Number(x))?Number(x):null
const diff=(a,b)=>a===null||b===null?null:a-b
export function effect1663(job,selection,cut,verified){
  if(typeof verified!=='function'||verified(job,selection,cut)!==true)return {gap:'unverified'}
  const raw=structuredClone(cut)
  const stop=gap=>({gap,raw})
  if(!valid(job?.actor)||!valid(job.cube)||!same(raw?.binding,job)||!same(raw.selection,selection)
     ||!keys.includes(raw.key)||selection?.menu!==111||selection.sent!==true||selection.once!==true
     ||!same(selection.actor,ref(job.actor))||!same(selection.cube,ref(job.cube))
     ||!Array.isArray(selection.parts)||selection.parts.length!==3||!selection.parts.every(valid)
     ||new Set(selection.parts.map(x=>x.id)).size!==3)return stop('dispatch')
  const rows=raw.rows
  if(!Array.isArray(rows)||rows.length>13||!rows.every(x=>valid(x?.subject)&&Array.isArray(x.fields)&&x.fields.length<=5
    &&x.fields.every(v=>v===null||typeof v==='string'&&v.length<=180)))return stop('rows')
  const events=[],by=new Map()
  for(const {subject,fields:f} of rows){
    const [tag,k]=f
    const slot=tag==='before'||tag==='after',part=tag==='partBefore'||tag==='partAfter'
    const product=tag==='created'||tag==='placed'
    if(!slot&&!part&&!product&&tag!=='write')return stop('tag')
    if(f.length!==(slot?4:part||product?5:3))return stop('shape')
    if(slot&&(!Object.hasOwn(slots,k)||slots[k]!==f[2]))return stop('slot-name')
    if((slot||tag==='write')&&!same(ref(subject),ref(job.actor)))return stop('recipient')
    if(part&&!selection.parts.some(p=>same(ref(p),ref(subject))))return stop('part-life')
    const key=slot?tag+k:part?tag+subject.id:tag
    if(by.has(key))return stop('duplicate-'+key)
    by.set(key,{...ref(subject),f})
    events.push(tag)
  }
  const before={},after={}
  for(const id of Object.keys(slots)){
    before[id]=num(by.get('before'+id)?.f[3])
    after[id]=num(by.get('after'+id)?.f[3])
  }
  const consumed=selection.parts.map(p=>{
    const a=by.get('partBefore'+p.id)?.f,b=by.get('partAfter'+p.id)?.f
    const initial=num(a?.[3]),remaining=num(b?.[3])
    const local=a?.[2]==='false'&&a[4]===job.cube.id&&initial>0
    const retired=b?.[2]==='true'?true:b?.[2]==='false'&&remaining!==null?false:null
    // Stock decrementCount returns the result of incrementCount(-1).
    const units=!local||b?.[1]!=='true'?null:retired===true&&initial===1?1:
      retired===false&&b[4]===job.cube.id?diff(initial,remaining):null
    return {...ref(p),units,retired}
  })
  const disk=tag=>{
    const x=by.get(tag)
    return x?{...ref(x),key:x.f[1],template:x.f[2],parent:x.f[3],rawCount:num(x.f[4])}:null
  }
  const output=disk('created'),placed=disk('placed')
  const write=by.get('write')?.f
  const id=Number(Object.keys(slots).find(k=>slots[k]===write?.[1]))
  const credit=id?{name:write[1],id,delta:diff(after[id],before[id]),after:after[id]}:null
  const seq=['before','before','created','partBefore','partAfter','partBefore','partAfter','partBefore','partAfter','placed',...(write?['write']:[]),'after','after']
  let gap=null
  if(!same(events,seq)||[3,5,7].some(i=>!same(ref(rows[i].subject),ref(rows[i+1].subject))))gap='stock-order-or-incomplete'
  else if(!same(ref(output),ref(placed)))gap='product-life'
  else if(consumed.some(c=>c.units===null||c.retired===null))gap='decrement-unresolved'
  else if([...Object.values(before),...Object.values(after)].includes(null))gap='slot-read'
  else if(!credit||write[2]!=='true')gap='no-confirmed-slot-write'
  return {gap,raw,before,after,placed,fields:{recipe:raw.key,consumed,output,credit}}
}
