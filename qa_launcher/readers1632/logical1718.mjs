// Call only with a trusted Studio reader. No packet input or synthetic dispatch.
// A1714 is an independently verified projection from the same authenticated stream.
import {isDeepStrictEqual as same} from 'node:util'
const seq=x=>Number.isSafeInteger(x)&&x>=0
export function logical1718(record,authenticate){
  const out={logical:null,send:null,issues:[]}
  function hold(field,expected,actual){
    out.issues.push({field,expected,actual:actual??null})
    return out
  }
  let v
  try {v=authenticate(record)}catch{}
  const b=v?.binding, t=v?.observation, pairs=v?.pairs915
  if(!b||v.current!==true||v.complete!==true||!same(b,t?.binding)||
     b.ordinary!==true||b.exclusive!==true||b.continuous!==true||b.foreground!==true||
     !['attempt','owner','gesture','session','build','generation','inventoryLife','ownerLife','window','setup']
       .every(k=>typeof b[k]==='string'&&b[k].length>0)||
     ![1,2].includes(b.index)||!Array.isArray(pairs)||pairs.length!==2)
    return hold('binding','original authenticated complete drag',null)
  const pair=pairs[b.index-1]
  if(!Array.isArray(pair)||pair.length!==4||pair[0]===pair[1]||
     ![0,1].every(i=>typeof pair[i]==='string'&&/^[1-9]\d{0,18}$/.test(pair[i])&&BigInt(pair[i])<2n**63n))
    return hold('selection','original pair',null)
  const [launcher,pack]=pair
  if(t.invalid!==false||t.resolved!==true||t.closed!==true||t.releases!==1||t.calls!==1)
    return hold('scope','one resolved closed icon release and logical dispatch',[t.invalid,t.resolved,t.closed,t.releases,t.calls])
  if(t.actualLauncher!==launcher||t.actualPack!==pack)return hold('pair','chosen launcher then chosen pack','different or unavailable')
  if(![t.release,t.logical,t.returned].every(seq)||t.release>=t.logical||t.logical>=t.returned)
    return hold('order','release before logical call before scope exit',[t.release,t.logical,t.returned])
  out.logical={binding:b,launcher,pack,releaseOrdinal:t.release,logicalOrdinal:t.logical,exitOrdinal:t.returned}
  const s=v.send,j=s?.join
  if(!s||!same(b,s.binding)||s.complete!==true||s.count!==1||s.settled!==true||
     !same(s.issues,[])||!j||!['attempt','owner','gesture','session','build','generation','index'].every(k=>j[k]===b[k])||
     j.launcher!==launcher||j.pack!==pack||j.releaseOrdinal!==t.release||j.reliable!==true||
     !seq(j.sendOrdinal)||!seq(j.outboundOrdinal)||!seq(s.start)||!seq(s.end)||
     !(s.start<=t.release&&t.logical<j.sendOrdinal&&j.sendOrdinal<t.returned&&t.returned<s.end))
    return hold('send1714','independent complete same-scope selected dispatch inside original call',null)
  out.send=s
  return out
}
