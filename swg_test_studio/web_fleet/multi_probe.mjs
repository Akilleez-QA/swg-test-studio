/**
 * Cekis MULTI login probe, Node 22+. Same one-request NDJSON contract,
 * memory checks, process supervision and digest checks as login_probe.mjs.
 * A cohort is one MULTI host and one WebGL 2 context. Background panels
 * normally stop drawing. Evidence is restricted to SWPF advances during
 * observed foreground turns. The hold tests overlapping responsiveness,
 * never simultaneous foreground rendering or authenticated game play.
 */
import { setTimeout as sleep } from "node:timers/promises";
import { pathToFileURL } from "node:url";
import {
  ProbeError, createContext, disposeContext, main, observer, preflight, probe, runCohort, validate,
} from "./login_probe.mjs";

function requireState(ok, message) {
  if (!ok) throw new ProbeError(message);
}

export function verifyMulti(c, signal, request = fetch) {
  return preflight(c, signal, request, true);
}

// The pulse is the earliest handoff after verified progress. It is not a
// timer for forcibly hiding a renderer that has only just received the GPU.
export const switchMs = () => 40;

// Chromium can start an iframe at a complete about:blank, then reuse the
// same global object for the game while replacing its document. A listener
// on the blank document cannot observe that transition. Defer the original
// meter until the host confirms ownership of the committed document.
// This observes an existing fetch. It never generates or redirects one.
function mountMeter(origin, attach) {
  if (window === top || window.parent !== top) return;
  const host = origin + "/native/multi.html";
  const client = origin + "/native/?sharedGpu=1";
  let frame, owner, harness;
  try {
    frame = window.frameElement;
    owner = window.parent;
    harness = owner.__studioMulti;
  } catch { return; }
  function pinned() {
    try {
      return owner === window.parent && owner === top && owner.location.href === host &&
        harness === owner.__studioMulti && typeof harness?.owns === "function" &&
        frame && frame === window.frameElement && frame.ownerDocument === owner.document &&
        frame.src === client && frame.contentWindow === window && frame.contentDocument === document;
    } catch { return false; }
  }
  function committed() {
    return pinned() && location.href === client && harness.owns(frame);
  }
  if (!pinned()) return;
  if (committed()) return attach();
  if (location.href !== "about:blank" && location.href !== client) return;
  const original = globalThis.fetch;
  let delegate;
  function firstFetch(...args) {
    // Restore the exact original before attaching the standard observer.
    // Captured references also delegate once per invocation.
    if (!delegate) {
      delegate = original;
      if (globalThis.fetch === firstFetch) {
        globalThis.fetch = original;
        if (committed()) {
          attach();
          delegate = globalThis.fetch;
        }
      }
    }
    return Reflect.apply(delegate, this, args);
  }
  globalThis.fetch = firstFetch;
}

export function multiObserver(pin, clients, interval) {
  const origin = JSON.stringify(pin.origin);
  return "(" + mountMeter.toString() + ")(" + origin + ",() => {" + observer(pin, true) +
    "});\n(" + installMulti.toString() + ")(" + origin + "," + clients + "," + interval + ");";
}

// Installed in the fresh test page only. The host's own controls implement
// add/select/close. Never force visibility, change game settings or replace
// SWGClassicHost. No event handlers or data from any user's browser.
export function installMulti(origin, capacity, interval) {
  const hostPage = origin + "/native/multi.html";
  const clientPage = origin + "/native/?sharedGpu=1";
  if (window !== top || location.href !== hostPage) return;
  const $ = id => document.getElementById(id);
  const slots = [];
  let current = -1, next = 0, timer, failed = false, stopped = false;
  const clock = () => window.performance.now();
  const fault = () => { failed = true; };
  for (const event of ["error", "unhandledrejection", "pagehide", "webglcontextlost"]) {
    window.addEventListener(event, fault, true);
  }
  const live = () => !failed && !stopped && location.href === hostPage && window.crossOriginIsolated &&
    document.visibilityState === "visible";
  function ready() {
    if (!live()) return -1;
    if (document.readyState === "loading") return 0;
    if (!$("notice")?.hidden) return -1;
    return typeof window.SWGClassicHost?.acquire === "function" && $("first")?.disabled === false &&
      $("add")?.disabled === false && $("count")?.textContent === "0" ? 1 : 0;
  }
  function fail(slot) {
    if (slot) slot.failure = "client reported failure";
    return { failure: "client reported failure" };
  }
  function sample(index) {
    const slot = slots[index];
    if (!slot || !live()) return fail(slot);
    if (slot.failure) return { failure: slot.failure };
    try {
      const { frame, tab } = slot;
      const active = current === index;
      if (frame !== $("game-" + (index + 1)) || tab !== $("tab-" + (index + 1)) ||
          !frame.isConnected || !tab.isConnected || frame.src !== clientPage ||
          tab.getAttribute("aria-selected") !== String(active) ||
          frame.getAttribute("aria-hidden") !== String(!active) || frame.inert !== !active ||
          tab.dataset.state === "error" || tab.title.endsWith(" · Session ended")) return fail(slot);
      const child = frame.contentWindow;
      if ((!child || child.location.href === "about:blank") && !slot.doc) return null;
      if (!child || child.parent !== window || child.frameElement !== frame ||
          child.location.href !== clientPage || !frame.contentDocument ||
          child.document !== frame.contentDocument || (slot.doc && slot.doc !== child.document)) return fail(slot);
      slot.doc = child.document;
      const meter = child.__studioLoginSample?.();
      if (meter?.failure) {
        slot.failure = meter.failure;
        return { failure: slot.failure };
      }
      if (meter?.count == null || tab.dataset.state !== "running") {
        if (slot.raw != null) return fail(slot);
        slot.warming = !!meter && (meter.count != null || meter.waiting === "status" || !meter.waiting);
        return { waiting: !meter ? "meter" : meter.waiting ??
          (tab.dataset.state === "running" ? "counter" : "status"), count: null };
      }

      // Keep each slot's own raw value to detect resets, including resets
      // during background turns. Only add deltas bracketed by two readings
      // in the same foreground turn. Slot changes clear the baseline.
      const n = meter.count;
      if (!Number.isInteger(n) || n < 0 || n > 0xffffffff ||
          (slot.raw != null && ((n - slot.raw) >>> 0) > 1000000)) return fail(slot);
      // Enforce the original ten-second ceiling inside the host as well as
      // at the reader. A late, positive delta cannot erase a missed deadline.
      const now = clock();
      slot.lastProof ??= now;
      const gap = now - slot.lastProof;
      slot.maxGap = Math.max(slot.maxGap, gap);
      if (gap >= 10000 || gap < 0) {
        slot.stalled = true;
        return fail(slot);
      }
      if (active && slot.baseline != null && n !== slot.baseline) {
        slot.frames = (slot.frames + ((n - slot.baseline) >>> 0)) >>> 0;
        slot.lastProof = now;
        if (!slot.progress) {
          slot.productive++;
          slot.progress = true;
        }
      }
      slot.raw = n;
      slot.baseline = active ? n : null;
      return { count: slot.frames };
    } catch {
      return fail(slot);
    }
  }
  function start(index) {
    const slot = slots[index];
    current = index;
    slot.progress = false;
    slot.turnAt = clock();
    slot.turns++;
    slot.baseline = null;
  }
  function leave(arrival) {
    if (current < 0) return;
    const slot = slots[current];
    if (arrival) sample(current);
    slot.maxTurn = Math.max(slot.maxTurn, clock() - slot.turnAt);
    if (!slot.progress && !slot.failure) {
      if (arrival) slot.preempted++;
      else if (slot.raw == null) slot.loading++;
      else slot.expired++;
    }
    slot.baseline = null;
  }
  function allowance(slot) {
    // Divide a 7.2s round among the currently mounted documents. A stalled
    // tab relinquishes its turn. Leave room for observer and timer jitter.
    const ticks = Math.floor(7200 / slots.length / interval);
    const cap = Math.min(1200, interval * Math.max(1, ticks));
    // A document past preload may need a full turn to complete its first
    // draw. Only earlier download / instantiation stages get a shorter slice.
    return slot.raw == null && !slot.warming ? Math.min(cap, 200) : cap;
  }
  function rotate() {
    if (!live() || slots.length < 2) return;
    try {
      const slot = slots[current];
      sample(current);
      if (!slot.failure && !slot.progress && clock() - slot.turnAt < allowance(slot)) return;
      // Adding a client selects the newest tab. Keep a separate cursor so
      // repeated arrivals cannot reset rotation to tab one and starve peers.
      for (let i = 0; i < slots.length; i++) {
        const index = next;
        next = (next + 1) % slots.length;
        if (index === current || slots[index].failure) continue;
        leave(false);
        start(index);
        slots[index].tab.click();
        sample(index);
        break;
      }
    } catch { fault(); }
  }
  function open(index) {
    if (!live() || !Number.isSafeInteger(index) || index !== slots.length || index >= capacity ||
        $("count")?.textContent !== String(index)) return false;
    const add = $(index ? "add" : "first");
    if (!add || add.disabled) return false;
    leave(true);
    add.click();
    const tab = $("tab-" + (index + 1)), frame = $("game-" + (index + 1));
    if (!tab || !frame || $("count")?.textContent !== String(index + 1) ||
        tab.getAttribute("aria-controls") !== frame.id || frame.src !== clientPage ||
        frame.ownerDocument !== document || tab.ownerDocument !== document) {
      fault();
      return false;
    }
    slots.push({ frame, tab, frames: 0, turns: 0, productive: 0, expired: 0,
      loading: 0, preempted: 0, maxGap: 0, maxTurn: 0 });
    start(index);
    if (index === 1) timer = window.setInterval(rotate, interval);
    return true;
  }
  function read(indices) {
    if (!Array.isArray(indices) || indices.length > slots.length) return null;
    return indices.map(index => {
      const slot = slots[index];
      if (!slot || !Number.isSafeInteger(index)) return null;
      const meter = sample(index);
      return { index, meter, stalled: !!slot.stalled, turns: slot.turns, productive: slot.productive,
        expired: slot.expired, preempted: slot.preempted, loading: slot.loading,
        max_gap_ms: Math.ceil(slot.maxGap), max_turn_ms: Math.ceil(slot.maxTurn) };
    });
  }
  function close() {
    stopped = true;
    if (timer != null) window.clearInterval(timer);
    if (location.href !== hostPage) return false;
    while (slots.length) {
      const { tab, frame } = slots.at(-1);
      if (tab !== $("tab-" + slots.length) || frame !== $("game-" + slots.length)) return false;
      tab.click();
      if (tab.getAttribute("aria-selected") !== "true") return false;
      $("close").click();
      if (!$("confirm").open) return false;
      $("accept").click();
      if (frame.isConnected || tab.isConnected || $("confirm").open) return false;
      slots.pop();
    }
    return $("count")?.textContent === "0" && !document.querySelector("#stage iframe");
  }
  function owns(frame) {
    const index = slots.findIndex(slot => slot.frame === frame);
    return live() && index >= 0 && frame.isConnected && frame === $("game-" + (index + 1)) &&
      slots[index].tab === $("tab-" + (index + 1)) && frame.src === clientPage;
  }
  Object.defineProperty(window, "__studioMulti", { value: Object.freeze({ ready, open, read, sample, close, owns }) });
}

// Cohort timers can converge under CPU pressure. Combine only *pending*
// samples into one pipe call. A later request always needs a later reading.
export function sampleQueue(rows, evaluate, signal) {
  const pending = new Map();
  let running = false;
  const keys = ["turns", "productive", "expired", "preempted", "loading", "max_gap_ms", "max_turn_ms"];
  function accept(item, index) {
    requireState(item?.index === index && typeof item.stalled === "boolean" &&
      keys.every(key => Number.isSafeInteger(item[key]) && item[key] >= 0 && item[key] <= 2_000_000) &&
      item.turns >= item.productive + item.expired + item.preempted + item.loading,
      "MULTI host telemetry unavailable");
    const prior = rows[index].foreground;
    requireState(!prior || keys.every(key => item[key] >= prior[key]), "MULTI host telemetry unavailable");
    // No tab titles, URL strings or game logs cross the diagnostic boundary.
    rows[index].foreground = Object.fromEntries(keys.map(key => [key, item[key]]));
    if (item.stalled) throw new ProbeError("engine stall or observation gap");
    return item.meter;
  }
  async function flush() {
    running = true;
    while (pending.size) {
      await sleep(40);
      const group = [...pending];
      pending.clear();
      try {
        signal.throwIfAborted();
        const ids = group.map(([i]) => i);
        const readings = await evaluate("globalThis.__studioMulti.read(" + JSON.stringify(ids) + ")", 9000);
        signal.throwIfAborted();
        requireState(Array.isArray(readings) && readings.length === ids.length, "MULTI host telemetry unavailable");
        group.forEach(([i, task], pos) => {
          try { task.resolve(accept(readings[pos], i)); }
          catch (e) { task.reject(e); }
        });
      } catch (e) {
        for (const [, task] of group) task.reject(e);
      }
    }
    running = false;
  }
  return index => new Promise((resolve, reject) => {
    requireState(Number.isSafeInteger(index) && index >= 0 && index < rows.length &&
      !pending.has(index), "invalid MULTI slot");
    pending.set(index, { resolve, reject });
    if (!running) void flush();
  });
}

export async function runMulti({ c, rows, pipe, pin, signal, emit, admission }) {
  validate(c);
  requireState(pin?.server === c.server && pin.origin === "http://127.0.0.1:" + c.port, "gateway selection mismatch");
  const interval = switchMs(c.clients);
  const browserContextId = await createContext(pipe);
  let evaluate, complete = false;
  try {
    const { targetId } = await pipe.call("Target.createTarget", {
      url: "about:blank", browserContextId, newWindow: true, background: false,
    });
    const { sessionId } = await pipe.call("Target.attachToTarget", { targetId, flatten: true });
    const rpc = (method, params, timeout) => pipe.call(method, params, sessionId, timeout);
    evaluate = async (expression, timeout) => {
      const response = await rpc("Runtime.evaluate", { expression, returnByValue: true }, timeout);
      requireState(!response.exceptionDetails, "MULTI host telemetry unavailable");
      return response.result?.value;
    };
    await rpc("Page.enable");
    await rpc("Emulation.setDeviceMetricsOverride", { width: 1024, height: 768, deviceScaleFactor: 1, mobile: false });
    const source = multiObserver(pin, c.clients, interval);
    await rpc("Page.addScriptToEvaluateOnNewDocument", { source });
    const nav = await rpc("Page.navigate", { url: pin.origin + "/native/multi.html" });
    requireState(!nav.errorText, "MULTI gateway navigation failed");
    const deadline = performance.now() + Math.min(30000, (c.timeout_s - c.seconds) * 1000);
    for (;;) {
      signal.throwIfAborted();
      const ready = await evaluate("globalThis.__studioMulti?.ready()");
      if (ready === 1) break;
      requireState(ready !== -1, "MULTI host rejected setup");
      requireState(performance.now() < deadline, "MULTI host readiness timeout");
      await sleep(100, undefined, { signal });
    }
    emit({ event: "multi", at: (performance.timeOrigin + performance.now()) / 1000,
      clients: c.clients, switch_ms: interval });
    const sample = sampleQueue(rows, evaluate, signal);
    const open = async index => {
      signal.throwIfAborted();
      requireState(Number.isSafeInteger(index) && index >= 0 && index < c.clients, "invalid MULTI slot");
      requireState(await evaluate("globalThis.__studioMulti.open(" + index + ")") === true, "MULTI panel creation failed");
      return () => sample(index);
    };
    await runCohort(c, rows, open, signal, emit, { admission });
    // No late failure can be hidden by the first panel to finish its hold.
    // Keep reported rows immutable. This final reading can only veto them.
    const passed = rows.filter(row => row.passed).map(row => row.index);
    if (passed.length) {
      const audit = await evaluate("globalThis.__studioMulti.read(" + JSON.stringify(passed) + ")", 5000);
      requireState(Array.isArray(audit) && audit.length === passed.length && audit.every((r, i) =>
        r?.index === passed[i] && r.stalled === false && !r.meter?.failure &&
        Number.isInteger(r.meter?.count) && r.meter.count >= 0 && r.meter.count <= 0xffffffff),
      "MULTI host telemetry unavailable");
    }
    complete = true;
  } finally {
    let closed = false;
    try {
      if (evaluate && !signal.aborted) closed = await evaluate("globalThis.__studioMulti?.close()", 3000) === true;
    } finally {
      // The context belongs only to this cohort. Its disposal also handles
      // a host that has crashed or cannot close a particular panel.
      // Share the stock ownership ledger and count only an acknowledged
      // disposal. Leave time for the browser to stop on external cancellation.
      await disposeContext(pipe, browserContextId, signal.aborted ? 500 : 3000);
    }
    if (complete && !signal.aborted) requireState(closed, "MULTI panel cleanup unconfirmed");
  }
}

export function multiProbe(request, emit, options = {}) {
  return probe(request, emit, { ...options, run: runMulti, verify: verifyMulti });
}

if (process.argv[1] && pathToFileURL(process.argv[1]).href === import.meta.url) await main(multiProbe);
