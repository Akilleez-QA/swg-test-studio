// Synthetic readbacks. No page, keyboard or dispatch callback is available.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { test } from "node:test";
import { settleWindow } from "../swg_test_studio/web_fleet/settle.mjs";

const digest = text => createHash("sha256").update(text).digest("hex");
const empty = digest(""), slash = digest("/"), command = digest("/example");
const plan = { run: "a".repeat(32), sha256: "b".repeat(64), case: 1,
  actor: 7, surface: 3, controller: 9, target: "draft", inputs: 8, submits: 0,
  prior: slash, expected: command };

function sample(step, extra = {}, { actor, prior, expected, ...binding } = plan) {
  return { ...binding, selected: actor, acks: binding.inputs, clean: true, step,
    ms: 100 * step, count: 50 + 5 * step, draws: 700 + 19 * step, chat: true,
    draft_sha256: step ? expected : prior, ...extra };
}
const open = (p = plan) => settleWindow(p, sample(0, {}, p));

test("a delayed slash or full draft can settle on the last two fresh frames", () => {
  for (const p of [{ ...plan, inputs: 1, prior: empty, expected: slash }, plan]) {
    const check = open(p);
    for (const step of [1, 2]) {
      assert.equal(check.observe(sample(step, { draft_sha256: p.prior }, p)).status, "pending");
    }
    assert.equal(check.observe(sample(3, {}, p)).status, "pending");
    assert.deepEqual(check.observe(sample(4, { ms: 5500 }, p)),
      { status: "settled", reason: null, samples: 4 });
    assert.throws(() => check.observe(sample(5, {}, p)), /closed/);
  }
});

test("draft review requires distinct planned text and a verified prior line", () => {
  for (const bad of [{ submits: 1 }, { inputs: 0 }, { expected: empty }, { prior: command },
    { expected: plan.sha256 }, { prior: plan.sha256 }, { expected: "raw" }, { prior: null },
    { expected: command.toUpperCase() }, { expected: command + "\n" }, { expected: null }]) {
    assert.throws(() => open({ ...plan, ...bad }), /plan/);
  }
  for (const bad of [{ draft_sha256: command }, { draft_sha256: null }, { chat: false },
    { acks: 7 }, { view: "match" }, { selected: 8 }, { clean: false }]) {
    assert.throws(() => settleWindow(plan, sample(0, bad)), /anchor/);
  }
});

test("a conflicting draft, lost focus or extra input ends the attempt permanently", () => {
  for (const bad of [{ draft_sha256: digest("/Example") }, { draft_sha256: digest("/example ") },
    { draft_sha256: null }, { draft_sha256: empty }, { draft_sha256: digest("/ex") },
    { chat: false }, { chat: 1 }, { controller: 10 }, { selected: 8 }, { surface: 4 },
    { clean: false }, { inputs: 9, acks: 9 }, { acks: 7 }, { submits: 1 },
    { step: 0 }, { count: 50 }, { draws: 700 }, { ms: 0 }, { raw: "private" }]) {
    for (const after of [0, 1]) {
      const check = open();
      if (after) check.observe(sample(1));
      assert.equal(check.observe(sample(1 + after, bad)).status, "held");
      assert.throws(() => check.observe(sample(2 + after)), /closed/);
    }
  }
  const lost = open();
  lost.observe(sample(1));
  assert.equal(lost.observe(sample(2, { draft_sha256: slash })).reason, "draft");
  assert.throws(() => lost.observe(sample(3)), /closed/);
});

test("a single sighting, interruption or expired capture cannot settle a draft", () => {
  const lone = open();
  for (let step = 1; step <= 3; step++) {
    assert.equal(lone.observe(sample(step, { draft_sha256: slash })).status, "pending");
  }
  assert.equal(lone.observe(sample(4)).reason, "limit");
  const interrupted = open();
  interrupted.observe(sample(1));
  assert.equal(interrupted.finish().reason, "interrupted");
  assert.throws(() => interrupted.observe(sample(2)), /closed/);
  const expired = open();
  expired.observe(sample(1));
  assert.equal(expired.observe(sample(2, { ms: 5501 })).reason, "deadline");
  assert.equal(open().observe(sample(1, { ms: 5500 })).reason, "deadline");
});

test("reused buffers cannot change a draft plan and results contain no text digests", () => {
  const p = { ...plan }, frame = sample(0);
  const check = settleWindow(p, frame);
  Object.assign(p, { actor: 8, expected: empty, prior: command });
  Object.assign(frame, sample(1));
  assert.equal(check.observe(frame).status, "pending");
  Object.assign(frame, sample(2));
  assert.deepEqual(check.observe(frame), { status: "settled", reason: null, samples: 2 });
});
