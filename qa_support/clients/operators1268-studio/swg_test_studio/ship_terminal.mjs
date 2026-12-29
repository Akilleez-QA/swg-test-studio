// SWG-185 only. A held ship or deed is never used. The last chassis page
// can only be cancelled. Actor IDs and page text stay inside the peer.
import {radial} from './radial.mjs'

const need = x => { if (!x) throw Error('Unsupported ship observation') }
const steps = [
  ['Current Testing Options:',9,'Ships'],
  ['Select the desired deed option',1,'Ship Chassis'],
  ['Select the desired testing option.',-1,'Factionless YT-2400'],
]

// Own CREO 6, up to the packed worn objects. A slotted datapad can be
// included here without a separate SceneCreateObject. Reject ambiguous
// lifetimes, partial lists, unknown equipment encodings and changed roots.
export function packedDatapad(r,crc,base) {
  const vector=(max,read)=>{
    const count=r.u32()
    need(count<=max)
    r.u32()
    for (let i=0;i<count;i++) read()
  }
  const fields=r.u16()
  need(fields>=24 && fields<=64)
  r.u32(); r.text(); r.u32(); r.text(); r.byte()
  vector(1024,()=>r.id())
  r.u32()
  vector(1024,()=>r.id())
  vector(1024,()=>r.int())
  vector(1024,()=>{need(r.byte()===0);r.text();r.text();r.text();r.take(16)})
  r.u16(); r.int(); r.text(); r.text()
  r.id(); r.id(); r.id(); r.text(); r.id()
  r.int(); r.id(); r.id(); r.byte(); r.int(); r.int()
  for (let n=0;n<2;n++) vector(32,()=>r.int())
  const ids = new Set()
  let datapad
  vector(128,()=>{
    r.text()
    const arrangement=r.int(), id=r.id(), template=r.u32(), weapon=r.byte()
    need(!ids.has(id) && id!=='0' && (weapon===0 || weapon===1))
    ids.add(id)
    if (template===crc) {
      need(!weapon && !datapad && arrangement>=0 && arrangement<64)
      datapad=id
    }
    if (weapon) {
      for (const pack of [3,6]) {
        need(r.u16()===5 && r.u32()===base && r.id()===id)
        r.take(4)
        need(r.byte()===pack)
        r.take(r.u32())
      }
    }
  })
  return datapad
}

export function shipTerminal({actor, valid, sui, controls}) {
  let pending, invalid=false, used=false
  const seen=new Set()
  function stop(){
    invalid=true
    pending?.(null)
  }
  function receive(e){
    if (e.type==='pageClose' && seen.has(e.page)) return
    if (e.type==='page' || e.type==='pageClose') {
      if (!pending || e.type!=='page' || e.update || e.unsupported ||
          !Number.isInteger(e.page) || e.page<=0 || seen.has(e.page)) return stop()
      seen.add(e.page)
      pending(e)
    } else if (pending && !valid()) stop()
  }
  function next(send) {
    return new Promise(resolve=>{
      need(!pending && !invalid && valid())
      const timer=setTimeout(stop,3500)
      pending=e=>{clearTimeout(timer); pending=null; resolve(e)}
      try {send()} catch {stop()}
    })
  }
  async function inspect(target, entries) {
    const evidence={pages:0,yt2400:'unknown',cancel_sent:false}
    if (used || invalid || !valid() || !sui || !controls || radial(entries,21)!=='enabled' ||
        !entries.some(row=>row.type===21 && (row.flags&2))) return evidence
    used=true
    try {
      let page=await next(()=>controls.use(target))
      for (const [prompt,row,label] of steps) {
        need(page && !invalid && valid() && [target,actor,'0'].includes(page.object))
        need(Number.isFinite(page.range) && (page.range<=0 || page.object===target))
        const state=sui.buildPage(page,undefined,text=>text)
        const v=state.view
        need(v.layout==='list' && state.options.size===v.rows.length && !v.disabled && v.list && v.title==='Test Center Terminal' &&
             v.prompt===prompt && v.rows.length>0 && v.rows.length<=256 &&
             [...state.options.keys()].every((k,i)=>k===String(i)))
        const cancel=row===-1
        const matches=v.rows.filter(s=>s===label).length
        need(cancel || (v.rows[row]===label && matches===1))
        const buttons=v.buttons.filter(b=>b.role===(cancel?'cancel':'ok') && !b.disabled)
        need(buttons.length===1)
        const response=sui.pageValues(state,{event:buttons[0].event,row})
        const sub=state.subscriptions[response.index]
        need(response.close && sub.type===(cancel?10:9) &&
             sub.props.includes('list.lstlist.selectedrow') &&
             response.values[sub.props.indexOf('list.lstlist.selectedrow')]===String(row))
        const answer=()=>controls.answer(page.page,response.index,response.values)
        evidence.pages++
        if (cancel) {
          need(valid() && !invalid)
          answer()
          evidence.cancel_sent=true
          evidence.yt2400=matches===1 ? 'listed' : matches ? 'ambiguous' : 'not_listed'
          return evidence
        }
        page=await next(answer)
      }
    } catch {stop()}
    return evidence
  }
  return {receive,stop,inspect}
}
