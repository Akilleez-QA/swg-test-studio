// One authenticated bundle. Keep the original vendor receipt independent of Add.
import {add1691} from './add1691.mjs'
import {purchase1694} from './purchase1694.mjs'
export function bridge1695(record,authenticate){
  const out={purchase:null,addition:null,issue:null}
  let stage='authentication'
  try{
    const {vendor,before,add,confirm,yes,settled}=authenticate(record)
    stage='purchase'
    const purchase=out.purchase=purchase1694(vendor,x=>x)
    if(purchase.issue){
      out.issue=purchase.issue
      return out
    }
    stage='addition'
    // Already verified by purchase1694. Reuse its actual distribution ordinal,
    // both bag cuts and the original destination, including verified autostack.
    const {distribution,lane}=vendor
    out.addition=add1691({pickup:{distribution,lane},prior:lane.before,before,add,confirm,yes,settled},{
      authenticate:x=>x,hunt1691:()=>purchase
    })
    out.issue=out.addition.issue
  }catch{out.issue={stage,field:'input',expected:'authenticated '+stage,actual:null}}
  return out
}
