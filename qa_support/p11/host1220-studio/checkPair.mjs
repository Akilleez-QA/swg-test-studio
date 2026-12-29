import {test} from 'node:test'
import {createHash} from 'node:crypto'
import {founders} from './guild.mjs'
import assert from 'node:assert/strict'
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
test('bind two subscriptions before either menu, out of order receipts match by identity',()=>{
  const {args,subs,rows,frame,seen}=fixture(),g=founders(args)
  assert.equal(Object.keys(subs).length,2)
  g.ready(rows[1]);g.ready(rows[0]);g.begin()
  subs.partner(frame('partner'));subs.actor(frame('actor'))
  assert.deepEqual(seen,[['partner',1],['actor',2]])
  assert.throws(()=>subs.actor(frame('actor')))
  assert.equal(g.status(),'held');g.close();assert.deepEqual(subs,{})
  assert.throws(()=>founders(args))
})
test('stop on overlap, incomplete pair, crossed proof, nonempty guild, missing room, stale parent or actor',()=>{
  for(const edit of [f=>f.args.tasks.actor.slot='qa02',f=>f.args.events.actor.source='other',
    f=>f.rows.pop(),f=>f.rows[1].row.nonce=f.rows[0].row.nonce,f=>f.rows[1].row.guild_id=9,
    f=>f.rows[0].row.screen_room=0,f=>f.views.actor.index.get('101').parent='204',
    f=>f.rows[0].row.generation=sha('other'),f=>f.views.actor.ordinary=false,
    f=>f.views.partner.peer=f.views.actor.peer,f=>f.rows[1].row.remote=f.rows[0].row.remote]){
    const f=fixture();edit(f)
    assert.throws(()=>{const g=founders(f.args);f.rows.forEach(g.ready);g.begin()})
  }
})
export {fixture}
import {pair292} from '../W8/a1220/guild292.mjs'
function bound(){
  const f=fixture();f.args.pair292=pair292
  const g=founders(f.args)
  f.rows.reverse().forEach(g.ready);g.begin()
  const menu=r=>{
    g.menu(r,'create',11)
    const target=r==='actor'?'101':'201',sequence=11
    f.subs[r]({...f.frame(r),event:{type:'menu',id:target,sequence,entries:[
      {item:1,parent:0,type:268,flags:3,label:'@guild:menu_create'}]}})
    return g.pending(r)
  }
  return {...f,menu,g}
}
test('W8 pair292 receives each real-shaped Create menu through its own subscription',()=>{
  const {g,menu,sent}=bound()
  for(const r of ['actor','partner']){
    const ticket=menu(r)
    assert.equal(ticket.owner,r==='actor'?'100':'200')
    g.dispatch(r,ticket)
    const [role,bytes]=sent.at(-1)
    assert.equal(role,r)
    assert.equal(bytes.toString('hex'),r==='actor'?'03004433221165000000000000000c01':'030044332211c9000000000000000c01')
    assert.equal(g.pending(r),null)
  }
  g.close()
})
test('independent cursors permit concurrent menus, reject replay, crossed ticket or withdrawn consent',()=>{
  const {g,menu,sent}=bound()
  const a=menu('actor'),b=menu('partner')
  g.dispatch('actor',a)
  g.dispatch('partner',b)
  const next=bound()
  const wrong=next.menu('actor');next.menu('partner')
  assert.throws(()=>next.g.dispatch('partner',wrong))
  assert.throws(()=>g.dispatch('actor',a))
  const f=fixture();f.args.pair292=pair292;f.args.consent=()=>false
  const x=founders(f.args);f.rows.forEach(x.ready);x.begin()
  assert.throws(()=>x.menu('actor','create',1))
})
test('uncertain delivery is terminal',()=>{
  const f=fixture();f.args.pair292=pair292
  let n=0
  f.args.emit=()=>{n++;return false}
  const g=founders(f.args);f.rows.forEach(g.ready);g.begin()
  assert.throws(()=>g.menu('actor','create',1),/delivery-unknown/)
  assert.throws(()=>g.menu('actor','create',2))
  assert.equal(n,1)
})
