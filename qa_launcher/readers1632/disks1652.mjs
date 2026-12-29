// SWG-785. Synchronous, private evidence only. No commands, timers or retries.
// verified(record) authenticates the original observation, including complete
// direct inventory, retirement events, unchanged World and actual selection.
import {isDeepStrictEqual as same} from 'node:util'

const phases=['original','afterImperial','afterRebel']
const keys=['imperial','rebel'].flatMap(f=>[1,2,3,4,5,'combined'].map(i=>'item_eow_'+f+'_data_disk_'+i))
const expected=[
  [1,1,2,1,1,0, 1,1,1,1,1,0],
  [0,0,1,0,0,1, 1,1,1,1,1,0],
  [0,0,1,0,0,1, 0,0,0,0,0,1]
]
const bagTemplate='object/tangible/inventory/shared_character_inventory.iff'
const id=x=>typeof x==='string' && /^[1-9][0-9]{0,18}$/.test(x) && BigInt(x)<2n**63n
const int=x=>Number.isSafeInteger(x) && x>=0
const live=x=>x?.present===true && x.ready===true && int(x.life) && x.life>0
const units=x=>x===0?1:x
const asTotals=values=>Object.fromEntries(keys.map((k,i)=>[k,values[i]]))

export function disks1652(job,{index,verified}) {
  const g=structuredClone(job)
  const retained={binding:g,frames:[],first:null}
  const seen=new Set()
  let actor,bag,last,closed=false
  function evidence(){return structuredClone(retained)}
  function observe(record) {
    if(closed)throw Error('785-closed')
    const i=retained.frames.length, phase=phases[i]
    const f={phase,actionRan:null,expected:asTotals(expected[i]),actual:null,rows:[],issues:[]}
    retained.frames.push(f)
    function issue(field,expected,actual) {
      const r={phase,field,expected,actual:actual??null}
      f.issues.push(r)
      retained.first??=r
    }
    function need(ok,...args) {
      if(!ok){issue(...args);throw stop}
    }
    const stop=Symbol()
    let step='authentication'
    try {
      const w=verified(record)
      need(w && same(w.binding,g) && w.phase===phase && g.fresh===true && g.ordinary===true &&
        g.nonTrader===true && id(g.actor) && id(g.bag) && g.actor!==g.bag &&
        ['attempt','build','generation','session','request_sha'].every(k=>typeof g[k]==='string' && g[k]) &&
        int(g.opened_ms) && int(g.expires_ms) && g.opened_ms<g.expires_ms,
        'binding','original ordinary non-Trader and phase',null)
      f.observed_ms=w.observed_ms
      f.sequence=w.sequence
      const prior=retained.frames[i-1]
      step='action'
      if(i===0) {
        need(w.action===null,'action',null,'unexpected action')
        f.actionRan=false
      } else {
        const a=w.action
        f.actionRan=typeof a?.sent==='boolean'?a.sent:null
        f.action=a && {id:a.id,life:a.life,order:a.order,sequence:a.sequence,sent:f.actionRan}
        const clicked=last.get(a?.id)
        const target=keys[i===1?2:6]
        need(a?.sent===true && a.once===true && a.actor===g.actor && a.key===target && clicked?.key===target &&
          clicked.life===a.life && int(a.order) && prior.sequence<a.order && a.order<w.sequence &&
          int(a.selected_ms) && prior.observed_ms<=a.selected_ms && a.selected_ms<=w.observed_ms,
          'selection',{key:target,once:true},{key:clicked?.key??null,action:f.action})
      }
      step='settlement'
      need(int(w.observed_ms) && w.observed_ms>=g.opened_ms && w.observed_ms<g.expires_ms &&
        int(w.sequence) && (!prior || w.observed_ms>=prior.observed_ms),'time','original window',w.observed_ms)
      for(const flag of ['settled','complete','active','noTransfer','noNestedDisks'])
        need(w[flag]===true,flag,true,w[flag])
      f.active=w.active;f.settled=w.settled;f.complete=w.complete
      step='owner'
      const self=index.get(g.actor), inventory=index.get(g.bag)
      const bags=[...index.children(g.actor)].filter(x=>x.template===bagTemplate)
      need(live(self) && live(inventory) && bags.length===1 && bags[0]===inventory &&
        inventory.parent===g.actor && int(inventory.arrangement) &&
        (!i || (self===actor && inventory===bag && prior.actorLife===self.life && prior.bagLife===inventory.life)),
        'owner','same live owner and inventory',null)
      actor=self;bag=inventory;f.actorLife=self.life;f.bagLife=bag.life
      step='direct'
      const peer=new Map()
      for(const x of index.children(g.bag)) {
        const k=x.nameRef?.key, d=x.descriptionRef?.key
        if(!keys.includes(k) && !keys.includes(d))continue
        need(!peer.has(x.id),'duplicate-peer','unique id',x.id)
        peer.set(x.id,x)
      }
      need(Array.isArray(w.rows) && Array.isArray(w.retired),'coverage','rows and confirmed retirements',null)
      const current=new Map()
      for(const r of w.rows) {
        const x=index.get(r.id)
        const row={id:r.id,key:r.key,count:r.count,parent:r.parent,trade:r.trade,life:x?.life,
          peerParent:x?.parent,arrangement:x?.arrangement,nameTable:x?.nameRef?.table,descriptionTable:x?.descriptionRef?.table,
          peerKey:x?.nameRef?.key,peerDescription:x?.descriptionRef?.key,peerCount:x?.count}
        f.rows.push(row)
        need(id(r.id) && r.id!==g.actor && r.id!==g.bag && !current.has(r.id) && keys.includes(r.key) &&
          r.live===true && r.parent===g.bag && r.trade===false && int(r.count) && r.count<=2147483647,
          'server-row','unique live direct static item and raw count',row)
        need(live(x) && peer.get(r.id)===x && x.parent===g.bag && x.arrangement===-1 &&
          x.nameRef?.table==='static_item_n' && x.descriptionRef?.table==='static_item_d' &&
          x.nameRef.key===r.key && x.descriptionRef.key===r.key && x.count===r.count,
          'peer-row',{id:r.id,key:r.key,count:r.count},row)
        current.set(r.id,row)
        peer.delete(r.id)
      }
      need(peer.size===0,'unexpected-peer',[],[...peer.keys()])
      step='retirement'
      const retired=new Set()
      for(const r of w.retired) {
        const old=last?.get(r.id)
        need(old && old.life===r.life && r.destroyed===true && !index.get(r.id) &&
          !retired.has(r.id) && !current.has(r.id),'retired','confirmed prior destruction',r.id)
        retired.add(r.id)
      }
      f.retired=[...retired]
      for(const old of last?.values()??[]) {
        const now=current.get(old.id)
        need(now ? old.life===now.life : retired.has(old.id),'continuity',old.life,now?.life)
      }
      for(const r of current.values())
        need(!seen.has(r.id) || last?.has(r.id),'id-reuse','unrecycled id',r.id)
      step='totals'
      const totals=Array(keys.length).fill(0)
      for(const r of current.values()) {
        totals[keys.indexOf(r.key)]+=units(r.count)
        seen.add(r.id)
      }
      f.actual=asTotals(totals)
      for(const k of keys)if(f.actual[k]!==f.expected[k])issue(k,f.expected[k],f.actual[k])
      if(i) {
        const output=keys[i===1?5:11]
        const created=[...current.values()].filter(r=>!last.has(r.id))
        if(created.length!==1 || created[0].key!==output || units(created[0].count)!==1)
          issue('new-output',output,created)
        for(const old of last.values()) {
          const now=current.get(old.id)
          const used=i===1 ? (keys.indexOf(old.key)<5 && (old.key!==keys[2] || old.id===w.action.id))
                           : (keys.indexOf(old.key)>=6 && old.key!==keys[11])
          const wanted=used ? (old.count>1 ? {...old,count:old.count-1,peerCount:old.count-1}:null) : old
          if(!same(now??null,wanted))issue('survivor',wanted,now??null)
        }
      }
      last=current
    }catch(e) {
      if(e!==stop)issue(step,'complete authenticated observation',null)
    }
    closed=!!retained.first || i===2
    return evidence()
  }
  return Object.freeze({observe,evidence})
}
