// C1176 P13 only. One C766 task, one existing World and its current peer.
// The supervisor verifies the immutable A766 chain, including both transfer
// markers for Chronicles. No raw recipient, command, item or target input.
import {createHash} from 'node:crypto'
import {isDeepStrictEqual as same} from 'node:util'
import {loginPages} from './login423.mjs'
import {pools6} from './medic725.mjs'
import {tradeEvent} from './swg_test_studio/trade_wire.mjs'
import {observe1176,mission367,vendor219} from './batch_adapters1176.mjs'

const home='terrain/tatooine.trn',away='terrain/corellia.trn'
import release,{current1198,ENT,SHOP} from './release1198.mjs'
const player=release.player_utility
const native='154056d8f5b0ffef927bf6442fc507421defa7d48d4c0e6c8e337e4815ed224e'
const off='3a89e0ffdc99c52b545698163b4df440231eb717cccfdf248f4d777feb16385f'
import {planFor} from './release1198.mjs'
const indexed=new Set(['object','details','baselines','motion','transform','cell','appearance','parent'])
const paths=['object/tangible/terminal/shared_terminal_mission_entertainer.iff',
  'object/tangible/mission_bag/shared_mission_bag.iff','object/player/shared_player.iff']
const taskKeys='id attempt kind plan_kind tester mode slot scene expires profile actor_binding scope766 scope setup build player_utility generation digest'
const boardReceipt='status recipe actor attempt generation nonce request_sha observed_ms scene parent target '+
  'actor_xyz target_xyz world_xyz target_world_xyz range posture level solo profession specialty template'
const sha=v=>createHash('sha256').update(v).digest('hex')
const hex=(x,n=64)=>typeof x==='string'&&x.length===n&&/^[0-9a-f]+$/.test(x)&&!/^0+$/.test(x)
const exact=(v,k)=>v&&Object.getPrototypeOf(v)===Object.prototype&&same(Object.keys(v).sort(),k.split(' ').sort())
const present=o=>o?.present===true&&o.ready===true
class Invalid extends Error{}
const need=(v,msg='scope')=>{if(!v)throw new Invalid(msg)}
const pause=ms=>new Promise(resolve=>setTimeout(resolve,ms))
const clean=code=>typeof code==='string'&&/^[a-z][a-z0-9-]{0,47}$/.test(code)?code:'unverified'
const attempts=new Set()

export function bindBatch1176(task,profile,{EntityIndex,reader,messages},window){
  const plan=planFor(task?.id)
  need(plan&&['vendor','terminal'].includes(plan.adapter))
  const shop=plan.adapter==='vendor',actor=profile?.characterId
  need(exact(task,taskKeys)&&task.scope766==='C766AUTO'&&task.plan_kind==='protocol'&&
    task.kind==='ordinary'&&task.scene==='tatooine'&&task.build===native&&task.setup===off&&
    current1198(task)&&hex(player)&&hex(release.auto766)&&/^qa(0[1-9]|10)$/.test(task.slot)&&
    hex(task.attempt,32)&&[task.profile,task.scope,task.generation,task.digest].every(x=>hex(x))&&
    !attempts.has(task.attempt)&&exact(profile,'characterId scene username')&&profile.scene===task.scene&&
    typeof actor==='string'&&/^[1-9][0-9]{0,18}$/.test(actor)&&BigInt(actor)>1n&&BigInt(actor)<2n**63n&&
    task.actor_binding===sha(JSON.stringify(['object',actor]))&&
    sha(JSON.stringify(profile,Object.keys(profile).sort()))===task.profile&&
    exact(window,'start end source')&&typeof window.source==='string'&&window.source.length<=65536)
  const {start,end}=window,source=Buffer.from(window.source,'base64')
  need(source.toString('base64')===window.source&&sha(source)===plan.proof.source_sha&&
    [start,end,task.expires,task.expires*1000].every(Number.isSafeInteger)&&
    start<=Date.now()&&Date.now()<end&&end===Math.min(start+180000,task.expires*1000),'window')
  attempts.add(task.attempt)
  const original=Object.freeze({...task}),order=[
    'bind',...(shop?['catalog']:[]),...plan.steps.flatMap(k=>['intent-'+k,k]),'finish']
  const resolve=new Map(paths.map(p=>[reader.opcode(p),p]))
  const pages=loginPages({expertiseReset:true,training915:!shop})
  const views=new Set([reader.opcode('BaselinesMessage'),reader.opcode('DeltasMessage')])
  const base=reader.opcode('BaselinesMessage')
  const pageOps=new Set(['SuiCreatePageMessage','SuiUpdatePageMessage','SuiForceClosePage'].map(reader.opcode))
  let origin,bus,index,epoch=0,scene=null,owner,ready=false,server=false
  let retired,frames,buffered,ownerBase,api,receipt,setupSha,bound=false
  let busy=false,cursor=0,stopped=false,finished=false,issue=null
  let pending,grant,deadline,command,queued,last=start
  function fail(reason){issue??=clean(reason)}
  function active(){
    const now=Date.now()
    if(now<last||now>=end)fail('expired')
    last=now
    return !issue&&!stopped&&!finished&&same(original,task)
  }
  function valid(){
    need(active(),issue??'inactive')
  }
  function current(){
    const me=index.get(actor),self=owner.current(),hp=me?.attributes?.values?.[0]
    const alive=Number.isInteger(hp)&&hp>0&&me.posture===0
    const clear=!pages.blocked()&&!issue&&!stopped&&
      (!pages.pending()||pages.diagnostic()?.callback==='veteran'&&pages.diagnostic()?.reason===null)
    return {...self,actor,peer:origin,index,retired,terminal:receipt,epoch,scene,
      ready:ready&&server&&!!bus&&self.ready&&self.scene===scene&&me?.parent===self.parent&&
        same(me?.position,self.position),alive,clear,no_transfer:!issue}
  }
  function eligible(){
    if(!owner||!bus||scene!==(shop?away:home))return false
    const s=current()
    return s.ready&&s.alive&&s.clear&&s.connected&&s.ordinary===true&&s.combat===false&&
      s.piloting===false&&s.posture===0&&s.parent===receipt.parent
  }
  // Only the typed E1162 serializers have a path to this bus. Bind each
  // operation to exactly one enqueue. The catalog consists of 12 distinct
  // non-mutating requests, each sequenced after its corresponding reply.
  function forward(packet){
    valid()
    need(bound&&busy&&command&&!queued&&eligible()&&Buffer.isBuffer(packet),'output')
    const op=packet.readUInt32LE(2)
    if(command==='purchase'||command==='use'){
      need(!grant&&!pending&&op===0x7ca18726&&packet.length===16&&
        packet.readUInt16LE(14)===(command==='purchase'?69:21),'choice')
    }else{
      const code=packet.readUInt32LE(10)
      need(op===0x80ce5e46&&String(packet.readBigInt64LE(14))===actor&&
        (command==='list'?!pending&&!grant&&packet.length===36&&code===245&&
          String(packet.readBigInt64LE(28))===receipt.target:
         command==='menu'?code===326:['open','examine'].includes(command)&&code===278),'packet')
    }
    queued=true
    return bus.send(packet)===true
  }
  function output(name,fn){
    valid()
    need(!command&&eligible(),'eligibility')
    command=name;queued=false
    try{
      const out=fn()
      need(queued&&!issue,'not-enqueued')
      return out
    }finally{command=undefined}
  }
  function authorization(request){
    valid()
    need(pending&&pending.step===command&&same(pending,request)&&
      same(grant,{...pending,approved:true}),'decision')
    const approval=grant
    pending=grant=undefined
    return approval
  }
  function listIntent(){
    return {step:'list',attempt:task.attempt,digest:task.digest,generation:task.generation,
      setup_sha:setupSha,proof:api.inspect1176()}
  }
  function newScene(packet,e){
    need(!bound&&cursor===0&&!command&&epoch<2&&
      e.scene===(epoch===0||!shop?home:away),'scene')
    epoch++;scene=e.scene
    ready=server=ownerBase=false
    bus=api=undefined
    index=new EntityIndex(value=>resolve.get(value)??value)
    retired=new Set();frames=[];buffered=0
    owner=observe1176(actor,scene===away,{EntityIndex,reader,messages},true)
    owner.receive(packet)
    if(!shop){
      api=mission367({task,actor,index,reader,current,send:forward,
        guard:t=>same(t,original)&&authorization(listIntent()).approved===true})
      api.receive(packet,e)
    }
  }
  function raw(packet,e,peer){
    if(stopped||issue||finished)return
    try{
      valid()
      need(peer&&typeof peer==='object'&&(!origin||peer===origin),'peer')
      origin??=peer
      need(!tradeEvent(packet),'transfer')
      const op=packet.readUInt32LE(2)
      if(pageOps.has(op)){
        need(e&&['page','pageClose'].includes(e.type),'page')
        pages.receive(e,!bound)
        if(bound||pages.blocked()&&!pages.settling())fail('dialog')
        return
      }
      if(e?.type==='scene')return newScene(packet,e)
      if(e?.type==='logout')return fail('closed')
      if(!epoch)return
      if(e?.type==='serverReady')server=true
      const self=views.has(op)&&String(packet.readBigInt64LE(6))===actor
      const removing=e?.type==='object'&&e.id===actor&&!e.present
      // Destruction in a genuine pre-setup handoff cannot carry observations
      // into the next scene. A subsequent creation in this epoch is invalid.
      if(removing&&!bound){retired.add(actor);index.apply(e);owner.stop();return}
      if(retired.has(actor)&&!bound){
        need(!(e?.id===actor&&e.type==='object'&&e.present),'replacement')
        return
      }
      owner.receive(packet)
      need(!owner.hazard(),owner.hazard()??'self')
      if(self&&packet[18]===6){
        const fields=pools6(reader,new reader.Reader(packet.subarray(23)),op!==base,base)
        e={type:'details',id:actor,fields}
      }
      if(indexed.has(e?.type)){
        if(e.type==='object'&&(!e.present||index.get(e.id)?.present))retired.add(e.id)
        need(index.apply(e)||['motion','transform'].includes(e.type),'index')
      }
      if(!shop){
        api.receive(packet,e)
        if(api.status().issue)fail(api.status().issue)
      }else if(scene===away){
        if(api)api.receive(peer,packet)
        else if((self&&packet[18]===1)||op===0xf3f12f2a){
          // Only this final Corellia epoch's owner package and stale price
          // identifiers are needed by the adapter before its first bind.
          if(self&&op===base)ownerBase=true
          buffered+=packet.length
          need(buffered<=1048576&&frames.length<1024,'setup-stream')
          frames.push(Buffer.from(packet))
        }
      }
    }catch(e){fail(e instanceof Invalid?e.message:api?.status()?.issue??'frame')}
  }
  function state(e){
    if(stopped||finished||e?.type!=='state')return
    if(e.phase==='loading')ready=false
    if(e.phase==='ready'){
      if(!server||e.scene!==scene)fail('readiness')
      ready=true
    }
    owner?.state(e)
  }
  function bind(busValue){
    if(stopped||finished)return
    if(!ready||bus||!origin||busValue?.peer!==origin||
      typeof busValue.next!=='function'||typeof busValue.send!=='function')return fail('binding')
    bus=busValue
  }
  async function wait(predicate,reason){
    while(active()&&performance.now()<deadline){
      if(predicate())return
      await pause(30)
    }
    need(false,issue??(typeof reason==='function'?reason():reason))
  }
  async function setup(data){
    need(exact(data,'op assignment serial raw sha256')&&typeof data.raw==='string'&&
      data.raw.length<=5464,'receipt')
    const bytes=Buffer.from(data.raw,'base64')
    need(bytes.toString('base64')===data.raw&&bytes.length<=4096&&sha(bytes)===data.sha256,'receipt')
    const row=JSON.parse(bytes.toString('ascii'))
    need(row.status==='ready'&&row.recipe===task.mode&&row.actor===actor&&row.attempt===task.attempt&&
      row.generation===task.generation&&hex(row.request_sha)&&hex(row.nonce,32)&&row.nonce!==task.attempt&&
      Number.isSafeInteger(row.observed_ms)&&start<=row.observed_ms&&row.observed_ms<=Date.now(),'receipt')
    receipt=row;setupSha=data.sha256
    if(!shop){
      need(exact(row,boardReceipt),'receipt')
      await wait(()=>eligible()&&api?.status().ready,
        ()=>api?.status().waiting??'terminal-not-ready')
    }else{
      await wait(()=>eligible()&&ownerBase&&[actor,row.target,row.parent,row.building,row.bag,...row.stacks.map(a=>a.id)]
        .every(k=>present(index.get(k)))&&row.stacks.every(s=>index.get(s.id).count===s.count)&&
        [actor,row.bag].every(k=>[...index.children(k)].every(present)),'vendor-not-ready')
      api=vendor219({task,actor,peer:origin,wire:messages,reader,current,
        accept:(t,p,r,h)=>active()&&p===origin&&same(t,original)&&
          (!bound&&r===null&&h===null||same(r,receipt)&&h===setupSha),
        approve:authorization,
        next:()=>{need(active()&&busy&&['open','examine'].includes(command),'sequence');return bus.next()},
        send:(p,packet)=>{need(p===origin,'peer');return forward(packet)}})
      for(const p of frames)api.receive(origin,p)
      frames=[];buffered=0
      api.bind(row,bytes)
    }
    bound=true
    return {bound:true}
  }
  async function catalog(){
    output('menu',()=>api.requestMenu(13))
    await wait(()=>api.status().phase==='converse','converse')
    output('open',api.open)
    await wait(()=>api.progress()==='examine','offers')
    for(let i=0;i<10;i++){
      output('examine',api.examine)
      await wait(()=>api.status().manuals.length===i+1,'price')
    }
    const {manuals,holocrons,phase}=api.status()
    need(phase==='catalogued','catalog')
    return {manuals,holocrons}
  }
  async function intent(step){
    need(!pending&&!grant&&eligible(),'decision-state')
    if(step==='use'){
      output('menu',()=>api.requestMenu(14))
      await wait(()=>api.status().phase==='usable','item-menu')
    }
    pending=shop?api.inspect1176(step):listIntent()
    return {...pending}
  }
  async function decide(op,approval){
    need(pending?.step===op&&same(approval,{...pending,approved:true})&&eligible(),'decision')
    grant={...approval}
    if(op==='list')return output(op,api.request)
    output(op,api[op])
    const progress=op==='purchase'?'paid':'settle'
    await wait(()=>api.progress()===progress,op==='purchase'?'payment':'consumption')
    api[progress]()
    return api.status()
  }
  async function finish(){
    need(bound&&!pending&&!grant&&eligible(),'finish')
    if(!shop){
      // Stop after the first unambiguous rows. Do not resend or wait for
      // different amounts when a displayed payment misses the expected band.
      while(active()&&performance.now()<deadline&&!api.observed1176())await pause(30)
    }
    valid()
    const result=api.finish()
    finished=true
    return result
  }
  async function advance(data){
    const op=data?.op,expected=cursor+1
    const known=['bind','catalog','intent','list','purchase','use','finish'].includes(op)
    try{
      valid()
      need(!busy&&known&&expected===data.serial&&cursor<order.length&&data.assignment===original.digest&&
        (op==='intent'?'intent-'+data.step:op)===order[cursor],'order')
      busy=true
      deadline=performance.now()+Math.min(op==='catalog'?30000:15000,end-Date.now()-250)
      need(deadline>performance.now(),'expired')
      let value
      if(op==='bind')value=await setup(data)
      else{
        need(exact(data,'op serial assignment'+(op==='intent'?' step':op==='catalog'||op==='finish'?'':' approval')),'frame')
        if(op==='intent')value=await intent(data.step)
        else if(op==='catalog')value=await catalog()
        else if(op==='finish')value=await finish()
        else value=await decide(op,data.approval)
      }
      need(!issue&&!stopped&&!grant,'incomplete')
      cursor++
      return {serial:expected,op,value}
    }catch(e){
      fail(e instanceof Invalid?e.message:api?.status()?.issue??'unverified')
      return {serial:expected,op:known?op:'invalid',value:{issue}}
    }finally{busy=false}
  }
  function stop(){
    stopped=true
    bus=pending=grant=frames=undefined
    owner?.stop()
  }
  return Object.freeze({raw,state,bind,advance,stop,
    boarding:()=>!stopped&&!finished&&!bound&&cursor===0&&!issue,
    clockPending:()=>!ready||!bus||!index?.get(actor)?.ready,
    arrival:e=>!bound&&epoch===2&&e.scene===(shop?away:home)&&!issue})
}
