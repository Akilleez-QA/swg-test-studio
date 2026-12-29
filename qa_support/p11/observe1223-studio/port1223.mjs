// The future trusted host owns the simulation-thread Port and its lifetime.
// No external request, polling, string parsing or client packet can supply it.
import {roles,need} from './client1223.mjs'
export function port1223(native){
  let attached=false,spent=false,closed=false
  const close=()=>{if(!closed){closed=true;native.close()}}
  return Object.freeze({
    scope:native.scope,
    bind(lease){
      need(!spent&&!closed,'observer-spent')
      spent=true
      try{
        attached=native.attach(lease)===true
        return attached
      }finally{if(!attached)close()}
    },
    read(index,credit){
      need(attached&&!closed&&[0,1].includes(index)&&typeof credit==='boolean','observer-scope')
      const out={}
      try{
        need(native.project(roles[index],credit?'credit':'mutual',out)===true,'projection-failed')
        return structuredClone(out)
      }catch(e){close();throw e}
    },
    close
  })
}
