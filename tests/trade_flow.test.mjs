import test from 'node:test';
import assert from 'node:assert/strict';
import { tradeFlow } from '../swg_test_studio/trade_flow.mjs';

const plan = Object.freeze({
  attempt: 'fixture-1', openedAt: 100, expiresAt: 200, case: 'exchange',
  a: Object.freeze({ actor: '11', item: '9007199254740992', approved: true }),
  b: Object.freeze({ actor: '22', item: '9007199254740993', approved: true }),
});
const sent = (role, action) => ({ role, kind: 'sent', action });
const held = role => ({ role, kind: 'custody', actor: plan[role].actor,
  partner: plan[role === 'a' ? 'b' : 'a'].actor, item: plan[role].item, held: true });
const notice = (role, kind) => ({ role, kind });
const admit = [
  sent('a', 'request'), { role: 'b', kind: 'requested', actor: '22', partner: '11' },
  sent('b', 'join'), { role: 'b', kind: 'begin', partner: '11' },
  { role: 'a', kind: 'begin', partner: '22' },
];
const pair = [held('a'), held('b')];
const offers = [...admit, ...pair, sent('a', 'offer'),
  { role: 'b', kind: 'offer', item: plan.a.item }, sent('b', 'offer'),
  { role: 'a', kind: 'offer', item: plan.b.item }];
const accepted = [...offers, sent('a', 'accept'), notice('b', 'accept'), sent('b', 'accept')];
const verification = [...accepted, notice('b', 'verification'), notice('a', 'accept'),
  notice('a', 'verification')];
const first = [...verification, ...pair, sent('a', 'verify'), notice('b', 'verify')];
const committed = [...first, ...pair, sent('b', 'verify')];
const finish = [notice('b', 'complete'), notice('a', 'verify'), notice('a', 'complete')];
const full = [...committed, ...finish];
const abort = { state: 'abort', role: 'a', kind: 'abort' };

const ledger = rows => rows.map((event, i) =>
  ({ attempt: plan.attempt, step: i+1, at: 100+i, ...event }));
const flow = (rows, p = plan, now = 150) => tradeFlow(p, ledger(rows), now);

test('every prefix permits only the exact typed next send, both notices required', () => {
  for (const [i, next] of full.entries()) {
    const wanted = next.kind === 'sent'
      ? { state: 'send', role: next.role, kind: next.action }
      : { state: 'wait', role: null, kind: null };
    assert.deepEqual(flow(full.slice(0, i)), wanted);
  }
  const events = Object.freeze(ledger(full).map(Object.freeze));
  assert.deepEqual(tradeFlow(plan, events, 150), { state: 'complete', role: null, kind: null });
  assert.equal(flow([...full, finish[0]]).state, 'uncertain');
});

test('separate reliable streams can interleave but cannot reorder locally', () => {
  const other = [...accepted, notice('a', 'accept'), notice('a', 'verification'),
    notice('b', 'verification'), ...pair.toReversed(), sent('a', 'verify'), notice('b', 'verify'),
    ...pair.toReversed(), sent('b', 'verify'), finish[1], finish[2], finish[0]];
  assert.equal(flow(other).state, 'complete');
  assert.deepEqual(flow([...accepted, notice('a', 'verification')]), abort);
  assert.equal(flow([...committed, notice('a', 'complete')]).state, 'uncertain');
  assert.equal(flow([...committed, finish[0], finish[0]]).state, 'uncertain');
});

test('no complete result with any single event missing, duplicated or role swapped', () => {
  for (const [i, e] of full.entries()) {
    assert.notEqual(flow(full.toSpliced(i, 1)).state, 'complete');
    assert.notEqual(flow(full.toSpliced(i, 0, e)).state, 'complete');
    assert.notEqual(flow(full.with(i, { ...e, role: e.role === 'a' ? 'b' : 'a' })).state, 'complete');
  }
});

test('both approvals and all four distinct canonical actor/item IDs bind the plan', () => {
  for (const role of ['a', 'b']) {
    for (const patch of [{ approved: false }, { approved: 1 }, { actor: '01' }, { actor: '0' },
      { item: '9223372036854775808' }, { item: '-1' }, { item: 88 }, { item: plan[role].actor },
      { item: plan[role === 'a' ? 'b' : 'a'].item }, { amount: 0 }]) {
      const other = { ...plan, [role]: { ...plan[role], ...patch } };
      assert.equal(flow([], other).state, 'blocked');
      assert.equal(flow(offers, other).state, 'uncertain');
    }
  }
  for (const patch of [{ attempt: '' }, { a: plan.b }, { case: 'unknown' },
    { openedAt: 151 }, { expiresAt: 150 }, { arbitrary: 'unknown' }]) {
    assert.equal(flow([], { ...plan, ...patch }).state, 'blocked');
  }
});

test('invitation, both begin peers and later partner assertions must stay bound', () => {
  for (const i of [1, 3, 4, 5, 18, 21]) {
    const rows = full.slice(0, i).concat({ ...full[i], partner: '99' });
    assert.equal(flow(rows).state, 'uncertain');
  }
  assert.equal(flow([admit[0], { ...admit[1], actor: '11' }]).state, 'uncertain');
  for (const kind of ['denied', 'busy', 'unreachable']) {
    assert.equal(flow([admit[0], { kind, role: 'a', actor: '11', partner: '22' }]).state, 'blocked');
  }
  assert.equal(flow([...admit, admit[3]]).state, 'uncertain');
  assert.equal(flow([...offers, admit[1]]).state, 'uncertain');
});

test('custody of both items is freshly witnessed before offers and before each verify', () => {
  for (const rows of [admit, verification, first]) {
    for (const role of ['a', 'b']) {
      assert.equal(flow([...rows, held(role)]).state, 'wait');
      assert.deepEqual(flow([...rows, { ...held(role), held: false }]), abort);
      assert.deepEqual(flow([...rows, { ...held(role), item: '81' }]), abort);
      assert.deepEqual(flow([...rows, held(role), held(role)]), abort);
      assert.equal(flow([...rows, { ...held(role), actor: '82' }]).state, 'uncertain');
    }
  }
  assert.equal(flow([...first, sent('b', 'verify')]).state, 'uncertain');
});

test('wrong or extra offers, money, invalidation and repeated acknowledgments stop both roles', () => {
  assert.deepEqual(flow([...offers.slice(0, 8), { ...offers[8], item: plan.b.item }]), abort);
  assert.deepEqual(flow([...offers.slice(0, 10), { ...offers[10], item: '88' }]), abort);
  for (const event of [offers[8], notice('a', 'money'), notice('a', 'deny'),
    notice('a', 'unaccept'), notice('b', 'verify'), notice('b', 'accept'),
    { role: 'a', kind: 'offerFailed', item: plan.a.item },
    { role: 'b', kind: 'remove', item: plan.a.item }]) {
    assert.deepEqual(flow([...offers, event]), abort);
  }
  assert.deepEqual(flow([...first, notice('b', 'verify')]), abort);
});

test('pre-accept cancellation never permits accept, sends once, awaits both aborts', () => {
  const negative = { ...plan, case: 'cancel_pre_accept' };
  assert.deepEqual(flow(offers, negative), abort);
  assert.equal(flow([...offers, sent('a', 'accept')], negative).state, 'uncertain');
  const stopped = [...offers, sent('a', 'abort')];
  assert.equal(flow(stopped, negative).state, 'wait');
  assert.equal(flow([...stopped, sent('a', 'abort')], negative).state, 'uncertain');
  const one = [...stopped, notice('b', 'abort')];
  assert.equal(flow(one, negative).state, 'wait');
  assert.equal(flow([...one, notice('b', 'abort')], negative).state, 'uncertain');
  assert.equal(flow([...one, notice('a', 'abort')], negative).state, 'aborted');
  assert.equal(flow(full, negative).state, 'uncertain');
});

test('server cancellation broadcasts may arrive first, never send another abort', () => {
  const stopped = [...offers, notice('a', 'abort')];
  assert.equal(flow(stopped).state, 'wait');
  assert.equal(flow([...stopped, sent('a', 'abort')]).state, 'uncertain');
  assert.equal(flow([...stopped, notice('b', 'abort')]).state, 'aborted');
  assert.equal(flow([...committed, ...stopped.slice(-1), notice('b', 'abort')]).state, 'aborted');
  assert.equal(flow([...committed, finish[0], notice('a', 'abort')]).state, 'uncertain');
});

test('timeouts and cancellation never send against an unbound or possibly settled trade', () => {
  for (const kind of ['timeout', 'cancel']) {
    const signal = notice('b', kind);
    assert.equal(flow([...admit.slice(0, 4), signal]).state, 'uncertain');
    assert.deepEqual(flow([...first, signal]), abort);
    assert.equal(flow([...first, signal, sent('a', 'abort'), notice('a', 'abort'),
      notice('b', 'abort')]).state, 'aborted');
    assert.equal(flow([...committed, signal]).state, 'uncertain');
  }
  assert.equal(flow(offers, plan, 200).state, 'uncertain');
  assert.equal(flow([], plan, 200).state, 'blocked');
  assert.equal(flow(offers, plan, 101).state, 'uncertain');
});

test('stale, malformed or out-of-sequence rows cannot authorize further actions', () => {
  for (const patch of [{ step: 1 }, { step: 99 }, { at: 99 }, { at: 151 }, { at: NaN },
    { at: 102.2 }, { attempt: 'old' }, { role: 'x' }, { kind: 'unknown' }, { amount: 0 }]) {
    assert.equal(flow([...offers, patch]).state, 'uncertain');
    const rows = ledger(offers);
    Object.assign(rows.at(-1), patch);
    assert.equal(tradeFlow(plan, rows, 150).state, 'uncertain');
  }
  const rows = ledger(admit);
  delete rows[1];
  assert.equal(tradeFlow(plan, rows, 150).state, 'blocked');
  assert.equal(tradeFlow(plan, Array(49).fill(null), 150).state, 'blocked');
  assert.equal(flow([sent('a', 'unknown')]).state, 'uncertain');
  assert.equal(flow([sent('a', 'verify')]).state, 'uncertain');
  assert.equal(flow([...offers, { role: 'a', kind: 'money', amount: 0 }]).state, 'uncertain');
});

const giftPlan = {
  ...plan, attempt: 'fixture-gift', case: 'gift', b: { ...plan.b, item: null },
};
// A single offer. Both actors still provide each custody proof and approval.
function giftRows(p = giftPlan) {
  return full.toSpliced(9, 2).map(e => {
    const self = p[e.role], other = p[e.role === 'a' ? 'b' : 'a'];
    if (e.kind === 'requested') return { ...e, actor: self.actor, partner: other.actor };
    if (e.kind === 'begin') return { ...e, partner: other.actor };
    if (e.kind === 'custody') return { ...e, actor: self.actor, partner: other.actor, item: self.item };
    if (e.kind === 'offer') return { ...e, item: other.item };
    return e;
  });
}
const giftLedger = (rows, p = giftPlan) => ledger(rows).map(e => ({ ...e, attempt: p.attempt }));
const give = (rows, p = giftPlan) => tradeFlow(p, giftLedger(rows, p), 150);

test('gift has exactly one A offer, two accepts and two verifications', () => {
  const rows = giftRows();
  const sends = [];
  for (const [i, next] of rows.entries()) {
    const decision = give(rows.slice(0, i));
    if (next.kind === 'sent') {
      assert.deepEqual(decision, { state: 'send', role: next.role, kind: next.action });
      sends.push([decision.role, decision.kind]);
    } else assert.equal(decision.state, 'wait');
  }
  assert.deepEqual(sends, [['a','request'], ['b','join'], ['a','offer'],
    ['a','accept'], ['b','accept'], ['a','verify'], ['b','verify']]);
  assert.equal(give(rows).state, 'complete');
});

test('gift requires explicit plan and affirmative custody of receive-only role every time', () => {
  for (const bad of [
    { ...giftPlan, case: 'exchange' }, { ...giftPlan, case: 'cancel_pre_accept' },
    { ...giftPlan, b: plan.b }, { ...giftPlan, b: { ...giftPlan.b, approved: false } },
    { ...giftPlan, a: { ...giftPlan.a, item: null } },
    { ...giftPlan, b: { ...giftPlan.b, item: '0' } },
    { ...giftPlan, b: { actor: '22', approved: true } },
  ]) assert.equal(give([], bad).state, 'blocked');
  const rows = giftRows();
  for (const [i, event] of rows.entries()) {
    if (event.kind !== 'custody' || event.role !== 'b') continue;
    assert.equal(event.item, null);
    assert.deepEqual(give([...rows.slice(0, i), { ...event, held: false }]), abort);
    assert.deepEqual(give([...rows.slice(0, i), { ...event, item: '89' }]), abort);
    assert.notEqual(give(rows.toSpliced(i, 1)).state, 'complete');
  }
});

test('gift cannot acquire a second offer, omit a witness or permit any money', () => {
  const rows = giftRows();
  const offered = rows.slice(0, 9);
  assert.deepEqual(give([...offered, notice('b','money')]), abort);
  assert.deepEqual(give([...offered, { role:'a', kind:'offer', item:'91' }]), abort);
  assert.equal(give([...offered, sent('b','offer')]).state, 'uncertain');
  assert.equal(give([...offered, { role:'a', kind:'offer', item:null }]).state, 'uncertain');
  assert.deepEqual(give([...offered.slice(0, -1), { role:'b', kind:'offer', item:'99' }]), abort);
  for (const i of rows.keys()) assert.notEqual(give(rows.toSpliced(i, 1)).state, 'complete');
  assert.equal(give([...offered, notice('a','cancel'), sent('a','abort'),
    notice('b','abort'), notice('a','abort')]).state, 'aborted');
  assert.equal(give([...rows.slice(0,-3), notice('a','timeout')]).state, 'uncertain');
});

test('gift return is a distinct role-swapped attempt and cannot reuse outbound evidence', () => {
  const inverse = {
    ...giftPlan, attempt:'fixture-return', a:{ ...giftPlan.b, item:giftPlan.a.item },
    b:{ ...giftPlan.a, item:null },
  };
  assert.equal(give(giftRows(inverse), inverse).state, 'complete');
  assert.equal(tradeFlow(inverse, giftLedger(giftRows()), 150).state, 'uncertain');
  assert.equal(give(giftRows(), inverse).state, 'uncertain');
  assert.equal(give(giftRows(inverse), giftPlan).state, 'uncertain');
});
