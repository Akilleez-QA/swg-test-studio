// Ordered ordinary host loop. The caller keeps receiving the entire owned
// stream (including during RPCs and after measurement until ordinary leave).
// Local elapsed time only stops an incomplete observation. Only PLAY measures.
import {setTimeout as pause} from 'node:timers/promises'

const stages=['entry','arrival','draci','s_41','s_10','s_44','s_48','launch','terminal',
  'progress','return','interval','prompt','removal','reply','complete']
const edges=['approach','arrived','launched','one-terminal','removed']
const masks=[[2,1],[4,3],[0x1f08,7],[0x1e08,0x107],[null,null]]
const lines=['s_41','s_10','s_44','s_48']
const dispatch=['converse','reply','reply','reply','use','abandon','converse']
const issues=new Set((
  'scope arrival exchange confirmation interrupted unverified stale replay order timeout '+
  'binding owner actor owner-life control scene page trade entity self setup ground route peer '+
  'clock path dialog dispatch leg leg-target location target-life speaker speaker-life '+
  'speaker-combat speaker-range return-range terminal terminal-range terminal-life terminal-collision '+
  'menu stale-menu menu-stage menu-disabled menu-count menu-repeat menu-timeout dialog-order '+
  'dialog-timeout combat frame correction interleaved target facts unexpected-dialog unexpected-confirm '+
  'receipt rejected choices choice reply message final sequence selection current position-entry '+
  'position-terminal position-return origin arrival unverified journal history progress removal '+
  'revision played prompt abandon draci directed interval approach unsafe feedback blocked task-1 '+
  'task-2 send spent proof wrong-proof unknown status identity converse-menu'
).split(' '))
const runs=new WeakMap()
const number=v=>Number.isSafeInteger(v)&&v>=0&&v<=0xffffffff?v:null
const questions={Imperial:'quest/legacy_button_darklighter',Rebel:'quest/legacy_button_reb_darklighter'}
function prefix(value,choices){
  return Array.isArray(value)&&value.length<=choices.length&&
    value.every((v,i)=>v===choices[i])?choices.slice(0,value.length):[]
}
function cleanIssue(v){return issues.has(v)?v:'unverified'}

// Re-read after ordinary close. A delayed directed contradiction or rejected
// command invalidates the earlier provisional observation. Never copy raw rows.
export function result838(client){
  const run=runs.get(client)
  let r
  try{r=client.read()}catch{}
  const stage=stages.includes(r?.stage)?r.stage:null
  const route=typeof r?.route==='string'&&Object.hasOwn(questions,r.route)?r.route:null
  const sent=prefix(r?.sent,dispatch),spoken=prefix(r?.spoken,lines),transitions=prefix(r?.transitions,edges)
  const journal=[]
  if(Array.isArray(r?.journal))for(const row of r.journal.slice(0,transitions.length)){
    const i=journal.length,[a,d]=masks[i]
    if(number(row?.revision)===null||row.revision<=(journal.at(-1)?.revision??-1)||
        row.active_mask!==a||row.done_mask!==d||row.present!==(i!==4)||
        row.terminals_completed!==[null,null,0,1,null][i])break
    journal.push({revision:row.revision,present:row.present,active_mask:a,done_mask:d,
      terminals_completed:row.terminals_completed})
  }
  const x=r?.approach
  const approach=x?{steps:number(x.steps),sent:number(x.sent),reads:number(x.reads),
    complete:x.complete===true,arrival:x.arrival===true,issue:x.issue?cleanIssue(x.issue):null}:null
  const played=number(r?.played_delta_s)
  const past=played!==null&&r?.past_900===(played>900)?r.past_900:null
  const removed=journal.length===5&&r?.removed===true?true:null
  const attempted=dispatch.includes(r?.attempted)?r.attempted:null
  const issue=run?.issue??r?.issue??r?.transport?.issue??approach?.issue
  const measured=!!(run?.observed&&!issue&&stage==='complete'&&route===run.route&&
    r.measured===true&&r.response==='s_20'&&r.attempted===null&&sent.length===7&&spoken.length===4&&
    removed&&past&&played>=930&&played%30===0&&approach?.complete&&approach.arrival&&
    approach.steps>=2&&approach.reads===approach.steps+2&&approach.sent===approach.reads)
  return {route,stage,issue:issue?cleanIssue(issue):measured?null:'unverified',measured,
    response:measured?'s_20':null,played_delta_s:played,past_900:past,removed,transitions,
    spoken,sent,attempted,journal,approach}
}

class Block extends Error {}
const need=(ok,issue)=>{if(!ok)throw new Block(issue)}
export async function runCache838({client,setup,guard,call}){
  if(runs.has(client))return {...result838(client),measured:false,response:null,issue:'replay'}
  const run={issue:null,observed:false}
  runs.set(client,run)
  let failure='scope'
  function check(){
    failure='scope'
    need(guard()!==false,'scope')
    const r=client.read()
    need(!r.issue,cleanIssue(r.issue))
    need(typeof r.route==='string'&&Object.hasOwn(questions,r.route)&&
      (!run.route||run.route===r.route)&&stages.includes(r.stage),'status')
    return r
  }
  try{
    const entry=check()
    run.route=entry.route
    need(entry.stage==='entry'&&!entry.approach&&setup.kind==='entry'&&
      setup.recipe==='cache68'+entry.route.toLowerCase(),'order')
    failure='arrival'
    const authorized=await call('arrival',{})
    need(authorized===true||authorized===undefined,'arrival')
    need(check().stage==='entry','order')
    failure='approach'
    await client.approach(setup)
    need(check().stage==='draci','approach')
    const order=['terminal','return']
    let legs=0,prior=setup.receipt,confirmed=false,last=-1,deadline
    for(;;){
      const r=check(),i=stages.indexOf(r.stage)
      need(i>=last,'order')
      if(i!==last){
        last=i
        // The 30 second played counter needs a new anchor then 31 updates.
        deadline=performance.now()+(r.stage==='interval'?1080000:30000)
      }
      need(performance.now()<deadline,'timeout')
      if(r.stage==='complete'){
        need(legs===2&&confirmed&&r.measured,'order')
        run.observed=true
        return result838(client)
      }
      const p=client.pending()
      if(p){
        const [active,done]=masks[2+legs]??[]
        need(legs<2&&p.kind===order[legs]&&p.kind===r.stage&&p.recipe===setup.recipe&&
          p.previous===prior&&number(p.revision)!==null&&p.revision<=r.revision&&
          p.active_mask===active&&p.done_mask===done,'leg')
        const {kind,recipe,revision,previous,active_mask,done_mask}=p
        failure='exchange'
        const landing=await call('leg',{kind,recipe,revision,previous,active_mask,done_mask})
        need(check().stage===kind&&client.pending()?.revision===revision,'stale')
        failure='leg'
        client.land(landing)
        check()
        need(!client.pending(),'replay')
        prior=landing.receipt
        legs++
      }else if(r.stage==='prompt'){
        need(legs===2&&!confirmed&&r.past_900===true&&r.played_delta_s>=930&&
          number(r.revision)!==null,'confirmation')
        confirmed=true
        const quest=questions[r.route],revision=r.revision
        failure='confirmation'
        const response=await call('abandon',{quest,revision})
        const now=check()
        need(now.stage==='prompt'&&now.revision===revision,'stale')
        need(response?.confirmed===true&&response.quest===quest&&response.revision===revision&&
          Object.keys(response).length===3,'confirmation')
        failure='confirmation'
        client.confirm(response)
        need(check().stage==='removal','confirmation')
      }else{
        failure='unverified'
        client.advance()
        const now=check()
        if(now.stage===r.stage)await pause(r.stage==='interval'?500:75)
      }
    }
  }catch(e){
    run.issue=e instanceof Block?cleanIssue(e.message):failure
    client.stop()
    return result838(client)
  }
}
