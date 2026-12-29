// Passive only. Studio authenticates one complete, ordered connection slice,
// including every list request/response, and the original delivered fish.
// No request id exists on this wire. Never pair across an unresolved request.
import {isDeepStrictEqual as same} from 'node:util'

const types = 'blackfish blowfish bluefish faa laa ray striped'.split(' ')
const planets = 'corellia dantooine dathomir endor lok naboo rori talus tatooine yavin4'.split(' ')
const id = s => typeof s === 'string' && /^[1-9][0-9]{0,18}$/.test(s) && BigInt(s)<2n**63n
const positive = x => Number.isSafeInteger(x) && x>0
function check(ok, phase) {
  if (!ok) throw new Error('310-first-'+phase)
}

function parse(packet, request, cluster, keys) {
  let pos=0
  function take(n) {
    check(Buffer.isBuffer(packet) && pos+n<=packet.length,'truncated')
    pos+=n
    return packet.subarray(pos-n,pos)
  }
  const u16=()=>take(2).readUInt16LE()
  const u32=()=>take(4).readUInt32LE()
  const i32=()=>take(4).readInt32LE()
  function narrow() {
    let n=u16()
    if (n===65535) { n=u32(); check(n>=65535,'length') }
    return take(n).toString('latin1')
  }
  check(u16()===2 && u32()===(request?0x4f686fd9:0x56527bf9),'message')
  const version=narrow()
  if (!(request && version==='')) {
    const prefix=cluster+'.'
    const update=version.slice(prefix.length)
    check(version.length<=126 && version.startsWith(prefix) &&
      /^(0|[1-9][0-9]{0,9})$/.test(update) && Number(update)<=2147483647,'cluster-version')
  }
  const claims=[null,null]
  if (!request) {
    const count=i32()
    check(count>=0 && count<=Math.floor((packet.length-pos)/18),'count')
    let last
    const seen=new Set()
    for (let i=0;i<count;i++) {
      const seconds=i32(), key=narrow()
      check(key.length && !key.includes('\0') && !seen.has(key),'duplicate-or-empty')
      check(!last || last.seconds<seconds || (last.seconds===seconds && last.key<key),'set-order')
      seen.add(key)
      last={seconds,key}
      const claimant=take(8).readBigInt64LE()
      const raw=take(u32()*2)
      const slot=keys.indexOf(key)
      if (slot<0) continue
      const name=raw.toString('utf16le')
      check(seconds>0 && claimant>0n && name.length && !name.includes('\0') &&
        !/[\uD800-\uDFFF]/u.test(name),'claim')
      claims[slot]={seconds,claimant:String(claimant),name}
    }
  }
  check(packet.length===pos,'trailing')
  return {version,claims}
}

// retainPrivate receives the two scoped tuples, versions and original timing.
// Public output contains no ids, names, times, cluster, scope or version.
export function galaxy310(scope, {verified,retainPrivate}) {
  const s=structuredClone(scope)
  check(id(s.actor) && id(s.fish) && s.actor!==s.fish && positive(s.actorLife) &&
    positive(s.fishLife) && types.includes(s.species) && planets.includes(s.planet) &&
    ['attempt','generation','request','connection','cluster','cast'].every(k=>
      typeof s[k]==='string' && s[k].length>0 && !s[k].includes('\0')),'scope')
  const w=verified()
  check(w?.complete===true && w.noOutstanding===true && w.sameLifetime===true &&
    same(w.scope,s) && Array.isArray(w.rows),'coverage')
  const keys=['fish_record_type_'+s.species,'fish_record_planet_'+s.planet]
  const privateRows={before:{},after:{}}
  let side='before', pending=null, order=0, time=0, version=w.initialVersion
  check(typeof version==='string','initial-version')
  for (const r of w.rows) {
    check(positive(r?.order) && r.order>order && positive(r.ms) && r.ms>=time,'chronology')
    order=r.order
    time=r.ms
    if (r.kind==='catch') {
      check(side==='before' && same(r.scope,s),'catch')
      privateRows.catch={order,time}
      side='after'
      continue
    }
    const row=privateRows[side]
    if (r.kind==='request') {
      check(!pending && !row.request,'ambiguous-request')
      const req=parse(r.packet,true,s.cluster,keys)
      check(req.version===version,'cached-version')
      row.request={version,order,time}
      pending=side
    } else {
      check(r.kind==='response' && pending===side,'unmatched-response')
      const response=parse(r.packet,false,s.cluster,keys)
      check(response.version!==version,'unchanged-response')
      version=response.version
      row.response={...response,order,time}
      pending=null
    }
  }
  check(side==='after','missing-catch')
  const {before,after}=privateRows
  const status=x=>x.response?'observed':x.request?'no-response':'no-request'
  function compare(i) {
    if (!before.response || !after.response) return 'unknown'
    const a=before.response.claims[i], b=after.response.claims[i]
    if (!a) return b?'newly-listed':'absent-both'
    if (!b) return 'no-longer-listed'
    if (a.claimant!==b.claimant || a.seconds!==b.seconds) return 'claim-changed'
    return a.name===b.name?'preserved':'name-changed'
  }
  const summary={before:status(before),after:status(after),type:compare(0),planet:compare(1)}
  check(retainPrivate({scope:s,keys,...privateRows})===true,'retention')
  return summary
}
