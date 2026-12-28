// Synthetic adapter records only. The reviewer receives no pixels or input channel.
import assert from "node:assert/strict";
import { test } from "node:test";
import { settleWindow } from "../swg_test_studio/web_fleet/settle.mjs";

const plan = { run: "a".repeat(32), sha256: "b".repeat(64), case: 1,
  actor: 7, surface: 3, controller: 9, target: "reply", inputs: 10, submits: 1,
  expected: "c".repeat(64) };
const other = "d".repeat(64);
const quiet = { sequence: 37, line: null };

function sample(step, extra = {}) {
  const { actor, expected, ...binding } = plan;
  return { ...binding, selected: actor, acks: binding.inputs, clean: true, step,
    ms: 100 * step, count: 50 + 5 * step, draws: 700 + 19 * step,
    sequence: quiet.sequence + 1, line: expected, ...extra };
}
const open = () => settleWindow(plan, sample(0, quiet));

test("footer redraws earn no credit before a delayed reply persists", () => {
  const check = open();
  // The footer changes on both frames while the adapter sees no new line.
  assert.equal(check.observe(sample(1, { ...quiet, ms: 221 })).status, "pending");
  assert.equal(check.observe(sample(2, { ...quiet, ms: 373 })).status, "pending");
  assert.equal(check.observe(sample(3, { ms: 760 })).status, "pending");
  assert.deepEqual(check.observe(sample(4, { ms: 850 })),
    { status: "settled", reason: null, samples: 4 });
  assert.throws(() => check.observe(sample(5)), /closed/);
});

test("a reply requires one submission, a pinned digest and an empty baseline", () => {
  for (const key of Object.keys(plan)) {
    const p = { ...plan };
    delete p[key];
    assert.throws(() => settleWindow(p, sample(0, quiet)), /plan/);
  }
  for (const bad of [{ submits: 0 }, { submits: 2 }, { inputs: 0 }, { expected: null },
    { expected: "C".repeat(64) }, { expected: "c".repeat(63) }, { expected: "x".repeat(64) },
    { expected: plan.expected + "\n" }, { target: "highlight" }]) {
    assert.throws(() => settleWindow({ ...plan, ...bad }, sample(0, quiet)), /plan/);
  }
  for (const bad of [{ line: plan.expected }, { line: other }, { line: undefined },
    { sequence: -1 }, { sequence: 1.5 }, { sequence: "37" }, { sequence: 2 ** 53 },
    { view: "match" }, { selected: 8 }, { acks: 9 }]) {
    assert.throws(() => settleWindow(plan, sample(0, { ...quiet, ...bad })), /anchor/);
  }
});

test("a retained, skipped, mismatched or ambiguous first line stops the check", () => {
  for (const bad of [{ sequence: 37 }, { sequence: 36 }, { sequence: 39 }, { line: other },
    { line: null }, { line: undefined }, { sequence: "38" }, { sequence: 38.5 },
    { sequence: 36, line: null }, { view: "match" }, { expected: plan.expected }]) {
    const check = open();
    assert.equal(check.observe(sample(1, bad)).status, "held");
    assert.throws(() => check.observe(sample(2)), /closed/);
  }
});

test("a second message, a lost reply or a stale frame cannot confirm the first", () => {
  for (const bad of [{ sequence: 39 }, { sequence: 37 }, { line: other }, { line: null },
    quiet, { selected: 8 }, { surface: 4 }, { controller: 10 }, { case: 2 }, { clean: false },
    { inputs: 11, acks: 11 }, { submits: 2 }, { acks: 9 }, { count: 55 }, { draws: 719 },
    { ms: 100 }, { step: 1 }]) {
    const check = open();
    assert.equal(check.observe(sample(1)).status, "pending");
    assert.equal(check.observe(sample(2, bad)).status, "held");
    assert.throws(() => check.observe(sample(3)), /closed/);
  }
});

test("the final permitted frame can confirm a reply but cannot start a new pair", () => {
  for (const first of [7, 8, 9]) {
    const check = open();
    for (let step = 1; step < 8; ++step) {
      assert.equal(check.observe(sample(step, step < first ? quiet : {})).status, "pending");
    }
    assert.equal(check.observe(sample(8, first > 8 ? quiet : {})).status,
      first === 7 ? "settled" : "held");
  }
  for (const ms of [3000, 3001]) {
    const check = open();
    check.observe(sample(1, { ms: 2990 }));
    assert.equal(check.observe(sample(2, { ms })).status, ms === 3000 ? "settled" : "held");
  }
  const interrupted = open();
  interrupted.observe(sample(1));
  assert.deepEqual(interrupted.finish(), { status: "held", reason: "interrupted", samples: 1 });
  assert.throws(() => interrupted.observe(sample(2)), /closed/);
});

test("reusing a capture buffer cannot move the baseline or replace the expected line", () => {
  const p = { ...plan };
  const frame = sample(0, { sequence: 0, line: null });
  const check = settleWindow(p, frame);
  p.expected = other;
  Object.assign(frame, sample(1, { sequence: 1 }));
  assert.equal(check.observe(frame).status, "pending");
  Object.assign(frame, sample(2, { sequence: 1 }));
  assert.equal(check.observe(frame).status, "settled");
});
