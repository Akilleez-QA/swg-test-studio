// P09-68 only. The existing host supplies its verified current scene,
// hazard checks, Draci identity, entity lifetimes and local journal decision.
// No connection, selection, movement, SUI responses, retries or result credit.
import {createHash} from 'node:crypto'
import {isDeepStrictEqual as equal} from 'node:util'

const paths={Imperial:'quest/legacy_button_darklighter',Rebel:'quest/legacy_button_reb_darklighter'}
const file='conversation/legacy_darklighter_guard'
const terminal='object/tangible/quest/legacy_darklighter_pallet1_datapad.iff'
const lines=[['s_41','s_8'],['s_10','s_43','s_13'],['s_44','s_47'],['s_48']]
const id=v=>typeof v==='string'&&/^[1-9][0-9]{0,18}$/.test(v)&&BigInt(v)<2n**63n
const vector=v=>Array.isArray(v)&&v.length===3&&v.every(Number.isFinite)
class Block extends Error {}
const need=(ok,why)=>{if(!ok)throw new Block(why)}

// Append only to the pinned lib/world-messages.js in memory. Use its private
// command() and the invalid target default. CommandCppFuncs.cpp:8215–8248.
export function extend825(source){
  need(typeof source==='string'&&createHash('sha256').update(source).digest('hex')===
    '4ee89c325183e72a29d2c68af002e4e84b2c42888e5b6aae38c053dd3656c311','serializer')
  return source+'\n'+`
    export function abandon825(actor,sequence,route){
      const names=${JSON.stringify(paths)}
      if(typeof route!=='string'||!Object.hasOwn(names,route))throw Error('unsupported route')
      return command(actor,sequence,'abandonquest','0 '+names[route])
    }
  `
}

// NpcConversation.cpp:125–155,236–266 emits a NUL, then a single prose
// package at -1 with this bare StringId. Never match a rendered caption.
function matches(value,key){
  if(typeof value!=='string'||value.length>256||value[0]!=='\0')return false
  const n=84+file.length+key.length, pad=n%2, b=Buffer.alloc(n+pad)
  b.writeUInt16LE(pad)
  b[2]=1
  b.writeInt32LE(-1,3)
  b.writeUInt16LE(file.length,7)
  b.write(file,9)
  b.writeUInt16LE(key.length,13+file.length)
  b.write(key,15+file.length)
  return Buffer.from(value.slice(1),'utf16le').equals(b)
}

// An Examine-only seed ensures both consumed actions were added by the
// server. retrieve_item_on_item.java:49–70 can add a second notifying Use
// with a quest label. Both map to the same type, never two selections.
function offered(entries,kind){
  need(Array.isArray(entries)&&entries.length>0&&entries.length<=255,'menu')
  const ids=new Set(),use=kind==='use'
  let count=0
  for(const row of entries){
    need(Number.isInteger(row.item)&&row.item>0&&row.item<=255&&!ids.has(row.item),'menu')
    ids.add(row.item)
    if(row.type!==(use?21:26))continue
    need(row.parent===0&&row.flags===(use?3:1),'menu-disabled')
    count++
  }
  need(count>=1&&count<=(use?2:1),'menu-count')
}

// current() = {...action.read(), ...now} with actor, scene, posture, parent,
// measured draci/terminal and actual now.confirm. Menu and dialog come only
// from this module. Feed each decoded gameplay event to receive(event).
// Use action.advance(t.facts(),t.send) and stop both on either issue.
// send(packet) returns true only after a synchronous enqueue on this peer.
export function transport825({actor,route,wire,send,nextCommand,current,clock=()=>performance.now()}){
  need(id(actor)&&typeof route==='string'&&Object.hasOwn(paths,route)&&wire&&
    [send,nextCommand,current,clock].every(f=>typeof f==='function'),'binding')
  const quest=paths[route], commands=new Map(), sent=[]
  let issue=null,attempted=null,rejected=null,closed=false,inSend=false,last=-1
  let menu,menuSequence=0,phase='draci',speaker,line=0,text=false,dialog,due
  function read(){return {issue,attempted,sent:[...sent],rejected:rejected&&{...rejected}}}
  function stop(){closed=true;return read()}
  function fail(err){
    issue??=err instanceof Block?err.message:'unverified'
    closed=true
    return false
  }
  function time(){
    const t=clock()
    need(Number.isFinite(t)&&t>=last,'clock')
    last=t
    need(!menu||t<menu.due,'menu-timeout')
    need(due===undefined||t<due,'dialog-timeout')
    return t
  }
  function sample(){
    const n=current()
    need(n?.actor===actor&&n.route===route&&n.issue===null&&n.scene==='tatooine'&&
      n.ordinary===true&&n.combat===false&&n.posture===0&&!n.dialog,'current')
    return n
  }
  function target(n,kind){
    const use=kind==='use',d=use?n.terminal:n.draci
    need(d&&id(d.id)&&d.id!==actor&&Number.isSafeInteger(d.life)&&d.life>0,'target')
    if(use){
      need(d.id!==speaker.id&&n.cell===11&&d.cell===11&&id(n.parent)&&n.parent===d.parent&&
        d.template===terminal&&vector(n.local)&&vector(d.local)&&
        Math.hypot(...n.local.map((x,i)=>x-d.local[i]))<=5,'terminal')
    }else{
      need(n.parent==='0'&&d.in_range===true&&d.combat===false&&
        (!speaker||d.id===speaker.id)&&(!['start','talk'].includes(phase)||d.life===speaker.life),'draci')
    }
    return d
  }
  function menuTarget(n,kind){
    need(kind==='use'?phase==='terminal'&&n.stage==='terminal':
      kind==='converse'&&((phase==='draci'&&n.stage==='draci')||
                          (phase==='removal'&&n.stage==='removal'&&n.removed===true)),'menu-stage')
    const d=target(n,kind)
    need(!menu||(menu.id===d.id&&menu.life===d.life&&menu.kind===kind),'stale-menu')
    return d
  }
  function enqueue(bytes){
    need(!inSend&&Buffer.isBuffer(bytes)&&bytes.length>0,'dispatch')
    inSend=true
    try{need(send(bytes)===true&&!issue,'dispatch')}finally{inSend=false}
  }
  function request(kind){
    if(closed)return false
    try{
      const t=time(),n=sample(),d=menuTarget(n,kind)
      need(!menu&&!n.confirm&&menuSequence<3,'menu-repeat')
      menu={kind,id:d.id,life:d.life,sequence:++menuSequence,due:t+3500,ready:false}
      enqueue(wire.menuRequest(actor,d.id,menu.sequence,false))
      return true
    }catch(e){return fail(e)}
  }
  function receive(e){
    if(closed)return false
    try{
      need(!inSend,'interleaved')
      const t=time()
      if(!e)return true
      if(e.type==='page'||e.type==='npcInvalid')throw new Block('unexpected-dialog')
      if(e.type==='result'&&e.kind==='say'&&commands.has(e.sequence)){
        const row=commands.get(e.sequence)
        need(!row.done&&Number.isInteger(e.result)&&e.result>=0&&e.result<=8,'receipt')
        row.done=true
        if(e.result!==0){rejected={op:row.op,result:e.result};throw new Block('rejected')}
      }else if(e.type==='menu'){
        need(menu&&!menu.ready&&e.sequence===menu.sequence&&e.id===menu.id,'stale-menu')
        menuTarget(sample(),menu.kind)
        offered(e.entries,menu.kind)
        menu.ready=true
        menu.due=t+30000
      }else if(['npcStart','npcStop','npcText','npcChoices'].includes(e.type)){
        const n=sample()
        need(!dialog&&['start','talk'].includes(phase)&&n.stage===lines[line][0],'dialog-order')
        target(n,'converse')
        if(e.type==='npcStart'){
          need(phase==='start'&&e.id===speaker.id&&
            (e.name===''||e.name==='legacy_darklighter_guard'),'speaker')
          phase='talk'
        }else{
          need(phase==='talk','speaker')
          const [key,...offers]=lines[line]
          if(e.type==='npcText'){
            need(!text&&offers.length&&matches(e.value,key),'message')
            text=true
          }else{
            if(e.type==='npcChoices'){
              need(text&&offers.length&&Array.isArray(e.choices)&&e.choices.length===offers.length&&
                offers.every((value,i)=>matches(e.choices[i],value)),'choices')
            }else{
              need(!text&&!offers.length&&e.id===speaker.id&&e.final?.table===file&&
                e.final.key===key&&e.prose===''&&e.response==='','final')
            }
            dialog={speaker:speaker.id,life:speaker.life,file,key,offers}
          }
        }
      }
      return true
    }catch(err){return fail(err)}
  }
  function facts(){
    if(closed)return null
    try{
      time()
      const n={...sample()}
      if(n.draci){n.draci={...n.draci};delete n.draci.menu}
      if(n.terminal){n.terminal={...n.terminal};delete n.terminal.menu;delete n.terminal.server_notify}
      if(menu)menuTarget(n,menu.kind)
      if(n.stage==='draci'||n.stage==='removal'){
        if(menu?.ready&&menu.kind==='converse')n.draci.menu=26
        else delete n.draci
      }
      if(n.stage==='terminal'){
        if(menu?.ready&&menu.kind==='use')Object.assign(n.terminal,{menu:21,server_notify:true})
        else delete n.terminal
      }
      if(dialog){
        need(n.stage===dialog.key,'dialog-order')
        target(n,'converse')
        n.dialog={...dialog,offers:[...dialog.offers]}
        if(!dialog.offers.length){dialog=undefined;phase='terminal';due=undefined}
      }
      return n
    }catch(err){fail(err);return null}
  }
  function dispatch(c){
    if(closed)return false
    try{
      const t=time(),n=sample(),op=c.op
      attempted=op
      function sequence(){
        const number=nextCommand()
        need(Number.isInteger(number)&&number>0&&number<=0xffffffff&&!commands.has(number),'sequence')
        commands.set(number,{op,done:false})
        return number
      }
      if(op==='converse'||op==='use'){
        const d=menuTarget(n,op), use=op==='use'
        need(!n.confirm&&menu?.ready&&equal(c,{op,target:d.id,life:d.life,menu:use?21:26}),'selection')
        menu=undefined
        if(use){
          enqueue(wire.notifyMenu(d.id,21))
          phase='progress'
        }else{
          enqueue(wire.startConversation(actor,sequence(),d.id))
          if(phase==='draci'){
            speaker={id:d.id,life:d.life};phase='start';due=t+8000
          }else phase='reply'
        }
      }else if(op==='reply'){
        need(!n.confirm&&phase==='talk'&&dialog&&dialog.offers.length&&n.stage===dialog.key,'reply')
        target(n,'converse')
        need(equal(c,{op,target:speaker.id,life:speaker.life,file,key:dialog.offers[0],index:0}),'choice')
        enqueue(wire.answerConversation(actor,sequence(),0))
        line++;dialog=undefined;text=false;due=t+10000
      }else{
        need(op==='abandon'&&phase==='progress'&&n.stage==='prompt'&&n.past_900===true&&
          Number.isInteger(n.played_delta_s)&&n.played_delta_s>=930&&Number.isSafeInteger(n.revision)&&
          n.revision>=0&&equal(n.confirm,{confirmed:true,quest,revision:n.revision})&&
          equal(c,{op,quest,revision:n.revision}),'confirmation')
        target(n,'converse')
        enqueue(wire.abandon825(actor,sequence(),route))
        phase='removal'
      }
      sent.push(op);attempted=null
      return true
    }catch(err){return fail(err)}
  }
  return Object.freeze({request,receive,facts,send:dispatch,read,stop})
}
