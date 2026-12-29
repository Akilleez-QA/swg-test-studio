// Private preflight only. Studio authenticates one current, fresh, ordinary
// buyer, materialized build provenance, actual loaded winners and observation.
const iff='e7f311b8961edf6bbf7068c3933d0bab6c6e303bdf455a773c83e7851cf18a04'
const tab='38974d6738c73b722cfccd728f19cb2161d223e066a247a9f3c709b70594fb95'
const java='4e6639145b3a961cb7e37230fd6c8117a472aa4ccf1bf8c06e853a9391dcdee4'
const id=x=>typeof x==='string'&&/^[1-9][0-9]{0,18}$/.test(x)&&BigInt(x)>1n&&BigInt(x)<2n**63n
const pin=(x,n=64)=>typeof x==='string'&&x.length===n&&/^[a-f0-9]+$/.test(x)&&!/^0+$/.test(x)
const money=x=>Number.isInteger(x)&&x>=0&&x<=2147483647
export function buyer1656(record,authenticate){
  const {scope:s,buyer:b,inputs:i}=authenticate(record)
  const need=(ok,k)=>{if(!ok)throw Error('buyer1204-'+k)}
  need(s.ticket==='SWG-1204'&&s.fresh===true&&s.ordinary===true&&s.current===true&&
    s.exclusive===true&&pin(s.attempt,32)&&[s.session,s.generation,s.build].every(v=>pin(v)),'binding')
  need(i.tableSource===tab&&i.librarySource===java&&i.loadedTable===iff&&
    pin(i.builtClass)&&i.loadedClass===i.builtClass,'shop-inputs')
  need([s.opened_ms,b.observed_ms,s.now_ms,s.expires_ms].every(Number.isSafeInteger)&&
    0<s.opened_ms&&s.opened_ms<=b.observed_ms&&b.observed_ms<=s.now_ms&&s.now_ms<s.expires_ms,'window')
  const ids=[b.actor,b.bag,b.vendor,b.cell,b.building]
  need(ids.every(id)&&new Set(ids).size===ids.length&&s.actor===b.actor&&b.scene==='tatooine'&&
    Number.isFinite(b.range)&&b.range>=0&&b.range<=10,'contact')
  need(b.active===true&&['2011','all'].includes(b.year),'festival')
  need(typeof b.staleKey==='string'&&/^st_[a-z0-9_]+$/.test(b.staleKey)&&b.staleKey===s.staleKey&&
    money(b.staleCost)&&b.staleCost>0,'held-selection')
  need([b.cash,b.bank,b.total].every(money)&&b.total===b.cash+b.bank&&b.funds===true&&
    b.total>=950+b.staleCost,'funds')
  need(Number.isSafeInteger(b.room)&&b.room>=2,'capacity')
  const {actor,attempt,session,generation,build,ordinary}=s
  return {binding:{actor,attempt,session,generation,build,ordinary,bag:b.bag,vendor:b.vendor,dataSha:i.loadedTable},
    buyer:structuredClone(b)}
}
