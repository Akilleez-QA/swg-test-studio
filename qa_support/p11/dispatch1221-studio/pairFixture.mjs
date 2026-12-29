import {createHash} from 'node:crypto'
const sha=x=>createHash('sha256').update(JSON.stringify(x)).digest('hex')
let n=0
function fixture(){
  const now=1800000000000,attempt=sha(++n).slice(0,32),authorization_sha=sha('approval'),generation=sha('g')
  const shared={id:'synthetic',tester:'W3',scene:'tatooine',attempt,generation}
  const approval={cluster:'QA',names:{actor:{name:'First',abbrev:'F'},partner:{name:'Second',abbrev:'S'}},...shared,authorization_sha,build:sha('native'),client:sha('client'),chat:sha('chat')}
  const task={...shared,authorization_sha,recipe:'guild292',bindings:{},profiles:{},births:{}}
  const views={},tasks={},events={},rows=[],subs={},seen=[]
  for(const [i,r] of ['actor','partner'].entries()){
    const actor=String(100+i*100),slot='qa0'+(i+1),username='qa'+String(i).repeat(13)
    const profile=task.profiles[r]={characterId:actor,scene:shared.scene,username}
    task.bindings[r]=slot
    task.births[r]={status:'created',roster_confirmed:true,slot,attempt,creation_receipt_sha:sha('proof'+i),
      profile:sha(profile),actor:'actor_'+sha(['object',actor]),account:'account_'+sha(['user',username])}
    const info={id:shared.id,tester:shared.tester,slot,attempt,scope:authorization_sha,generation,digest:sha(r),actor_binding:sha(['object',actor])}
    tasks[r]={...info,role:r,kind:'ordinary',plan_kind:'protocol',scope766:'C766AUTO',mode:task.recipe,
      build:approval.build,scene:shared.scene,profile:sha(profile),expires:now/1000+100}
    events[r]={...info,control:'enter-world',event:'keypress',source:'tester',processed:now-1}
    const [registry,inventory,remote,datapad]=[1,2,3,4].map(x=>String(+actor+x))
    rows.push({receipt_sha:sha('receipt'+r),row:{status:'ready',recipe:task.recipe,actor,attempt,generation,nonce:sha('nonce'+r).slice(0,32),
      request_sha:sha('request'+r),observed_ms:now,registry,inventory,remote,datapad,screen_room:2,guild_id:0}})
    const index=new Map()
    function put(id,parent,template){index.set(id,{id,parent,template,life:1,present:true,ready:true})}
    put(registry,inventory,'object/tangible/furniture/technical/guild_registry_initial.iff')
    put(remote,datapad,'object/intangible/data_item/guild_stone.iff')
    views[r]={actor,peer:'p'+r,epoch:1,current:true,ordinary:true,clear:true,guild_id:0,screen_room:2,inventory,datapad,index}
  }
  const frame=r=>({attempt,generation,peer:views[r].peer,actor:views[r].actor,epoch:1,cursor:1,event:{type:'synthetic'}})
  const sent=[]
  const args={emit:(r,data)=>{sent.push([r,data]);return true},opcode:()=>0x11223344,
    wire:{menuRequest:(actor,target,seq)=>Buffer.from([Number(actor),Number(target),seq])},task,tasks,events,approval,guard:()=>true,now:()=>now,view:r=>views[r],verify:v=>v,
    subscribe(r,fn){subs[r]=fn;return ()=>delete subs[r]},
    consent:()=>true,pair292:()=>({bind:x=>x.actor.actor==='100'&&x.partner.actor==='200',receive(r,f,s){seen.push([r,s]);return true}})}
  return {sent,args,subs,views,rows,frame,seen}
}
export {fixture}
