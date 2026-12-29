// One fresh C766AUTO wearer. No historical role, recovery stage, or disposal.
import {createHash} from 'node:crypto'
import {registerHooks} from 'node:module'
import {readFileSync} from 'node:fs'
const path=name=>new URL(name,import.meta.url)
const sha=text=>createHash('sha256').update(text).digest('hex')
const need=ok=>{if(!ok)throw Error('Unverified fresh Scout controls')}
const hex=(s,n=64)=>typeof s==='string'&&s.length===n&&/^[0-9a-f]+$/.test(s)&&!/^0+$/.test(s)
const id=s=>typeof s==='string'&&/^[1-9][0-9]{0,18}$/.test(s)&&BigInt(s)>1n&&BigInt(s)<2n**63n
const pinned=(file,digest)=>{
  const src=readFileSync(path(file),'utf8')
  need(sha(src)===digest)
  return src
}
function replace(text,a,b){
  need(text.split(a).length===2)
  return text.replace(a,()=>b)
}
function splice(text,a,b,body){
  const first=text.indexOf(a),last=text.indexOf(b,first)
  need(first>=0&&last>first)
  return replace(text,text.slice(first,last),body)
}

// Preserve the original independently checked command completions,
// parent/lifetime tests, strict Prompt and raw Examine implementations.
async function edition(){
  const armor='./swg_test_studio/armor236.mjs', session='./scout_worker400.mjs', pages='./scout_worker715.mjs'
  let proof=pinned(armor,'8efd02a374a432c2b0106f5de0288df80f95532da1af64d9a621a3e47a9fefd3')
  proof=replace(proof,"pin.tester==='W7'&&pin.slot==='eta'","['W2','W3','W7','W8'].includes(pin.tester)&&/^qa(0[1-9]|10)$/.test(pin.slot)")
  proof=replace(proof,"supportsScout236(pin.piece)","pin.piece==='gloves_camo'")
  proof=replace(proof,"tag('W3-1002-scout:70e:W7:eta:'+actor)","tag(JSON.stringify(['object',actor]))")
  proof=replace(proof,"linked?'eta'","linked?'wearer'")
  // The prompt is a fresh stock message on the one outstanding transfer.
  // A ranged position or different item cannot authorize the ordinary Yes.
  proof=replace(proof,"e.template==='Script.messageBox'&&",`
    e.template==='Script.messageBox'&&Array.isArray(e.location)&&e.location.length===3&&
    [0,1,2].every(i=>e.location[i]===Math.fround(3.4028234663852886e38))&&`)
  proof=splice(proof,"  async function action(stage,v)","  return Object.freeze({raw,receive,stop",`
  async function equip(v) {
    const report={action:'worn',piece:pin.piece,item:v.item,previous:v.receipt}
    if (running||!valid()||refs)return {issue:'unavailable'}
    running=true
    let checkpoint='entry'
    try{
      need(v.action==='setup'&&v.piece===pin.piece&&digest(v.receipt)&&digest(v.item)&&
           v.type===1&&v.faction===-615855020&&v.level===90&&v.pending===true&&
           v.no_trade===true&&!open.size,'stage')
      piece=v.item
      const view=snapshot(false)
      need(refs.bag===v.bag&&view.no_children===true,'bag')
      previous={parent:refs.bag,arrangement:-1}
      report.before=await inspect(false)
      need(report.before.link==='pending'&&report.before.no_trade,'pending')
      await requireApproval(report,false,'transfer')
      need(!open.size,'page-open')
      active={expectPage:true,results:new Map()}
      report.transfer_attempted=true
      checkpoint='transfer-send'
      const seq=ops.equip(refs.id,pin.piece)
      checkpoint='transfer-wait'
      try{await completion(seq,()=>!!active.page)}
      finally{
        report.command=active.results.has(seq)?(active.results.get(seq)===0?'accepted':'refused'):'unknown'
        report.page_seen=!!active.page
      }
      checkpoint='ownership'
      snapshot(false)
      checkpoint='prompt'
      const page=active.page,reply=prompt(page,refs.id,true,sui)
      checkpoint='answer-gate'
      const pageTag=tag(pin.attempt+':'+page.page)
      await requireApproval(report,false,'answer',{page:pageTag,reply:'Yes'})
      need(open.size===1&&open.has(page.page),'page-changed')
      checkpoint='answer-send'
      active.answered=true
      active.destination=pin.actor
      active.arrangement=index
      report.answer_attempted=true
      need(ops.answer(page.page,reply.index,reply.values)!==false,'answer')
      open.delete(page.page)
      report.page=pageTag
      report.reply='Yes'
      report.prompt_binding=page.object==='0'?'correlated':'object'
      checkpoint='regular-parent'
      await wait(()=>active.moved)
      const after=snapshot(true)
      previous={parent:refs.t.parent,arrangement:refs.t.arrangement}
      report.regular_slots=[...after.regular_slots]
      checkpoint='worn-examine'
      report.after=await inspect(true)
      need(report.after.link==='wearer'&&report.after.no_trade&&valid()&&!open.size,'wearer')
      return {...report,wearer_matches:true,no_trade:true,no_open_prompts:true,
              no_transfer:true,exclusive_clean_ordinary:true}
    }catch(err){
      const detail=['association','callback','buttons','response','sequence','command','page-changed',
        'ownership','lifetime','unsafe','pending','wearer','incomplete','authorization'].includes(err?.message)
          ?err.message:'unknown'
      stop()
      return {...report,issue:'unverified',checkpoint,detail}
    }
    finally{active=null}
  }
`)
  proof=proof.slice(0,proof.indexOf('cancel:v=>'))+'equip})\n}'
  need(proof.endsWith('healthy:valid,equip})\n}'))
  let base=pinned(session,'e59b31853f952d27a44d21a87ae9b274922318842beaf8943ff43b23048e5270')
  // The same CREO6 collection layouts used by owner289.collection and
  // equipment484. Step over each complete sibling before reading field 2.
  // Do not change the shared decoder or use a projection to fill missing data.
  const combat='./comm_client289.mjs'
  let stream=pinned(combat,'f2fa58baaf0c441f37bc25a2bfda59adafe53d386f2f79b96e297daed6b7edb2')
  stream=replace(stream,'else if(delta&&f===23&&equipment){',`
    else if(delta&&[3,5,6,7].includes(f)){
      const n=r.u32();r.u32()
      need(n>0&&n<=1024)
      for(let j=0;j<n;j++){
        const op=r.byte();need(op<=2)
        if(f===7){r.text();r.text();r.text();r.take(16)}
        else if(op!==2)r.take(f===6?4:8)
      }
    }
    else if(delta&&f===33){
      const n=r.u32()
      need(n>0&&equipment(r,n)===true)
    }
    else if(delta&&f===23&&equipment){`)
  stream=replace(stream,'delta&&i===count-1&&r.pos<r.packet.length',
                         'delta&&f===26&&i===count-1&&r.packet.length-r.pos>=9')
  base=replace(base,"from './comm_client289.mjs'","from './comm_client289.mjs?fresh766'")
  base=replace(base,"from './swg_test_studio/armor236.mjs'","from './swg_test_studio/armor236.mjs?fresh766'")
  base=replace(base,"task.mode!=='scout236'","task.mode!=='scout1002'")
  base=replace(base,"import {scoutSite589} from './site589.mjs'","import {skipEquipment484} from './equipment484.mjs'")
  base=replace(base,'combat6(new reader.Reader(packet.subarray(23)),op===delta)',
    'combat6(new reader.Reader(packet.subarray(23)),op===delta,(r,count)=>skipEquipment484(r,base,count))')
  for(const part of [',site=scoutSite589(actor)','site.scene(e)','site.observe(e,entities.get(actor),accepted)',
                     "store:(...a)=>bound.store(...a),","'store',"])base=replace(base,part,'')
  // Retain the first actual invalidating condition. A later packet cannot
  // clear a lifetime, command map, combat or transfer failure.
  base=replace(base,'let combatOwner,combatValue','let combatOwner,combatValue,ownerFault')
  base=replace(base,'const lostCombat=()=>{','const lostCombat=(why="owner-lifetime")=>{ownerFault??=why;')
  base=replace(base,'const value=combat6(', 'let value;try{value=combat6(')
  base=replace(base,'          if(op===base){',`
          }catch{return lostCombat(op===base?'combat-baseline':'combat-delta')}
          if(op===base){`)
  base=replace(base,'projected!==value)return lostCombat()',"projected!==value)return lostCombat('combat-conflict')")
  base=replace(base,'catch{lostCombat()}',"catch{lostCombat('owner-frame')}")
  base=replace(base,'await loaded(()=>status().eligible)\n      return status()',`await loaded(()=>status().eligible)
      const row=status()
      if(!row.eligible){
        const me=entities.get(actor)
        row.reason=modeError||ownerFault||(transfer?'transfer':!bound?'not-bound':!seenScene?'scene':
          stopped||!client.healthy()?'stopped':!protectedEntity(me)?'owner-lifetime':
          me.parent!=='0'?'parent':![0,8].includes(me.posture)?'posture':
          row.ordinary!==true?'mode-missing':!row.direct?'inventory':
          !row.combat_known?'combat-missing':row.in_combat?'combat-active':
          !row.no_open_prompts?'prompt':'unavailable')
      }
      return row`)
  base=replace(base,'    const target=candidates[0]',`
    const target=candidates[0]
    if(container.id!==armed.bag||target.template!=='armor_scouttrooper_gloves_camo_04_01')return
    const wornName=actorLife.customName||bound.name
    if(typeof wornName!=='string'||!wornName.trim()||wornName.startsWith('@')||
       (actorLife.customName&&bound.name&&actorLife.customName!==bound.name))return`)
  base=splice(base,'    if(retiring&&','    if(!armed){','')
  base=splice(base,'    if(retiring)return','  function bind({armor})',`
    if(op!=='worn'||armed||busy||!status().eligible||typeof authorize!=='function')return {issue:'unavailable'}
    busy=true
    armed=Object.freeze({...stage})
    grant=authorize
    try{
      await loaded(()=>current(armed.item))
      return await client.equip(armed)
    }finally{grant=null;busy=false}
  }
`)
  base=base.slice(0,base.indexOf('  function site589()'))+'  return Object.freeze({raw,receive,bind,stop,advance})\n}'
  // Same passive-login recognition, no reply, no dismiss, no old page reuse.
  let notices=pinned(pages,'0a7538a6c4659da07d22ef2ab321a9e1e87d1e2fa111fa8b84eef59dc57890cb')
  notices="import {loginPages} from './login423.mjs'\nimport {scoutPeer236 as peer766} from './scout_worker400.mjs?fresh766'\n"+
    notices.slice(notices.indexOf('function promptReason(')).replace('loaded.scoutPeer659(', 'peer766(')
  // Only the complete, independent veteran list may remain unanswered.
  // no_open_prompts refers to the armor channel. Report an outstanding
  // reminder separately, never forward its ID or controls to that channel.
  notices=replace(notices,'const notices=loginPages(),',
                  'const notices=loginPages({serverClose:true,expertiseReset:true}),')
  // Close-before-create is stale even when it races the equip response.
  notices=replace(notices,'if(!prior.has(e.page))return peer.receive(e)',`
      if(!prior.has(e.page)){
        // A late display is never a candidate for the item. Preserve its
        // identity across closes. Unknown choices and updates still stop.
        if(e.type==='page'){
          if(channel.has(e.page))return block('prompt-stale')
          const handler=e.commands?.[0]?.narrow?.[2]
          if(handler!=='handleEquipBioLinkSui'){
            const passivePage=loginPages({expertiseReset:true})
            if(e.update!==false||!passivePage.receive(e,true)||!passivePage.diagnostic()?.inert||
               !notices.receive(e,true)||prior.size>=1024)return block('prompt-unrelated')
            if(handler==='handleSUI'){
              if(expertiseSeen)return block('prompt-stale')
              expertiseSeen=true
            }
            prior.add(e.page)
            passive.add(e.page)
            return
          }
          channel.add(e.page)
        }
        if(e.type==='pageClose'){
          prior.add(e.page)
          if(prior.size>1024)return block('prompt-unsupported')
        }
        return peer.receive(e)
      }`)
  notices=replace(notices,'  let startup=true,blocked',`
  const channel=new Set()
  let startup=true,blocked,reminder,expertiseSeen=false
  const independent=()=>reminder!==undefined&&notices.pending()
  const observed=row=>independent()?{...row,veteran_unanswered:true}:row
  const obstacle=()=>blocked||(notices.blocked()?promptReason(notices.diagnostic()):
    notices.pending()&&!independent()?'prompt-choice':null)`)
  notices=replace(notices,"if(e.type==='pageClose'&&passive.delete(e.page))return",`
      if(e.type==='pageClose'&&e.page===reminder&&independent()){
        notices.receive(e,false)
        return
      }
      if(e.type==='pageClose'&&passive.delete(e.page))return`)
  notices=splice(notices,'      if(!accepted||','      passive.add(e.page)',`
      if(accepted&&e.commands?.[0]?.narrow?.[2]==='handleSUI')expertiseSeen=true
      if(!accepted){
        if(e.page===reminder||!['consequential','unknown-callback'].includes(d?.reason))block(promptReason(d))
        return
      }
      // pending() can first become true only after noticeStream verified
      // the complete producer. While pending, diagnostic() continues to
      // describe that list even for other accepted startup displays.
      if(notices.pending()){
        if(d?.callback!=='veteran'||d.template!=='list'||d.inert!==false||d.reason!==null)
          return block('prompt-choice')
        if(reminder===undefined){
          if(e.update!==false||e.template!=='Script.listBox'||d.event!=='create')
            return block('prompt-choice')
          reminder=e.page
        }
        if(e.page===reminder)return
      }else if(!d?.inert||!['display','quest','generic','chronicles'].includes(d.callback))return block(promptReason(d))
`)
  notices=splice(notices,"    if(op!=='original'","  return Object.freeze({...peer",`
    if(op==='status'){
      const row=await peer.advance(data,authorize)
      const reason=obstacle()
      const dialog=notices.summary()
      return observed(reason?{...row,eligible:false,no_open_prompts:false,reason,...(dialog?{dialog}:{})}:row)
    }
    if(obstacle())return {issue:'unavailable'}
    startup=false
    const result=await peer.advance(data,authorize)
    return blocked?{issue:'unverified',checkpoint:'channel',detail:blocked,command:result?.command}:observed(result)
  }
`)
  const modules=new Map([[armor,proof],[session,base],[pages,notices],[combat,stream]].map(([file,code])=>[path(file+'?fresh766').href,code]))
  const h=registerHooks({load(url,ctx,next){
    return modules.has(url)?{format:'module',source:modules.get(url),shortCircuit:true}:next(url,ctx)
  }})
  try{return (await import(path(pages+'?fresh766'))).scoutPeer715}finally{h.deregister()}
}
const make=await edition()
export function freshScout(task,actor,Index,reader,sui){
  need(task?.mode==='scout1002'&&task.id==='W3-1002-scout'&&task.scope766==='C766AUTO'&&
    task.kind==='ordinary'&&task.plan_kind==='protocol'&&task.scene==='tatooine'&&
    ['W2','W3','W7','W8'].includes(task.tester)&&/^qa(0[1-9]|10)$/.test(task.slot)&&
    id(actor)&&task.actor_binding===sha(JSON.stringify(['object',actor]))&&
    hex(task.attempt,32)&&['scope','digest','generation','build','profile','setup','player_utility'].every(k=>hex(task[k]))&&
    Number.isSafeInteger(task.expires)&&task.expires*1000>Date.now())
  return make({...task,piece:'gloves_camo'},actor,Index,reader,sui)
}

const worker='./swg_test_studio/parity_worker.mjs'
export function program(){
  let code=pinned(worker,'8dc04e4a64352d720af3620a7067ddc9618a07bcc68f07f57a39abf304b61a57')
  const hashes=pinned('./swg_test_studio/parity_modules.json','605d958b71f98981e9041ed1d6410bdb0ad7da2a7c372ab874103ae322d66f6e')
  code=splice(code,'import { actionClient','import { createHash',`
import {freshScout} from '../fresh_scout.mjs?observer'
import {pending766,world766} from '../fresh_input.mjs'
import {extendArmor236} from './armor236.mjs'
import {isDeepStrictEqual} from 'node:util'
const expectedHashes=${hashes}
`)
  code=splice(code, "      if (gameplay === 'compare209')", "        source=source.replace(receive,receive+' globalThis.studioGame.raw(packet);", '')
  // ClientCommandQueue.cpp increments visible commands by 32 and tags a
  // normal command with bit 30. Keep the exact sequence for the CM279.
  code=replace(code,'equip:(item,piece)=>{const seq=++this.#sequence;',
    'equip:(item,piece)=>{const seq=0x40000000|((++this.#sequence*32)&0x3fffffff);')
  code=splice(code,'              store:(item,bag)=>','              attributes:item=>','')
  code=splice(code,"      } else if (gameplay === 'direct194')",'    files.set(url.href, source)','    }\n')
  code=replace(code,'globalThis.studioGame.raw(packet);','globalThis.studioGame.raw(packet,event);')
  code=splice(code,'// A private random marker','  const target = {host:',`
async function start({root,hashes,task,profile,entry766}){
  const entry=pending766(task,entry766)
  check(isDeepStrictEqual(hashes,expectedHashes)&&root.startsWith('/')&&profile.scene==='tatooine'&&
    /^qa[0-9a-z]{13}$/.test(profile.username)&&Object.keys(profile).length===3&&
    task.profile===createHash('sha256').update(JSON.stringify(profile,Object.keys(profile).sort())).digest('hex'))
  const [{exchange},{World},entities,reader,sui]=await loadLibrary(root,expectedHashes,'scout236')
  const direct=false, flight=false
  scoutMode=true
  game=globalThis.studioGame=freshScout(task,profile.characterId,entities.EntityIndex,reader,sui)
`)
  code=splice(code,'    } else if(game?.attachComparison','  } catch { fail() }',`
    }else if(line==='leave')leave()
    else if(!stopping&&checking&&scoutGate&&line==='scout-yes')scoutGate(true)
    else if(!checking&&!stopping&&phase==='ready'&&!challenge&&line.startsWith('next ')){
      const data=JSON.parse(line.slice(5))
      check(['status','worn'].includes(data.op)&&Object.keys(data).sort().join(',')==='op,stage')
      checking=true
      game.advance(data,authorizeScout).then(result=>{
        checking=false
        if(!stopping&&!ended)mark('step',result)
      }).catch(fail)
    }else{
      check(!checking&&!stopping&&phase==='ready'&&count>0&&!challenge&&/^[a-f0-9]{32}$/.test(line))
      challenge=line
    }
`)
  code=replace(code,'source=source.replace(receive,receive+','source=world766(source).replace(receive,receive+')
  code=replace(code,'  world.start({host: target.host, gamePort: expected})',
                    '  entry(world)\n  world.start({host: target.host, gamePort: expected})')
  code=replace(code,'  stopping = true','  globalThis.studioInput766?.close()\n  stopping = true')
  code=replace(code,'  ended = true','  globalThis.studioInput766?.close()\n  ended = true')
  return code
}
if(import.meta.main){
  const source=program()
  const target=path(worker+'?fresh766').href
  const hook=registerHooks({load(url,ctx,next){
    return url===target?{format:'module',source,shortCircuit:true}:next(url,ctx)
  }})
  try{await import(target)}finally{hook.deregister()}
}
