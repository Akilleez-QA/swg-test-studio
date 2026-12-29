import {decode248} from '../gcw1219-studio/contribution248.mjs'
import {founders} from '../host1220-studio/guild.mjs'
import {bindMeasured247} from '../host1220-studio/duty.mjs'
import {isDeepStrictEqual as same} from 'node:util'
const need=(v,t='scope')=>{if(!v)throw Error(t)}
const cases={guild292:['Controller-P11-292','W2'],gcw247pad248:['Controller-P11-247','W7']}
export function starter1221(t){
  need(Object.hasOwn(cases,t.recipe)&&same([t.id,t.tester],cases[t.recipe])&&
    same(Object.keys(t).sort(),['expires','id','profession','recipe','role','tester'])&&
    Number.isSafeInteger(t.expires)&&t.profession===null&&
    (t.role==='actor'||t.role==='partner'&&t.recipe==='guild292'))
  return [null,'combat_marksman','class_commando_phase1_novice']
}
export function guild1221(host,{pair292,extend292,Reader}){
  const {task,view,roomSelf,opcode}=host
  need(same([task.id,task.tester],cases.guild292)&&task.recipe==='guild292'&&host.guard()===true)
  return founders({...host,pair292:extend292(pair292,{view,roomSelf,Reader,opcode})})
}

export function gcw1222(host,award247){
  const b=structuredClone(host.binding),a=host.approval
  need(a.recipe===b.recipe&&same([a.id,a.tester],cases.gcw247pad248)&&
    ['generation','attempt','build','authorization_sha','scene'].every(k=>b[k]===a[k])&&host.guard()===true)
  let from=b.path[0],feedback=false,leg=0,moving=false,goal=false,stopped=false,cut
  let held=false,route,stage=0,last=-1,first=false,second=false,displayed=false
  const guard=()=>!held&&host.guard()===true
  const stop=fn=>{try{need(guard());return fn()}catch(e){held=true;throw e}}
  const score=award247(b)
  function mark(x,m='frame'){
    need(same(x.binding,b)&&Number.isSafeInteger(x.cursor)&&x.cursor>last,'frame')
    last=x.cursor
    return {...x,awardCursor:score.sample(host.snapshot(x),m)}
  }
  const duty=bindMeasured247({...host,guard,
    messages:{movement(actor,n,stamp,q,speed){
      need((!goal||(leg===14&&speed===0))&&!stopped&&actor===b.actor&&guard(),'order')
      const x=host.beforeMovement()
      mark(x)
      need(host.targetAbsent(x)===true&&guard(),'motion-window')
      if(speed===0){
        need(leg===14&&goal&&moving&&same(q.position,b.path[14]),'stop')
        stopped=true
      }else{
        if(!moving){
          need(leg<14&&host.advance(leg+1,x)===true,'advance')
          leg++;moving=true
        }
        goal=same(q.position,b.path[leg])
      }
      need(!feedback&&host.siteFrame(leg,from.slice(),q.position.slice(),stopped)===true,'site-frame')
      feedback=true
      return host.messages.movement(actor,n,stamp,q,speed)
    }},
    readSelf:async()=>{
      const x=mark(await host.readSelf())
      need(host.targetAbsent(x)===true,'target-drift')
      if(feedback){
        need(host.feedback(leg,stopped,x)===true&&x.serverObserved===true,'site-feedback')
        from=x.position.slice()
        feedback=false
      }
      if(goal&&(leg<14||stopped)){
        need(x.serverObserved===true&&host.observed(leg,x)===true,'observed')
        moving=goal=false
      }
      return x
    }})
  function observe(evidence,frame){return stop(()=>{
    const kind=['combatant','pvp','declared','landing'][stage]
    need(kind&&same(frame.binding,b)&&frame.current===true&&frame.ordinary===true&&
         Number.isSafeInteger(frame.cursor)&&frame.cursor>last,'boundary')
    const row=host.verifyPhase(kind,evidence,frame)
    need(row.actor===b.actor&&row.attempt===b.attempt&&row.generation===b.generation&&row.pad===b.pad&&
        row.inventory===b.inventory&&row.phase===kind&&row.recipe===b.recipe,'phase')
    last=frame.cursor
    route=duty.observe({...row,type:kind,current:frame.current,ordinary:frame.ordinary,binding:b,cursor:last})
    if(kind==='landing')need(host.originalLandingWitness(frame)===true,'landing')
    stage++
  })}
  function beforeOutside(x){return stop(()=>{
    need(route&&!first&&!cut&&host.targetAbsent(x)===true&&host.outsideSettled(x)===true,'outside')
    cut=mark(x,'outside-select').awardCursor
    need(cut>0&&host.padBoundary(false,cut,x)===true,'outside-cut')
  })}
  function selected(x){return stop(()=>{
    need(route&&!second&&host.targetAbsent(x)===true,'pad-window')
    need(cut>0&&(!first||stopped),'boundary')
    route.selected(mark(x))
    if(first)second=true
    first=true
  })}
  function receive(x,e){return stop(()=>{
    const inside=second&&!displayed&&e.type==='page'&&e.template==='Script.tablePage'
    if(inside)decode248(e,b.header)
    if(first&&!displayed)need(host.targetAbsent(x)===true,'target-drift')
    const observed=mark(x,inside?'inside-page':'frame')
    const accepted=route.receive(observed,e)
    if(second&&!displayed)need(accepted===inside,'page-match')
    if(inside){
      const result=route.display()
      need(result.unchanged&&observed.awardCursor===cut&&host.padBoundary(true,cut,x)===true,'inside-cut')
      displayed=true
    }
    return accepted
  })}
  async function cross(samples){
    try{need(guard()&&first&&!second);await route.cross(samples);need(guard())}
    catch(e){held=true;throw e}
  }
  function result(x){return stop(()=>{
    need(displayed,'display')
    need(host.insideSettled(x)===true,'inside')
    mark(x,'end')
    const stream=score.stream()
    return {display:route.display(),score:stream.inside?route.scoreInput(stream):null,
      outside:stream.outside,inside:stream.inside}
  })}
  return Object.freeze({observe,beforeOutside,selected,receive,cross,result,display:()=>route?.display()})
}
