// node --test tests/multi_probe_test.mjs
// Offline, synthetic controls and SWPF pages. No browser, network or game assets.
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import { test } from "node:test";
import { fileURLToPath } from "node:url";
import vm from "node:vm";
import {
  installMulti, runMulti, switchMs, verifyMulti, sampleQueue, multiProbe,
} from "../swg_test_studio/web_fleet/multi_probe.mjs";

const wasm = Buffer.from("multi offline fixture");
const digest = createHash("sha256").update(wasm).digest();
const request = {
  server: "10.23.0.7:45001", port: 48002, wasm_sha256: digest.toString("hex"),
  clients: 2, seconds: 1, stagger_ms: 0, timeout_s: 6,
};
const origin = "http://127.0.0.1:48002";
const hostURL = origin + "/native/multi.html";
const childURL = origin + "/native/?sharedGpu=1";
process.env.SWG_WEB_TEST_SERVER = request.server;
const pin = { server: request.server, origin, boot: "1".repeat(32), tag: '"' + digest.toString("base64url") + '"' };
const config = {
  ready: true, edition: "source", sharedGpu: true, present: "draw", memory64: true,
  entry: "SwgClient.mjs", archives: true, bootId: pin.boot, udp: "ws://127.0.0.1:48002/udp",
  selectedServer: { host: "10.23.0.7", port: 45001 },
};
const fixture = (changes = {}, hash = pin.tag) => async url => {
  assert.ok([origin + "/native/config.json", origin + "/native/SwgClient.wasm"].includes(url));
  const payload = url.endsWith("config.json") ? JSON.stringify({ ...config, ...changes }) : wasm;
  const response = new Response(payload, { headers: { etag: hash } });
  Object.defineProperty(response, "url", { value: url });
  return response;
};

test("MULTI requires the per-run loopback origin, shared draw build, digest and isolated galaxy", async () => {
  const signal = new AbortController().signal;
  assert.deepEqual(await verifyMulti(request, signal, fixture()), pin);
  for (const changes of [
    { sharedGpu: false }, { sharedGpu: undefined }, { sharedGpu: 1 }, { present: "canvas" },
    { selectedServer: { host: "10.23.0.7", port: 45002 } }, { udp: "ws://127.0.0.1:48001/udp" },
    { bootId: "invalid" }, { entry: "another.mjs" }, { memory64: false }, { ready: false },
  ]) await assert.rejects(verifyMulti(request, signal, fixture(changes)), /gateway selection/);
  await assert.rejects(verifyMulti(request, signal, fixture({}, "wrong")), /entity tag/);
  await assert.rejects(verifyMulti({ ...request, wasm_sha256: "2".repeat(64) }, signal, fixture()), /build mismatch/);
});

test("wrong galaxy and arbitrary input keys are rejected by the actual CLI before opening a browser", () => {
  const path = fileURLToPath(new URL("../swg_test_studio/web_fleet/multi_probe.mjs", import.meta.url));
  for (const update of [{ server: "10.23.0.7:45003" }, { username: "PRIVATE" }, { clients: 129 }]) {
    const run = spawnSync(process.execPath, [path], {
      input: JSON.stringify({ ...request, ...update }) + "\n", encoding: "utf8", timeout: 5000,
    });
    assert.equal(run.status, 1);
    assert.equal(run.stderr, "");
    assert.doesNotMatch(run.stdout, /PRIVATE|45003/);
    const result = JSON.parse(run.stdout);
    assert.equal(result.event, "complete");
    assert.equal(result.clean, true);
    assert.deepEqual(result.results, []);
  }
});

// Cooperative host stand-in. It implements the public tab state machine,
// never the probe itself. Manual interval ticks make every switch observable.
function makeHost({ n = 2, source, url = hostURL, isolated = true } = {}) {
  const elements = new Map(), slots = [], listeners = new Map();
  const get = id => elements.get(id);
  const doc = {
    readyState: "complete", visibilityState: "visible", getElementById: get,
    querySelector: name => name === "#stage iframe" ? slots[0]?.frame : undefined,
  };
  let tick, current, ms, time = 0;
  const context = vm.createContext({
    document: doc, location: new URL(url), crossOriginIsolated: isolated, SWGClassicHost: { acquire() {} },
    performance: { now: () => time },
    addEventListener: (name, handler) => listeners.set(name, handler),
    setInterval(fn, interval) { tick = fn; ms = interval; return 12; },
    clearInterval(id) { assert.equal(id, 12); tick = null; },
  });
  const win = vm.runInContext("globalThis.window = globalThis.top = globalThis", context);
  function element(id, values) {
    const el = {
      id, isConnected: true, ownerDocument: doc, attributes: {}, getAttribute(key) { return this.attributes[key]; },
      ...values,
    };
    elements.set(id, el);
    return el;
  }
  function select(index) {
    current = index;
    for (const [i, slot] of slots.entries()) {
      slot.tab.attributes["aria-selected"] = String(i === index);
      slot.frame.attributes["aria-hidden"] = String(i !== index);
      slot.frame.inert = i !== index;
    }
  }
  function add() {
    const idx = slots.length;
    const frame = element("game-" + (idx + 1), { src: childURL, contentDocument: {} });
    const tab = element("tab-" + (idx + 1), {
      title: "Test · Running", dataset: { state: "running" }, click() { select(idx); },
    });
    tab.attributes["aria-controls"] = frame.id;
    const slot = { tab, frame, count: 0, meter: () => ({ count: slot.count }) };
    frame.contentWindow = {
      parent: win, frameElement: frame, document: frame.contentDocument, location: new URL(childURL),
      __studioLoginSample: () => slot.meter(),
    };
    slots.push(slot);
    get("count").textContent = String(slots.length);
    select(idx);
  }
  for (const id of ["first", "add"]) element(id, { disabled: false, click: add });
  element("notice", { hidden: true });
  element("count", { textContent: "0" });
  element("close", { click() { get("confirm").open = true; } });
  element("confirm", { open: false });
  element("accept", { click() {
    assert.equal(current, slots.length - 1);
    const slot = slots.pop();
    for (const el of [slot.frame, slot.tab]) { elements.delete(el.id); el.isConnected = false; }
    get("confirm").open = false;
    get("count").textContent = String(slots.length);
    select(slots.length - 1);
  } });
  vm.runInContext(source ?? "(" + installMulti.toString() + ")(" + JSON.stringify(origin) + "," +
    n + "," + switchMs(n) + ")", context);
  return {
    api: win.__studioMulti, context, win, doc, slots, get,
    tick: (elapsed = ms) => { time += elapsed; tick?.(); }, now: () => time,
    interval: () => tick && ms, active: () => current, event: name => listeners.get(name)(),
  };
}

test("only an isolated, visible, ready MULTI page accepts ordered panel creation", () => {
  assert.equal(makeHost({ url: hostURL + "?other" }).api, undefined);
  assert.equal(makeHost({ isolated: false }).api.ready(), -1);
  const h = makeHost();
  h.doc.readyState = "loading";
  assert.equal(h.api.ready(), 0);
  h.doc.readyState = "complete";
  assert.equal(h.api.ready(), 1);
  h.doc.visibilityState = "hidden";
  assert.equal(h.api.ready(), -1);
  assert.equal(h.api.open(0), false);
  h.doc.visibilityState = "visible";
  for (const i of [-1, 1, 0.5, "0", null]) assert.equal(h.api.open(i), false);
  assert.equal(h.api.open(0), true);
  assert.equal(h.api.open(0), false);
  assert.equal(h.api.open(1), true);
  assert.equal(h.api.open(2), false);
  assert.equal(h.slots.length, 2);
  assert.equal(h.api.close(), true);
  assert.equal(h.slots.length, 0);
  assert.equal(h.interval(), null);
  assert.equal(h.api.open(0), false);
});

test("each panel earns its own foreground advances only, with no credit for hidden frames", () => {
  const h = makeHost();
  h.api.open(0);
  h.slots[0].count = 84;
  assert.equal(h.api.sample(0).count, 0);
  h.slots[0].count += 7;
  h.api.open(1);
  assert.equal(h.api.sample(0).count, 7);
  h.slots[0].count += 500;
  assert.equal(h.api.sample(0).count, 7);
  h.slots[1].count = 18;
  assert.equal(h.api.sample(1).count, 0);
  h.slots[1].count += 6;
  h.tick();
  assert.equal(h.active(), 0);
  assert.equal(h.api.sample(1).count, 6);
  h.slots[0].count += 3;
  h.slots[1].count += 27;
  h.tick();
  assert.equal(h.api.sample(0).count, 10);
  assert.equal(h.api.sample(1).count, 6);
  h.slots[1].count++;
  assert.equal(h.api.sample(1).count, 7);
});

test("SWPF rollover is handled but a counter reset, substituted document or lost panel invalidates its row", () => {
  const h = makeHost();
  h.api.open(0);
  h.slots[0].count = 0xfffffffe;
  assert.equal(h.api.sample(0).count, 0);
  h.slots[0].count = 2;
  assert.equal(h.api.sample(0).count, 4);
  for (const bad of [
    slot => { slot.count = 0; },
    slot => { slot.count = NaN; },
    slot => { slot.count = -1; },
    slot => { slot.frame.inert = true; },
    slot => { slot.tab.dataset.state = "error"; },
    slot => { slot.tab.title = "Client 1 · Session ended"; },
    slot => { slot.frame.contentWindow.document = slot.frame.contentDocument = {}; },
    slot => { slot.frame.contentWindow.location.href = childURL + "#other"; },
    slot => { slot.frame.contentWindow = null; },
    slot => { slot.frame.isConnected = false; },
    slot => { slot.meter = () => ({ waiting: "meter", count: null }); },
  ]) {
    const p = makeHost();
    p.api.open(0);
    p.slots[0].count = 37;
    assert.equal(p.api.sample(0).count, 0);
    bad(p.slots[0]);
    assert.ok(p.api.sample(0).failure);
    assert.ok(p.api.sample(0).failure);
  }
});

test("a real panel meter failure is isolated, a shared graphics loss fails both panels", () => {
  const h = makeHost();
  h.api.open(0);
  h.api.open(1);
  h.slots[0].meter = () => ({ failure: "native client stopped" });
  assert.equal(h.api.sample(0).failure, "native client stopped");
  assert.equal(h.api.sample(1).count, 0);
  h.event("webglcontextlost");
  for (const i of [0, 1]) assert.ok(h.api.sample(i).failure);
});

test("128 simulated panels rotate in order and do not share frame counters", () => {
  const h = makeHost({ n: 128 });
  for (let i = 0; i < 128; ++i) assert.ok(h.api.open(i));
  assert.equal(h.interval(), 40);
  assert.ok(h.interval() * 128 < 10000);
  h.tick();
  for (let i = 0; i < 128; ++i) {
    assert.equal(h.active(), i);
    h.slots[i].count += i + 1;
    h.tick();
  }
  for (let i = 0; i < 128; ++i) assert.equal(h.api.sample(i).count, i + 1);
  assert.equal(h.api.close(), true);
});

test("a stream of new panels cannot reset the turn order of existing clients", () => {
  const h = makeHost({ n: 24 });
  for (let i = 0; i < 4; ++i) assert.ok(h.api.open(i));
  for (let i = 4; i < 24; ++i) {
    h.api.sample(h.active());
    h.slots[h.active()].count++;
    h.tick();
    assert.equal(h.active(), i - 4);
    assert.ok(h.api.open(i));
  }
  h.api.sample(h.active());
  h.slots[h.active()].count++;
  h.tick();
  assert.equal(h.active(), 20);
  assert.ok(h.api.close());
});

// Run the actual host-document and frame observers, native counter reader,
// host controller and hold logic against a synthetic CDP transport.
async function installChild(host, slot, source, changes = {}) {
  const memory = { buffer: new SharedArrayBuffer(4096) };
  const header = new Uint32Array(memory.buffer, 16, 4);
  header.set([0x46505753, 1, 64, 12]);
  const status = { textContent: "Running.", classList: { contains: () => false } };
  const canvas = { clientWidth: 1024, clientHeight: 768 };
  const doc = { visibilityState: "visible", getElementById: id => ({ status, canvas })[id] };
  const context = vm.createContext({
    URL, SharedArrayBuffer, location: new URL(childURL), document: doc, parent: host.win, top: host.win,
    frameElement: slot.frame, WebAssembly: { instantiate: async () => ({ instance: { exports: { swg_perf_block: () => 16n } } }) },
    addEventListener() {}, fetch: fixture(changes), console: { log() {}, warn() {}, error() {} },
  });
  slot.frame.contentDocument = doc;
  slot.frame.contentWindow = vm.runInContext("globalThis.window = globalThis", context);
  vm.runInContext(source, context);
  assert.equal(context.__studioMulti, undefined);
  assert.equal(context.__studioLoginSample().waiting, "gateway");
  await context.fetch(origin + "/native/config.json");
  await context.fetch(origin + "/native/SwgClient.wasm");
  await context.WebAssembly.instantiate(wasm, { env: { memory } });
  context.console.log("Preloading took 123ms");
  slot.counter = header;
  assert.equal(context.__studioLoginSample().count, 12);
}

function fakeRun({ isolated = true, freeze = -1, abortOpen = false, failClose = false, failAudit = false,
                   invalidContext = false, lostDisposal = false } = {}) {
  const events = [], commands = [], controller = new AbortController();
  const rows = Array.from({ length: 2 }, (_, index) => ({
    index, passed: false, started: null, ended: null, first_frame: null, last_frame: null, frames: 0,
  }));
  let source, host;
  const pipe = {
    contexts: new Set(), retiring: new Set(), disposed: 0,
    async call(method, params = {}, sessionId, timeout) {
      commands.push(method);
      assert.equal(sessionId, method.startsWith("Target.") ? undefined : "private");
      switch (method) {
        case "Target.createBrowserContext":
          assert.equal(params.disposeOnDetach, true);
          return { browserContextId: invalidContext ? "" : "once" };
        case "Target.createTarget":
          assert.equal(params.url, "about:blank");
          assert.equal(params.browserContextId, "once");
          return { targetId: "tab" };
        case "Target.attachToTarget":
          assert.equal(params.targetId, "tab");
          return { sessionId: "private" };
        case "Page.enable":
        case "Emulation.setDeviceMetricsOverride": return {};
        case "Page.addScriptToEvaluateOnNewDocument": source = params.source; return {};
        case "Page.navigate":
          assert.equal(params.url, hostURL);
          host = makeHost({ source, isolated });
          assert.equal(host.win.__studioLoginSample, undefined);
          return {};
        case "Runtime.evaluate": {
          const code = params.expression;
          if (code.includes(".read(")) {
            if (failAudit && rows.every(r => r.passed)) host.event("webglcontextlost");
            // Simulate half a second of scheduler ticks per read batch.
            for (let i = 0; i < 12; ++i) {
              const slot = host.slots[host.active()];
              if (slot.counter && host.active() !== freeze) slot.counter[3]++;
              host.tick();
            }
          }
          if (code.includes(".close()") && failClose) return { result: { value: false } };
          const value = vm.runInContext(code, host.context);
          if (code.includes(".open(")) {
            assert.equal(value, true);
            const slot = host.slots.at(-1);
            await installChild(host, slot, source);
            if (abortOpen) controller.abort();
          }
          return { result: { value } };
        }
        case "Target.disposeBrowserContext":
          assert.deepEqual(params, { browserContextId: "once" });
          assert.equal(timeout, controller.signal.aborted ? 500 : 3000);
          if (lostDisposal) return undefined;
          return {};
        default: assert.fail(method);
      }
    },
  };
  const execute = () => runMulti({
    c: request, pipe, pin, rows, signal: controller.signal, admission: () => 8192, emit: e => events.push(e),
  });
  return { execute, rows, commands, events, pipe, host: () => host };
}

test("one host and one context support a measured overlapping hold through both embedded observers", async () => {
  const run = fakeRun();
  await run.execute();
  for (const command of ["Target.createTarget", "Target.createBrowserContext", "Page.navigate", "Target.disposeBrowserContext"]) {
    assert.equal(run.commands.filter(x => x === command).length, 1);
  }
  assert.equal(run.commands.at(-1), "Target.disposeBrowserContext");
  assert.equal(run.pipe.disposed, 1);
  assert.equal(run.pipe.contexts.size, 0);
  assert.equal(run.host().slots.length, 0);
  assert.equal(run.events.filter(x => x.event === "client").length, 2);
  assert.equal(run.events.find(x => x.event === "hold").presenting, 2);
  for (const row of run.rows) {
    assert.ok(row.passed, row.error);
    assert.ok(row.frames > 0 && row.first_frame >= row.started && row.last_frame <= row.ended);
  }
  const overlap = Math.min(...run.rows.map(r => r.last_frame)) - Math.max(...run.rows.map(r => r.first_frame));
  assert.ok(overlap >= request.seconds);
});

test("an aborted, rejected or unconfirmed host still disposes only its own context", async () => {
  for (const options of [{ isolated: false }, { abortOpen: true }, { failClose: true }]) {
    const run = fakeRun(options);
    if (options.abortOpen) {
      await run.execute();
      assert.ok(run.rows.every(r => !r.passed));
    } else {
      await assert.rejects(run.execute(), options.failClose ? /cleanup/ : /rejected setup/);
    }
    assert.equal(run.commands.at(-1), "Target.disposeBrowserContext");
    assert.equal(run.pipe.disposed, 1);
    assert.equal(run.pipe.contexts.size, 0);
  }
});

test("one frozen worker never receives credit from a rotating, responsive sibling", async () => {
  const run = fakeRun({ freeze: 1 });
  await run.execute();
  assert.equal(run.events.find(x => x.event === "hold").presenting, 1);
  assert.equal(run.rows[0].passed, true);
  assert.equal(run.rows[1].passed, false);
  assert.equal(run.rows[1].first_frame, null);
  assert.equal(run.rows[1].frames, 0);
  assert.match(run.rows[1].error, /timeout/);
});

test("MULTI refuses a missing context identity before creating or disposing any tab", async () => {
  const run = fakeRun({ invalidContext: true });
  await assert.rejects(run.execute(), /identity/);
  assert.deepEqual(run.commands, ["Target.createBrowserContext"]);
  assert.equal(run.pipe.contexts.size, 0);
  assert.equal(run.pipe.disposed, 0);
});

test("MULTI does not credit an unacknowledged context disposal", async () => {
  const run = fakeRun({ isolated: false, lostDisposal: true });
  await assert.rejects(run.execute(), /cleanup unconfirmed/);
  assert.deepEqual([...run.pipe.contexts], ["once"]);
  assert.equal(run.pipe.disposed, 0);
  assert.equal(run.commands.filter(c => c === "Target.disposeBrowserContext").length, 1);
});

test("the worker checks the operator-pinned build before dispatch", async t => {
  let dispatched = false;
  t.mock.method(globalThis, "fetch", fixture());
  const result = await multiProbe({ ...request, wasm_sha256: "2".repeat(64) }, () => {}, {
    admission: () => 32000, disk: { read: () => 65536, env: {} }, launch: () => { dispatched = true; },
  });
  assert.equal(result.clean, true);
  assert.equal(result.error, "WASM build mismatch");
  assert.equal(dispatched, false);
});

test("a ready panel keeps its unproven turn then hands off on the first pulse after proof", () => {
  const h = makeHost();
  h.api.open(0); h.api.open(1);
  h.api.sample(1);
  for (let i=0; i<9; ++i) h.tick();
  assert.equal(h.active(),1);
  h.slots[1].count++;
  h.tick();
  assert.equal(h.active(),0);
  assert.equal(h.api.sample(1).count,1);
  assert.equal(h.api.read([1])[0].productive,1);
  assert.equal(h.api.read([1])[0].max_turn_ms,400);
  h.api.close();
});

test("an unready download gets a short turn, while the first real draw has room to finish", () => {
  for(const waiting of ["preload","status"]) {
    const h=makeHost();
    h.api.open(0); h.api.open(1);
    h.slots[1].meter=()=>({waiting,count:null});
    for(let i=0;i<5;++i)h.tick();
    assert.equal(h.active(),waiting==="preload"?0:1);
    if(waiting==="status") {
      h.slots[1].meter=()=>({count:h.slots[1].count});
      h.tick(); h.slots[1].count++; h.tick();
      assert.equal(h.active(),0);
      assert.equal(h.api.sample(1).count,1);
    } else {
      assert.equal(h.api.read([1])[0].loading,1);
    }
    h.api.close();
  }
});

test("late meter motion cannot clear a ten-second observation gap", () => {
  const h=makeHost();
  h.api.open(0);
  assert.equal(h.api.sample(0).count,0);
  h.tick(9999); h.slots[0].count++;
  assert.equal(h.api.sample(0).count,1);
  h.tick(10000); h.slots[0].count++;
  const [reading]=h.api.read([0]);
  assert.equal(reading.stalled,true);
  assert.equal(reading.meter.count,undefined);
  assert.equal(reading.max_gap_ms,10000);
  h.api.close();
});

// One deliberately slow mock renderer needs 360 ms of uninterrupted foreground
// to show a draw. Others need 80..240ms. Hidden counter movement is not credit.
function driveTurns(n, { stuck = false } = {}) {
  const h = makeHost({ n });
  for(let i=0;i<n;i++) assert.ok(h.api.open(i));
  const all=Array.from({length:n},(_,i)=>i);
  for(const index of all)h.api.sample(index);
  let dwell=0;
  while(h.now()<32000) {
    const current=h.active(), ms=h.interval();
    dwell+=ms;
    const cost=current===6?(stuck?Infinity:360):80+40*(current%5);
    if(dwell>=cost){h.slots[current].count++;dwell=0;}
    for(const index of all)if(index!==current)h.slots[index].count+=3;
    h.tick();
    if(h.active()!==current)dwell=0;
    if(Math.floor(h.now()/500)!==Math.floor((h.now()-ms)/500))
      for(const i of all)h.api.sample(i);
  }
  const rows = h.api.read(all);
  assert.equal(h.api.close(),true);
  return rows;
}

test("a panel needing 360 ms of foreground advances at widths 8, 12 and 16", t => {
  for(const width of [8,12,16]) {
    const rows=driveTurns(width);
    assert.ok(rows.every(r=>!r.stalled && r.productive>=8 && r.max_gap_ms<=3600));
    assert.ok(rows.every(r=>r.meter.count===r.productive && r.expired===0));
    const counts=rows.map(r=>r.productive);
    assert.ok(Math.max(...counts)-Math.min(...counts)<=1);
    t.diagnostic("Simulated width " + width + ", productive turns " + Math.min(...counts) + ".." +
      Math.max(...counts) + ", longest gap " + Math.max(...rows.map(r=>r.max_gap_ms)) + " ms");
  }
});

test("a frozen renderer loses its own verdict without keeping responsive peers off screen", () => {
  const rows=driveTurns(8,{stuck:true});
  assert.ok(rows[6].stalled && rows[6].expired>0 && !rows[6].productive);
  assert.ok(rows.filter((_,i)=>i!==6).every(r=>r.meter.count>10 && !r.stalled));
});

test("one fresh read batch, no duplicate credit, delayed requests never receive cached samples",async()=>{
  const rows=[{},{}], calls=[], signal=new AbortController().signal;
  let release, issued;
  const entered=new Promise(resolve=>{issued=resolve;});
  const gate=new Promise(resolve=>{release=resolve;});
  const sample=sampleQueue(rows, async expression=>{
    const ids=JSON.parse(expression.slice(expression.indexOf("(")+1,-1));
    calls.push(ids);
    if(calls.length===1){issued();await gate;}
    return ids.map(index=>({index,stalled:false,meter:{count:calls.length},turns:1,productive:1,
      expired:0,preempted:0,loading:0,max_gap_ms:0,max_turn_ms:0,private:"do not keep"}));
  },signal);
  const a=sample(0), b=sample(1);
  await assert.rejects(sample(1),/invalid MULTI slot/);
  await entered;
  const fresh=sample(0);
  release();
  assert.deepEqual(await Promise.all([a,b,fresh]),[{count:1},{count:1},{count:2}]);
  assert.deepEqual(calls,[[0,1],[0]]);
  assert.ok(!JSON.stringify(rows).includes("private"));
});

test("lost foreground telemetry and forged or regressing diagnostics fail closed",async()=>{
  const rows=[{}], base={index:0,stalled:false,meter:{count:1},turns:1,productive:1,
    expired:0,preempted:0,loading:0,max_gap_ms:400,max_turn_ms:400};
  let item=base;
  const sample=sampleQueue(rows,async()=>[item],new AbortController().signal);
  assert.equal((await sample(0)).count,1);
  for (const bad of [{index:10},{turns:0},{productive:0},{max_gap_ms:1},{max_turn_ms:-1},{loading:NaN}]) {
    item={...base,...bad};
    await assert.rejects(sample(0),/telemetry/);
  }
  item={...base,stalled:true};
  await assert.rejects(sample(0),/observation gap/);
});

test("a lost graphics context after the shared hold vetoes the apparent all-panel success",async()=>{
  const run=fakeRun({failAudit:true});
  await assert.rejects(run.execute(),/MULTI host telemetry unavailable/);
  assert.equal(run.pipe.disposed,1);
});

test("MULTI checks disk before gateway access and a shared context allocation", async () => {
  let dispatched = false;
  const result = await multiProbe(request, () => {}, {
    admission: () => 32000, disk: { read: () => 2175, env: {} }, launch: () => { dispatched = true; },
  });
  assert.equal(result.clean, true);
  assert.equal(result.error, "disk reserve reached");
  assert.equal(dispatched, false);
});
