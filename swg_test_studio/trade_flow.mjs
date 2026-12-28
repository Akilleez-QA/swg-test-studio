// One immutable plan and the complete private, globally ordered attempt ledger.
// Receiver roles refer to the local connection. All send arguments come from the
// bound plan. The coordinator serializes decisions and records actual dispatches.
const actions = new Set(['request', 'join', 'offer', 'accept', 'verify', 'abort']);
const peers = new Set(['requested', 'denied', 'busy', 'unreachable']);
const items = new Set(['offer', 'offerFailed', 'remove']);
const bare = new Set(['money', 'accept', 'unaccept', 'verification', 'verify',
  'deny', 'complete', 'abort', 'timeout', 'cancel']);
const base = ['attempt', 'step', 'at', 'role', 'kind'];

const result = (state, role = null, kind = null) => ({ state, role, kind });
const stop = () => result('uncertain');
const blocked = () => result('blocked');
const time = x => Number.isSafeInteger(x) && x >= 0;
const id = x => typeof x === 'string' && /^[1-9][0-9]{0,18}$/.test(x) && BigInt(x) < (1n << 63n);

function record(obj, fields) {
  if (!obj || typeof obj !== 'object' || Array.isArray(obj)) return false;
  const proto = Object.getPrototypeOf(obj);
  return (proto === Object.prototype || proto === null) &&
    Reflect.ownKeys(obj).length === fields.length && fields.every(field => {
      const d = Object.getOwnPropertyDescriptor(obj, field);
      return d?.enumerable && Object.hasOwn(d, 'value');
    });
}

const isGift = plan => Object.hasOwn(plan, 'case') && plan.case === 'gift';

function authorized(plan, now) {
  const fields = ['attempt', 'openedAt', 'expiresAt', 'a', 'b'];
  if (!record(plan, fields) && !(record(plan, [...fields, 'case']) &&
      ['exchange', 'cancel_pre_accept', 'gift'].includes(plan.case))) return false;
  if (typeof plan.attempt !== 'string' || !/^[A-Za-z0-9_.-]{1,64}$/.test(plan.attempt) ||
      !time(plan.openedAt) || !time(plan.expiresAt) || !time(now) ||
      now < plan.openedAt || now >= plan.expiresAt) return false;
  for (const role of ['a', 'b']) {
    const p = plan[role];
    const receiveOnly = role === 'b' && isGift(plan);
    if (!record(p, ['actor', 'item', 'approved']) || p.approved !== true ||
        !id(p.actor) || (receiveOnly ? p.item !== null : !id(p.item))) return false;
  }
  return new Set([plan.a.actor, plan.a.item, plan.b.actor, plan.b.item]).size === 4;
}

// W2 tradeEvent fields plus three supervisor evidence types. A wrong peer
// invalidates the binding: an unaddressed abort could hit an unrelated trade.
function validEvent(e, plan, step, last, now) {
  if (!e || typeof e !== 'object') return false;
  const kind = Object.getOwnPropertyDescriptor(e, 'kind')?.value;
  let fields;
  if (peers.has(kind)) fields = ['actor', 'partner'];
  else if (items.has(kind)) fields = ['item'];
  else if (kind === 'begin') fields = ['partner'];
  else if (kind === 'custody') fields = ['actor', 'partner', 'item', 'held'];
  else if (kind === 'sent') fields = ['action'];
  else if (bare.has(kind)) fields = [];
  else return false;
  if (!record(e, [...base, ...fields]) || e.attempt !== plan.attempt ||
      e.step !== step || !time(e.at) || e.at < last || e.at > now ||
      (e.role !== 'a' && e.role !== 'b')) return false;
  const other = e.role === 'a' ? 'b' : 'a';
  if (fields.includes('partner') && e.partner !== plan[other].actor) return false;
  if (fields.includes('actor') && e.actor !== plan[e.role].actor) return false;
  if (fields.includes('item') && !id(e.item)) {
    // Only the receive-only role's local custody assertion permits a null item.
    if (kind !== 'custody' || e.role !== 'b' || !isGift(plan) || e.item !== null) return false;
  }
  if (kind === 'sent' && !actions.has(e.action)) return false;
  return kind !== 'custody' || typeof e.held === 'boolean';
}

// Within a barrier, each connection is ordered but the two may interleave.
// No role advances past a barrier until both streams have supplied their proof.
const send = (role, action) => ({ role, action });
const pair = kind => ({ a: [kind], b: [kind] });
const opening = [
  send('a', 'request'), { b: ['requested'] }, send('b', 'join'),
  pair('begin'), pair('custody'),
  send('a', 'offer'), { b: ['offer'] },
];
const settlement = [
  send('a', 'accept'), { b: ['accept'] }, send('b', 'accept'),
  { a: ['accept', 'verification'], b: ['verification'] },
  pair('custody'), send('a', 'verify'), { b: ['verify'] },
  pair('custody'), send('b', 'verify'),
  { a: ['verify', 'complete'], b: ['complete'] },
];

const exchange = [...opening, send('b', 'offer'), { a: ['offer'] }, ...settlement];
const gift = [...opening, ...settlement];

export function tradeFlow(plan, events, now) {
  if (!Array.isArray(events) || events.length > 48 ||
      Reflect.ownKeys(events).length !== events.length + 1) return blocked();
  if (!authorized(plan, now)) return events.length ? stop() : blocked();

  const phases = isGift(plan) ? gift : exchange;
  let phase = 0, counts = { a: 0, b: 0 }, last = plan.openedAt;
  let paired = false, committed = false, completedOne = false;
  let cancelling = false, abortSent = false;
  const aborted = new Set();

  for (let i = 0; i < events.length; i++) {
    const entry = Object.getOwnPropertyDescriptor(events, i);
    if (!entry?.enumerable || !Object.hasOwn(entry, 'value')) return stop();
    const e = entry.value;
    if (!validEvent(e, plan, i + 1, last, now)) return stop();
    last = e.at;
    const { kind, role } = e;
    const expected = phases[phase];
    if (!expected || aborted.size === 2) return stop();

    if (kind === 'abort') {
      if (!paired || completedOne || aborted.has(role)) return stop();
      cancelling = true;
      aborted.add(role);
      continue;
    }
    if (cancelling) {
      if (kind !== 'sent' || e.action !== 'abort' || role !== 'a' ||
          abortSent || aborted.size || committed) return stop();
      abortSent = true;
      continue;
    }
    if (kind === 'sent') {
      if (expected.role !== role || expected.action !== e.action) return stop();
      if (role === 'b' && e.action === 'verify') committed = true;
      phase++;
      continue;
    }

    if (kind === 'begin' || peers.has(kind)) {
      if (peers.has(kind) && kind !== 'requested' && role === 'a' &&
          expected.b?.[0] === 'requested' && i === events.length - 1) return blocked();
      if (expected[role]?.[counts[role]] !== kind) return stop();
    }
    const permitted = expected[role]?.[counts[role]] === kind;
    const other = role === 'a' ? 'b' : 'a';
    if (!permitted || (kind === 'offer' && e.item !== plan[other].item) ||
        (kind === 'custody' && (!e.held || e.item !== plan[role].item))) {
      // Once B verifies, the server may have transferred either or both items.
      // Never try to roll it back by sending another unaimed message.
      if (!paired || committed || kind === 'complete') return stop();
      cancelling = true;
      continue;
    }
    if (kind === 'complete') completedOne = true;
    counts[role]++;
    if (counts.a === (expected.a?.length ?? 0) && counts.b === (expected.b?.length ?? 0)) {
      if (kind === 'begin') paired = true;
      counts = { a: 0, b: 0 };
      phase++;
      if (Object.hasOwn(plan, 'case') && plan.case === 'cancel_pre_accept' &&
          phases[phase]?.action === 'accept') cancelling = true;
    }
  }

  if (aborted.size === 2) return result('aborted');
  if (cancelling) return abortSent || aborted.size ? result('wait') : result('abort', 'a', 'abort');
  const next = phases[phase];
  if (!next) return result('complete'); // two notifications, no custody or release claim
  return next.action ? result('send', next.role, next.action) : result('wait');
}
