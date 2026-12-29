// The only response permitted here is handleChroniclerGetStoredXp's Cancel.
// The page is created with self as owner AND recipient. Game association
// stays unset, so correlate it with the single initiating peer and callbacks.
const key = '@saga_system:chronicles_stored_'
const need = condition => { if (!condition) throw Error('Unconfirmed stored Silver dialog') }

export function silverPage(page, sui) {
  need(page.type==='page' && page.template==='Script.messageBox' && page.update===false &&
    !page.unsupported && page.object==='0' && page.range===0 &&
    Number.isInteger(page.page) && page.page>0)
  const subscriptions=page.commands.filter(c=>c.code===5)
  need(subscriptions.length===2 && subscriptions.every(({wide,narrow},i)=>
    wide.length===0 && narrow.length===3 && narrow[0]==='' &&
    narrow[1]===String.fromCharCode(9+i) && narrow[2]==='handleChroniclerGetStoredXp'))
  const state=sui.buildPage(page,undefined,raw=>raw)
  const v=state.view
  need(v.layout==='message' && v.title===key+'data_title' && !v.disabled &&
    v.buttons.length===2 && !v.list && !v.input && state.subscriptions.length===2)
  const cancel=v.buttons.find(b=>b.role==='cancel' && !b.disabled && b.label===key+'data_cancel')
  need(cancel && v.buttons.filter(b=>b.role==='ok' && b.label===key+'data_claim').length===1)
  const lines=v.prompt.split('  \n ')
  need(lines.length===5 || lines.length===6)
  need(lines[0]===key+'data_prompt' && lines[1]==='' && lines.at(-1)==='')
  function value(i,name) {
    const prefix='  \\#99FF33 '+key+name+'  \\#FFFFFF '
    need(lines[i].startsWith(prefix))
    return lines[i].slice(prefix.length)
  }
  const amount=s=>{
    need(/^(0|[1-9][0-9]{0,9})$/.test(s) && Number(s)<=2147483647)
    return Number(s)
  }
  const xp=value(2,'xp')
  if(xp!=='Chronicle Master') amount(xp)
  const storedSilver=amount(value(3,'silver_tokens'))
  if(lines.length===6)need(amount(value(4,'gold_tokens'))>0)
  const response=sui.pageValues(state,{event:cancel.event})
  need(response.close && response.index===1 && state.subscriptions[1].type===10 &&
    state.subscriptions[1].props.length===0 && response.values.length===0)
  return {page:page.page,storedSilver}
}

export function reserve726(valid,sui) {
  let used=false,stale=false,wait,controls
  const unknown=()=>({mode:'reserve',storedSilver:null,cancel_sent:false,actor_ready:!!valid()})
  function stop(){stale=true; wait?.()}
  function receive(e) {
    if(!['page','pageClose'].includes(e.type))return
    if(!wait || e.type!=='page')return stop()
    wait(e)
  }
  async function run() {
    if(stale || used || !valid() || !controls)return unknown()
    used=true
    const page=await new Promise(resolve=>{
      const timer=setTimeout(stop,7000)
      wait=e=>{clearTimeout(timer);wait=null;resolve(e)}
      try{controls.read()}catch{stop()}
    })
    try {
      const result=silverPage(page,sui)
      need(!stale && valid())
      controls.cancel(result.page)
      return {mode:'reserve',storedSilver:result.storedSilver,cancel_sent:true,actor_ready:!!valid()}
    } catch {return unknown()}
  }
  return {receive,run,stop,bind:ops=>{controls=ops}}
}
