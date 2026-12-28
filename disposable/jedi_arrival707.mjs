// One private W3 setup. World.parseWorld checks the CmdStartScene actor;
// the signed setup receipt verifies the selected site, weapon and opponent.
// This module never opens a transport, sends input or accepts a new target.
const need=ok=>{if(!ok)throw Error('Invalid setup arrival')}
const terrain='terrain/tatooine.trn'
const valid=e=>e.scene===terrain&&Array.isArray(e.position)&&e.position.length===3&&e.position.every(Number.isFinite)

export function arrival707(task,profile,entry,permit){
  if(permit===undefined)return
  need(permit&&Object.keys(permit).length===5&&entry&&task.kind==='ordinary'&&task.mode==='jedi442'&&
    task.tester==='W3'&&task.slot==='beta'&&profile.scene==='tatooine'&&
    task.id==='P02-89-saber-flurry'&&task.action==='fs_dm_1'&&task.comparisonScope&&
    !Object.hasOwn(task,'npc')&&!Object.hasOwn(task,'weapon')&&
    ['scope','attempt','generation'].every(k=>permit[k]===task[k]&&entry[k]===task[k]))
  const {start_ms:start,end_ms:end}=permit
  need(Number.isSafeInteger(start)&&Number.isSafeInteger(end)&&end===start+30000&&
    end<=task.expires*1000&&start<=Date.now()+2500&&Date.now()<end)
  const limit=performance.now()+(end-Date.now())
  const timely=()=>Date.now()<end&&performance.now()<limit
  let scenes=0,retired=false,state='empty',server=false,base=false
  function scene(e){
    need(valid(e)&&scenes<2&&timely()&&['empty','loading','ready'].includes(state))
    ++scenes
    retired=server=base=false
    state='start'
    return scenes===2
  }
  function retire(){
    need(scenes===1&&!retired&&timely()&&(state==='loading'||state==='ready'))
    retired=true
  }
  function event(e){
    if(state!=='loading'||retired)return
    if(e?.type==='serverReady')server=true
    if(e?.type==='baselines'&&e.id===profile.characterId)base=true
  }
  function phase(prior,e){
    if(!timely()||!valid(e))return false
    if(e.phase==='loading'&&state==='start'&&
       (scenes===1?prior==='selecting':prior==='loading'||prior==='ready')){
      state='loading'
      return true
    }
    if(e.phase==='ready'&&prior==='loading'&&state==='loading'&&base&&server&&!retired){
      state='ready'
      return true
    }
    return false
  }
  return Object.freeze({scene,retire,event,phase,
    blocked:()=>retired||state!=='ready',
    retired:()=>retired,second:()=>scenes===2})
}
