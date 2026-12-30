// Review recorded observations only. This module cannot move a pointer or submit a form.
import { settleWindow } from "./settle.mjs";

const phases = [
  ["inspect", 0, "away", "checked"],
  ["aim", 1, "over", "exposed"],
  ["toggle-park", 3, "away", "clear"],
];

/** Review one tutorial checkbox transition on the character name form. */
export function reviewTutorialToggle(plan, records) {
  const held = (phase, reason) => Object.freeze({ status: "held", phase, reason });
  if (plan?.target !== "highlight" || plan.submits !== 0 || !Number.isSafeInteger(plan.inputs) ||
      !Number.isSafeInteger(plan.inputs + 3) || plan.inputs < 0) return held(null, "plan");
  if (!Array.isArray(records) || records.length !== 9) return held(null, "length");

  let index = 0, reference = null, previous;
  for (const [phase, inputs, pointer, glyph] of phases) {
    const { action, ...anchor } = records[index++] ?? {};
    if (action !== phase || anchor.view !== "settling") return held(phase, "anchor");
    let window;
    try {
      window = settleWindow({ ...plan, inputs: plan.inputs + inputs }, anchor);
    } catch {
      return held(phase, "anchor");
    }
    if (previous && (anchor.ms <= previous.ms || anchor.ms - previous.ms > 3000 ||
        anchor.count <= previous.count || anchor.count - previous.count > 1_000_000 ||
        anchor.draws <= previous.draws)) return held(phase, "stale");

    for (let step = 1; step <= 2; ++step) {
      const { cursor, mark, surname, source, ...sample } = records[index++] ?? {};
      if (source !== reference) return held(phase, "reference");
      if (cursor !== pointer || mark !== glyph || sample.view !== "match") return held(phase, "control");
      if (surname !== "blank" && surname !== "caret") return held(phase, "field");
      const decision = window.observe(sample);
      if (decision.status !== (step === 1 ? "pending" : "settled")) return held(phase, decision.reason);
      previous = sample;
    }
    // Bind both later pairs to the very same unobscured, checked frame.
    if (phase === "inspect") reference = previous.count;
  }
  return Object.freeze({ status: "settled", phase: "toggle-park", reason: null });
}
