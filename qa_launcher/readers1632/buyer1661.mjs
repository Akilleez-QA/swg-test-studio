// Offline only. Keep the original Theater guard and replace only the event,
// price and capacity policy. Neither source is an installed class.
import {createHash} from 'node:crypto'
const master='7f1cf44544a0029c76f3bf850055c5e9547e55273d17b5e01c88972763b05610'
const versions=new Map([
  ['fef4360140d7b795a36a883f29620fb532129824f8953bff56dce8082d411388',
    'b4d02375775bd138b69a6d87adfd8c45da4b0f28d4d2f8bff5904d39b6c30ac9'],
  ['38974d6738c73b722cfccd728f19cb2161d223e066a247a9f3c709b70594fb95',
    '4e6639145b3a961cb7e37230fd6c8117a472aa4ccf1bf8c06e853a9391dcdee4']
])
const need=(ok,k)=>{if(!ok)throw Error('buyer801-'+k)}
export function compose1661(fragment){
  need(createHash('sha256').update(fragment).digest('hex')===
    'b5edafd37d434403a73b4319a1623927dd591ee2e6fa2cbdcf41501061ff1fb3','theater-source')
  const src=fragment.toString()
  return src.slice(0,src.indexOf('        String year='))
    .replace('buyer1204(obj_id s,String staleKey)','buyer801(obj_id s)')+
    '        String year=holiday.getEmpireDayYear();\n'+
    '        boolean active=holiday.isEmpireDayYear(2011);\n'+
    '        jedi501Require(active && "2011".equals(year),"shop-empire-day");\n'+
    src.slice(src.indexOf('        obj_id bag='))
      .replace('950+staleCost','4620')
      .replace('data.put("staleCost",staleCost);data.put("staleKey",staleKey);','')
}
const id=x=>typeof x==='string'&&/^[1-9][0-9]{0,18}$/.test(x)&&BigInt(x)>1n&&BigInt(x)<2n**63n
const pin=(x,n=64)=>typeof x==='string'&&x.length===n&&/^[a-f0-9]+$/.test(x)&&!/^0+$/.test(x)
const money=x=>Number.isInteger(x)&&x>=0&&x<=2147483647
export function buyer1661(record,authenticate){
  const {scope:s,buyer:b,inputs:i}=authenticate(record)
  need(s.ticket==='SWG-801'&&s.fresh===true&&s.ordinary===true&&s.current===true&&
    s.exclusive===true&&pin(s.attempt,32)&&[s.session,s.generation,s.build].every(v=>pin(v)),'binding')
  need(i.generation===s.generation&&i.build===s.build&&i.masterSource===master&&
    versions.has(i.tableSource)&&versions.get(i.tableSource)===i.librarySource,'shop-sources')
  for(const part of ['Master','Table','Class'])
    need(pin(i['built'+part])&&i['loaded'+part]===i['built'+part],'effective-'+part)
  need(new Set([i.loadedMaster,i.loadedTable,i.loadedClass]).size===3,'aliased-inputs')
  need([s.opened_ms,b.observed_ms,s.now_ms,s.expires_ms].every(Number.isSafeInteger)&&
    0<s.opened_ms&&s.opened_ms<=b.observed_ms&&b.observed_ms<=s.now_ms&&s.now_ms<s.expires_ms,'window')
  const ids=[b.actor,b.bag,b.vendor,b.cell,b.building]
  need(ids.every(id)&&new Set(ids).size===ids.length&&s.actor===b.actor&&b.scene==='tatooine'&&
    Number.isFinite(b.range)&&b.range>=0&&b.range<=10,'contact')
  need(b.active===true&&b.year==='2011','empire-day')
  need([b.cash,b.bank,b.total].every(money)&&b.total===b.cash+b.bank&&b.funds===true&&
    b.total>=4620,'funds')
  need(Number.isSafeInteger(b.room)&&b.room>=10,'capacity')
  const {actor,attempt,session,generation,build,ordinary}=s
  return {binding:{actor,attempt,session,generation,build,ordinary,bag:b.bag,vendor:b.vendor,dataSha:i.loadedTable},
    buyer:structuredClone(b)}
}
