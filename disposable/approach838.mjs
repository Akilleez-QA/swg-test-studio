// One existing ordinary W7 peer. The host admits the signed legs838.setup
// projection, corroborates its landing and feeds observer and action before
// receive(). Neither the requested point nor a local prediction is a self read.
import {createHash} from 'node:crypto'
const scene='terrain/tatooine.trn', used=new WeakSet()
const session=['actor','recipe','attempt','generation','nonce','request_sha']
const vector=v=>Array.isArray(v)&&v.length===3&&v.every(Number.isFinite)
const length=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1],a[2]-b[2])
const near=(a,b)=>vector(a)&&vector(b)&&length(a,b)<=.12
const pin=v=>typeof v==='string'&&/^[0-9a-f]{64}$/.test(v)&&!/^0+$/.test(v)
const delay=ms=>new Promise(resolve=>setTimeout(resolve,ms))
class Block extends Error {}
function need(ok,why){if(!ok)throw new Block(why)}

// cache.inc c838Approach splits the samples by *horizontal* run. Never
// interpolate Y. The supplied arrival_count includes the 16 m waypoint.
function path(p,actor,route){
  need(['Imperial','Rebel'].includes(route)&&p?.actor===actor&&
    p.recipe==='cache68'+route.toLowerCase()&&p.kind==='entry'&&p.previous===null&&
    p.scene==='tatooine'&&p.parent==='0'&&p.clear===true&&p.floor===true&&
    p.posture===0&&near(p.world,p.local)&&pin(p.receipt)&&Number.isSafeInteger(p.observed_ms),'setup')
  const n=p.arrival_count, points=p.approach, imp=route==='Imperial'
  const z=imp?-6940:-6930, x=imp?-288:-276
  need(Array.isArray(points)&&Number.isInteger(n)&&n>=1&&n<=32&&
    points.length>n&&points.length-n<=32&&points.every(vector)&&
    Math.hypot(p.world[0]+282,p.world[2]-z)<=.251&&
    Math.hypot(points[n-1][0]-x,points[n-1][2]-z)<=.001&&
    Math.hypot(points.at(-1)[0]+301.11,points.at(-1)[2]+6940.35)<=8.001,'route')
  let prev=p.world
  for(const q of points){
    const run=Math.hypot(q[0]-prev[0],q[2]-prev[2])
    need(run>0&&run<=1.501&&q[1]!==0&&Math.abs(q[1]-prev[1])<=run+.001,'ground')
    prev=q
  }
  return points.map(q=>Object.freeze([...q]))
}

// guard() is synchronous, including assignment, deadline, same actor,
// uninterrupted session, no obstruction, competing input or blocking prompt.
// self() obtains only the response keyed to the just-sent frame. Request
// contains no proposed position. Host authenticates the read and receipt.
export function approach838({actor,route,setup,entry=setup,peer,messages,observer,action,
  self,guard,sleep=delay}){
  need(typeof actor==='string'&&/^[1-9]\d{0,18}$/.test(actor)&&BigInt(actor)<2n**63n&&
    peer?.actor===actor&&[peer.nextCommand,peer.send,messages?.movement,observer?.current,
      observer?.hazard,action?.read,action?.advance,self,guard,sleep].every(f=>typeof f==='function'),'binding')
  const points=path(setup,actor,route), split=setup.arrival_count
  const bound=Object.fromEntries(session.map(k=>[k,setup[k]]))
  need([bound.request_sha,bound.generation].every(pin)&&bound.attempt!==bound.nonce&&
    [bound.attempt,bound.nonce].every(s=>typeof s==='string'&&/^[0-9a-f]{32}$/.test(s)),'setup')
  const prefix=['A766',bound.request_sha,bound.nonce,setup.receipt].join('|')
  let measured=[...setup.world],target=measured,observed=setup.observed_ms
  let identity,issue=null,started=false,complete=false,arrival=false
  let steps=0,reads=0,sent=0,sequence=0,lastStamp
  const report=()=>({issue,steps,reads,sent,arrival,complete})
  function fail(err){
    issue??=err instanceof Block?err.message:'unverified'
    return report()
  }
  function stop(){return complete?report():fail(new Block('interrupted'))}
  function check(){
    need(!issue&&guard()===true&&peer.actor===actor,'control')
    const c=observer.current()
    need(c?.peer&&c.peer===identity&&c.actor===actor&&c.connected===true&&
      c.scene===scene&&c.epoch===1,'peer')
    need(c.ordinary===true&&c.combat===false&&c.piloting===false&&c.posture===0&&
      c.ready===true&&c.exterior===true&&c.parent==='0'&&!observer.hazard(),'unsafe')
    const log=action.read()
    need(log.route===route&&!log.issue&&['entry','arrival','draci'].includes(log.stage),'journal')
    return log
  }
  function receive(e){
    if(!started||issue||complete)return
    try{
      need(!['scene','logout'].includes(e?.type),'peer')
      if(e?.id===actor){
        need(e.type!=='object'&&e.type!=='transform'&&
          (e.type!=='parent'||e.parent==='0'),'correction')
        // Outdoor UpdateTransformMessage quantizes each axis to quarters.
        // It can contradict the step but cannot validate it.
        if(e.type==='motion')need(e.parent==='0'&&vector(e.position)&&
          e.position.every((x,i)=>Math.abs(x-target[i])<=.251),'correction')
      }
      check()
    }catch(e){fail(e)}
  }
  const now=()=>({actor,ordinary:true,combat:false,posture:0,scene:'tatooine',
    world:[...measured],parent:'0',steps})
  function facts(){
    need(complete&&!issue,'unfinished')
    check()
    return now()
  }
  async function waitJournal(first){
    const before=first?'entry':'arrival',after=first?'arrival':'draci'
    for(let i=0;i<100;i++){
      need(check().stage===before,'order')
      const value=now()
      if(first)value.positioning=entry
      const log=action.advance(value,()=>false)
      need(!log.issue,'journal')
      if(log.stage===after){
        const j=log.journal
        need(j.length===(first?1:2)&&j[0]?.present===true&&j[0].active_mask===2&&
          j[0].done_mask===1&&(first||j[1]?.present===true&&j[1].active_mask===4&&
          j[1].done_mask===3&&j[1].revision>j[0].revision),'journal')
        return
      }
      need(log.stage===before,'order')
      await sleep(100)
    }
    throw new Block(first?'task-1':'task-2')
  }
  async function frame(point,yaw,speed){
    check()
    const stamp=peer.stamp
    need(Number.isInteger(stamp)&&stamp>=0&&stamp<=0xffffffff&&
      (lastStamp===undefined||((stamp-lastStamp)>>>0)>0&&((stamp-lastStamp)>>>0)<0x80000000),'clock')
    const n=peer.nextCommand()
    need(Number.isInteger(n)&&n>sequence&&n<=0xffffffff,'sequence')
    sequence=n;lastStamp=stamp;target=point
    const packet=messages.movement(actor,n,stamp,{position:point,parent:'0',yaw},speed)
    check()
    const queued=peer.send(packet)
    need(queued===undefined||queued===true,'send')
    sent++
    check()
    // Let the ordinary packet travel before requesting the sole read.
    await sleep(175)
    check()
    const r=await self({index:sent,sequence:n})
    check()
    const sha=createHash('sha256').update(prefix+'|'+sent,'ascii').digest('hex')
    need(r?.status==='ready'&&session.every(k=>r[k]===bound[k])&&r.index===sent&&
      r.read_sha===sha&&r.scene==='tatooine'&&Number.isSafeInteger(r.observed_ms)&&
      r.observed_ms>observed&&Number.isFinite(r.yaw),'feedback')
    need(r.parent==='0'&&r.posture===0&&
      near(r.world,r.local)&&near(r.world,point),'blocked')
    observed=r.observed_ms;measured=[...r.world];reads++
    if(speed>0)steps++
  }
  async function run(){
    need(!started&&!issue,'spent')
    started=true
    try{
      const c=observer.current()
      identity=c?.peer
      need(identity&&typeof identity==='object'&&!used.has(identity),'spent')
      used.add(identity)
      check()
      need(near(c.position,measured),'origin')
      await waitJournal(true)
      for(let i=0;i<points.length;i++){
        const q=points[i],delta=length(measured,q)
        const yaw=Math.atan2(q[0]-measured[0],q[2]-measured[2])
        // travel_walk.walk timing, real sample geometry only, no catch-up.
        const ms=Math.max(110,Math.ceil(1000*delta/1.35))
        await sleep(ms)
        await frame(q,yaw,delta*1000/ms)
        if(i+1===split||i+1===points.length){
          await sleep(120)
          await frame(measured,yaw,0)
          if(i+1===split){
            await waitJournal(false)
            arrival=true
          }
        }
      }
      need(check().stage==='draci'&&arrival,'journal')
      complete=true
      return report()
    }catch(e){return fail(e)}
  }
  return Object.freeze({receive,run,report,facts,stop})
}
