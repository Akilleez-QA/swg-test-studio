// Authorized continuation edition. Keep the sealed C659 worker, its ordinary
// guards and its only transfer, without accepting a probe as a fresh receipt.
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
import {registerHooks} from 'node:module'
import {loginPages} from './login423.mjs'

// Keep the two module caches disjoint. Only the new fixed worker URL
// recognizes a carry, and it cannot accept the already spent link.
const carry=new URL(import.meta.url).search==='?carry745'
const version=carry?'?carry745':'?link715'
function edition(){
  const raw=readFileSync(new URL('./scout_worker659.mjs',import.meta.url),'utf8')
  if(createHash('sha256').update(raw).digest('hex')!=='2c28f3cccfa5a36041c0a1d7b3e78aa01c58d693b7cc9ea2c9b6c35b4a15f2eb')
    throw Error('Unverified C659 worker')
  const text=raw.replaceAll('?gloves659',version)
  // The sealed loader's change() rejects missing or repeated insertion points.
  return text.replace('  const code=new Map',`
  session=change(session,'return Object.freeze({raw,receive,bind,stop,advance,site589})',
    'return Object.freeze({raw,receive,bind,stop,advance,site589,'+
    'instant:()=>({...status(),safe:!stopped&&client.healthy()})})')
  clothing="import {original672} from './scout_original672.mjs'\\n"+clothing
  clothing=change(clothing,'  function stop(){stopped=true;base.stop()}',
    '  const original=original672(task,actor,entities,templates,retired,base.instant)\\n'+
    '  function stop(){stopped=true;base.stop();original.event()}')
  clothing=change(clothing,'    base.raw(packet,event)','    base.raw(packet,event);original.event()')
  clothing=change(clothing,'    base.receive(e)','    base.receive(e);original.event(e)')
  clothing=change(clothing,"stage.action==='probe'","stage.action==='${carry?'carry':'link'}'")
  clothing=change(clothing,'    seen.add(key)','    seen.add(key)\\n    if(view)await original.wait(item)')
  clothing=change(clothing,"return {issue:'unverified'}",
    "return data.op==='original'?{issue:'unverified',reason:original.reason()}:{issue:'unverified'}")
  const code=new Map`)
}
const url=new URL('./scout_worker659.mjs'+version,import.meta.url).href
const source=edition()
const hook=registerHooks({load(name,ctx,next){
  if(name===url)return {format:'module',source,shortCircuit:true}
  return next(name,ctx)
}})
let loaded
try{loaded=await import(url)}finally{hook.deregister()}
export const {extend645}=loaded

// No replies or dismissals. Keep IDs private and permanently out of the armor
// channel even when the server closes a page before its creation is observed.
function promptReason(d) {
  if(d?.callback==='veteran'&&!d.reason)return 'prompt-choice'
  switch(d?.reason){
    case 'consequential':return 'prompt-consequential'
    case 'unknown-callback':case 'unknown-or-interactive':case 'mixed-subscriptions':
    case 'no-subscription':return 'prompt-unknown'
    case 'unbound-update':case 'stale-or-duplicate':return 'prompt-stale'
    case 'changed-page':return 'prompt-changed'
    case 'object-associated':case 'range-associated':case 'location-associated':return 'prompt-associated'
    case 'unsupported-decode':case 'template-mismatch':case 'subscription-shape':return 'prompt-unsupported'
    default:return 'prompt'
  }
}

export function scoutPeer715(task,actor,Index,reader,sui){
  const peer=loaded.scoutPeer659(task,actor,Index,reader,sui)
  const notices=loginPages(),prior=new Set(),passive=new Set()
  let startup=true,blocked
  function block(reason){
    blocked??=reason
    peer.stop()
  }
  const create=reader.opcode('SuiCreatePageMessage'),update=reader.opcode('SuiUpdatePageMessage')
  function raw(packet,e){
    const op=packet.length>=6&&packet.readUInt32LE(2)
    if((op===create||op===update)&&(e?.type!=='page'||e.update!==(op===update)))
      return block('prompt-unsupported')
    peer.raw(packet,e)
  }
  function receive(e){
    if(e.type!=='page'&&e.type!=='pageClose')return peer.receive(e)
    if(!Number.isInteger(e.page)||e.page<0||e.page>0x7fffffff)return block('prompt-unsupported')
    if(!startup){
      if(!prior.has(e.page))return peer.receive(e) // stock correlated armor checks
      if(e.type==='pageClose'&&passive.delete(e.page))return
      return block('prompt-stale')
    }
    prior.add(e.page)
    if(prior.size>1024)return block('prompt-unsupported')
    try{
      const accepted=notices.receive(e,true)
      if(e.type==='pageClose'){
        passive.delete(e.page)
        return
      }
      const d=notices.diagnostic()
      // A list of reminder choices is not a display-only message, even if
      // the general-purpose notice reader recognizes its producer.
      if(!accepted||!d?.inert||notices.pending()||notices.blocked()||
          !['display','quest'].includes(d.callback))return block(promptReason(d))
      passive.add(e.page)
    }catch{block('prompt-unsupported')}
  }
  async function advance(data,authorize){
    const {op}=data
    if(op!=='original'&&op!=='status')startup=false
    const result=blocked?null:await peer.advance(data,authorize)
    if(!blocked)return result
    if(op==='original')return {issue:'unverified',reason:blocked}
    if(op==='status')return {issue:'unavailable',no_open_prompts:false,eligible:false}
    return {issue:'unverified'}
  }
  return Object.freeze({...peer,raw,receive,advance})
}
