import assert from 'node:assert/strict'
import test from 'node:test'
import {createHash} from 'node:crypto'
import {pathToFileURL} from 'node:url'
import {join} from 'node:path'
import {readFileSync} from 'node:fs'
import {palacePlan457} from '../palace457.mjs'
import {receipt,choice} from './notices113.mjs'
import {bindPalace723} from '../palace_peer723.mjs'
import {world} from '../swg_test_studio/travel_walk.mjs'
import {emptyOwner,fullOwner} from './owner103.mjs'

const lib=process.env.STUDIO_TEST_LIBRARY
const live=testcase=>testcase
const pins=JSON.parse(readFileSync(new URL('../swg_test_studio/parity_modules.json',import.meta.url)))
const sha=data=>createHash('sha256').update(data).digest('hex')
async function pinned(file){
  if(!lib)return {}
  const path=join(lib,'lib',file+'.js')
  assert.equal(sha(readFileSync(path)),pins['lib/'+file+'.js'])
  return import(pathToFileURL(path).href)
}
const reader=await pinned('login'),{EntityIndex}=await pinned('entities')
const wire=await pinned('world-messages')
const actor='11',scene='terrain/tatooine.trn'
const task={id:'Controller-P01-77',kind:'ordinary',mode:'palace723',scope:'P01-77',tester:'W8',slot:'kappa',
  plan_kind:'protocol',attempt:'3'.repeat(32),scene:'tatooine',profile:sha('kappa'),cohort:'unclassified',
  actor_binding:sha(JSON.stringify(['object',actor])),digest:sha('scope'),generation:sha('test'),
  expires:Math.floor(Date.now()/1000)+3600,
  build:'4b785474b73291f98bab68e6987b63dd3abb91c006884e4ed31e8062b12f7755',
  setup:'3a89e0ffdc99c52b545698163b4df440231eb717cccfdf248f4d777feb16385f',
  player_utility:'fb05efd938414e178d24d4ca31ea0b138a3169acc61362f7e0cc47fca10c198b'}
const pool762={scope762:'C762POOL',
  generation:'1ee452346e90069e9558ec9e3ca99ef43bd491f569b0610974ff5b0aacb80749',
  player_utility:'5dec0e7b854a444939f3f1c5601ce9ebc3f20fb16848f4181d53d614a23de0b4'}
const size=(n,f,v)=>{const b=Buffer.alloc(n);b[f](v);return b}
const u16=v=>size(2,'writeUInt16LE',v),u32=v=>size(4,'writeUInt32LE',v),net=v=>size(8,'writeBigInt64LE',BigInt(v))
const cat=(...rows)=>Buffer.concat(rows)
const combat=cat(u16(18),u32(0),u16(0),u32(0),u16(0),Buffer.of(0),
  Buffer.alloc(36),u16(1),u32(0),u16(0),u16(0),Buffer.alloc(24),u16(0),Buffer.alloc(8),u32(0),Buffer.alloc(16))
const frame=(n,data,id=actor,delta=false)=>cat(u16(5),u32(reader.opcode(delta?'DeltasMessage':'BaselinesMessage')),net(id),
  Buffer.from(id===actor?'OERC':'YALP'),Buffer.of(n),u32(data.length),data)
const map=cat(u16(9),Buffer.alloc(44),u32(0),u32(4),u16(0))

// The only external modules are the pinned codec and entity index. The private
// channel, ordinary peer and every event below are synthetic in-memory inputs.
function fixture(opts={}){
  const {building,cells,legs}=palacePlan457(),feeds=new WeakMap(),ops=[],moves=[]
  const start=legs[0].samples[0]
  let local=[1.5,40.5,11],parent='0',yaw=-55.23,posture=opts.seated?8:0,phase,seq=0,height=null
  if(opts.task?.scope766){
    phase='SITE'
    if(!opts.wrongApron)local=start.position.slice()
  }
  let api,count=0
  const origin=[...local]
  function feed(e,p=Buffer.alloc(6)){feeds.set(p,e);api.receive(p)}
  const pose=()=>({id:actor,position:local.slice(),parent})
  function change(to){
    posture=to
    feed({type:'details',id:actor,fields:{posture}},frame(3,cat(u16(1),u16(13),Buffer.of(to)),actor,true))
  }
  const peer={actor,stamp:8000,exclusive:true,local:true,generation:opts.task?.generation??task.generation,profile:task.profile,
    nextCommand:()=>++seq,
    send(packet){
      moves.push(packet)
      if(packet==='stand')return change(0)
      if(packet==='sit')return change(8)
      if(opts.blocked)return
      local=[...packet.position]
      parent=packet.parent
      yaw=packet.yaw*180/Math.PI
      if(opts.bounce)feed({type:'transform',...pose(),parent:'0',sequence:3})
    }}
  const edition={EntityIndex,reader,messages:{
    parseWorld:(p,c)=>opts.wire&&p.length>6?wire.parseWorld(p,c):feeds.get(p),sit:()=> 'sit',stand:()=> 'stand',
    movement:(a,s,t,m,speed)=>{
      assert.equal(a,actor);assert.equal(s,seq)
      if(opts.wire){
        const bytes=wire.movement(a,s,t,m,speed)
        assert.equal(bytes.readUInt32LE(10),m.parent==='0'?113:241)
        assert.equal(bytes.readUInt32LE(26),t)
        assert.equal(bytes.readUInt32LE(30),s)
        if(m.parent!=='0')assert.equal(bytes.readBigInt64LE(34).toString(),m.parent)
      }
      return m
    }}}
  const host={isCurrent:t=>!opts.stale&&t.digest===task.digest,
    step(action,flags){
      ops.push(action)
      const p={scene,local:local.slice(),parent,world:world({position:local.slice(),cell:parent==='0'?0:1},building),
        yaw,posture,receipt:sha(String(++count)),legacy:opts.legacy??'absent',space:opts.newCredit&&count>2?'present-unknown':'absent'}
      if(['height','near'].includes(action))assert.deepEqual(flags,{jabba_credit:false,jabba_active:false,
        clone_relics_active:false,clone_relics_completed:false})
      if(action==='open')phase='HOME'
      if(action==='height'){phase='HEIGHT';height=opts.badHeight?0:90}
      if(action==='near'||action==='home'){
        phase=action==='near'?'NEAR':'RESTORE'
        local=phase==='NEAR'?start.position.slice():[...origin]
        if(!opts.noArrival)feed({type:'transform',...pose(),sequence:count})
      }
      if(action==='self'&&phase==='NEAR')phase='SITE'
      if(action==='self'&&phase==='RESTORE')phase='RETURNED'
      if(action==='yaw'){phase='YAW';yaw=-55.23}
      if(action==='finish')phase=opts.lost?'YAW':'DONE'
      return {...p,phase,height}
    }}
  let waits=0
  const bind=()=>bindPalace723({...task,...opts.task},host,peer,edition,async()=>{
    waits++
    if(ops.length===0)opts.loading?.(feed,waits)
  })
  api=bind()
  if(opts.initial){
    feed({type:'scene',scene,position:[1,2,3]})
    api.state({phase:'loading',scene,position:[1,2,3]})
    if(opts.initial==='ready')api.state({phase:'ready',scene,position:[1,2,3]})
    if(opts.notice)feed(opts.notice)
    if(opts.retire){
      feed({type:'object',id:actor,present:true})
      feed({type:'object',id:actor,present:false})
      assert.equal(api.boarding(),true)
      if(opts.retire==='twice'){
        feed({type:'object',id:actor,present:false})
        assert.equal(api.boarding(),false)
      }
    }
    if(opts.warning)feed({type:'chat',kind:'system',text:'@theme_park_jabba/warning:jabba'})
  }
  const landing={scene,position:local.slice()}
  feed({type:'scene',...landing})
  api.state({phase:'loading',...landing})
  if(opts.initial)assert.equal(api.arrivalState({phase:'loading',...landing}),!opts.wrongApron&&opts.retire!=='twice')
  assert.equal(api.arrivalState({phase:'loading',...landing}),false)
  if(opts.third)feed({type:'scene',...landing})
  function object(id,data,owner,body){
    feed({type:'object',present:true,id,...data})
    feed({type:'parent',id,parent:owner})
    body?.()
    feed({type:'baselines',id})
  }
  object(actor,pose(),'0',()=>{
    const stance=opts.posture??posture,bits=opts.states??0n
    const self=opts.wire?cat(u16(19),Buffer.alloc(28),u16(0),Buffer.alloc(24),Buffer.of(1,stance,0),
                             Buffer.alloc(16),net(bits)):u16(19)
    feed({type:'details',id:actor,fields:{posture:stance,states:bits}},frame(3,self))
    if(!opts.noRole)feed(null,frame(4,opts.role??emptyOwner()))
    if(!opts.noCombat)feed({type:'details',id:actor,fields:{inCombat:false}},frame(6,combat))
  })
  object('12',{template:'object/player/shared_player.iff'},actor,()=>{
    if(!opts.noMap)feed(null,frame(8,map,'12'))
  })
  object('15',{template:'object/tangible/inventory/shared_character_inventory.iff'},actor)
  object(building.id,building,'0')
  for(const c of Object.values(cells))if(c.index)object(c.id,c,building.id,()=>feed({type:'cell',id:c.id,index:c.index}))
  api.state({phase:'ready',scene})
  return {api,ops,moves,feed,bind,get waits(){return waits}}
}
const check=(title,fn)=>test(title,{skip:!lib},fn)
const disposable={scope766:'C766AUTO',slot:'qa10',scope:sha('W1'),player_utility:sha('766')}
check('C766 requires an independent upright apron self, verified history and exact fresh scope',async()=>{
  for(const changed of [{slot:'kappa'},{scope762:'C762POOL'},{generation:pool762.generation},
    {actor_binding:null},{scope:'P01-77'},{command:'stand'},{player_utility:pool762.player_utility}]){
    assert.throws(()=>fixture({task:{...disposable,...changed}}))
  }
  for(const opts of [{wrongApron:true},{noMap:true},{legacy:'int:0'},{seated:true}]){
    const f=fixture({task:disposable,...opts})
    assert.ok((await f.api.advance('approach')).issue)
    assert.deepEqual(f.moves,[])
    assert.ok(f.ops.every(k=>k==='self'))
  }
})
check('C766 full route carries the measured parents, one way with self reads only',async()=>{
  const f=fixture({task:disposable,wire:true})
  let s=await f.api.advance('approach')
  assert.equal(s.issue,null)
  assert.equal(s.cohort,'fresh')
  assert.deepEqual(f.ops,['self'])
  for(let i=0;i<16;i++){
    s=await f.api.advance('walk')
    assert.equal(s.issue,null)
    await assert.rejects(f.api.advance('return'))
  }
  assert.deepEqual(s.rooms.map(r=>r.cell),[1,2,3,4,5,9,23,16,23,9,22,36,17,18,19,34])
  assert.ok(s.rooms.every(r=>r.parent===String(1177465+r.cell)&&!r.returning))
  assert.deepEqual(s.entered,['hall1','hall8','throneroom','display','garage2','garage1'])
  assert.equal(s.stage,'done')
  assert.equal(s.after.space,false)
  assert.ok(!('restored' in s)&&!('exited' in s))
  assert.ok(f.ops.length<2048&&f.ops.length>16&&f.ops.every(k=>k==='self'))
  await assert.rejects(f.api.advance('walk'))
})
check('C766 preserves real adverse evidence on the first affected leg and cannot resume',async()=>{
  for(const [opts,issue] of [[{newCredit:true},'history-changed'],[{bounce:true},'movement-correction'],[{},'warning']]){
    const f=fixture({task:disposable,...opts})
    assert.equal((await f.api.advance('approach')).issue,null)
    if(issue==='warning')f.feed({type:'chat',kind:'system',text:'@theme_park_jabba/warning:porcellus'})
    const s=await f.api.advance('walk')
    assert.equal(s.issue,issue)
    if(opts.newCredit)assert.equal(s.after.space,true)
    assert.deepEqual(s.rooms,[])
    await assert.rejects(f.api.advance('walk'))
  }
})
check('only exact C731 task on same peer',()=>{
  for(const changed of [{slot:'epsilon'},{actor_binding:sha('other')},{tester:'W2'},{player_utility:sha('old')},
      {plan_kind:'manual'},{expires:1}])assert.throws(()=>fixture({task:changed}))
  assert.throws(fixture().bind)
})
check('C762 requires the exact approved successor, player and original actor together',()=>{
  for(const changed of [{scope762:undefined},{scope762:'other'},{actor_binding:null},
    {actor_binding:sha('other')},{slot:'iota'},{generation:task.generation},{player_utility:task.player_utility},
    {setup:sha('other')},{build:sha('other')}])assert.throws(()=>fixture({task:{...pool762,...changed}}))
  assert.throws(()=>fixture({task:{generation:pool762.generation}}))
})
check('C762 measured owner baselines and stand delta through the pinned codec, one round trip',async()=>{
  const f=fixture({task:pool762,seated:true,wire:true})
  assert.equal((await f.api.advance('approach')).issue,null)
  for(let i=0;i<16;i++)assert.equal((await f.api.advance('walk')).issue,null)
  for(let i=0;i<12;i++)assert.equal((await f.api.advance('return')).issue,null)
  assert.equal((await f.api.advance('restore')).phase,'DONE')
  assert.equal(f.ops.filter(x=>x==='near').length,1)
  assert.equal(f.ops.filter(x=>x==='home').length,1)
  await assert.rejects(f.api.advance('approach'))
})
check('actual absent history and ordinary return including original seated pose',async()=>{
  const f=fixture({seated:true})
  const s=await f.api.advance('approach')
  assert.equal(s.issue,null)
  assert.equal(s.cohort,'fresh')
  assert.deepEqual(f.ops,['open','self','height','self','near','self'])
  f.feed({type:'chat',kind:'system',text:'@theme_park_jabba/warning:jabba'})
  for(let i=0;i<16;i++)assert.equal((await f.api.advance('walk')).issue,null)
  for(let i=0;i<12;i++)assert.equal((await f.api.advance('return')).issue,null)
  const done=await f.api.advance('restore')
  assert.deepEqual(done.entered,['hall1','hall8','throneroom','display','garage2','garage1'])
  assert.equal(done.rooms.length,28)
  assert.equal(done.warnings[0].key,'jabba')
  assert.equal(done.after.space,false)
  assert.equal(done.exited.legacy,false)
  assert.equal(done.exited.holiday,null)
  assert.equal(done.restored,true)
  assert.equal(done.phase,'DONE')
  assert.deepEqual(f.ops.slice(-4),['home','self','yaw','finish'])
  assert.equal(f.moves.at(-1),'sit')
  assert.equal(f.moves[0],'stand')
  assert.ok(JSON.stringify(done).length<4000)
  await assert.rejects(f.api.advance('approach'))
})
check('present zero, unknown or absent map cannot establish fresh history',async()=>{
  for(const opts of [{legacy:'int:0'},{legacy:'present-unknown'},{noMap:true},{badHeight:true}]){
    const f=fixture({...opts,seated:true})
    const result=await f.api.advance('approach')
    assert.equal(result.issue,opts.badHeight?'terrain':'history')
    assert.equal(result.restored,true)
    assert.ok(!f.ops.includes('near')&&!f.moves.length)
    assert.equal(f.ops.at(-1),'finish')
  }
})
check('no fabricated landing, crossing or terminal receipt',async()=>{
  for(const opts of [{noArrival:true},{blocked:true},{bounce:true},{legacy:'int:0',lost:true}]){
    const f=fixture(opts)
    let result=await f.api.advance('approach')
    if(!result.issue)result=await f.api.advance('walk')
    assert.ok(['arrival','movement-correction','walk-blocked','unconfirmed-finish'].includes(result.issue),result.issue)
    assert.equal(result.restored,false)
    assert.deepEqual(result.entered,[])
    await assert.rejects(f.api.advance('walk'))
  }
})
check('only the first approach may await missing owner fields on the same peer',async()=>{
  const f=fixture({noRole:true,noCombat:true,loading(feed,n){
    if(n===1)feed(null,frame(4,emptyOwner()))
    if(n===3)feed({type:'details',id:actor,fields:{inCombat:false}},frame(6,combat))
  }})
  const result=await f.api.advance('approach')
  assert.equal(result.issue,null)
  assert.equal(f.waits,3)
  assert.deepEqual(f.ops,['open','self','height','near','self'])
  for(const [opts,reason] of [[{noRole:true},'role-loading'],[{noCombat:true},'combat-loading']]){
    const g=fixture(opts)
    const stalled=await g.api.advance('approach')
    assert.equal(stalled.issue,reason)
    assert.deepEqual(Object.keys(stalled),Object.keys(result))
    assert.equal(g.waits,65)
    assert.deepEqual([g.ops,g.moves],[[],[]])
    await assert.rejects(g.api.advance('approach'))
  }
})
check('unsafe evidence stops even while other self fields are loading',async()=>{
  const elevated=fullOwner()
  elevated.write('admin',elevated.indexOf('stand'))
  for(const [opts,expected] of [[{role:elevated,noCombat:true},'role-elevated'],
    [{posture:3,noRole:true},'posture-unsafe'],[{states:2n,noRole:true},'combat-active'],
    [{states:1n<<29n},'piloting'],[{states:1n<<17n},'ground-unsafe']]){
    const f=fixture(opts)
    assert.equal((await f.api.advance('approach')).issue,expected)
    assert.equal(f.waits,0)
    assert.deepEqual([f.ops,f.moves],[[],[]])
  }
  const f=fixture({noRole:true,loading(feed){
    feed({type:'page',page:3,unsupported:true})
    feed({type:'pageClose',page:3})
    feed(null,frame(4,emptyOwner()))
  }})
  assert.equal((await f.api.advance('approach')).issue,'dialog-blocked')
  assert.equal(f.waits,1)
  assert.deepEqual([f.ops,f.moves],[[],[]])
})
check('mixed own CREO6 equipment and combat requires a complete vector before the combat field',async()=>{
  for(const [op,active,expected] of [[1,0,null],[1,1,'combat-active'],[9,0,'combat-frame']]){
    const f=fixture()
    const mixed=cat(u16(2),u16(23),u32(1),u32(1),Buffer.of(op),u16(0),
      u16(0),u32(2),net(44),u32(234),Buffer.of(0),u16(2),Buffer.of(active))
    f.feed(null,frame(6,mixed,actor,true))
    assert.equal((await f.api.advance('approach')).issue,expected)
    if(expected)assert.deepEqual([f.ops,f.moves],[[],[]])
    else assert.equal(f.ops[0],'open')
  }
})

check('one fresh placement before approach, rebind only to the actual apron',async()=>{
  for(const initial of ['loading','ready']){
    const f=fixture({task:disposable,initial,wire:true})
    const r=await f.api.advance('approach')
    assert.equal(r.issue,null)
    assert.equal(r.cohort,'fresh')
    assert.deepEqual(f.ops,['self'])
    for(const invalid of [{wrongApron:true},{third:true},{warning:true},{noMap:true}]){
      const blocked=fixture({task:disposable,initial,...invalid})
      if(invalid.noMap||invalid.warning)assert.ok((await blocked.api.advance('approach')).issue)
      else{
        assert.equal(blocked.api.report().issue,'origin')
        await assert.rejects(blocked.api.advance('approach'),/sequence/)
      }
      assert.deepEqual(blocked.moves,[])
    }
  }
})

check('E804 keeps guarded history and real choices across the signed exterior re-load',async()=>{
  const login=receipt(44)
  login.commands[2].wide[0]='@spam:expertise_reset_from_changes'
  for(const retire of [false,true]){
    const f=fixture({task:disposable,initial:'ready',wire:true,notice:login,retire})
    assert.equal(f.api.boarding(),false)
    assert.equal((await f.api.advance('approach')).cohort,'fresh')
    assert.deepEqual(f.ops,['self'])
    const b=fixture({task:disposable,initial:'ready',notice:choice(45),retire})
    assert.equal((await b.api.advance('approach')).issue,'dialog-blocked')
    assert.deepEqual(b.ops,[])
  }
  const repeated=fixture({task:disposable,initial:'ready',retire:'twice'})
  assert.equal(repeated.api.report().issue,'changed-lifetime')
  assert.deepEqual(repeated.ops,[])
})
