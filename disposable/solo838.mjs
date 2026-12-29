import {install1596} from '../swg_test_studio/sync1596.mjs'
// Bind only one preselected Cache role. runtime838 owns endpoint checks,
// admission, clocks and stock leave. No action runs on a state callback.
import {pending766,world766} from './fresh_input.mjs'
import {observe541} from './quest_world541.mjs'
import {loginPages} from './login423.mjs'
import {cacheClient838} from './cache_client838.mjs'
import {extend825} from './transport825.mjs'

const scene='terrain/tatooine.trn'
const need=ok=>{if(!ok)throw Error('Unverified Cache owner')}
function inject(source,marker,before,after=''){
  need(source.split(marker).length===2)
  return source.replace(marker,()=>before+marker+after)
}
function transformWorld(source){
  source=world766(install1596(source))
  source=inject(source,'this.#timer = setInterval(() => {',`
    globalThis.studioSolo838.bind(this,this.#peer,{
      getStamp:()=>this.#peer.stamp,
      next:()=>++this.#sequence,
      send:p=>{
        if(this.#closed||this.#phase!=='ready')throw Error('Not ready')
        this.#peer.send(p)
      }
    });
  `)
  return inject(source,'const event = wire.parseWorld(packet, this.#actor);','',
    ' globalThis.studioSolo838.receive(this,packet,event);')
}

export function solo838({task,tasks,events,self,guard,fail}){
  const t=tasks.actor,actor=task.profiles.actor.characterId
  need(task.id==='Controller-P09-68'&&task.tester==='W7'&&t.id===task.id&&
    t.role==='actor'&&t.tester===task.tester&&['cache68imperial','cache68rebel'].includes(t.mode)&&
    !tasks.partner&&[self,guard,fail].every(f=>typeof f==='function'))
  const route=t.mode==='cache68imperial'?'Imperial':'Rebel'
  const pages=loginPages({serverClose:true,expertiseReset:true})
  let client,bound=false,available=false,arrived
  function bind({worlds,reader,EntityIndex,wire,peerBound}){
    need(!bound&&!globalThis.studioSolo838&&worlds.actor&&!worlds.partner)
    bound=true
    const entry=pending766(t,events.actor),world=worlds.actor
    let bus,observer,closed=false,fault=false,loads=0,retired=false,pending
    const current=()=>!fault&&!closed&&!!bus&&!retired&&guard()===true
    const peer={actor,get stamp(){need(current());return bus.getStamp()},
      nextCommand(){need(current());return bus.next()},
      send(packet){need(current());bus.send(packet);return true}}
    function fresh(){
      observer=observe541(actor,false,{EntityIndex,reader,messages:wire},true)
      client=cacheClient838({actor,route,reader,messages:wire,EntityIndex,observer,peer,
        guard:current,self,pages})
    }
    function unstarted(){
      const p=client.read()
      return !available&&!fault&&!closed&&!p.issue&&p.stage==='entry'&&
        !p.approach&&!observer.hazard()&&!pages.blocked()
    }
    function initial(){return loads===1&&unstarted()}
    // The authenticated setup reply and local scene can arrive in either
    // order. Wait for the same entry pose required by approach838.
    arrived=setup=>{
      need(unstarted()&&setup?.actor===actor&&setup.recipe===t.mode&&
        setup.attempt===task.attempt&&setup.generation===task.generation&&
        setup.kind==='entry'&&setup.scene==='tatooine'&&setup.parent==='0'&&
        Array.isArray(setup.world)&&setup.world.length===3&&setup.world.every(Number.isFinite))
      const c=observer.current()
      return !retired&&!pending&&c.actor===actor&&c.scene===scene&&c.epoch===1&&
        c.exterior===true&&c.posture===0&&Math.hypot(...c.position.map((v,i)=>v-setup.world[i]))<=.12
    }
    function receive(owner,packet,event){
      if(fault)return
      try{
        need(owner===world&&bus)
        if(!closed&&event?.type==='object'&&event.id===actor&&event.present===false){
          need(initial()&&!retired)
          retired=true
          return
        }
        if(!closed&&event?.type==='scene'){
          need(event.scene===scene)
          if(loads){
            // Only W4's initial ordinary exterior staging before play. Do
            // not carry the prior owner projection, discard a blocked notice,
            // forget a measured action, or use this as a post-entry reset.
            const p=event.position,z=route==='Imperial'?-6940:-6930
            need(initial()&&Array.isArray(p)&&p.length===3&&p.every(Number.isFinite)&&
              Math.hypot(p[0]+282,p[2]-z)<=.251)
            client.stop()
            observer.stop()
            fresh()
            pending=p.slice()
            retired=false
          }
          loads++
        }
        observer.receive(packet)
        client.receive(packet,event)
        if(!closed)need(!observer.hazard()&&!client.read().issue)
      }catch{
        fault=true
        fail('cache-owner')
      }
    }
    fresh()
    globalThis.studioSolo838=Object.freeze({receive,bind(owner,gamePeer,ops){
      need(!bus&&!closed&&owner===world&&[ops.getStamp,ops.send,ops.next].every(f=>typeof f==='function'))
      peerBound('actor',gamePeer)
      bus=ops
    }})
    entry(world)
    return Object.freeze({
      transit(role,e){
        if(role!=='actor'||closed||fault||available)return false
        if(e.type==='object')return e.id===actor&&e.present===false&&retired&&initial()
        if(!pending||e.phase!=='loading'||e.scene!==scene||
            !pending.every((x,i)=>e.position?.[i]===x))return false
        pending=null
        return true
      },
      state(role,e){
        need(role==='actor')
        if(!closed&&e.type==='state')observer.state(e)
      },
      close(){
        if(closed)return
        closed=true
        entry.close()
        // Passive contradiction checks through the ordinary logout packet.
        // The guard and wire are both barred as soon as leave is requested.
        client.beginLeave()
      }
    })
  }
  function selected(){
    need(client&&(available||guard()===true))
    available=true
    return client
  }
  return Object.freeze({bind,client:selected,arrived:setup=>arrived(setup),transformWorld,transformWire:extend825})
}
