// Drive the ordinary client's own Interactions and Dialogues. Never construct
// a menu, select a guessed row, or use the privileged roadmap branch.
const need=ok=>{if(!ok)throw Error('Unavailable Character Builder level operation')}
const template='object/tangible/terminal/shared_terminal_character_builder.iff'

export function builderLevel({observation,current,dialogues,terminal,menu,level,catalog,signal}){
  const {id,life}=terminal
  const before=observation.current()
  need(Number.isInteger(level)&&catalog.levels.includes(level)&&Number.isInteger(before.level)&&
    before.roadmap&&before.level!==level&&id&&life!=null&&menu.status==='live')
  const use=menu.entries.filter(e=>e.action==='use'&&e.type===21&&e.notify&&!e.reason)
  need(use.length===1)
  let step=0,last=0
  function live(){
    const s=current(),t=s?.terminal,now=observation.current()
    need(!signal.aborted&&s?.connected===true&&s.ordinary===true&&s.current===true&&
      s.actor===before.characterId&&now.characterId===s.actor&&now.roadmap===before.roadmap&&
      t?.id===id&&t.life===life&&t.template===template&&t.range>=0&&t.range<=6)
    return now
  }
  function advance(view){
    try{
      const now=live()
      need(step>=0&&step<3&&now.level===before.level&&view.type==='window'&&!view.disabled&&
        Number.isInteger(view.token)&&view.token>last)
      const ok=view.buttons.filter(b=>b.role==='ok'&&!b.disabled)
      need(ok.length===1)
      const action={kind:'pageEvent',token:view.token,event:ok[0].event}
      if(step<2){
        const label=step===0?'Skills':'Set Level'
        need(view.layout==='list'&&view.title==='Test Center Terminal'&&
          view.prompt===(step===0?'Current Testing Options:':'Select the desired Roadmap option')&&
          view.rows.filter(v=>v===label).length===1)
        action.row=view.rows.indexOf(label)
      }else{
        need(view.layout==='input'&&view.input&&!view.list&&view.prompt==='Enter your desired level.')
        action.value=String(level)
      }
      last=view.token
      step++
      dialogues.action(action)
    }catch(error){step=-1;throw error}
  }
  live()
  dialogues.action({kind:'use',id,life,menu:menu.menu,item:use[0].item})
  return Object.freeze({advance,read(){
    need(step>=0)
    const now=live()
    return {before,now,submitted:step===3,observed:step===3&&now.level===level}
  }})
}
