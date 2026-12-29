// Mac Node enrollment and ordinary Test Center Terminal interaction.
// The authorized host supplies one disposable grant and one World stream per role.
import {createOrdinary,observeOrdinary} from '../disposable/fresh_create.mjs'
import {radial} from './radial.mjs'

const terminal='object/tangible/terminal/shared_terminal_character_builder.iff'
const title='Test Center Terminal'
const rootPrompt='Current Testing Options:'
const skillsPrompt='Select the desired Roadmap option'
const levelPrompt='Enter your desired level.'
const use=21
const check=value=>{if(!value)throw Error('Unsupported character setup')}

function answer(sui,wire,page,phase,level){
  const state=sui.buildPage(page,undefined,value=>value)
  const {view}=state
  const input=phase==='input'
  check(view.layout===(input?'input':'list')&&!view.disabled)
  const ok=view.buttons.filter(b=>b.role==='ok'&&!b.disabled)
  check(ok.length===1)
  const event=ok[0].event,props=state.subscriptions[event].props
  const action={event}
  if(input){
    check(view.input&&view.prompt===levelPrompt&&props.includes('txtinput.localtext'))
    action.value=String(level)
  }else{
    const root=phase==='root',label=root?'Skills':'Set Level'
    check(view.list&&view.title===title&&view.prompt===(root?rootPrompt:skillsPrompt))
    check(props.includes('list.lstlist.selectedrow')&&view.rows.filter(x=>x===label).length===1)
    action.row=view.rows.indexOf(label)
    // These server callbacks switch on row indices. Refuse reordered options.
    check(action.row===(root?3:2))
  }
  const response=sui.pageValues(state,action)
  check(response.close)
  return wire.pageResponse(page.page,response.index,response.values)
}

export async function createCharacter(input, client, host){
  if(!input?.settings||!host?.catalog||!client)return {status:'blocked',reason:'setup-unavailable'}
  const {level,...settings}=input.settings
  const {catalog,current,signal,authorizeBuilder}=host
  if(!Number.isSafeInteger(level)||level<1||level>90||!catalog.levels.includes(level)||
      Object.hasOwn(settings,'expectedLevel')||typeof current!=='function'||
      typeof authorizeBuilder!=='function'||!client.sui||!client.wire)
    return {status:'blocked',reason:'setup-unavailable'}
  let scope
  const receipt=await createOrdinary({...input,settings},client,{catalog,signal,current(grant){
    scope??=Object.freeze({...grant,level,resetsExpertise:true})
    return current(scope)===true
  }})
  if(receipt.status!=='created')return receipt
  const reader=observeOrdinary(receipt,client,{continuous:true})
  const actor=receipt.characterId
  const {wire,sui,opcode}=client
  const targets=new Set(),pages=new Set()
  let phase='baseline',session,result,observed,submitted=false
  const stop=reason=>result??=Object.freeze({status:submitted?'uncertain':'blocked',
    reason,verified:false,phase,level:observed?.level,characterId:actor})
  function active(){
    return !signal?.aborted&&Date.now()<scope.expires*1000&&current(scope)===true
  }
  function write(bytes,next){
    check(active()&&targets.has(session.target)&&authorizeBuilder(session.grant)===true)
    phase=next
    if(next==='readback')submitted=true
    check(session.send(bytes)===true)
  }
  function start({target,sequence,send}){
    if(result)return result
    try{
      check(phase==='ready'&&typeof send==='function'&&Number.isInteger(sequence)&&sequence>0&&sequence<=255)
      check(targets.has(target)&&target!==actor&&BigInt(target)>1n)
      session={target,sequence,send,grant:Object.freeze({...scope,characterId:actor,target,sequence})}
      write(wire.menuRequest(actor,target,sequence),'menu')
    }catch{return stop('builder-unavailable')}
    return read()
  }
  function read(){
    if(!result&&(signal?.aborted||Date.now()>=scope.expires*1000))return stop('permission')
    return result??{targets:phase==='ready'?[...targets]:[],status:phase==='ready'?'ready':'pending',phase,verified:false,
      characterId:actor,level:observed?.level,roadmap:observed?.roadmap}
  }
  function raw(packet){
    if(result)return result
    try{
      if(!active())return stop('permission')
      observed=reader.raw(packet)
      if(!observed.verified&&observed.status!=='pending')return stop(observed.status)
      const e=wire.parseWorld(packet,{id:actor})
      if(e?.type==='object'){
        if(session?.target===e.id)return stop('target-changed')
        targets.delete(e.id)
        if(e.present&&[terminal,opcode(terminal)].includes(e.template)){
          check(targets.size<256)
          targets.add(e.id)
        }
      }
      if(observed.verified&&phase==='baseline')phase='ready'
      if(observed.verified&&observed.level===level&&['ready','readback'].includes(phase)){
        result=Object.freeze({...observed,requestedLevel:level,profession:scope.profession,
          role:scope.role,levelSubmitted:submitted})
        return result
      }
      if(!session)return read()
      if(observed.level===level&&phase!=='readback')return stop('unexpected-level-change')
      if(e?.type==='menu'){
        check(phase==='menu'&&e.id===session.target&&e.sequence===session.sequence)
        check(radial(e.entries,use)==='enabled'&&e.entries.some(x=>x.type===use&&(x.flags&2)))
        write(wire.notifyMenu(e.id,use),'root')
      }else if(e?.type==='page'&&phase!=='readback'){
        check(!e.update&&!e.unsupported&&!pages.has(e.page)&&['root','skills','input'].includes(phase))
        check(e.object===session.target||e.object==='0')
        pages.add(e.page)
        write(answer(sui,wire,e,phase,level),{root:'skills',skills:'input',input:'readback'}[phase])
      }
    }catch{return stop('builder-response')}
    return read()
  }
  return Object.freeze({status:'created',verified:false,characterId:actor,read,start,raw,
    close:()=>stop('incomplete')})
}
