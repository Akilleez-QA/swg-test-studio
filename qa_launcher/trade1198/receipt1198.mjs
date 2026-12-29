// Offline reduction only. Host authenticates the entire ordered pair transcript,
// including the actual item on each typed send, and exact server inventory reads.
export const keys=Object.freeze(['bat_pheromone_01_01','spider_pheromone_01_01','trick_device_02_01']
  .map(s=>'item_event_halloween_'+s))
const id=x=>typeof x==='string' && /^[1-9][0-9]{0,18}$/.test(x) && BigInt(x)<2n**63n
const pin=x=>typeof x==='string' && /^[a-f0-9]{32}$/.test(x) && !/^0+$/.test(x)
const exact=(x,y)=>Array.isArray(x)&&x.length===y.length&&y.every((v,i)=>x[i]===v)
function need(ok){if(!ok)throw Error('unverified')}
export function receipt1198(input,{verify,tradeFlow}){
  let stage='binding',transfer=null,duplicate=null
  try {
    const t=structuredClone(input)
    need(verify(t)===true)
    const {attempt,build,a,b,openedAt,expiresAt,now,baseline,issued,events,received,challenge}=t
    need(t.ticket==='SWG-1198' && pin(attempt) && typeof build==='string' && /^[0-9a-f]{12,64}$/.test(build))
    for(const p of [a,b])need(p.fresh===true&&p.ordinary===true&&p.approved===true&&pin(p.session))
    need(a.session!==b.session)
    const ids=issued.a.map(o=>o.id)
    const all=[a.actor,b.actor,a.bag,b.bag,...ids]
    need(all.length===7&&all.every(id)&&new Set(all).size===7)
    let last=openedAt
    function stamp(at){need(Number.isSafeInteger(at)&&at>=last&&at<=now);last=at}
    function snapshot(s){
      stamp(s.at)
      need(s.complete===true&&s.attempt===attempt&&s.sender===a.bag&&s.recipient===b.bag&&
        Array.isArray(s.a)&&Array.isArray(s.b))
    }
    function triplet(rows,bag){
      need(rows.length===3)
      for(const [i,key] of keys.entries()){
        const o=rows[i]
        need(o.key===key&&o.id===ids[i]&&o.parent===bag&&o.arrangement===-1&&o.ready===true&&o.present===true)
        need(i<2?o.charges===1:o.unique===true&&o.temporary===true)
      }
    }
    stage='baseline';snapshot(baseline)
    need(!baseline.a.length&&!baseline.b.length&&[baseline.freeA,baseline.freeB].every(n=>Number.isSafeInteger(n)&&n>=3))
    stage='issuance';snapshot(issued)
    need(issued.normalStatic===true&&!issued.b.length)
    triplet(issued.a,a.bag)
    stage='ledger'
    need(Array.isArray(events)&&events.length===29)
    const offers=[]
    for(const [i,e] of events.entries()){
      stamp(e.at)
      need(e.step===i+1&&e.attempt===attempt)
      if(e.kind==='sent'&&e.action==='offer'){
        need(e.role==='a'&&e.item===ids[offers.length]&&events[i+1]?.kind==='offer'&&
          events[i+1].role==='b'&&events[i+1].item===e.item)
        offers.push(i)
      }
      if(e.kind==='custody')need(exact(e.items,e.role==='a'?ids:[])&&e.held===true)
    }
    need(exact(offers,[7,9,11]))
    // Validate all three views of this single original ledger against stock
    // request/join, both begins, three custody barriers and both completions.
    for(const [j,item] of ids.entries()){
      const view=[]
      for(const [i,e] of events.entries()){
        if(i>=7&&i<=12&&Math.floor((i-7)/2)!==j)continue
        const r={...e,step:view.length+1}
        if(i===offers[j])delete r.item
        if(r.kind==='custody'){need(!Object.hasOwn(r,'item'));delete r.items;r.item=r.role==='a'?item:null}
        view.push(r)
      }
      need(tradeFlow({case:'gift',attempt,openedAt,expiresAt,a:{actor:a.actor,item,approved:true},
        b:{actor:b.actor,item:null,approved:true}},view,now).state==='complete')
    }
    stage='receipt';snapshot(received)
    need(received.a.length===0&&exact(received.departed,ids)&&exact(received.directB,ids))
    triplet(received.b,b.bag)
    transfer=true
    stage='duplicate'
    snapshot(challenge)
    need(challenge.a.length===0&&challenge.targetBag===b.bag&&challenge.key===keys[2]&&
      challenge.heldThroughout===ids[2]&&challenge.normalStatic===true&&challenge.attempts===1&&
      challenge.spaceAvailable===true&&challenge.ordinary===true&&challenge.explicitDuplicateRefusal===true)
    triplet(challenge.b,b.bag)
    duplicate=true;stage='observed'
  }catch{}
  return {stage,transfer,duplicate}
}
