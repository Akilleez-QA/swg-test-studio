// One authenticated W9 bundle, with original W7 raw input as field.payload.
// W9's other observations are independent and remain unchanged.
import {field1722} from './field1722.mjs'
import {medic1722} from './medic1722.mjs'
import {compare405} from './compare405.mjs'
export function field405(record,authenticate){
  return compare405(record,x=>{
    const {mapping,bundle}=authenticate(x)
    const rows=bundle.observations.filter(e=>e.kind==='field')
    const one=rows.length===1?rows[0]:null
    const observations=bundle.observations.map(e=>e===one?
      {...e,payload:field1722(e.payload,y=>y)}:e)
    return {mapping,medic:medic1722({...bundle,observations},y=>y),view:one?.view}
  })
}
