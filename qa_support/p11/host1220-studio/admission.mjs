// C766 runtime838 per-role projection, isolated for offline pairing. Caller verifies signed authority first.
import {createHash} from 'node:crypto'
const sha=x=>createHash('sha256').update(x).digest('hex')
const pin=(s,n=64)=>typeof s==='string'&&s.length===n&&/^[a-f0-9]+$/.test(s)&&!/^0+$/.test(s)
const exact=(obj,list)=>obj&&Object.keys(obj).length===list.length&&list.every(k=>Object.hasOwn(obj,k))
const need=ok=>{if(!ok)throw Error('Unverified ordinary World')}

export function validatePair(task,tasks,events,approval,now){
  const roles=['actor','partner']
  need(task.id===approval.id&&task.tester===approval.tester&&task.generation===approval.generation&&
    task.attempt===approval.attempt&&task.authorization_sha===approval.authorization_sha&&
    task.recipe==='guild292'&&pin(approval.build)&&pin(approval.chat)&&pin(approval.client)&&
    approval.scene===task.scene&&typeof task.id==='string'&&/^W[1-9][0-9]*$/.test(task.tester)&&
    Number.isSafeInteger(now)&&now>0&&
    pin(task.attempt,32)&&pin(task.generation)&&pin(task.authorization_sha)&&
    [task.bindings,task.profiles,task.births,tasks,events].every(obj=>exact(obj,roles)))
  const profiles={}
  for(const role of roles){
    const t=tasks[role],p=task.profiles[role],b=task.births[role],e=events[role]
    need(t.role===role&&t.kind==='ordinary'&&t.plan_kind==='protocol'&&t.scope766==='C766AUTO'&&
      t.mode===task.recipe&&t.build===approval.build&&
      ['tester','id','scene','attempt','generation'].every(k=>t[k]===task[k])&&
      pin(t.digest)&&t.scope===task.authorization_sha&&Number.isSafeInteger(t.expires)&&
      t.expires===tasks.actor.expires&&t.expires*1000>now&&
      t.slot===task.bindings[role]&&/^qa(0[1-9]|10)$/.test(t.slot)&&
      b.status==='created'&&b.roster_confirmed===true&&b.slot===t.slot&&b.attempt===task.attempt&&
      pin(b.creation_receipt_sha)&&exact(p,['username','scene','characterId'])&&
      typeof p.username==='string'&&/^qa[0-9a-z]{13}$/.test(p.username)&&p.scene===t.scene&&
      typeof p.characterId==='string'&&/^[1-9][0-9]{0,18}$/.test(p.characterId)&&
      BigInt(p.characterId)>1n&&BigInt(p.characterId)<2n**63n&&
      t.profile===b.profile&&t.profile===sha(JSON.stringify(p,['characterId','scene','username']))&&
      t.actor_binding===sha(JSON.stringify(['object',p.characterId]))&&b.actor==='actor_'+t.actor_binding&&
      b.account==='account_'+sha(JSON.stringify(['user',p.username])))
    const fields=['id','tester','slot','attempt','scope','generation','digest','actor_binding']
    need(exact(e,[...fields,'control','event','source','processed'])&&fields.every(k=>e[k]===t[k])&&
      e.control==='enter-world'&&e.event==='keypress'&&e.source==='tester'&&Number.isSafeInteger(e.processed)&&
      e.processed<=now&&now-e.processed<120000)
    profiles[role]=Object.freeze({...p})
  }
  need(['slot','actor','account','profile','creation_receipt_sha'].every(
    k=>task.births.actor[k]!==task.births.partner[k])&&tasks.actor.digest!==tasks.partner.digest)
  return {roles,profiles,expires:tasks.actor.expires*1000}
}
