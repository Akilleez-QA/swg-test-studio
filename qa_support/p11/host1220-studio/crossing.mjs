// No transport. Supply the scoped host's existing measured exterior movement and self-read callbacks.
import {observer248} from '../gcw1219-studio/contribution248.mjs'
import {distance,walk} from '../walk.mjs'
import {isDeepStrictEqual as same} from 'node:util'
const need=(ok,reason)=>{if(!ok)throw Error(reason)}
const xyz=a=>Array.isArray(a)&&a.length===3&&[0,1,2].every(i=>Number.isFinite(a[i]))
export function crossing({binding,guard,readSelf,move,sleep}){
  const b=structuredClone(binding),pad=observer248(b)
  need(b.recipe==='gcw247pad248'&&b.scene==='tatooine'&&[1,-1].includes(b.sign)&&
    b.path?.length===15&&Array.isArray(b.path),'site')
  const [a,z]=b.hqs.map(h=>h.position),dx=z[0]-a[0],dz=z[2]-a[2],len=Math.hypot(dx,dz)
  const mid=Math.sqrt(1500**2-len**2/4)
  need(len>0&&mid>10,'span')
  for(let i=0;i<=14;i++){
    const p=b.path[i],offset=b.sign*(mid+10-20*i/14)
    need(xyz(p)&&Math.abs(p[0]-Math.fround((a[0]+z[0])*.5-dz/len*offset))<.002&&
      Math.abs(p[2]-Math.fround((a[2]+z[2])*.5+dx/len*offset))<.002&&
      (!i||Math.abs(p[1]-b.path[i-1][1])<=1.43),'pinned-path')
  }
  need(b.hqs.every(h=>distance(h.position,b.path[0])>1500&&distance(h.position,b.path[14])<1500),'side')
  let phase='outside',start,finish,last=-1,scoreCut
  function current(){
    need(phase!=='held'&&guard()===true,'scope')
  }
  function frame(x){
    current()
    need(same(b,x.binding)&&x.current===true&&x.ground===true&&x.ordinary===true&&x.parent==='0'&&
      x.siteVerified===true&&x.roleVerified===true&&x.eligible===true&&x.faction==='imperial'&&x.region===b.region&&x.otherEligible===0&&
      x.onlyPair===true&&x.loaded===true&&xyz(x.position)&&Number.isSafeInteger(x.awardCursor)&&
      (!start||start.awardCursor===x.awardCursor),'actor-ground-or-award')
  }
  function selected(x){
    try{
      frame(x)
      need(phase==='outside'&&distance(b.path[0],x.position)<.12||(phase==='arrived'&&distance(finish,x.position)<.12),'selection-order')
      pad.selected({...x,ordinaryCrossing:phase==='arrived'})
      phase=phase==='outside'?'first':'second'
    }catch(e){phase='held';throw e}
  }
  function receive(x,e){
    try{
      current()
      const inside=phase==='second'
      if(!pad.receive({...x,ordinaryCrossing:inside},e))return false
      frame(x)
      need(inside||phase==='first','page-order')
      if(!inside)start=structuredClone(x)
      else scoreCut=x.awardCursor
      phase=inside?'complete':'read'
      return true
    }catch(err){phase='held';throw err}
  }
  async function check(q,stopped=false){
    const self=await readSelf()
    frame(self)
    need((!stopped||self.speed===0)&&self.serverObserved===true&&self.previousClosed===true&&self.upright===true&&
      self.onFoot===true&&self.clear===true&&Number.isSafeInteger(self.serial)&&self.serial>last&&
      distance(q,self.position)<.12,'measured-readback')
    last=self.serial
    return self.position.slice()
  }
  async function cross(samples){
    try{
      current()
      need(phase==='read'&&Array.isArray(samples)&&samples.length>=2&&samples.length<=1800,'single-crossing')
      phase='walking'
      const route=structuredClone(samples),commands=[]
      let metres=0,anchor=0
      for(const [i,s] of route.entries()){
        need(xyz(s.position)&&s.parent==='0'&&s.passable===true&&s.clear===true&&s.dry===true&&
          s.measured===true&&s.region===b.region,'surface')
        if(anchor<15&&same(s.position,b.path[anchor]))anchor++
        else{
          need(anchor>0&&anchor<15,'path')
          const xy=p=>Math.hypot(s.position[0]-p[0],s.position[2]-p[2])
          need(xy(b.path[anchor-1])+xy(b.path[anchor])<20/14+.002,'detour')
        }
        if(!i){need(distance(start.position,s.position)<.06,'start');continue}
        const a=route[i-1].position,z=s.position,delta=distance(a,z)
        metres+=delta
        need(s.edgeClear===true&&delta>.001&&delta<=.45&&Math.abs(z[1]-a[1])<=delta*.55&&metres<=220,'edge')
        commands.push({cell:0,position:z,yaw:Math.atan2(z[0]-a[0],z[2]-a[2]),delta})
      }
      const end=route.at(-1).position
      need(anchor===15&&b.hqs.every(h=>distance(h.position,end)<1500),'endpoint')
      await check(route[0].position,true)
      await walk(commands,current,async(q,speed)=>{
        need(await move(structuredClone(q),speed)===true,'movement')
        current()
        const actual=await check(q.position,!speed)
        if(!speed)finish=actual
      },sleep)
      need(b.hqs.every(h=>distance(h.position,finish)<1500),'unconfirmed-arrival')
      phase='arrived'
    }catch(e){phase='held';throw e}
  }
  function display(){need(phase==='complete','incomplete');return pad.result()}
  function scoreInput({binding,mode,outside,inside}){
    display()
    need(same(binding,b)&&['stock','qa'].includes(mode)&&outside.last<=scoreCut&&inside.first>scoreCut&&
      [outside.last,inside.first].every(Number.isSafeInteger),'score-interval')
    return structuredClone({build:b.build,recipient:b.actor,side:'imperial',region:b.region,mode,outside,inside})
  }
  return Object.freeze({selected,receive,cross,display,scoreInput})
}
