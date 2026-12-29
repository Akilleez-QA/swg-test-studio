// Capture at board finish while on the original peer. No interaction capability.
export function watchRemoval(peer,index,actor,root,epoch){
  const lives=[actor,root].map(id=>index.get(id))
  if(!peer||!epoch||root===actor||lives.some(o=>!o?.present||!o.ready||o.life==null))
    throw Error('unverified terminal lifetime')
  const values=lives.map(o=>o.life)
  let state='pending'
  function receive(e,source,scene){
    if(state==='unknown')return
    if(source!==peer||scene!==epoch||['scene','logout'].includes(e?.type)||
        [actor,root].some((k,i)=>index.get(k)!==lives[i]||lives[i].life!==values[i]||!lives[i].present)){
      state='unknown';return
    }
    if(e?.type==='object'&&(e.id===actor||e.id===root)){
      state=e.id===root&&e.present===false&&state==='pending'?'removed':'unknown'
    }
  }
  return Object.freeze({receive,status:()=>state})
}
