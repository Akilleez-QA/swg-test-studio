// U1391. One signed creation interval in this peer's only Tatooine scene.
function atTerminal(position,point,slack=.121){
  return vector(position)&&vector(point)&&Math.hypot(position[0]-3528,position[2]+4804)<=2.5+slack&&
    Math.hypot(position[0]-point[0],position[2]+3-point[2])<=slack&&
    Math.abs(position[1]-point[1])<.5+Math.max(0,slack-.121)&&distance(position,point)<6
}
function contact1391(index,retired,base,delta){
  const lives=new WeakMap()
  function observe(packet,e){
    if(!Buffer.isBuffer(packet)||packet.length<6)return
    const op=packet.readUInt32LE(2),view=op===base||op===delta
    const key=view&&packet.length>=19?String(packet.readBigInt64LE(6)):e?.id
    if(!key)return
    const o=index.get(key)
    if(!o?.present||o.template!==terminal)return
    if(e?.type==='object'&&e.present){
      if(lives.has(o)||o.ready||o.parent!=='0'||!vector(o.position))retired.add(key)
      else lives.set(o,{life:o.life,created:Date.now(),xyz:[...o.position],visible:false,end:false})
      return
    }
    const seen=lives.get(o)
    if(!seen||seen.life!==o.life||o.parent!=='0'||!same(o.position,seen.xyz)){
      retired.add(key);return
    }
    if(view&&packet[18]===3){
      if(packet.toString('latin1',14,18)!=='ONAT'||packet.length<25||packet.readUInt16LE()!==5||
         packet.readUInt32LE(19)!==packet.length-23||e?.type!=='details'||e.id!==key||
         (op===base&&(seen.visible||seen.end||e.fields?.visible!==true||o.visible!==true))||
         (op===delta&&(!seen.visible||o.visible!==true)))retired.add(key)
      else if(op===base)seen.visible=true
    }
    if(e?.type==='baselines'){
      if(!seen.visible||seen.end||!o.ready)retired.add(key)
      else seen.end=true
    }
  }
  function matches(o,r,now){
    const seen=lives.get(o)
    return !!seen&&seen.end&&seen.visible&&seen.life===o.life&&o.visible===true&&valid(o)&&
      !retired.has(o.id)&&same(o.position,seen.xyz)&&r.fixture==='birth1391'&&
      Number.isSafeInteger(r.until_ms)&&Number.isSafeInteger(r.observed_ms)&&
      r.until_ms-30000<=r.observed_ms&&r.observed_ms<=now&&
      r.until_ms-30000<=seen.created&&seen.created<=now&&now<r.until_ms
  }
  return {observe,matches}
}
