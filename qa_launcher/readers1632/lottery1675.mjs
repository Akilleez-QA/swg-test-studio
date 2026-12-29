// Private archive only. authenticate must verify a single original handle,
// generation, attempt, ordered cuts and the provenance of U1660.join.
// No callbacks to the native control or transport.
import {isDeepStrictEqual as same} from 'node:util'
import {bid1667} from './bid1667.mjs'
import {lottery1659} from './lottery1659.mjs'

export function lottery1675(record, authenticate) {
  const out = {issue:null, issues:[], outbound:null, pulse:null, custody:null,
    foreign:false, discrepancy:[], matched:null}
  function hold(reason) {
    out.issue ??= reason
    out.issues.push(reason)
    return out
  }
  function conflict(reason) {
    out.discrepancy.push(reason)
    return hold(reason)
  }
  let stage = 'authentication'
  try {
    const {job:j, server:s, client:c, lanes} = authenticate(record)
    stage = 'server-binding'
    if (!same(s.job,j) || !/^[1-9]\d{0,18}$/.test(j.group) ||
        typeof j.group !== 'string' || BigInt(j.group)<=1n || BigInt(j.group)>=2n**63n ||
        [j.corpse,j.inventory,j.bidder.actor,j.initiator.actor,j.bidder.bag,j.initiator.bag].includes(j.group))
      return hold(stage)
    const {facts:f, projection:p} = s
    if (!f || !p) return hold(f?.issue ?? 'pulse-unavailable')
    out.pulse = structuredClone(p)
    if (f.group!==j.group || f.corpse!==j.corpse || f.inventory!==j.inventory)
      return hold(f.issue ?? 'pulse-scope')
    stage = 'pulse-roll'
    const roll = p.roll?.value
    if (!Number.isInteger(roll) || roll<1 || roll>100 || String(roll)!==f.roll ||
        p.roll.corpse!==j.corpse) return hold(stage)
    if (roll>10) {
      if (f.pending!=null || p.entry!=null || c!=null || p.issue1660!=='roll-miss')
        return conflict('roll-conflict')
      return hold(f.issue ?? 'roll-miss')
    }
    stage = 'custody'
    const k = out.custody = lottery1659({job:j,lanes,roll:p.roll,party:p.party,
      entry:p.entry,corpse:p.corpse}, x=>x)
    const e = p.entry
    const actor = j.bidder.actor
    stage = 'outbound'
    if (!c) hold(f.issue ?? p.issue1660 ?? 'outbound-unavailable')
    else if (!same(c.choose?.job,j) || c.group!==j.group) hold('client-scope')
    else {
      // Re-evaluate archived snapshots only. Never call a live bid object.
      const b = bid1667(j, name=>c[name])
      const choice = b.choose()
      if (choice && c.confirm) b.confirm()
      const o = out.outbound = b.observe()
      if (o.cancelled===true) hold('cancelled')
      if (o.sent!==true || o.issue || o.explicit!==true || o.cancelled!==false)
        hold(o.issue?.field ?? 'outbound-unconfirmed')
      if (!choice || !e) hold(p.issue1660 ?? 'pending-unavailable')
      else if (choice.choice.id!==e.id || e.id!==f.pending || e.id===j.group)
        conflict('bid-item')
      if (k.party && choice && c.choose.party.members.some(m=>
        m.faction!==k.party[m.actor===actor?'bidder':'initiator'])) conflict('party-changed')
    }
    stage = 'pulse-bids'
    // U1660 rejects a non-member before writing its ID. Do not guess it.
    if (f.issue==='draw-bidder' || e?.bidders?.some(x=>x!==actor)) {
      out.foreign=true
      hold('foreign-bidder')
    }
    if (f.issue || p.issue1660) hold(f.issue ?? p.issue1660)
    if (e?.complete!==true) hold('bid-list-incomplete')
    else if (!same(e.bidders,[actor])) {
      if (!e.bidders.length && out.outbound?.sent===true) conflict('sent-without-recorded-bid')
      else hold('not-sole-bidder')
    } else if (f.bidCount!=='1' || f.bid0!==actor) conflict('bid-fields')
    else if (e.winner==null || f.drawIndex==null) hold('winner-unavailable')
    else if (f.drawIndex!=='1' || f.winner!==actor || e.winner!==actor) conflict('winner-mismatch')
    if (s.continuous!==true) hold('callback-coverage')
    for (const issue of k.issues) {
      if (['escaped-entry','second-recipient','fragment-family','winner-faction'].includes(issue) ||
          (issue==='transfer' && k.receipt && p.corpse?.complete===true)) conflict(issue)
      else hold(issue)
    }
    if (k.receipt && (k.receipt.id!==f.part || k.receipt.id===j.group))
      conflict('award-identity')
    if (!out.issue && k.receipt) out.matched={job:structuredClone(j),pending:k.entry,
      winner:e.winner,receipt:structuredClone(k.receipt)}
    return out
  } catch {
    return hold(stage)
  }
}
