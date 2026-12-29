// U1223 private synchronous observation only. No client-supplied server fields.
import {isDeepStrictEqual as same} from 'node:util'
import {warLedger} from '../guild1222-studio/launch1222.mjs'
import {roles,need} from './client1223.mjs'
export const request='454647b5afbacfe5e524860b6e4484d8fee7497d1513be8e759682ab205f45bb'
export const build='4fa0a8b6e3445632406015ca916496fb729b6ad8601315c8bf7542b59ce7ed88'
const common='role actor attempt generation kind war revision own enemy declared reciprocal mutual current'.split(' ')
const extra='victim warPvp grounded eligible credited before after'.split(' ')
const int=x=>Number.isSafeInteger(x)&&x>=0&&x<=2147483647
const keys=(x,k)=>x&&Object.getPrototypeOf(x)===Object.prototype&&same(Object.keys(x).sort(),k.slice().sort())
export function observer1223(task,session,port,snapshot){
  need(port.scope.request===request&&port.scope.build===build,'lease')
  const lease={request,tester:task.tester,recipe:task.recipe,attempt:task.attempt,generation:task.generation,
    build,id:roles.map(r=>task.profiles[r].characterId)}
  let armed=false,disposed=false
  const got=new Set(),facts=[]
  let serial=1,revision=-1,first,credited=false,busy=false,held=false
  function once(fn){
    try{
      need(!busy&&!disposed&&!held&&session.current(),'scope')
      busy=true
      const result=fn()
      need(!held&&session.current(),'changed')
      return result
    }catch(e){held=true;session.stop();throw e}
    finally{busy=false}
  }
  function read(r,f,kind){
    const kill=kind==='credit',other=roles.find(x=>x!==r)
    need(armed,'before-founders')
    session.consume(r,f)
    const cut=snapshot()
    need(roles.includes(r)&&serial<=3&&int(serial)&&cut.phase===[0,2,3][serial-1]&&
      cut.transition==null&&f.event?.type===kind,'stage')
    need(kill?serial===1&&!credited&&got.size===2:!got.has(r),'spent')
    const ids=session.members(cut)
    if(!first)first={...ids}
    need(same(ids,first)&&Object.values(ids).every(n=>int(n)&&n>0),'guild-drift')
    const war=ids.actor+'/'+ids.partner+'/'+serial
    const x=port.read(roles.indexOf(r),kill)
    need(keys(x,kill?[...common,...extra]:common)&&x.role===r&&x.kind===kind&&x.war===war&&
      x.actor===task.profiles[r].characterId&&x.attempt===task.attempt&&x.generation===task.generation&&
      x.own===ids[r]&&x.enemy===ids[other]&&int(x.revision)&&x.revision>=revision&&
      ['declared','reciprocal','mutual','current'].every(k=>x[k]===true),'server-identity')
    if(kill)need(x.victim===task.profiles[other].characterId&&
      ['warPvp','grounded','eligible','credited'].every(k=>x[k]===true)&&
      same(x.before,[0,0])&&same(x.after,[1,0]),'score-not-committed')
    const v=session.view(r)
    need(v.peer===f.peer&&v.epoch===f.epoch&&v.actor===f.actor&&
      same(session.members(snapshot()),ids)&&session.current(),'peer-changed')
    revision=x.revision
    if(kill)credited=true
    else got.add(r)
    const matched={...structuredClone(x),cursor:f.cursor,epoch:v.epoch,peer:v.peer}
    facts.push(matched)
    return matched
  }
  const ledger=warLedger(task,read)
  return Object.freeze({
    beforeMenu:(r,action)=>once(()=>{
      if(action!=='declare'||armed)return
      const s=snapshot()
      need(r==='actor'&&s.phase===0&&s.history.length===0&&s.transition==null,'pre-war')
      first=session.members(s)
      need(port.bind(structuredClone(lease))===true,'no-authoritative-bind')
      armed=true
    }),
    close(){if(!disposed){disposed=true;if(armed)port.close()}},
    mutual:(r,f)=>once(()=>ledger.mutual(r,f)),
    credit:(r,f)=>once(()=>ledger.credit(r,f)),
    ended:war=>once(()=>{
      const s=snapshot(),t=s.history.at(-1)
      need(got.size===2&&s.phase===serial+1&&t?.war===war&&t.kind==='ended'&&
           t.action===['accept','surrender','disband'][serial-1]&&s.transition==null,'end')
      ledger.ended(war)
      got.clear();serial++
    }),
    attribution:()=>once(()=>{
      const s=snapshot()
      if(!credited)return null
      need(!s.held&&!s.extensionHeld,'client-hold')
      const t=s.history[0]
      if(!t||t.kind!=='active'||t.action!=='offer'||!t.actor||!t.partner)return null
      return ledger.attribution(s)
    }),
    evidence:()=>structuredClone({held:held||!session.current(),facts})
  })
}
