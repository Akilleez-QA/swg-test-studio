// Only consume the reserved outbound namespace on the original World peer.
// A correlation is an observation, never an authorization.
const prefix=Buffer.from('STUDIO1|')
const need=ok=>{if(!ok)throw Error('Invalid progression owner delivery')}
function number(value,max=2147483647){
  need(/^(0|[1-9][0-9]{0,9})$/.test(value)&&Number(value)<=max)
  return Number(value)
}
function names(value){
  const list=value?value.split(','):[]
  need(list.length<=1024&&list.every(s=>/^[A-Za-z0-9_]{1,128}$/.test(s))&&new Set(list).size===list.length)
  return Object.freeze(list)
}
function result(fields,identity){
  need(fields.length===16)
  const [body,roadmap,profession,l,working,xpType,x,root,p,s,r]=fields.slice(5)
  const level=number(l,90),skills=names(s),ranks=names(r)
  const key=/^[a-z][a-z0-9_]{0,47}$/
  need(/^object\/creature\/player\/[a-z_]+\.iff$/.test(body)&&key.test(roadmap)&&key.test(profession)&&
    level>0&&/^[a-z0-9_]{0,128}$/.test(working)&&['combat_general','entertainer','crafting'].includes(xpType)&&
    (root==='1'||root==='0')&&skills.includes('expertise')===(root==='1')&&
    ranks.join(',')===skills.filter(v=>v.startsWith('expertise_')).join(','))
  return Object.freeze({characterId:identity.characterId,login:identity.login,body,roadmap,profession,
    level,working,xpType,xp:number(x),root:root==='1',points:number(p),skills,ranks})
}
export function progressionOwner({client,binding,current,claim}){
  const actor=binding.characterId,op=client.opcode('ConGenericMessage')
  need(typeof actor==='string'&&/^[1-9][0-9]{0,18}$/.test(actor)&&BigInt(actor)>1n&&
    BigInt(actor)<2n**63n&&typeof current==='function'&&typeof claim==='function')
  const pending=Promise.withResolvers(),prepared=Promise.withResolvers()
  // Both can fail before the host starts awaiting readiness.
  pending.promise.catch(()=>{})
  prepared.promise.catch(()=>{})
  let identity,ended=false
  function close(){
    ended=true
    const error=Error('Progression owner delivery ended')
    pending.reject(error)
    prepared.reject(error)
  }
  function raw(packet){
    if(packet.length<8||packet.readUInt32LE(2)!==op)return false
    const start=packet.readUInt16LE(6)===65535?12:8
    if(!packet.subarray(start,start+prefix.length).equals(prefix))return false
    try{
      need(!ended&&start===8&&packet.readUInt16LE(0)===3&&packet.length<=32767+12&&
        packet.readUInt16LE(6)===packet.length-12&&packet.readUInt32LE(packet.length-4)===0)
      const text=packet.toString('latin1',8,packet.length-4)
      need(/^[!-~]+$/.test(text)&&current(binding)===true&&binding.characterId===actor)
      const fields=text.split('|'),[,kind,characterId,time,correlation]=fields
      const login=number(time)
      need(actor===characterId&&login>0&&/^[a-f0-9]{32}$/.test(correlation))
      if(kind==='P'){
        need(!identity&&fields.length===5)
        identity=Object.freeze({characterId,login,correlation})
        need(claim(identity)===true)
        pending.resolve(identity)
      }else{
        need(identity&&identity.login===login&&identity.correlation===correlation)
        ended=true
        if(kind==='F'){
          need(fields.length===5)
          prepared.reject(Error('Game reported progression failure'))
        }else{
          need(kind==='C')
          const measured=result(fields,identity)
          need(measured.body===binding.body)
          prepared.resolve(Object.freeze({...identity,result:measured}))
        }
      }
      return true
    }catch(error){
      close()
      throw error
    }
  }
  return Object.freeze({raw,close,pending:pending.promise,prepared:prepared.promise})
}
