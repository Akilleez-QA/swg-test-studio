// Receive-only on the existing decoded C766 page stream. No transport or UI responses.
import {isDeepStrictEqual as same} from 'node:util'
import {createHash} from 'node:crypto'
const callback='onGcwPersonalContributionTableDictionaryResponse'
const title='@gcw:gcw_personal_contribution_war_terminal_menu'
const source='comp.TablePage.dataTable',table='comp.TablePage.table'
const max=Math.fround(3.4028234663852886e38)
export const fallback='These are the GCW regions/categories to which you have contributed over the past 30 days.'
const need=(v,msg='malformed-table')=>{if(!v)throw Error(msg)}
const text=v=>typeof v==='string'&&v.trim()!==''&&!/[\0\ufffd]/.test(v)
const hash=v=>createHash('sha256').update(JSON.stringify(v)).digest('hex')
const hex=(v,n=64)=>typeof v==='string'&&v.length===n&&/^[a-f0-9]+$/.test(v)&&!/^0+$/.test(v)
const id=v=>typeof v==='string'&&/^[1-9]\d{0,18}$/.test(v)&&BigInt(v)<2n**63n
const pid=p=>Number.isInteger(p)&&p>=0&&p<=0x7fffffff
function timestamp(v){
  const m=/^(\d{4}-\d\d-\d\d) (\d\d:\d\d:\d\d) [^\r\n]*$/.exec(v)
  if(!m)return false
  // Check the calendar fields only. Retain the server-local value and zone verbatim.
  const iso=m[1]+'T'+m[2]+'.000Z'
  return Number.isFinite(Date.parse(iso))&&new Date(iso).toISOString()===iso
}
export function decode248(e,expectedHeader=fallback){
  need(e?.type==='page'&&pid(e.page)&&e.update===false&&!e.unsupported&&
    e.template==='Script.tablePage'&&e.object==='0'&&e.range===0&&
    same(e.location,[max,max,max])&&Array.isArray(e.commands),'page-identity')
  let i=0
  function take(code,narrow,wide=[]){
    const r=e.commands[i++]
    need(r?.code===code&&same(r.narrow,narrow)&&Array.isArray(r.wide))
    if(wide===null){need(r.wide.length===1&&text(r.wide[0]));return r.wide[0]}
    need(same(r.wide,wide))
  }
  const prop=(widget,key,value)=>take(3,[widget,key],value===undefined?null:[value])
  for(const n of [9,10])take(5,['',String.fromCharCode(n),callback,table,'LogicalRowIndex',table,'SelectedRow'])
  prop('btnCancel','Enabled','False')
  prop('btnCancel','Visible','False')
  prop('btnOk','Text','@ok')
  prop('bg.caption.lblTitle','Text',title)
  const prompt=prop('comp.Prompt.lblPrompt','Text')
  const m=/^Friendly base bonus at your location: (0|[1-9]\d{0,8})%\n([\s\S]+)$/.exec(prompt)
  need(m&&text(expectedHeader)&&m[2]===expectedHeader,'location-or-header')
  prop('btnExport','Visible','true')
  take(1,[source])
  const columns=['GCW Region/Category','Time Of Last Contribution'].map((label,n)=>{
    const key=source+'.'+n, values=[]
    take(8,[source,'Name'],[String(n)])
    prop(key,'Label',label)
    prop(key,'Type','text')
    while(e.commands[i]?.code===4){
      const row='data'+values.length
      take(4,[key,'Name'],[row])
      values.push(prop(key+'.'+row,'Value'))
    }
    need(values.length>0,'empty-column')
    return values
  })
  const [regions,times]=columns
  need(i===e.commands.length&&regions.length===times.length&&new Set(regions).size===regions.length&&
    regions.every(v=>/^@gcw_regions:[^\s:]+$/.test(v))&&times.every(timestamp),'row-data')
  return {page:e.page,percent:Number(m[1]),header:m[2],rows:regions.map((v,j)=>[v,times[j]])}
}

// The host owns the signed task and independent observations. This never grants a menu selection.
const xyz=a=>Array.isArray(a)&&a.length===3&&[0,1,2].every(i=>Number.isFinite(a[i]))
const hq=['object/building/faction_perk/hq/hq_s04_imp.iff','object/building/faction_perk/hq/hq_s04_imp_pvp.iff']
export function observer248(binding){
  const b=structuredClone(binding)
  need(b.scope766==='C766AUTO'&&b.kind==='ordinary'&&b.plan_kind==='protocol'&&
    hex(b.attempt,32)&&hex(b.generation)&&hex(b.build)&&hex(b.authorization_sha)&&
    id(b.actor)&&id(b.pad)&&b.actor!==b.pad&&text(b.scene)&&text(b.region)&&text(b.header)&&
    text(b.peer)&&Number.isSafeInteger(b.epoch)&&b.epoch>0&&Array.isArray(b.hqs)&&b.hqs.length===2&&
    hq.every((template,i)=>b.hqs[i]?.template===template&&id(b.hqs[i].id)&&xyz(b.hqs[i].position))&&
    new Set([b.actor,b.pad,...b.hqs.map(h=>h.id)]).size===4,'binding')
  let cursor=-1,pending=null,failed=false
  const seen=new Set(),reads=[]
  function guard(fn){
    need(!failed,'stopped')
    try{return fn()}catch(err){failed=true;throw err}
  }
  function bound(x){
    need(same(x.binding,b)&&Number.isSafeInteger(x.cursor)&&x.cursor>cursor,'stale-peer')
    cursor=x.cursor
  }
  function position(x){
    need(x.current===true&&x.ordinary===true&&x.ground===true&&x.otherEligible===0&&
      x.eligible===true&&x.faction==='imperial'&&x.onlyPair===true&&x.loaded===true&&
      x.coverage===(reads.length?'inside':'outside')&&xyz(x.position)&&
      b.hqs.every(h=>{
        const distance=Math.hypot(...h.position.map((v,i)=>v-x.position[i]))
        return Number.isFinite(distance)&&(reads.length?distance<1500:distance>1500)
      })&&
      Number.isSafeInteger(x.awardCursor)&&x.awardCursor>=0,'current-observation')
    if(reads.length)need(x.previousClosed===true&&x.ordinaryCrossing===true&&reads[0].awardCursor===x.awardCursor&&!same(reads[0].position,x.position),'movement-or-award')
  }
  function selected(x){return guard(()=>{
    bound(x)
    need(!pending&&reads.length<2&&x.observedSend===true&&x.onlyOutstanding===true&&
      x.target===b.pad&&x.owner===b.actor&&x.padTemplate==='object/tangible/droid/war_intel_datapad.iff'&&
      x.parentMenu===115&&x.menu===113&&x.label===title&&x.freshOffer===true,'radial')
    position(x)
    pending=structuredClone(x)
  })}
  function receive(x,e){return guard(()=>{
    bound(x)
    if(e?.type!=='page'&&e?.type!=='pageClose')return false
    need(pid(e.page),'page-id')
    const reused=seen.has(e.page)
    seen.add(e.page)
    if(e.type==='pageClose')return false
    const candidate=e.template==='Script.tablePage'||e.commands?.some(r=>r.narrow?.includes(callback)||r.wide?.includes(title))
    if(!candidate)return false
    if(!pending&& !reads.some(r=>r.page===e.page))return false
    need(pending&&!reused,'stale-or-ambiguous')
    position(x)
    need(pending.awardCursor===x.awardCursor&&same(pending.position,x.position),'changed-window')
    const data=decode248(e,b.header)
    reads.push({...data,position:[...x.position],awardCursor:x.awardCursor,cursor:x.cursor})
    pending=null
    return true
  })}
  function result(){
    need(!failed&&!pending&&reads.length===2,'incomplete')
    const [outside,inside]=reads
    return {percent:reads.map(v=>v.percent),header:outside.header,rows:reads.map(v=>v.rows.length),
      positions:reads.map(v=>[...v.position]),rowDigests:reads.map(v=>hash(v.rows)),unchanged:same(outside.rows,inside.rows),
      expectedPercent:outside.percent===0&&inside.percent===22}
  }
  return Object.freeze({selected,receive,result})
}
