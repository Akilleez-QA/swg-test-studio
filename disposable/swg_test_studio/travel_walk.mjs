// Distances are in metres. Navigate only supplied, measured, reversible
// floor samples. Portal centres and nominal travel points are not paths.
import {need,ports} from './festival_transit.mjs'
export const vector=v=>Array.isArray(v)&&v.length===3&&v.every(Number.isFinite)
export const distance=(a,b)=>Math.hypot(...a.map((n,i)=>n-b[i]))
export function heading([x,y,z,w]){
  return Math.atan2(2*(x*z+w*y),1-2*(x*x+y*y))
}
export function world(point,building){
  need(vector(point.position)&&Number.isSafeInteger(point.cell)&&point.cell>=0,'pose')
  if(!point.cell)return point.position
  const [x,y,z]=point.position, [u,v,w]=building.position
  const a=heading(building.rotation)
  return [u+x*Math.cos(a)+z*Math.sin(a),v+y,w+z*Math.cos(a)-x*Math.sin(a)]
}

function insideTriangle(p,t) {
  need(t.length===3&&t.every(vector),'no-floor')
  const [[x,y,z],[l,m,n],[a,b,c]]=t
  const d=(n-c)*(x-a)+(a-l)*(z-c)
  need(Math.abs(d)>1e-8,'vertical-floor')
  const u=((n-c)*(p[0]-a)+(a-l)*(p[2]-c))/d
  const v=((c-z)*(p[0]-a)+(x-a)*(p[2]-c))/d
  return Math.min(u,v,1-u-v)>=-1e-5 && Math.abs(p[1]-u*y-v*m-(1-u-v)*b)<.06
}

// A walk across a portal must actually cross the bounded polygon rather
// than a wall on its infinite plane. Portal coordinates are building local.
const sub=(a,b)=>a.map((v,i)=>v-b[i])
const dot=(a,b)=>a.reduce((r,v,i)=>r+v*b[i],0)
const cross=([a,b,c],[x,y,z])=>[b*z-c*y,c*x-a*z,a*y-b*x]
export function portalCross(start,end,vertices) {
  const [p,q,r]=vertices
  need(vertices.length>=3&&vertices.every(vector),'missing-portal')
  const n=cross(sub(q,p),sub(r,p)),direction=sub(end,start)
  const t=dot(n,sub(p,start))/dot(n,direction)
  if(!(t>=0&&t<=1))return false
  const hit=start.map((v,i)=>v+direction[i]*t)
  return vertices.every((a,i)=>{
    const edge=sub(vertices[(i+1)%vertices.length],a)
    return dot(cross(edge,sub(hit,a)),n)>=-1e-6
  })
}

export function validateWalk(track,pose,building,links,port) {
  return validated(track,pose,building,links,port,false)
}

// Called only on the internal B path. Check the smaller unscaled doorway
// polygon. Actual passage is established on the client by a fresh parent
// and independent server pose, never by an "open" guess from the map.
export function observedWalk(samples,pose,building,links,port){
  return validated({samples,portalScale:1},pose,building,links,port,true)
}

function validated(track,pose,building,links,port,observed) {
  const {samples,clear,reverse,doors,portalScale}=track
  need((observed||clear===true&&reverse===true)&&Array.isArray(samples)&&samples.length>1&&
    samples.length<=1800&&(observed||Array.isArray(doors)),'no-verified-track')
  need(samples[0].cell===pose.cell&&distance(samples[0].position,pose.position)<.06,'wrong-start')
  const [,,x,z]=ports[port],commands=[]
  let metres=0
  for(let i=0;i<samples.length;i++){
    const point=samples[i],at=world(point,building)
    need(Math.hypot(at[0]-x,at[2]-z)<150&&(observed||point.passable===true&&
         point.dry===true&&point.clear===true&&insideTriangle(point.position,point.triangle)),'unproved-floor')
    if(!i)continue
    const prev=samples[i-1],from=world(prev,building)
    const delta=distance(at,from),rise=Math.abs(at[1]-from[1])
    if(!(delta>.001&&delta<=.45&&rise<=delta*.55)){
      const error=Error('gap-or-slope')
      if(observed){
        error.edge={index:i,from_cell:prev.cell,to_cell:point.cell,from:from.slice(),to:at.slice(),
          horizontal:Math.hypot(at[0]-from[0],at[2]-from[2]),delta,rise:at[1]-from[1],
          ratio:delta?rise/delta:null,too_short:delta<=.001,too_long:delta>.45,too_steep:rise>delta*.55,
          from_support:prev.support??(i===1?'current-self':'guide'),
          to_support:point.support??'guide',from_surface:prev.surface??null,to_surface:point.surface??null}
      }
      throw error
    }
    metres+=delta
    if(point.cell!==prev.cell){
      const candidates=links.filter(l=>l.from===prev.cell&&l.to===point.cell&&l.passable&&
        (observed||!l.door||doors.includes(l.id))&&links.some(b=>b.id===l.id&&b.from===l.to&&b.to===l.from&&b.passable))
      need(candidates.length===1,'closed-or-unbound-portal')
      // CellProperty.cpp translates the intersection query by 10 cm,
      // never the actor. Use the actual effective SharedObject setting.
      need(Number.isFinite(portalScale)&&portalScale>0&&portalScale<=1.1,'unknown-portal-scale')
      const link=candidates[0],points=link.polygon
      const base=world({cell:1,position:[0,0,0]},building)
      const normal=sub(world({cell:1,position:link.normal},building),base)
      need(dot(sub(at,from),normal)>0,'wrong-portal-direction')
      const mean=[0,1,2].map(i=>points.reduce((s,p)=>s+p[i],0)/points.length)
      const shape=points.map(p=>world({position:p.map((x,i)=>mean[i]+Math.max(1,portalScale)*(x-mean[i])),cell:1},building))
      need(portalCross([from[0],from[1]+.1,from[2]],[at[0],at[1]+.1,at[2]],shape),'missed-portal')
    }
    const localYaw=point.cell?heading(building.rotation):0
    const yaw=Math.atan2(at[0]-from[0],at[2]-from[2])-localYaw
    commands.push({cell:point.cell,position:point.position,yaw,delta})
  }
  need(metres<=220,'track-too-long')
  return commands
}

export async function walk(commands,guard,send,sleep,orientation) {
  // Pace each sample at walking speed. No burst after a stall.
  for (const point of commands) {
    const ms=Math.max(110,Math.ceil(1000*point.delta/1.35))
    await sleep(ms)
    guard()
    await send(point,point.delta*1000/ms)
  }
  await sleep(120)
  guard()
  const end=commands.at(-1)
  await send({...end,yaw:Number.isFinite(orientation)?orientation:end.yaw},0)
}
