import {createHash} from 'node:crypto'
// Inert operator adapter. Only the signed supervisor supplies observations and I/O.
const anchors=[[-1108,1624],[-1060,1624],[-1052,1612]]
const route='ADO', counts=[36,11], stops=[0,37,49]
const keys='status recipe actor attempt generation nonce request_sha observed_ms scene parent cell index x y z posture local world world_xyz home_xyz ground cleared quiet obstruction visibility action next_xyz'.split(' ')
const pin=s=>typeof s==='string'&&/^[a-f0-9]{64}$/.test(s)&&!/^0+$/.test(s)
const vector=p=>Array.isArray(p)&&p.length===3&&p.every(Number.isFinite)
const near=(p,q)=>vector(p)&&vector(q)&&Math.hypot(...p.map((v,i)=>v-q[i]))<=.12
class Hold extends Error {}
const need=(x,reason)=>{if(!x)throw new Hold(reason)}
export const source='9097fd4bbdb00d3707d91a9e751e82c98e31de51952ae23c7af215f034f50fe8'
export function target(n){
  need(Number.isInteger(n)&&n>=0&&n<=49,'index')
  for(let i=0;i<2;i++){
    const count=counts[i]
    if(n<=count)return anchors[i].map((v,k)=>Math.fround(v+(anchors[i+1][k]-v)*n/count))
    n-=count+1
  }
  return [...anchors[2]]
}

export function survey(task,owner,io){
  const v=structuredClone(task),peer=owner.current().peer
  need(v.id==='Controller-P16-1202'&&v.tester==='W8'&&v.recipe==='endor1202'&&v.source===source&&
    v.kind==='ordinary'&&v.fresh===true&&v.actors===1&&v.scenes.join(',')==='tatooine,endor'&&
    [v.generation,v.build,v.authorization].every(pin)&&pin(v.request_sha)&&/^[a-f0-9]{32}$/.test(v.nonce)&&vector(v.home)&&
    /^[a-f0-9]{32}$/.test(v.attempt)&&!/^(0+)$/.test(v.attempt)&&peer&&
    typeof v.actor==='string'&&/^[1-9]\d*$/.test(v.actor)&&v.actor===owner.current().actor&&
    Number.isSafeInteger(v.start)&&Number.isSafeInteger(v.end)&&v.end>v.start&&v.end-v.start<=600000,'binding')
  const points=[]
  let backSight=null,body=null,controller=null,port=null
  function landmark(obj,id){
    if(obj===null)return null
    need(Object.keys(obj).sort().join(',')==='circle,city,exterior,source,xyz'&&
      obj.source===id&&vector(obj.xyz)&&typeof obj.exterior==='boolean'&&
      (obj.city===null||obj.exterior&&obj.city===true)&&
      obj.circle===(Math.hypot(obj.xyz[0]+898,obj.xyz[2]-1587)<=400),'landmark')
    return structuredClone(obj)
  }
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
      for(;index<=50;index++){
        actual=null
        const packet=await io.receive(index)
        need(io.verified(structuredClone(v),index,packet)===true&&typeof packet.raw==='string'&&
          (index===0||packet.used===used),'receipt')
        const row=JSON.parse(packet.raw)
        need(['recipe','actor','attempt','generation','nonce','request_sha'].every(k=>row[k]===v[k])&&
          Number.isSafeInteger(row.observed_ms)&&row.observed_ms>previous&&row.observed_ms>=v.start&&
          row.observed_ms<v.end&&row.observed_ms<=Date.now(),'receipt')
        previous=row.observed_ms
        const fields=index===50?keys:[...keys,'city']
        if(index===37)fields.push('body','back_sight')
        if(index===49)fields.push('controller','port')
        need(Object.keys(row).sort().join(',')===[...fields].sort().join(',')&&row.status==='ready'&&row.index===index&&vector(row.home_xyz)&&row.home_xyz.every((q,i)=>q===v.home[i])&&
          row.ground===true&&row.obstruction===false&&row.quiet===true&&row.cleared===true&&
          row.visibility===null,'clearance')
        const back=index===50,scene=back?'tatooine':'endor'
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
        need([p,row.world,row.world_xyz,a.position].every(v=>vector(v)&&
          v[0]>=-2048&&v[0]<0&&v[2]>=0&&v[2]<2048&&Math.hypot(v[0]+898,v[2]-1587)<=400), 'tile')
        need(!pose||Math.hypot(...p.map((v,i)=>v-pose[i]))<=1.5,'step')
        pose=[...p]
        need(row.ground===true&&p[1]!==0,'ground')
        const [x,z]=target(index)
        need(near(p,[x,p[1],z])&&(index===0?near(a.position,p):near(last,p))&&io.corrected()===false,'detour')
        need(row.city===true||row.city===null,'city')
        if(index===37){
          need(typeof row.back_sight==='boolean'&&Number.isFinite(row.body)&&row.body>=.6,'defense')
          backSight=row.back_sight
          body=row.body
        }
        if(index===49){
          controller=landmark(row.controller,-940748906)
          port=landmark(row.port,6705352)
        }
        if(stops.includes(index)){
          const point=route[points.length]
          points.push({point,xyz:[...p],city:row.city})
        }
        if(index===49){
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
          check(2,'endor')
          const t=io.clock()
          need(io.corrected()===false&&performance.now()-start>=duration&&Number.isSafeInteger(t)&&
            t>=0&&t<=0xffffffff&&(stamp===undefined||t-stamp>=duration),'clock')
          stamp=t
          if(!stop)yaw=Math.atan2(dx,dz)
          else {
            const face=index===36?points[0].xyz:[-977.59,null,1554.06]
            yaw=Math.atan2(face[0]-p[0],face[2]-p[2])
          }
          last=q
          await io.move(t,[...q],yaw,stop?0:1.35)
        }
        check(2,'endor')
        used=['A766',v.request_sha,v.nonce,createHash('sha256').update(packet.raw).digest('hex'),index+1].join('|')
        need(io.corrected()===false&&await io.arm(index+1,used)===true,'arm')
      }
    }catch(e){
      held={index,reason:e instanceof Hold?e.message:'unverified',xyz:actual}
    }
    return {build:v.build,generation:v.generation,points,held:held??null,home,
      backSight,body,controller,port,pedestrianOnly:points.length===3&&home&&!held,room:null,landings:null,foliage:null,placementApproved:false}
  }
  return Object.freeze({run})
}
