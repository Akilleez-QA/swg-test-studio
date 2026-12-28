// One already admitted C766AUTO P09-68 peer. No I/O, movement or timers.
// The host verifies the actual signed setup, identity, site, menu provenance,
// ordinary movement and hazard state, and stops this instance on any gap.
import {cacheRoute825} from './cache_route825.mjs'

const branches = {
  Imperial: {credit:0xd0151a4d, cache:0xeb8dab25, goal:[-304,-6940],
    quest:'quest/legacy_button_darklighter'},
  Rebel: {credit:0xeeb03749, cache:0x5ff84267, goal:[-260,-6930],
    quest:'quest/legacy_button_reb_darklighter'}
}
const file = 'conversation/legacy_darklighter_guard'
const terminal = 'object/tangible/quest/legacy_darklighter_pallet1_datapad.iff'
const conversation = {
  s_41: [['s_8'], 's_10'],
  s_10: [['s_43','s_13'], 's_44'],
  s_44: [['s_47'], 's_48'],
  s_48: [[], 'launch']
}
const vector = v => Array.isArray(v) && v.length === 3 && v.every(Number.isFinite)
const valid = id => typeof id === 'string' && /^[1-9][0-9]{0,18}$/.test(id) && BigInt(id)<2n**63n
class Block extends Error {}
function need(ok, code) { if (!ok) throw new Block(code) }

export function action825({actor,route,reader,index,journal464,cache825,draci829,verifyPosition}) {
  need(valid(actor) && typeof route === 'string' && Object.hasOwn(branches,route),'binding')
  const motion=verifyPosition===undefined?null:cacheRoute825({actor,route,index,verify:verifyPosition})
  const branch = branches[route], other = branches[route==='Imperial'?'Rebel':'Imperial']
  let log
  const view = draci829({actor,route,reader,index,cache825,journal464(options) {
    need(!log && options.actor===actor && options.scope==='P09-68','journal-binding')
    log = journal464(options)
    return log
  }})
  let stage='entry', issue=null, life, speaker, speakerLife, landing, lastStep=-1
  let progress=-1, permitted=0, revision=null, elapsed=null, prompt, sending=false
  const spoken=[], sent=[], transitions=[], journal=[]
  let attempted=null, response=null, closed=false
  function read() {
    return {stage,route,issue,revision,transitions:[...transitions],journal:journal.map(r=>({...r})),
      spoken:[...spoken],
      attempted,sent:[...sent],played_delta_s:elapsed,past_900:elapsed===null?null:elapsed>900,
      removed:progress===4?true:null,response,measured:stage==='complete' && !issue}
  }
  function fail(err) {
    issue ??= err instanceof Block ? err.message : 'unverified'
    // W8 invalidates a duplicate or contradictory directed frame before
    // normal close. Never export the prior tentative match after that.
    if (stage==='complete') { stage='reply'; response=null }
    view.stop()
  }
  function stop() {
    if (closed) return read()
    closed=true
    if (stage==='complete') view.stop()
    else fail(new Block('interrupted'))
    return read()
  }
  function live(id) {
    const o=index.get(id)
    need(valid(id) && o?.id===id && o.ready===true && o.present===true && o.visible!==false &&
      Number.isSafeInteger(o.life) && o.life>0,'entity')
    return o
  }

  // Called for every packet, including while walking and during the interval.
  // Never splice two valid endpoints around a known map reset or lost owner.
  function check() {
    const c=view.cache(), directed=view.read()
    need(!['unknown','stopped'].includes(directed.state),'directed')
    if (c.status==='loading' && life===undefined) return
    need(c.status==='current' && c.route===route && Number.isInteger(c.revision) &&
         c.revision===log.read().revision,'journal')
    if (life===undefined) return c
    need(live(actor).life===life,'actor')
    need(log.quest(branch.credit).completed===true &&
      [other.credit,0x4f26bc33,0xfb535571,other.cache].every(k=>log.quest(k).present===false),
      'history')
    need(Number.isInteger(c.played_seconds),'played')
    const rank = c.present===false ? 4 :
      !c.active || c.completed ? -1 :
      c.active_mask===2 && c.done_mask===1 ? 0 :
      c.active_mask===4 && c.done_mask===3 ? 1 :
      c.active_mask===0x1f08 && c.done_mask===7 && c.phase==='launched' ? 2 :
      c.active_mask===0x1e08 && c.done_mask===0x107 && c.terminals_completed===1 &&
        ['awaiting-tick','tracking'].includes(c.phase) ? 3 : -1
    need(rank>=0 && rank<=permitted && (rank===progress || rank===progress+1),'progress')
    need(revision===null || c.revision>=revision && (rank===progress || c.revision>revision),'revision')
    if (rank===4) need(['removed','awaiting-reply','observed'].includes(directed.state),'removal')
    if (rank!==progress) {
      transitions.push(['approach','arrived','launched','one-terminal','removed'][rank])
      const {revision,present,active_mask,done_mask,terminals_completed}=c
      journal.push({revision,present,active_mask,done_mask,terminals_completed})
    }
    revision=c.revision
    progress=rank
    if (rank===3 && c.phase==='tracking') {
      need(Number.isInteger(c.elapsed_seconds) && c.elapsed_seconds>=(elapsed??0) &&
        c.past_900===(c.elapsed_seconds>900),'played')
      elapsed=c.elapsed_seconds
    }
    if (directed.state==='observed') {
      need(['reply','complete'].includes(stage) && directed.response==='s_20' && rank===4,'reply')
      response=directed.response
      stage='complete'
    }
    return c
  }
  function receive(packet,event) {
    if (closed || issue) return
    try {
      need(!sending,'interleaved')
      view.receive(packet,event)
      check()
    } catch (e) { fail(e) }
  }
  function draci(d, first=false) {
    need(d && d.id!==actor && (first || d.id===speaker) && live(d.id).life===d.life &&
      d.in_range===true && d.combat===false,'draci')
  }
  function arrived(kind,now) {
    if (!motion) return need(lastStep>landing,kind)
    try { need(motion.accept(kind,now,revision)===true,'position-'+kind) }
    catch { throw new Block('position-'+kind) }
  }
  // One fresh decoded event/observation per advance. Only an actual synchronous
  // enqueue is a send. A throw, refusal or uncertain dispatch ends the run.
  function advance(now,send) {
    if (closed || issue || stage==='complete') return read()
    try {
      need(!sending,'interleaved')
      const c=check()
      if (!c) return read()
      need(now.actor===actor && now.ordinary===true && now.combat===false &&
        now.scene==='tatooine' && now.posture===0 && vector(now.world) &&
        (now.parent==='0' || valid(now.parent)) && Number.isSafeInteger(now.steps) &&
        now.steps>=0 && now.steps>=lastStep,'current')
      lastStep=now.steps
      const radius=Math.hypot(now.world[0]-branch.goal[0],now.world[2]-branch.goal[1])
      const d=now.draci
      function speak() {
        need(d.menu===26,'converse-menu')
        return {op:'converse',target:d.id,life:d.life,menu:26}
      }
      function dispatch(command) {
        attempted=command.op
        sending=true
        try { need(send(Object.freeze(command))===true && !issue,'dispatch') }
        finally { sending=false }
        sent.push(command.op)
        attempted=null
      }
      need(!now.dialog || Object.hasOwn(conversation,stage),'unexpected-dialog')
      need(!now.confirm || stage==='prompt','unexpected-confirm')
      if (stage==='entry') {
        need(now.parent==='0' && radius>20,'origin')
        // The automatic opening communication can precede activation of task 1.
        if (c.active && c.active_mask===1 && c.done_mask===0) return read()
        life=live(actor).life
        check()
        if (motion) arrived('entry',now)
        landing=lastStep
        permitted=1
        stage='arrival'
      } else if (stage==='arrival') {
        need(now.parent==='0','arrival')
        if (radius<=20 && lastStep>landing && progress===1) stage='draci'
      } else if (stage==='draci' && d) {
        need(now.parent==='0','draci')
        draci(d,true)
        motion?.remember(now)
        speaker=d.id
        speakerLife=d.life
        dispatch(speak())
        stage='s_41'
      } else if (Object.hasOwn(conversation,stage) && now.dialog) {
        const m=now.dialog,[offers,next]=conversation[stage]
        if (d) draci(d)
        need(live(speaker).life===speakerLife && m.speaker===speaker && m.life===speakerLife &&
          m.file===file && m.key===stage && Array.isArray(m.offers) &&
          offers.length===m.offers.length && offers.every((key,n)=>key===m.offers[n]),'dialog')
        spoken.push(m.key)
        if (offers.length) {
          dispatch({op:'reply',target:speaker,life:speakerLife,file,key:offers[0],index:0})
          if (stage==='s_10') permitted=2
        }
        stage=next
      } else if (stage==='launch' && progress===2) {
        landing=lastStep
        motion?.arm('terminal',revision)
        stage='terminal'
      } else if (stage==='terminal' && now.terminal) {
        const t=now.terminal
        const obj=live(t.id)
        need(t.id!==actor && t.id!==speaker && obj.life===t.life &&
          t.template===terminal && t.menu===21 && t.server_notify===true &&
          now.cell===11 && t.cell===11 && valid(now.parent) && t.parent===now.parent &&
          obj.parent===t.parent && vector(now.local) && vector(t.local) &&
          Math.hypot(...now.local.map((value,i)=>value-t.local[i]))<=5,'terminal')
        arrived('terminal',now)
        dispatch({op:'use',target:t.id,life:t.life,menu:21})
        landing=lastStep
        permitted=3
        stage='progress'
      } else if (stage==='progress' && progress===3) {
        motion?.arm('return',revision)
        stage='return'
      } else if (stage==='return' && d) {
        need(now.parent==='0','return')
        draci(d)
        arrived('return',now)
        // Draci may have left ordinary visibility while inside the cave.
        speakerLife=d.life
        stage='interval'
      } else if (stage==='interval' && c.past_900===true) {
        draci(d)
        need(d.life===speakerLife && now.parent==='0' && elapsed>=930,'interval')
        prompt=revision
        stage='prompt'
      } else if (stage==='prompt' && now.confirm) {
        draci(d)
        need(now.parent==='0' && d.life===speakerLife && c.past_900===true &&
          now.confirm.confirmed===true && now.confirm.quest===branch.quest &&
          now.confirm.revision===revision && revision===prompt,'prompt')
        dispatch({op:'abandon',quest:branch.quest,revision})
        view.abandonObserved({actor,quest:branch.quest,revision,draci:speaker})
        need(view.read().state==='awaiting-removal','abandon')
        permitted=4
        stage='removal'
      } else if (stage==='removal' && progress===4 && d) {
        draci(d)
        need(d.life===speakerLife && now.parent==='0','speaker')
        dispatch(speak())
        view.converseObserved({actor,target:speaker,revision})
        need(view.read().state==='awaiting-reply','converse')
        stage='reply'
      }
    } catch(e) { fail(e) }
    return read()
  }
  return Object.freeze({receive,advance,read,stop,
    pending:()=>closed||issue?null:motion?.pending()??null})
}
