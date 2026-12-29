import {createHash} from 'node:crypto'
// Inert operator adapter. Only the signed supervisor supplies observations and I/O.
const anchors=[[44,-3002],[88,-3010],[56,-3024],[70,-3040],[88,-3010]]
const route='ADCBD', counts=[34,26,16,26], stops=[0,35,62,79,106]
const keys='status recipe actor attempt generation nonce request_sha observed_ms scene parent cell index x y z posture local world world_xyz home_xyz ground cleared quiet obstruction visibility action next_xyz'.split(' ').sort().join(',')
const pin=s=>typeof s==='string'&&/^[a-f0-9]{64}$/.test(s)&&!/^0+$/.test(s)
const vector=p=>Array.isArray(p)&&p.length===3&&p.every(Number.isFinite)
const near=(p,q)=>vector(p)&&vector(q)&&Math.hypot(...p.map((v,i)=>v-q[i]))<=.12
class Hold extends Error {}
const need=(x,reason)=>{if(!x)throw new Hold(reason)}
export const source='9e4bf0d8cb22ac2dbcd76a683d5e7ba31caa5fb862f28a6bc94a384acb5f31c7'
export function target(n){
  need(Number.isInteger(n)&&n>=0&&n<=106,'index')
  for(let i=0;i<4;i++){
    const count=counts[i]
    if(n<=count)return anchors[i].map((v,k)=>Math.fround(v+(anchors[i+1][k]-v)*n/count))
    n-=count+1
  }
  return [...anchors[4]]
}

export function survey(task,owner,io){
  const v=structuredClone(task),peer=owner.current().peer
  need(v.id==='Controller-P16-1194'&&v.tester==='W3'&&v.recipe==='dearic1194'&&v.source===source&&
    v.kind==='ordinary'&&v.fresh===true&&v.actors===1&&v.scenes.join(',')==='tatooine,talus'&&
    [v.generation,v.build,v.authorization].every(pin)&&pin(v.request_sha)&&/^[a-f0-9]{32}$/.test(v.nonce)&&vector(v.home)&&
    /^[a-f0-9]{32}$/.test(v.attempt)&&!/^(0+)$/.test(v.attempt)&&peer&&
    typeof v.actor==='string'&&/^[1-9]\d*$/.test(v.actor)&&v.actor===owner.current().actor&&
    Number.isSafeInteger(v.start)&&Number.isSafeInteger(v.end)&&v.end>v.start&&v.end-v.start<=600000,'binding')
  const points=[]
  let held,started=false,home=false,index=0,last,stamp,yaw,used,previous=-1,pose
  function check(epoch,scene){
    const a=owner.current()
    need(io.current(structuredClone(v))===true&&Date.now()>=v.start&&Date.now()<v.end,'authority')
    need(io.quiet(structuredClone(v))===true,'site-overlap')
    need(a.peer===peer&&a.actor===v.actor&&owner.hazard()===null&&a.connected===true&&
      a.epoch===epoch&&a.scene==='terrain/'+scene+'.trn'&&a.parent==='0'&&a.exterior===true&&
      a.ready===true&&a.ordinary===true&&a.combat===false&&a.piloting===false&&a.posture===0,'ordinary')
    return a
  }
  async function run(){
    need(!started,'spent')
    started=true
    let actual
    try{
      for(;index<=107;index++){
        actual=null
        const packet=await io.receive(index)
        need(io.verified(structuredClone(v),index,packet)===true&&typeof packet.raw==='string'&&
          (index===0||packet.used===used),'receipt')
        const row=JSON.parse(packet.raw)
        need(['recipe','actor','attempt','generation','nonce','request_sha'].every(k=>row[k]===v[k])&&
          Number.isSafeInteger(row.observed_ms)&&row.observed_ms>previous&&row.observed_ms>=v.start&&
          row.observed_ms<v.end&&row.observed_ms<=Date.now(),'receipt')
        previous=row.observed_ms
        need(Object.keys(row).sort().join(',')===keys&&row.status==='ready'&&row.index===index&&near(row.home_xyz,v.home)&&
          row.ground===true&&row.obstruction===false&&row.quiet===true&&row.cleared===true&&
          row.visibility===null,'clearance')
        const back=index===107,scene=back?'tatooine':'talus'
        const a=check(back?3:2,scene)
        const p=row.local
        if(vector(p))actual=[...p]
        need(row.scene===scene&&row.parent==='0'&&row.cell==='0'&&row.posture===0&&
          near(p,row.world)&&near(p,row.world_xyz)&&near(row.world,row.world_xyz)&&near(p,[row.x,row.y,row.z]),'pose')
        if(back){
          need(row.action==='done'&&row.next_xyz===null&&near(p,v.home)&&near(a.position,p),'home')
          home=true
          break
        }
        need(!pose||Math.hypot(...p.map((v,i)=>v-pose[i]))<=1.5,'step')
        pose=[...p]
        need(row.ground===true&&p[1]!==0,'ground')
        const [x,z]=target(index)
        need(near(p,[x,p[1],z])&&(index===0?near(a.position,p):near(last,p))&&io.corrected()===false,'detour')
        if(stops.includes(index)){
          const point=route[points.length]
          if(point==='C')need(Math.hypot(p[0]-425,p[2]+3000)<=400,'city')
          points.push({point,xyz:[...p],city:null})
        }
        if(index===106){
          need(row.action==='return'&&row.next_xyz===null,'return')
        }else{
          const q=structuredClone(row.next_xyz),stop=stops.includes(index+1)
          need(vector(q)&&q[1]!==0,'height')
          const [tx,tz]=target(index+1)
          const dx=q[0]-p[0],dz=q[2]-p[2],distance=Math.hypot(dx,dz)
          need(stop?row.action==='stop'&&q.every((v,i)=>v===p[i]):
            row.action==='walk'&&Math.fround(q[0])===tx&&Math.fround(q[2])===tz&&distance>0&&Math.hypot(dx,dz,q[1]-p[1])<=1.5,'target')
          const duration=stop?100:Math.ceil(1000*distance/1.35),start=performance.now()
          await io.delay(duration+2)
          check(2,'talus')
          const t=io.clock()
          need(io.corrected()===false&&performance.now()-start>=duration&&Number.isSafeInteger(t)&&
            t>=0&&t<=0xffffffff&&(stamp===undefined||t-stamp>=duration),'clock')
          stamp=t
          if(!stop)yaw=Math.atan2(dx,dz)
          last=q
          await io.move(t,[...q],yaw,stop?0:1.35)
        }
        check(2,'talus')
        used=['A766',v.request_sha,v.nonce,createHash('sha256').update(packet.raw).digest('hex'),index+1].join('|')
        need(io.corrected()===false&&await io.arm(index+1,used)===true,'arm')
      }
    }catch(e){
      held={index,reason:e instanceof Hold?e.message:'unverified',xyz:actual}
    }
    return {build:v.build,generation:v.generation,points,held:held??null,home,
      pedestrianOnly:points.length===5&&home&&!held,meetingArea:null,foliage:null,placementApproved:false}
  }
  return Object.freeze({run})
}
