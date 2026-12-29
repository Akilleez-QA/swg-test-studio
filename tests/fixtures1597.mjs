// Offline, no peer. Inject the pinned ordinary world-messages.js and Studio classifier.
import assert from 'node:assert/strict'
export function fixtures1597(wire,classify){
  const cases=[],actor='10'
  function frame(n=-2,who=actor,code=113){
    const p=Buffer.alloc(code===241?79:71)
    p.writeUInt16LE(5);p.writeUInt32LE(2161008198,2);p.writeUInt32LE(11,6)
    p.writeUInt32LE(code,10);p.writeBigInt64LE(BigInt(who),14);p.writeInt32LE(n,30)
    if(code===241)p.writeBigInt64LE(45n,34)
    p.writeFloatLE(1,code===241?54:46)
    return p
  }
  const parse=p=>wire.parseWorld(p,{id:actor})
  function add(name,p,want,who=actor,phase='loading',e=parse(p)){
    cases.push({name,want,actual:classify(p,e,who,phase)})
  }
  for(const [n,id,phase] of [[-2,actor,'loading'],[-3,actor,'ready'],[-2147483648,'9223372036854775807','ready'],[-1025,'98765432101234567','loading']]){
    const p=frame(n,id),e=parse(p)
    assert.deepEqual(e,{type:'transform',id,parent:'0',sequence:n,rotation:[0,0,0,1],position:[0,0,0]})
    add('self '+n,p,'sync',id,phase,e)
    const a=wire.teleportAck(id,n)
    assert.deepEqual([a.length,a.readUInt16LE(),a.readUInt32LE(2),a.readUInt32LE(6),a.readUInt32LE(10),a.readBigInt64LE(14),a.readFloatLE(22),a.readInt32LE(26)],
      [30,5,2161008198,35,319,BigInt(id),0,n])
  }
  add('internal lock',frame(-1),'hold')
  add('foreign including ship without controlled binding',frame(-2,'42'),'hold')
  add('parented sync',frame(-2,actor,241),'hold')
  add('not attached',frame(),'hold',actor,'selecting')
  add('wrong actor',frame(),'hold','20')
  for(const [name,offset,value] of [['members',0,4],['flags',6,35],['value',22,1],['stamp',26,1],['quaternion',34,1],['negative w',46,-1],['position',50,1],['nan',54,NaN],['speed',62,1],['yaw',66,1],['look',70,1],['bad bool',70,2]]){
    const p=frame()
    if(offset===0||offset===70)p[offset]=value
    else if(offset===6||offset===26)p.writeUInt32LE(value,offset)
    else p.writeFloatLE(value,offset)
    if(name==='nan')assert.throws(()=>parse(p),{code:'protocol'});else add(name,p,'hold')
  }
  for(const size of [62,66,70,72])add('length '+size,Buffer.concat([frame(),Buffer.alloc(1)]).subarray(0,size),'hold')
  for(const [field,value] of [['sequence',-3],['sequence',-2147483649],['sequence',-2.5],['parent','42'],['id','20'],['rotation',[0,0,0,-1]],['position',[0,1,0]]])
    add('decoded mismatch '+field+' '+value,frame(),'hold',actor,'ready',{...parse(frame()),[field]:value})
  for(const code of [113,241])for(const n of [0,1,2147483647]){
    const p=frame(n,actor,code)
    p.writeFloatLE(27,code===241?58:50)
    add('movement '+code+' '+n,p,'ordinary')
  }
  for(const code of ['UpdateTransformMessage','UpdateTransformWithParentMessage']){
    // Compact motion uses unsigned sequence. Classification consumes the decoded event.
    add(code,null,'ordinary',actor,'ready',{type:'motion',id:actor,sequence:0xffffffff,parent:code==="UpdateTransformMessage"?'0':'45'})
  }
  return {total:cases.length,failed:cases.filter(x=>x.actual!==x.want)}
}
