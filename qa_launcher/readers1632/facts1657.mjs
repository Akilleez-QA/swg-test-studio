// Adapter for disks1652's verified callback. Authenticated Studio inputs only.
// Same-boundary coverage, settled state, transfer history, W8 action and
// actual destruction events cannot be established by a bag traversal alone.
const keys=['imperial','rebel'].flatMap(f=>[1,2,3,4,5,'combined'].map(n=>'item_eow_'+f+'_data_disk_'+n))
const id=x=>typeof x==='string' && /^[1-9][0-9]{0,18}$/.test(x) && BigInt(x)>1n && BigInt(x)<2n**63n
function requireFact(ok,field,value) {
  if(!ok) throw Object.assign(Error('785-read-'+field),{field,actual:value??null})
}
function integer(text,min,max) {
  const v=Number(text)
  requireFact(Number.isSafeInteger(v) && String(v)===text && v>=min && v<=max,'integer',text)
  return v
}
const bit=s=>integer(s,0,1)===1

export function facts1657(record,authenticate) {
  const w=authenticate(record)
  requireFact(w?.sameBoundary===true && w.recipe==='disks785' && w.binding &&
    w.binding.nonTrader===true && w.binding.fresh===true && w.binding.ordinary===true,'scope')
  const {payload,binding:g,sequence,action,retired}=w
  requireFact(typeof payload==='string' && payload.length<=1024 && /^[ -~]+$/.test(payload),'payload')
  const parts=payload.split('|')
  const [version,phase,actor,bag,time,state,space,n,m,list]=parts
  requireFact(parts.length===10 && version==='D1' && phase===w.phase &&
    ['original','afterImperial','afterRebel'].includes(phase) &&
    id(actor) && id(bag) && actor===g.actor && bag===g.bag && actor!==bag,'identity')
  const observed_ms=integer(time,1,Number.MAX_SAFE_INTEGER)
  const active=bit(state), free=integer(space,-2147483648,2147483647)
  const direct=integer(n,0,4095),total=integer(m,direct,4095)
  const ids=new Set()
  const rows=list===''?[]:list.split(';').map(line=>{
    const fields=line.split(',')
    const [item,parent,key,raw,trade]=fields
    requireFact(fields.length===5 && id(item) && id(parent) && item!==actor && item!==bag &&
      item!==parent && !ids.has(item),'item',item)
    ids.add(item)
    return {id:item,parent,key:keys[integer(key,0,11)],count:integer(raw,-2147483648,2147483647),
      trade:bit(trade),live:true}
  })
  const directDisks=rows.filter(r=>r.parent===bag).length
  requireFact(directDisks<=direct && rows.length-directDisks<=total-direct,'coverage')
  return {binding:g,phase,observed_ms,sequence,action,retired,active,rows,
    complete:w.complete,settled:w.settled,noTransfer:w.noTransfer,
    noNestedDisks:directDisks===rows.length,free,direct,total,
    capacity:free>0}
}
