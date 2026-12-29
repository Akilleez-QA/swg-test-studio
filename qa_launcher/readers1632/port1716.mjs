// The native parent callback must resolve true only after transaction commit.
// Bind one instance to the existing supervisor and one authenticated case.
import {isDeepStrictEqual as same} from 'node:util'
export function port1716(parent,current){
  let state='new',gate=null
  return Object.freeze({
    async prepare(approval){
      if(state!=='new')return false
      state='pending'
      try{
        gate=structuredClone(approval)
        if(current(structuredClone(gate))===true&&await parent.reserve(structuredClone(gate))===true&&
           state==='pending'&&current(structuredClone(gate))===true){
          state='armed'
          return true
        }
      }catch{}
      state='held'
      return false
    },
    reserve(proposed){
      const armed=state==='armed'
      state='held'
      if(!armed||!same(proposed,gate)||current(structuredClone(gate))!==true)return false
      state='spent'
      return true
    },
    async applied(result){
      const spent=state==='spent'
      state='held'
      if(!spent||!same(result?.gate,gate)||result.state!=='settled'||result.issue!==null||
        result.attempted!==true||result.sent!==true||result.applied!==true)return false
      return await parent.applied(structuredClone(gate),structuredClone(result))===true
    }
  })
}
