// Synthetic adapter records only. This suite has no launcher or input channel.
import assert from "node:assert/strict";
import { test } from "node:test";
import { settleWindow } from "../swg_test_studio/web_fleet/settle.mjs";

const plan = { run: "a".repeat(32), sha256: "b".repeat(64), case: 1,
  actor: 7, surface: 3, controller: 9, target: "roster", inputs: 10, submits: 1 };

function sample(step, extra = {}, { actor, ...binding } = plan) {
  return { ...binding, selected: actor, acks: binding.inputs, clean: true, step,
    ms: 100 + 90 * step, count: 50 + 5 * step, draws: 700 + 19 * step, view: "match", ...extra };
}
const open = (p = plan) => settleWindow(p, sample(0, {}, p));

test("the anchor earns no credit and an intervening transition restarts the pair", () => {
  for (const target of ["roster", "highlight"]) {
    const p = { ...plan, target, submits: Number(target === "roster") };
    const check = open(p);
    for (const [step, view] of [[1, "match"], [2, "settling"], [3, "match"]]) {
      assert.equal(check.observe(sample(step, { view }, p)).status, "pending");
    }
    assert.deepEqual(check.observe(sample(4, {}, p)), { status: "settled", reason: null, samples: 4 });
    assert.throws(() => check.observe(sample(5, {}, p)), /closed/);
    assert.throws(() => check.finish(), /closed/);
  }
});

test("only an unchanged confirmed view can continue after a transition", () => {
  for (const [reason, changes] of [
    ["binding", { selected: 8 }], ["binding", { surface: 4 }], ["binding", { controller: 10 }],
    ["binding", { case: 4 }], ["binding", { run: "c".repeat(32) }],
    ["binding", { sha256: "d".repeat(64) }], ["binding", { target: "highlight" }],
    ["input", { acks: 9 }], ["input", { inputs: 11 }], ["input", { inputs: 11, acks: 11 }],
    ["input", { submits: 2 }], ["input", { submits: 0 }], ["view", { clean: false }],
    ["view", { view: "unknown" }], ["view", { clean: 1 }], ["view", { view: true }],
    ["record", { step: 3 }], ["record", { step: 1 }], ["record", { ms: NaN }],
    ["record", { count: 2 ** 32 }], ["record", { draws: 2.3 }], ["record", { extra: true }],
    ["stale", { ms: 190 }], ["stale", { count: 55 }], ["stale", { count: 1_000_056 }],
    ["stale", { draws: 719 }], ["stale", { count: 1 }], ["deadline", { ms: 3101 }],
  ]) {
    const check = open();
    check.observe(sample(1));
    const decision = check.observe(sample(2, changes));
    assert.deepEqual(decision, { status: "held", reason, samples: 2 });
    assert.throws(() => check.observe(sample(3)), /closed/);
  }
});

test("time and count limits include the last allowed observation", () => {
  for (const match of [true, false]) {
    const check = open();
    for (let i = 1; i < 8; ++i) {
      const view = match && i === 7 ? "match" : "settling";
      assert.equal(check.observe(sample(i, { view })).status, "pending");
    }
    assert.equal(check.observe(sample(8)).status, match ? "settled" : "held");
    assert.throws(() => check.observe(sample(9)), /closed/);
    const slow = open();
    slow.observe(sample(1, { view: match ? "match" : "settling" }));
    assert.equal(slow.observe(sample(2, { ms: 3100 })).status, match ? "settled" : "held");
  }
  const late = open();
  late.observe(sample(1, { ms: 3099 }));
  assert.equal(late.observe(sample(2, { ms: 3101 })).reason, "deadline");
});

test("missing, pending, noisy or inconsistent baselines cannot start a window", () => {
  for (const key of Object.keys(plan)) {
    const p = { ...plan };
    delete p[key];
    assert.throws(() => open(p), /plan/);
  }
  for (const bad of [{ actor: 0 }, { case: true }, { controller: 129 }, { inputs: -1 },
    { inputs: 0 }, { target: "other" }, { run: plan.run + "\n" }, { sha256: "" },
    { submits: 2 }, { surface: 0.5 }, { inputs: Infinity }]) {
    assert.throws(() => open({ ...plan, ...bad }), /plan/);
  }
  for (const key of Object.keys(sample(0))) {
    const baseline = sample(0);
    delete baseline[key];
    assert.throws(() => settleWindow(plan, baseline), /anchor/);
  }
  for (const bad of [{ inputs: 9 }, { acks: 9 }, { submits: 2 }, { clean: false },
    { step: 2 }, { selected: 8 }, { count: 0 }, { view: "unreadable" }]) {
    assert.throws(() => settleWindow(plan, sample(0, bad)), /anchor/);
  }
});

test("pinned values survive reused buffers and interruptions are terminal", () => {
  const p = { ...plan };
  const frame = sample(0);
  const check = settleWindow(p, frame);
  p.actor = 8;
  Object.assign(frame, sample(1));
  assert.equal(check.observe(frame).status, "pending");
  Object.assign(frame, sample(2));
  assert.equal(check.observe(frame).status, "settled");
  for (const count of [0, 1]) {
    const halted = open();
    if (count) halted.observe(sample(1));
    assert.deepEqual(halted.finish(), { status: "held", reason: "interrupted", samples: count });
    assert.throws(() => halted.observe(sample(count + 1)), /closed/);
  }
});

test("one uncertain input leaves independent surfaces useful", () => {
  const jobs = Array.from({ length: 128 }, (_, i) => {
    const n = i + 1;
    const p = { ...plan, actor: n, controller: n, surface: n, case: n };
    const check = open(p);
    check.observe(sample(1, { view: "settling" }, p));
    check.observe(sample(2, {}, p));
    return () => check.observe(sample(3, n === 17 ? { acks: 9 } : {}, p));
  });
  const outcomes = jobs.map(run => run());
  assert.equal(outcomes.filter(o => o.status === "settled").length, 127);
  assert.equal(outcomes[16].reason, "input");
  assert.equal(JSON.stringify(outcomes).includes(plan.run), false);
});
