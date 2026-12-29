// Feed this into A1664.observe. Preserve the original authenticated map in
// Studio. Never manufacture a successful callback or a token lifetime.
const id=x=>typeof x==='string' && /^[1-9][0-9]{0,18}$/.test(x) && BigInt(x)>1n && BigInt(x)<2n**63n
const value=x=>typeof x==='string' && /^(0|[1-9][0-9]*)$/.test(x) && Number.isSafeInteger(+x)?+x:null

export function callback1671(record,authenticate) {
  const w=authenticate(record)
  const {binding:g,stock:r,prior:t}=w
  if(!r || !g || r.actor!==g.actor || r.bag!==g.bag || r.sale!==w.sale ||
     r.id!==t?.id || r.key!==t.key || !id(r.id) || !Number.isSafeInteger(t.life) || t.life<=0 ||
     t.parent!==g.bag || t.count!==1 || w.sameOwner!==true || w.sameTokenLife!==true ||
     w.fresh!==true || g.ordinary!==true || w.stockBound!==true)
    throw Error('1671-binding')
  const start=value(r.started),end=value(r.ended),expires=value(r.expires)
  const window=Number.isSafeInteger(w.opened_ms)&&w.opened_ms>0 && start!==null && end!==null &&
    start>=w.opened_ms && start<=end && expires===w.expires_ms && end<expires
  const token={id:r.unit,life:t.life,parent:r.parent,key:r.static,count:value(r.count)}
  const direct=r.unit===r.id && r.static===r.key && r.parent===g.bag && token.count===1 &&
    r.template==='object/tangible/storyteller/story_token_prop.iff'
  const once=w.once===true && r.duplicate===undefined
  const units=direct && once && r.priorCount==='1' && r.destroyingBefore==='false' &&
    r.decrement==='true'?1:null
  const destroyed=units===1 && r.destroyingAfter==='true' && w.retired===true?true:null
  const consumption={id:r.unit,key:r.static,life:t.life,units,destroyed,result:r.result??null}
  const prop={id:r.created,template:r.propTemplate,key:r.propKey,storytellerid:r.creator,
    storytellerTokenName:r.propToken}
  const complete=w.complete===true && once && window && direct && r.beforeOwner==='true' &&
    r.afterOwner==='true' && r.live==='true' && id(r.created) && r.result===r.created
  return {...w,actor:r.actor,token,consumption,prop,complete,once}
}
