// Recorded adapter measurements only. No browser or game input.
import assert from "node:assert/strict";
import { test } from "node:test";
import { reviewTutorialToggle } from "../swg_test_studio/web_fleet/tutorial.mjs";

const plan = { run: "a".repeat(32), sha256: "b".repeat(64), case: 5, target: "highlight",
  actor: 4, surface: 2, controller: 8, inputs: 11, submits: 0 };

function trace() {
  const { actor, ...binding } = plan;
  return Array.from({ length: 9 }, (_, i) => {
    const phase = Math.floor(i / 3), step = i % 3, inputs = plan.inputs + [0, 1, 3][phase];
    const frame = { ...binding, selected: actor, step, clean: true, inputs, acks: inputs,
      ms: 100 + i * 60, count: 50 + i, draws: 200 + i * 3 };
    if (!step) return { ...frame, view: "settling", action: ["inspect", "aim", "toggle-park"][phase] };
    return { ...frame, view: "match", source: phase ? 52 : null, cursor: phase === 1 ? "over" : "away",
      mark: ["checked", "exposed", "clear"][phase], surname: step === 1 ? "blank" : "caret" };
  });
}

test("a covered tick can match its unobscured reference through a blinking caret", () => {
  const frames = trace();
  const decision = reviewTutorialToggle(plan, frames);
  assert.deepEqual(decision, { status: "settled", phase: "toggle-park", reason: null });
  assert.equal(JSON.stringify(decision).includes(plan.run), false);
  assert.deepEqual(frames, trace());
});

test("every pair requires exact evidence, including after the pointer parks", () => {
  for (const [index, changes, reason] of [
    [1, { mark: "exposed" }, "control"], [2, { cursor: "over" }, "control"],
    [4, { cursor: "away" }, "control"], [5, { mark: "clear" }, "control"],
    [4, { mark: "unknown" }, "control"], [5, { source: 51 }, "reference"],
    [7, { source: null }, "reference"], [8, { mark: "checked" }, "control"],
    [8, { cursor: "over" }, "control"], [8, { view: "settling" }, "control"],
  ]) {
    const frames = trace();
    Object.assign(frames[index], changes);
    assert.equal(reviewTutorialToggle(plan, frames).reason, reason);
  }
  for (const index of [1, 2, 4, 5, 7, 8]) {
    for (const surname of ["ink", "partial", null, true]) {
      const frames = trace();
      frames[index].surname = surname;
      assert.equal(reviewTutorialToggle(plan, frames).reason, "field");
    }
  }
});

test("one session, one aim, one toggle and one park with advancing counters", () => {
  for (const [index, changes] of [
    [0, { clean: false }], [2, { draws: 203 }], [3, { count: 52 }],
    [3, { ms: 3221 }], [3, { action: "toggle-park" }], [4, { acks: 11 }],
    [5, { surface: 1 }], [6, { controller: 9 }], [6, { draws: 215 }],
    [6, { action: "aim" }], [7, { selected: 1 }], [7, { inputs: 15, acks: 15 }],
    [8, { submits: 1 }], [8, { extra: true }], [8, { step: 3 }],
  ]) {
    const frames = trace();
    Object.assign(frames[index], changes);
    assert.equal(reviewTutorialToggle(plan, frames).status, "held");
  }
  for (const records of [null, trace().slice(0, 8), [...trace(), trace()[8]]]) {
    assert.equal(reviewTutorialToggle(plan, records).reason, "length");
  }
  for (const changes of [{ inputs: -1 }, { submits: 1 }, { target: "roster" }, { run: "" }]) {
    assert.equal(reviewTutorialToggle({ ...plan, ...changes }, trace()).status, "held");
  }
});

test("missing, extra, invalid or stale evidence cannot settle the sequence", () => {
  for (const [index, row] of trace().entries()) {
    for (const key of Object.keys(row)) {
      const frames = trace();
      delete frames[index][key];
      assert.equal(reviewTutorialToggle(plan, frames).status, "held", `${index} without ${key}`);
    }
    const frames = trace();
    frames[index].extra = true;
    assert.equal(reviewTutorialToggle(plan, frames).status, "held");
    for (const key of ["count", "draws", "ms"]) {
      const changed = trace();
      changed[index][key] = index ? changed[index - 1][key] : null;
      assert.equal(reviewTutorialToggle(plan, changed).status, "held");
    }
  }
});
