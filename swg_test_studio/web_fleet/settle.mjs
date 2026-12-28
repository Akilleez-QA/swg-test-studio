// Passive review of adapter observations. No timer, image processing or input.
const pins = ["run", "sha256", "case", "surface", "controller", "target"];
const expected = [...pins, "actor", "inputs", "submits"];
const fields = [...pins, "selected", "inputs", "acks", "submits", "clean",
  "step", "ms", "count", "draws", "view"];
const replyFields = [...fields.filter(k => k !== "view"), "line", "sequence"];
const integer = (n, low, high = Number.MAX_SAFE_INTEGER) =>
  Number.isSafeInteger(n) && n >= low && n <= high;
const row = (value, keys) => value !== null && typeof value === "object" &&
  !Array.isArray(value) && Object.keys(value).length === keys.length &&
  keys.every(key => Object.hasOwn(value, key));
const hex = (v, n) => typeof v === "string" && v.length === n && /^[a-f0-9]+$/.test(v);

/**
 * Start one observation window from a pinned plan and a fresh anchor. Feed
 * observations in order. A terminal response applies only to this window.
 */
export function settleWindow(plan, anchor) {
  const reply = plan?.target === "reply";
  if (!row(plan, reply ? [...expected, "expected"] : expected) ||
      (reply && (plan.submits !== 1 || !hex(plan.expected, 64))) ||
      !hex(plan.run, 32) || !hex(plan.sha256, 64) ||
      !integer(plan.case, 1, 0x7fffffff) || !["roster", "highlight", "reply"].includes(plan.target) ||
      !["actor", "surface", "controller"].every(k => integer(plan[k], 1, 128)) ||
      !integer(plan.inputs, 0) || !integer(plan.submits, 0, Math.min(plan.inputs, 1))) {
    throw new Error("Invalid settling plan");
  }
  const fixed = { ...plan };
  const baseline = anchor?.sequence;
  let matched = false, closed = false, samples = 0;

  function issue(sample, step) {
    if (!row(sample, reply ? replyFields : fields) || sample.step !== step || !integer(sample.ms, 0) ||
        !integer(sample.count, 1, 0xffffffff) || !integer(sample.draws, 1)) return "record";
    if (sample.selected !== fixed.actor || pins.some(k => sample[k] !== fixed[k])) return "binding";
    if (sample.inputs !== fixed.inputs || sample.acks !== fixed.inputs ||
        sample.submits !== fixed.submits) return "input";
    if (sample.clean !== true) return "view";
    if (!reply) return ["match", "settling"].includes(sample.view) ? null : "view";
    // The adapter counts rendered response lines, never changing pixels or draws.
    if (!integer(baseline, 0, Number.MAX_SAFE_INTEGER - 1)) return "record";
    if (sample.line === null) return !matched && sample.sequence === baseline ? null : "reply";
    if (!step || sample.sequence !== baseline + 1 || sample.line !== fixed.expected) return "reply";
    return null;
  }

  if (issue(anchor, 0)) throw new Error("Unsafe settling anchor");
  const start = anchor.ms;
  let { ms, count, draws } = anchor;

  function result(status, reason) {
    if (closed) throw new Error("Observation window closed");
    closed = status !== "pending";
    return Object.freeze({ status, reason, samples });
  }

  function observe(sample) {
    if (closed) throw new Error("Observation window closed");
    const problem = issue(sample, ++samples);
    if (problem) return result("held", problem);
    if (sample.ms <= ms || sample.count <= count || sample.count - count > 1_000_000 ||
        sample.draws <= draws) return result("held", "stale");
    if (sample.ms - start > 3000) return result("held", "deadline");
    const match = reply ? sample.line === fixed.expected : sample.view === "match";
    if (matched && match) return result("settled", null);
    if (samples >= 8) return result("held", "limit");
    if (sample.ms - start === 3000) return result("held", "deadline");
    matched = match;
    ({ ms, count, draws } = sample);
    return result("pending", null);
  }

  return Object.freeze({ observe, finish: () => result("held", "interrupted") });
}
