import {test} from 'node:test'
import assert from 'node:assert/strict'
import {fixture} from '../dispatch1221-studio/pairFixture.mjs'
import {owners1223,roles} from './client1223.mjs'
export function bound(){
  const {args,frame,views}=fixture()
  const task=args.task
  task.id='Controller-P11-292';task.tester='W2'
  const {id,tester,recipe,authorization_sha,generation,attempt}=task
  const scope={id,tester,recipe,authorization_sha,generation,attempt,owners:roles.map((r,i)=>({
    role:r,actor:views[r].actor,nonce:String(i+1).repeat(32),receipt_sha:String(i+3).repeat(64),
    request_sha:String(i+5).repeat(64),creation_receipt_sha:task.births[r].creation_receipt_sha}))}
  const streams={view:args.view,readCurrent:()=>undefined}
  const snapshot={held:false,extensionHeld:false,streams:[],roomState:{},phase:0,history:[]}
  for(const [i,r] of roles.entries()){
    const guild=views[r].guild_id=11+i
    snapshot.streams.push({role:r,membership:{guild,room:100+i,guildRoom:200+i}})
    snapshot.roomState[r]={guild,joined:true,leader:true,warLeft:false,departed:false}
  }
  return {task,frame,scope,views,snapshot,streams,session:owners1223(task,scope,streams,()=>true)}
}
test('bound pair needs current room, lifetime and bilateral identities',()=>{
  const {session,snapshot}=bound()
  assert.deepEqual(session.members(snapshot),{actor:11,partner:12})
  for(const drift of [x=>x.views.partner.epoch++,x=>x.snapshot.roomState.partner.warLeft=true,
    x=>x.views.actor.guild_id=12,x=>x.scope.owners.reverse(),x=>x.snapshot.roomState.actor.leader=false]){
    const x=bound();drift(x)
    assert.throws(()=>x.session.members(x.snapshot))
    assert.equal(x.session.current(),false)
  }
})
test('owner frame monotonic and unknown table never selects',()=>{
  const {session,frame}=bound()
  session.frame('actor',frame('actor'))
  assert.throws(()=>session.frame('actor',frame('actor')))
  const x=bound()
  assert.throws(()=>x.session.frame('actor',{...x.frame('actor'),event:{type:'page',page:2,commands:[
    {narrow:['','','onMasterGuildWarTableDictionaryResponse']}]}}))
  assert.equal(x.session.current(),false)
})

// W8 a1222 synthetic table builder, unmodified.
const ds='comp.TablePage.dataTable', widget='comp.TablePage.table'
function columns(active){
 const commands=[],push=(code,narrow,...wide)=>commands.push({code,narrow,wide})
 const prop=(w,p,v)=>push(3,[w,p],v)
 for(const n of [9,10])push(5,['',String.fromCharCode(n),
   active?'onMasterGuildWarTableDictionaryResponse':'onInactiveGuildWarTableDictionaryResponse',
   widget,'LogicalRowIndex',widget,'SelectedRow'])
 prop('btnCancel','Enabled','False');prop('btnCancel','Visible','False')
 prop('btnOk','Text','@ok')
 prop('bg.caption.lblTitle','Text','@guild:menu_list_of_guild_wars_'+(active?'active':'inactive'))
 prop('comp.Prompt','Visible','False');prop('btnExport','Visible','false')
 push(1,[ds])
 function col(label,v,type='text'){
   const i=String(index++),key=ds+'.'+i
   push(8,[ds,'Name'],i);prop(key,'Label',label);prop(key,'Type',type)
   push(4,[key,'Name'],'data0');prop(key+'.data0','Value',v)
   push(4,[key,'Name'],'data1');prop(key+'.data1','Value',v)
 }
 let index=0
 for(const side of ['A','B']){
   col('Name - Guild '+side,'placeholder '+side);col('Abbrev - Guild '+side,side)
   col('Kill Count - Guild '+side,'0','integer')
   if(active)col('Guild War PvP Enabled Count - Guild '+side,'0','integer')
 }
 col(active?'Last Updated':'Time Ended','');col('Status','')
 return {type:'page',page:1,update:false,object:'0',range:0,location:Array(3).fill(Math.fround(3.4028234663852886e38)),
   template:'Script.tablePage',commands}
}
test('Active and Ended re-read the real two UI properties or hold',()=>{
  for(const active of [true,false]){
    const x=bound()
    const f={...x.frame('partner'),role:'partner',event:columns(active)}
    let live={...f,current:true,page:f.event.page,okVisible:true,okEnabled:true,LogicalRowIndex:'1',SelectedRow:'0'}
    x.streams.readCurrent=r=>r==='partner'?live:undefined
    const v=x.session.frame('partner',f)
    assert.equal(v.table.LogicalRowIndex,'1')
    assert.equal(v.table.SelectedRow,'0')
    live={...live,SelectedRow:undefined}
    assert.throws(()=>x.session.view('partner'),/live-table-unavailable/)
    assert.equal(x.session.current(),false)
  }
})
import {observer1223,request,build} from './observer1223.mjs'
function pair(bind=true){
  const x=bound(),{session,frame,task,snapshot:s}=x
  const ctl={rev:0,serial:1,extra:{},reads:0}
  const port={scope:{request,build},bind(l){ctl.lease=l;return true},close(){ctl.closed=true},read(i,c){
    const r=roles[i],kind=c?'credit':'mutual'
    ctl.reads++
    const a=r==='actor'
    return {role:r,actor:task.profiles[r].characterId,attempt:task.attempt,generation:task.generation,
      kind,war:'11/12/'+ctl.serial,revision:ctl.rev++,own:a?11:12,enemy:a?12:11,
      declared:true,reciprocal:true,mutual:true,current:true,...(kind==='credit'?{
        victim:a?'200':'100',warPvp:true,grounded:true,eligible:true,credited:true,before:[0,0],after:[1,0]}:{}),
      ...ctl.extra}
  }}
  let seq=0
  const obs=observer1223(task,session,port,()=>structuredClone(s))
  if(bind)obs.beforeMenu("actor","declare")
  function push(r,type='mutual'){
    const f={...frame(r),cursor:++seq,event:{type}}
    session.frame(r,f)
    return obs[type](r,f)
  }
  function start(){
    const p=push('partner'),a=push('actor')
    assert.equal(p.war,a.war)
    return a.war
  }
  return {...x,ctl,obs,push,start}
}
test('W4 read and pair serial separate from global revision, three wars only',()=>{
  const {obs,start,snapshot:s,ctl}=pair()
  for(const action of ['accept','surrender','disband']){
    const war=start()
    if(action==='accept'){s.history.push({kind:'active',action:'offer',war});s.phase++}
    s.history.push({kind:'ended',action,war});s.phase++
    obs.ended(war);ctl.serial++
  }
  assert.equal(obs.evidence().facts.length,6)
  assert.throws(start,/stage/)
  assert.equal(ctl.reads,6)
})
test('credit needs actual both-party evidence and actor-oriented score on both tables',()=>{
  for(const r of roles){
    const {start,push,obs,snapshot:s}=pair()
    const war=start()
    push(r,'credit')
    assert.equal(obs.attribution(),null)
    const table={data:{kills:r==='actor'?[1,0]:[0,1]}}
    s.history.push({action:'offer',kind:'active',war,actor:table,partner:structuredClone(table)})
    s.phase++
    for(const lane of s.streams){
      assert.equal(obs.attribution(),null)
      lane.kill={winner:r,war}
    }
    assert.deepEqual(obs.attribution(),{winner:r,war})
    s.history[0].partner.data.kills=[0,0]
    assert.equal(obs.attribution(),null)
  }
})
test('wrong declaration, revision, participant, serial or extra data latches a hold',()=>{
  for(const extra of [{mutual:false},{declared:false},{reciprocal:false},{current:false},{war:'11/12/2'},
    {own:99},{enemy:12},{actor:'100'},{attempt:'unrelated'},{generation:'prior'},{revision:-1},{extra:1}]){
    const x=pair();x.ctl.extra=extra
    assert.throws(x.start)
    assert.equal(x.obs.evidence().held,true)
    assert.throws(x.start)
    assert.equal(x.ctl.reads,1)
  }
  const x=pair()
  x.ctl.rev=3;x.push('partner');x.ctl.rev=1
  assert.throws(()=>x.push('actor'))
})
test('reject pending write, unbound victim, non-ground, inactive PvP and duplicate credit',()=>{
  for(const extra of [{before:[1,0]},{after:[0,0]},{credited:false},{victim:'100'},{warPvp:false},{grounded:false},{eligible:false}]){
    const x=pair();x.start();x.ctl.extra=extra
    assert.throws(()=>x.push('actor','credit'))
    assert.equal(x.obs.evidence().facts.length,2)
  }
  const x=pair();x.start();x.push('actor','credit')
  assert.throws(()=>x.push('actor','credit'))
  assert.equal(x.ctl.reads,3)
})
test('no unrelated server reads without original same-turn owner frame',()=>{
  const x=pair()
  assert.throws(()=>x.obs.mutual('actor',{...x.frame('actor'),event:{type:'mutual'}}))
  assert.equal(x.ctl.reads,0)
  const y=pair()
  assert.throws(()=>y.session.frame('actor',{...y.frame('actor'),event:{type:'mutual',own:11}}))
  assert.equal(y.ctl.reads,0)
})
test('U1223 binds once after memberships before first declaration, keeps founder order',()=>{
  const a=pair(false)
  a.obs.beforeMenu('actor','create')
  assert.equal(a.ctl.lease,undefined)
  assert.throws(a.start,/before-founders/)
  const b=pair(false)
  b.snapshot.roomState.partner.joined=false
  assert.throws(()=>b.obs.beforeMenu('actor','declare'))
  assert.equal(b.ctl.lease,undefined)
  const x=pair()
  assert.deepEqual(x.ctl.lease,{request,tester:'W2',recipe:'guild292',attempt:x.task.attempt,
    generation:x.task.generation,build,id:['100','200']})
  x.obs.close()
  assert.equal(x.ctl.closed,true)
  assert.throws(x.start)
})
import {port1223} from './port1223.mjs'
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
test('W4 exact staged input and projection, same consumer and W2 source only',{skip:!process.env.STUDIO_TEST_INPUTS},()=>{
  const dir=process.env.STUDIO_TEST_INPUTS+'/W4/auto1223/'
  const hash=b=>createHash('sha256').update(b).digest('hex')
  const raw=readFileSync(dir+'input.json'),p=JSON.parse(raw)
  assert.equal(hash(raw),'e1e9dd766e79c448a4150d751c652a1fb17f8b3a6c5bd14e28ab574e699deaea')
  assert.equal(p.request,request)
  assert.equal(p.inactive&&p.sourceOnly,true)
  assert.equal(p.supply,'a86da23818806be6d8321dadf3f09003da1b7a6ca24b3ab31a7629715c2cfb6c')
  assert.equal(hash(readFileSync(new URL('./observer1223.mjs',import.meta.url))),p.consumer)
  assert.equal(hash(readFileSync(dir+'observer.patch')),p.patch)
  const h=readFileSync(dir+'Observer1223.h')
  assert.equal(hash(h),p.artifacts['engine/server/library/serverGame/src/shared/Observer1223.h'].qa)
  assert.deepEqual([...String(h).matchAll(/out\["(\w+)"\]/g)].map(m=>m[1]),p.projection.flat())
})
test('private sink is empty every time, partial on false discarded without retry',()=>{
  let n=0,closed=0
  const b=port1223({attach:()=>true,close:()=>closed++,project(role,kind,out){
    assert.deepEqual(out,{})
    out.role=role;out.kind=kind
    return ++n===1
  }})
  assert.equal(b.bind({}),true)
  assert.deepEqual(b.read(1,false),{role:'partner',kind:'mutual'})
  assert.throws(()=>b.read(0,true),/projection-failed/)
  assert.throws(()=>b.read(0,true))
  b.close()
  assert.equal(n,2);assert.equal(closed,1)
})
