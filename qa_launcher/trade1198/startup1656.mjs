// Internal only. The caller owns the checked library, authenticated channel
// and both original approvals. No independent task, alternate login or CLI.
import {isDeepStrictEqual as same} from 'node:util'
import {inputs1647} from './fresh_input.mjs'
import {worlds1647} from './worlds1647.mjs'
import {owner1647} from './owner1647.mjs'
import {prepare1650} from './roots1650.mjs'
import {bind1628} from './bind1628.mjs'
import {port1640} from './port1640.mjs'
const roles=['actor','partner']
const need=(x,k)=>{if(!x)throw Error('gift-start-'+k)}
const phases=['connecting','authorizing','selecting','loading','ready']
export async function select1656(exchange,profile,current){
 const target={host:'127.0.0.1',port:44453}
 const auth={username:profile.username}
 need(current()===true&&profile.scene==='tatooine','selection')
 const roster=await exchange(target,auth)
 const online=roster.galaxies.filter(g=>g.name==='swg'&&g.status==='Online')
 need(current()===true&&online.length===1&&roster.characters.length===1,'roster')
 const [actor]=roster.characters
 need(actor.galaxyId===online[0].id&&String(actor.id)===profile.characterId,'actor')
 const t=await exchange(target,auth,{selection:actor})
 need(current()===true&&t.galaxy.name==='swg'&&t.galaxy.status==='Online'&&
   t.galaxy.id===actor.galaxyId&&t.character.galaxyId===actor.galaxyId&&
   t.character.id===profile.characterId&&[44463,44464].includes(t.gamePort),'ticket')
 return t
}
export function close1656(role,id,retain){
 let step=0,frame=null,requested=false,closed=false,entered=null
 return {
   state(e){
     if(e.type!=='state')return
     need(!closed&&(requested?frame==='ready'&&e.phase==='leaving':e.phase===phases[step++]&&step<=5),'phase')
     if(['ready','loading'].includes(e.phase))need(e.scene==='terrain/tatooine.trn'&&
       Array.isArray(e.position)&&e.position.length===3&&e.position.every(Number.isFinite),'landing')
     frame=e.phase
     if(frame==='ready')entered=true
   },
   end(reason){
     need(!closed,'close')
     closed=true
     retain(role,{peer:id.peer,world_entered:entered,leave_requested:requested,
       previous_frame:frame,frame:reason})
   },
   canLeave:()=>!closed&&!requested&&frame==='ready',
   request(){need(this.canLeave(),'leave');requested=true},
   exit:()=>null
 }
}
export async function startup1656(data,edition,channel,inputs,wire){
 const {tasks,events,identities,profiles}=structuredClone(data)
 const actors={},lanes={},tickets={},controls={},states={}
 const valid=()=>roles.every(k=>{
   const id=identities[k],c=channel.decision(k)
   return c?.current===true&&c.clear===true&&c.ordinary===true&&
     ['actor','session','attempt','generation','peer'].every(f=>c[f]===id[f])&&
     channel.now()>=id.openedAt&&channel.now()<id.expiresAt
 })
 for(const k of roles){
   actors[k]=identities[k].actor
   need(actors[k]===profiles[k].characterId,'profile')
 }
 need(valid()&&actors.actor!==actors.partner&&profiles.actor.username!==profiles.partner.username,'independent')
 const approvals=inputs1647(tasks,events,actors)
 for(const k of roles)tickets[k]=await select1656(edition.exchange,profiles[k],valid)
 for(const k of roles){
   const id=identities[k]
   const c=controls[k]=owner1647(id,edition,{now:()=>channel.now(),current:()=>channel.decision(k)})
   const s=states[k]=close1656(k,id,(key,row)=>channel.close(key,row))
   lanes[k]={identity:id,slot:tasks[k].slot,ticket:tickets[k],input:approvals[k],control:c,...s}
 }
 const hosts=worlds1647(edition.World,lanes),roots={}
 for(const k of roles){
   const h=hosts[k],leave=h.leave.bind(h)
   h.leave=()=>{states[k].request();return leave()}
   roots[k]=prepare1650(h,inputs,valid)
 }
 const leave=()=>{
   for(const k of roles)if(states[k].canLeave()){
     try{hosts[k].leave()}catch{channel.issue(k,'leave')}
   }
 }
 channel.registerLeave(leave,roots)
 try{
   for(const k of roles){
     need(valid(),'entry')
     hosts[k].world.start({host:'127.0.0.1',gamePort:tickets[k].gamePort})
   }
   let bags
   do{
     need(valid(),'roots')
     bags={actor:roots.actor(),partner:roots.partner()}
     if(bags.actor&&bags.partner)break
     await channel.tick()
   }while(true)
   const snapshot=await channel.bind(bags),g=snapshot.grant
   need(valid()&&same(snapshot.bindings,{actor:tasks.actor.slot,partner:tasks.partner.slot}),'current')
   for(const [i,k] of roles.entries()){
     const id=identities[k],p=i?g.b:g.a
     need(roots[k]()===bags[k]&&p.bag===bags[k]&&p.actor===id.actor&&p.session===id.session&&
       id.attempt===g.attempt&&id.generation===g.generation&&g.expiresAt<=id.expiresAt,'changed')
   }
   const joint=bind1628(snapshot,port1640(g,channel),wire,hosts,inputs)
   while(!joint.ready()){
     need(valid()&&!joint.diagnostic().fault,'ready')
     await channel.tick()
   }
   return await joint.run()
 }finally{leave()}
}
