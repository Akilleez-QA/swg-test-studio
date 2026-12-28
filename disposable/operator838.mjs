// Admitted, private supervisor pipe. Only the existing Cache and Burst
// clients choose requests. No protocol action or target comes from stdin.
import {createInterface} from 'node:readline'
import {setTimeout as sleep} from 'node:timers/promises'
import {pathToFileURL} from 'node:url'
import {runtime838} from './runtime838.mjs'
import {solo838} from './solo838.mjs'
import {runCache838,result838} from './run_cache838.mjs'
import {owners838,world838} from './owners838.mjs'
import {wire825} from './fire825.mjs'
import {pair838,pairGuard838} from './pair838.mjs'

const need=v=>{if(!v)throw Error('Ordinary operator stopped')}
const startupIssue=new Set(['actor','state','clock','clock-timeout','startup','disconnected',
  'world','setup','cache-owner','controls','leave'])

async function operate(config,pipe){
  const {task,tasks,events,root,hashes}=config
  const paired=task?.id==='Controller-P09-400'
  let exits=paired?{actor:'notStarted',partner:'notStarted'}:{actor:'notStarted'}
  let runtime,owners,client,solo,result,inside=false,stage='startup',fault
  const halt=()=>{
    fault??=stage
    if(runtime)void runtime.leave()
  }
  const fail=reason=>{
    fault??=startupIssue.has(reason)?reason:stage
    pipe.stop()
  }
  const active=()=>pipe.active()&&!fault&&Date.now()<tasks.actor.expires*1000
  const current=()=>active()&&runtime?.current()===true
  // During the original inside placement the observers continue receiving
  // frames. No later RPC, reservation or cast can use this exception.
  const moving=()=>inside&&active()&&owners?.status().phase==='moving'&&
    !owners.status().issue&&owners.report().attempted===0
  const guard=()=>current()||moving()
  async function request(op,args){
    need(current())
    stage=op
    const first=op==='arm'&&args.phase==='inside'
    if(first)inside=true
    try{
      const value=await pipe.call(op,args)
      if(!paired&&op==='setup'){
        // Setup can complete before or during the one initial scene change.
        // No arrival request may use the first scene's clock replies.
        const until=Date.now()+155000
        while(!solo.arrived(value)){
          need(active()&&Date.now()<until)
          await sleep(20)
        }
        await runtime.placed()
        need(solo.arrived(value))
      }
      if(first){
        // Both new pose frames can trail the authenticated response. Keep
        // the original deadline while waiting for them and for any reload.
        need(Number.isSafeInteger(value?.expires_ms))
        while(moving()&&!owners.status(value).settled){
          need(Date.now()<value.expires_ms)
          await sleep(20)
        }
        need(moving())
        await runtime.settle()
        need(Date.now()<value.expires_ms&&owners.status(value).settled)
      }
      need(current())
      return value
    }finally{if(first)inside=false}
  }
  function bind(fields){
    owners=owners838({...fields,task,tasks,events,guard:pairGuard838(guard)})
    return {state(){},transit(role,e){
      if(!moving()||!['actor','partner'].includes(role))return false
      if(e.type==='object')return e.id===task.profiles[role].characterId&&e.present===false
      return e.phase==='loading'&&e.scene==='terrain/tatooine.trn'&&
        Math.hypot(e.position[0]-2484,e.position[2]-(role==='actor'?4775:4785))<=.25
    },close:owners.close}
  }
  pipe.onStop(halt)
  try{
    need(active())
    if(!paired)solo=solo838({task,tasks,events,guard:current,fail,self:q=>request('self',q)})
    runtime=await runtime838({root,hashes,task,tasks,events,fail,end:seen=>{exits=seen},
      bind:paired?bind:solo.bind,transformWorld:paired?world838:solo.transformWorld,
      transformWire:paired?wire825:solo.transformWire})
    need(active())
    stage='world'
    await runtime.start()
    const setup=await request('setup',{})
    if(paired){
      need(setup===true)
      result=await pair838({owners,call:request,guard})
    }else{
      need(setup?.actor===task.profiles.actor.characterId&&setup.attempt===task.attempt&&
        setup.generation===task.generation&&setup.recipe===tasks.actor.mode)
      client=solo.client()
      result=await runCache838({client,setup,guard:current,call:request})
    }
  }catch{fault??=stage}
  finally{
    pipe.cancel()
    if(runtime)await runtime.leave()
  }
  // The last directed frame may have contradicted an earlier candidate.
  if(client)result=result838(client)
  if(result&&fault)result={...result,measured:false,issue:result.issue??'scope',
    ...(!paired?{response:null}:{})}
  return {event:'ends',exits,result:result??{measured:false,issue:'scope',stage:fault??stage}}
}

// One request in flight, with no next operation accepted as a response.
// There is no default confirmation, replay, second configuration or retry.
function channel(input,write,run){
  let started=false,ended=false,stopped=false,pending,interrupt
  function cancel(){
    const p=pending
    pending=undefined
    p?.reject(Error('Unconfirmed request'))
  }
  function stop(){
    if(stopped||ended)return
    stopped=true
    cancel()
    interrupt?.()
  }
  function call(op,args){
    need(!pending&&!stopped&&!ended)
    return new Promise((resolve,reject)=>{
      pending={resolve,reject}
      try{write({event:'interaction',op,args})}catch{stop()}
    })
  }
  const pipe={active:()=>!stopped&&!ended,onStop:fn=>{interrupt=fn;if(stopped)fn()},call,stop,cancel}
  return new Promise(resolve=>{
    function finish(result){
      if(ended)return
      ended=true
      input.close()
      try{write(result)}finally{resolve(result)}
    }
    function refused(){
      finish({event:'ends',exits:{actor:'notStarted'},result:{measured:false,issue:'scope',stage:'startup'}})
    }
    input.on('close',()=>{if(!started)refused();else stop()})
    input.on('line',line=>{
      if(stopped||ended)return
      try{
        need(line.length<=1048576&&line!=='leave')
        const data=JSON.parse(line)
        if(!started){
          need(Object.keys(data).sort().join(',')==='events,hashes,root,task,tasks')
          started=true
          run(data,pipe).then(finish,stop)
          return
        }
        need(pending&&data?.ok===true&&Object.keys(data).length===2&&Object.hasOwn(data,'value'))
        const p=pending
        pending=undefined
        p.resolve(data.value)
      }catch{if(started)stop();else refused()}
    })
  })
}

if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
  const input=createInterface({input:process.stdin,terminal:false,crlfDelay:Infinity})
  process.stdin.on('error',()=>input.close())
  process.stdout.on('error',()=>input.close())
  const frame=await channel(input,event=>process.stdout.write(JSON.stringify(event)+'\n'),operate)
  process.stdin.destroy()
  process.exitCode=Object.values(frame.exits).every(v=>v==='loggedOut')?0:1
}
