// Ordinary travel terminal protocol, pinned src d0cd99e. Only the three
// approved public ports and single-hop travel for the original observer.
export const ports = {
  eisley:['tatooine','Mos Eisley Starport',3599.89,-4780.45],
  theed:['naboo','Theed Spaceport',-4858.83,4164.07],
  research:['endor','Research Outpost',3201.66,-3499.76],
}
export const itinerary=['eisley','theed','research','theed','eisley']
const baseFare={'naboo/tatooine':500,'endor/naboo':1750}
export function need(test,code='invalid') { if (!test) throw Error(code) }
export function price(start,end) {
  need(Object.hasOwn(ports,start) && Object.hasOwn(ports,end) && start!==end)
  const fare=baseFare[[ports[start][0],ports[end][0]].sort().join('/')]
  need(fare,'unavailable-route')
  return fare+300
}
export function tour() {
  return itinerary.slice(1).map((to,i)=>price(itinerary[i],to))
}

// Uses the pinned module's normal queue serializer. The caller cannot supply
// a command, a destination string, a target, an instant mode or a round trip.
export function ticketParams(start,end) {
  price(start,end)
  return [start,end].map(port=>ports[port].slice(0,2).map(s=>s.replaceAll(' ','_')).join(' ')).join(' ')+' 0 0'
}
export function parseTravel(packet,{Reader,opcode},shape={}) {
  if(!Buffer.isBuffer(packet)||packet.length<6)return
  const op=packet.readUInt32LE(2),modal=op===opcode('EnterTicketPurchaseModeMessage')
  if(!modal && op!==opcode('PlanetTravelPointListResponse'))return
  // Diagnostics never retain names, coordinates, fares or native exception text.
  Object.assign(shape,{kind:modal?'terminal':'list',member_count:packet.readUInt16LE(0),
    byte_length:packet.length,array_counts:[]})
  need(shape.member_count===(modal?4:6),'travel-header')
  const read=fn=>{try{return fn()}catch{throw Error('truncated-travel')}}
  const r=new Reader(packet.subarray(6)),planet=read(()=>r.text())
  const named=s=>s&&!s.includes('\ufffd')
  const end=()=>need(r.pos===r.packet.length,'trailing-travel-data')
  need(named(planet),'invalid-travel-name')
  if(modal) {
    const point=read(()=>r.text()),instant=read(()=>r.byte())
    end()
    need(named(point),'invalid-travel-name')
    need(instant===0,'unexpected-ticket-mode')
    return {type:'terminal',planet,point}
  }
  // Same u32 count and bound as Reader.array, recorded even on rejection.
  function array(fn){
    const n=read(()=>r.take(4).readUInt32LE())
    shape.array_counts.push(n)
    need(n<=1024,'oversize-point-list')
    return Array.from({length:n},fn)
  }
  const names=array(()=>read(()=>r.text()))
  const points=array(()=>{
    const point=read(()=>{
      const xyz=r.take(12)
      return [0,4,8].map(i=>xyz.readFloatLE(i))
    })
    need(point.every(Number.isFinite),'invalid-point-coordinate')
    return point
  })
  const costs=array(()=>read(()=>r.int()))
  const inter=array(()=>read(()=>r.byte()))
  end()
  need([points,costs,inter].every(a=>a.length===names.length),'unequal-point-counts')
  need(names.length,'empty-point-list')
  need(names.every(named),'invalid-travel-name')
  need(inter.every(i=>i===0||i===1),'invalid-point-flag')
  return {type:'list',planet,names,points,costs,inter}
}

export function checkPoint(list,key) {
  const [planet,point,x,z]=ports[key], i=list.names.indexOf(point)
  need(list.planet===planet && i>=0 && list.names.lastIndexOf(point)===i &&
    list.inter[i]===1 && list.costs[i]===150 &&
    Math.hypot(list.points[i][0]-x,list.points[i][2]-z)<1,'wrong-travel-point')
  return list.points[i]
}

export function ticketMatches(rows,from,to) {
  const expected = {
    travel_departure_planet:ports[from][0],travel_departure_point:ports[from][1],
    travel_arrival_planet:ports[to][0],travel_arrival_point:ports[to][1]
  }
  return Object.entries(expected).every(([k,v])=>{
    const values=rows.filter(([field])=>field===k || field==='@obj_attr_n:'+k)
    return values.length===1 && values[0][1].toLowerCase()===v.toLowerCase()
  })
}

export function terminalSession(from,to) {
  const expected=[...new Set([ports[from][0],ports[to][0]])]
  let modal=false, current, invalid=false, paid=false
  const points=new Map()
  return {
    receive(event){
      try {
        if (event.type==='terminal') {
          need(!modal && event.planet===ports[from][0] && event.point===ports[from][1],'unexpected-terminal-mode')
          modal=true
        } else {
          need(event.type==='list' && current && event.planet===current && !points.has(current),'unexpected-point-list')
          for(const key of [from,to]) if(ports[key][0]===current)checkPoint(event,key)
          points.set(current,event)
          current=undefined
        }
      } catch(e) {invalid||=e.message}
    },
    get fault(){return invalid},
    next(){
      need(modal && !current && !invalid && !paid,'no-valid-terminal')
      current=expected.find(p=>!points.has(p))
      return current
    },
    get ready(){return modal && !invalid && !current && !paid && points.size===expected.length},
    get confirmed(){return modal && !invalid},
    has(planet){return !invalid && points.has(planet)},
    purchase(){
      need(this.ready,'unverified-or-spent')
      paid=true
      return ticketParams(from,to)
    },
    arrival(){need(paid && !invalid);return checkPoint(points.get(ports[to][0]),to)}
  }
}
