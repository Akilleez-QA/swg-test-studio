// node --test tests/login_probe_test.mjs
// All fixtures are local. No browser launch, gateway, credentials or game assets.
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import { EventEmitter } from "node:events";
import { existsSync, statSync } from "node:fs";
import { PassThrough } from "node:stream";
import { test } from "node:test";
import { fileURLToPath } from "node:url";
import vm from "node:vm";
import {
  ProbeError, SessionPipe, availableMiB, browserCommand, createContext, disposeContext, frameCount, memoryAdmission, observeFrame,
  diskAdmission, observer, oneRequest, preflight, probe as runProbe, profileMiB, runCohort, validate,
} from "../swg_test_studio/web_fleet/login_probe.mjs";

// Synthetic hosts have a fixed profile volume regardless of the CI runner.
const probe = (plan, emit, options) => runProbe(plan, emit, {
  disk: { read: () => 65536, env: {} }, ...options,
});

const bytes = Buffer.from("test module");
const sha = createHash("sha256").update(bytes).digest();
const request = {
  port: 48001, wasm_sha256: sha.toString("hex"), server: "10.23.0.7:45001",
  clients: 2, seconds: 1, stagger_ms: 20, timeout_s: 5,
};
process.env.SWG_WEB_TEST_SERVER = request.server;
const pin = { server: request.server, origin: "http://127.0.0.1:48001", boot: "a".repeat(32), tag: '"' + sha.toString("base64url") + '"' };
const config = {
  ready: true, edition: "source", memory64: true, entry: "SwgClient.mjs", archives: true,
  selectedServer: { host: "10.23.0.7", port: 45001 }, bootId: pin.boot, udp: "ws://127.0.0.1:48001/udp",
};

function fixture({ cfg = config, module = bytes, etag = pin.tag, redirect, headers = {} } = {}) {
  return async url => {
    const data = url.endsWith("config.json") ? JSON.stringify(cfg) : module;
    const response = new Response(data, { headers: { etag, ...headers } });
    Object.defineProperty(response, "url", { value: redirect || url });
    return response;
  };
}

test("schema pins the galaxy, rejects URLs, unknown fields, impossible and oversized cohorts", () => {
  assert.equal(validate(request), request);
  for (const changes of [
    { url: "http://invalid/" }, { server: "10.23.0.7:45003" }, { username: "x" },
    { port: "48001" }, { port: 0 }, { port: 1023 }, { port: 65536 }, { seconds: Infinity },
    { clients: 0 }, { clients: 129 }, { clients: 1.5 }, { stagger_ms: -1 },
    { stagger_ms: 4000 }, { wasm_sha256: "gg".repeat(32) }, { timeout_s: 3600 },
  ]) assert.throws(() => validate({ ...request, ...changes }));
});

test("the deployment requires matching, canonical private IPv4 and unprivileged port", () => {
  try {
    delete process.env.SWG_WEB_TEST_SERVER;
    assert.throws(() => validate(request), /private test server/);
    for (const server of ["127.0.0.1:1024", "100.64.0.1:45001", "100.127.255.254:65535",
      "172.16.1.1:2000", "172.31.255.254:4200", "192.168.2.1:5000"]) {
      process.env.SWG_WEB_TEST_SERVER = server;
      assert.throws(() => validate(request), /dedicated test gateway/);
      assert.equal(validate({ ...request, server }).server, server);
    }
    for (const server of ["8.8.8.8:45001", "172.32.0.1:45001", "172.15.0.1:45001", "100.63.0.1:45001",
      "100.128.0.1:45001", "169.254.0.1:45001", "0.0.0.0:45001", "127.1:45001", "[::1]:45001",
      "localhost:45001", "10.002.1.1:45001", "10.1.2.300:45001", "10.2.2.2:045001", "10.2.2.2:1023",
      "10.2.2.2:65536", "10.2.2.2:45001\n", "http://10.2.2.2:45001", "10.2.2.2:45001/path", ""]) {
      process.env.SWG_WEB_TEST_SERVER = server;
      assert.throws(() => validate({ ...request, server }), /private test server/);
    }
  } finally {
    process.env.SWG_WEB_TEST_SERVER = request.server;
  }
});

test("both CLI entry points reject shared board operation before reading a request", () => {
  for (const mode of ["login", "multi"]) {
    const source = fileURLToPath(new URL("../swg_test_studio/web_fleet/" + mode + "_probe.mjs", import.meta.url));
    const run = spawnSync(process.execPath, [source], {
      env: { ...process.env, SWG_PULL_BOARD: "assigned" }, input: "", encoding: "utf8", timeout: 4000,
    });
    assert.equal(run.status, 1);
    assert.equal(run.stderr, "");
    assert.match(JSON.parse(run.stdout).error, /shared board/);
  }
});

test("CLI rejects malformed input without echoing supplied contents", () => {
  const source = fileURLToPath(new URL("../swg_test_studio/web_fleet/login_probe.mjs", import.meta.url));
  for (const input of ["PRIVATE\n", JSON.stringify(request) + "\nPRIVATE\n", "x".repeat(4097)]) {
    const run = spawnSync(process.execPath, [source], { encoding: "utf8", input, timeout: 4000 });
    assert.equal(run.status, 1);
    assert.equal(run.stderr, "");
    assert.equal(JSON.parse(run.stdout).event, "complete");
    assert.ok(!run.stdout.includes("PRIVATE"));
  }
});

test("one line starts a run without waiting for EOF and an incomplete request is interruptible", async () => {
  const input = new PassThrough();
  const ready = oneRequest(input);
  input.write(JSON.stringify(request) + "\n");
  assert.deepEqual(await ready, request);
  const pending = new PassThrough(), controller = new AbortController();
  const read = oneRequest(pending, controller.signal);
  pending.write("{");
  controller.abort();
  await assert.rejects(read, /request interrupted/);
  assert.ok(pending.destroyed);
});

test("preflight verifies origin, gateway, bounded content, digest and strong entity tag", async () => {
  const signal = new AbortController().signal;
  const resources = [];
  assert.deepEqual(await preflight(request, signal, (url, options) => {
    assert.equal(options.redirect, "error");
    assert.equal(options.credentials, "omit");
    resources.push(url);
    return fixture()(url);
  }), pin);
  assert.deepEqual(resources, [pin.origin + "/native/config.json", pin.origin + "/native/SwgClient.wasm"]);
  for (const changes of [
    { ready: false }, { memory64: false }, { edition: "other" }, { bootId: "" }, { archives: false },
    { selectedServer: { ...config.selectedServer, port: 45003 } }, { udp: "ws://other/udp" },
  ]) await assert.rejects(preflight(request, signal, fixture({ cfg: { ...config, ...changes } })), /selection mismatch/);
  await assert.rejects(preflight(request, signal, fixture({ module: "other" })), /build mismatch/);
  await assert.rejects(preflight(request, signal, fixture({ etag: "W/" + pin.tag })), /tag mismatch/);
  await assert.rejects(preflight(request, signal, fixture({ redirect: "https:\/\/elsewhere.invalid/" })), /invalid gateway/);
  await assert.rejects(preflight(request, signal, fixture({ headers: { "Content-Length": "9000000" } })), /invalid gateway/);
  await assert.rejects(preflight(request, signal, fixture({ cfg: "x".repeat(1048576) })), /oversized/);
});

test("command uses one throwaway profile and anonymous pipes on Mac and headless Linux", () => {
  for (const platform of ["linux", "darwin"]) {
    const { args, exe } = browserCommand("/tmp/testing", platform, "");
    assert.ok(exe.endsWith(platform === "linux" ? "/chromium-automation" : "/Google Chrome"));
    assert.ok(args.includes("--headless=new") && args.includes("--remote-debugging-pipe"));
    assert.ok(args.includes("--user-data-dir=/tmp/testing"));
    assert.ok(!args.some(flag => /no-sandbox|debugging-port|disable-web-security/.test(flag)));
  }
  assert.equal(browserCommand("/tmp/testing", "linux", "/absolute/guard").exe, "/absolute/guard");
  assert.throws(() => browserCommand("/tmp/testing", "linux", "relative/guard"));
});

test("memory reserve respects the smallest ancestor cgroup and macOS page size", () => {
  const data = {
    "/proc/meminfo": "MemAvailable: 8388608 kB",
    "/proc/self/cgroup": "0::/parent/child\n",
    "/sys/fs/cgroup/memory.max": "max",
    "/sys/fs/cgroup/parent/memory.max": "4294967296",
    "/sys/fs/cgroup/parent/memory.current": "3221225472",
    "/sys/fs/cgroup/parent/child/memory.max": "max",
  };
  assert.equal(availableMiB("linux", file => data[file]), 1024);
  assert.equal(availableMiB("darwin", null, () =>
    "(page size of 16384 bytes)\nPages free: 6400.\nPages inactive: 12800.\nPages speculative: 6400."), 400);
});

function meter() {
  const memory = { buffer: new SharedArrayBuffer(4096) };
  const header = new Uint32Array(memory.buffer, 16, 4);
  header.set([0x46505753, 1, 64, 128]);
  return { memory, header };
}

test("measure only the app's validated shared SWPF v1 frame counter", () => {
  const { memory, header } = meter();
  assert.equal(frameCount(memory, 16), 128);
  assert.equal(frameCount(memory, 17), null);
  assert.equal(frameCount(memory, 5000), null);
  assert.equal(frameCount({ buffer: new ArrayBuffer(4096) }, 16), null);
  for (const [index, value] of [[0, 1], [1, 2], [2, 63], [2, 74], [2, 2048]]) {
    const saved = header[index];
    header[index] = value;
    assert.equal(frameCount(memory, 16), null);
    header[index] = saved;
  }
});

test("one reading or a stalled counter never counts as a passing interval", () => {
  const row = { frames: 0 }, state = {};
  const frame = (count, t) => observeFrame(row, state, { count }, t);
  frame(null, 50);
  frame(0xffffffff, 51);
  frame(0xffffffff, 52);
  assert.equal(row.frames, 0);
  assert.equal(row.first_frame, undefined);
  frame(3, 53); // uint32 rollover
  assert.deepEqual(row, { frames: 4, first_frame: 51, last_frame: 53 });
  assert.throws(() => frame(null, 54), /telemetry lost/);
  assert.throws(() => frame(1, 54), /restarted/);
  assert.throws(() => frame(-1, 54), /invalid/);
  assert.throws(() => frame(4, 63), /stall/);
  assert.throws(() => observeFrame(row, state, { failure: "PRIVATE" }, 54), /^Error: native client failed$/);
});

// A fragmented, out-of-order, pipe-only peer for deterministic transport tests.
function peer(respond) {
  const child = Object.assign(new EventEmitter(), {
    pid: 192, exitCode: null, signalCode: null, calls: [],
    stdio: [null, null, null, new PassThrough(), new PassThrough()],
    close(code, signal = null) {
      this.exitCode = code;
      this.signalCode = signal;
      this.emit("exit", code, signal);
      this.stdio[3].end();
      this.stdio[4].end();
    },
    send(message) {
      const data = JSON.stringify(message) + "\0";
      this.stdio[4].write(data.slice(0, 4));
      this.stdio[4].write(data.slice(4));
    },
  });
  child.stdio[3].on("data", data => {
    const command = JSON.parse(data.toString().slice(0, -1));
    child.calls.push(command);
    respond(command, result => child.send({ id: command.id, sessionId: command.sessionId, result }), child);
  });
  return child;
}

function fakeBrowser(sample) {
  let count = 0;
  return peer(({ method, params, sessionId }, reply, child) => {
    switch (method) {
      case "Target.createBrowserContext": return reply({ browserContextId: "context-" + ++count });
      case "Target.createTarget": return reply({ targetId: "target-" + params.browserContextId });
      case "Target.attachToTarget": return reply({ sessionId: "session-" + params.targetId });
      case "Runtime.evaluate": return reply({ result: { value: sample(sessionId, child) } });
      case "Browser.close":
        reply({});
        return queueMicrotask(() => child.close(0));
      default: return reply({});
    }
  });
}

test("pipe matches fragmented replies by request and session, reports a detached context in isolation", async () => {
  const replies = [];
  let failed = 0;
  const child = peer((cmd, reply) => replies.push(reply));
  const pipe = new SessionPipe(child, () => failed++);
  const a = pipe.call("Page.enable", {}, "first");
  const b = pipe.call("Page.enable", {}, "second");
  replies[1]("b");
  replies[0]("a");
  assert.deepEqual(await Promise.all([a, b]), ["a", "b"]);
  const c = pipe.call("Page.enable", {}, "first");
  child.send({ id: 3, result: "stray", sessionId: "second" });
  await assert.rejects(c, /failed/);
  child.send({ method: "Target.detachedFromTarget", params: { sessionId: "first" } });
  await assert.rejects(pipe.call("Page.enable", {}, "first"), /disconnected/);
  const d = pipe.call("Page.enable", {}, "second");
  assert.equal(failed, 0);
  child.close(1);
  await assert.rejects(d, /failed/);
  assert.equal(failed, 1);
  assert.equal(pipe.pending.size, 0);
});

async function injected(source, overrides = {}, child = false) {
  const { memory, header } = meter();
  const status = { textContent: "Starting", classList: { contains: () => false } };
  const canvas = { clientWidth: 1024, clientHeight: 768 };
  const listeners = {};
  const context = vm.createContext({
    URL, SharedArrayBuffer, location: { origin: pin.origin, pathname: "/native/", search: child ? "?sharedGpu=1" : "" },
    document: { getElementById: id => ({ canvas, status })[id], visibilityState: "visible" },
    WebAssembly: { instantiate: async () => ({ instance: { exports: { swg_perf_block: () => 16n } } }) },
    addEventListener: (name, fn) => { listeners[name] = fn; },
    fetch: fixture(overrides), console: { log() {}, error() {}, warn() {} },
  });
  context.window = context;
  context.top = context.parent = child ? {} : context;
  vm.runInContext(source, context);
  const load = () => context.fetch(pin.origin + "/native/config.json");
  const binary = () => context.fetch(pin.origin + "/native/SwgClient.wasm?v=123");
  const instantiate = () => context.WebAssembly.instantiate(bytes, { env: { memory } });
  return { listeners, load, binary, instantiate, status, context, header, sample: context.__studioLoginSample };
}

test("a different server after verified preflight fails inside the shipped observer", async () => {
  const cfg = { ...config, selectedServer: { host: "192.168.4.1", port: 40500 } };
  try {
    process.env.SWG_WEB_TEST_SERVER = "192.168.4.1:40500";
    const verified = await preflight({ ...request, server: process.env.SWG_WEB_TEST_SERVER },
      new AbortController().signal, fixture({ cfg }));
    const source = observer(verified);
    const valid = await injected(source, { cfg });
    await valid.load();
    assert.equal(valid.sample().waiting, "binary");
    for (const selectedServer of [config.selectedServer, { ...cfg.selectedServer, port: 40501 },
      { ...cfg.selectedServer, port: "40500" }, { ...cfg.selectedServer, host: ["192.168.4.1"] }]) {
      const changed = await injected(source, { cfg: { ...cfg, selectedServer } });
      await assert.rejects(changed.load(), /gateway changed/);
      assert.equal(changed.sample().failure, "gateway changed while starting");
    }
  } finally {
    process.env.SWG_WEB_TEST_SERVER = request.server;
  }
});

test("the real injected observer only reports running, visible, preloaded, pinned game frames", async () => {
  const child = fakeBrowser();
  const pipe = new SessionPipe(child, () => {});
  await pipe.open(pin);
  const source = child.calls.find(c => c.method === "Page.addScriptToEvaluateOnNewDocument").params.source;
  const { sample, load, binary, instantiate, context, status, header, listeners } = await injected(source);
  assert.equal(sample().waiting, "gateway");
  await load();
  assert.equal(sample().waiting, "binary");
  await binary();
  assert.equal(sample().waiting, "meter");
  await instantiate();
  assert.equal(sample().waiting, "preload");
  context.console.log("Preloading took 305 ms");
  assert.equal(sample().waiting, "status");
  status.textContent = "Running.";
  assert.equal(sample().count, 128);
  header[3]++;
  assert.equal(sample().count, 129);
  context.document.visibilityState = "hidden";
  assert.equal(sample().count, null);
  listeners.webglcontextlost();
  assert.equal(sample().failure, "lost graphics context");
  const changed = await injected(source, { cfg: { ...config, bootId: "b".repeat(32) } });
  await assert.rejects(changed.load(), /gateway changed/);
  assert.equal(changed.sample().failure, "gateway changed while starting");
  const wrong = await injected(source, { etag: "different" });
  await wrong.load();
  await assert.rejects(wrong.binary(), /binary changed/);
  assert.equal(wrong.sample().failure, "client binary changed while starting");
  child.close(0);
});

test("shared and ordinary clients enforce disjoint gateway modes, including in the frame", async () => {
  const signal = new AbortController().signal;
  const cfg = { ...config, sharedGpu: true, present: "draw" };
  await assert.rejects(preflight(request, signal, fixture({ cfg })), /selection mismatch/);
  await assert.rejects(preflight(request, signal, fixture(), true), /selection mismatch/);
  await assert.rejects(preflight(request, signal, fixture({ cfg: { ...cfg, present: "copy" } }), true), /selection mismatch/);
  assert.deepEqual(await preflight(request, signal, fixture({ cfg }), true), pin);
  const source = observer(pin, true);
  assert.equal((await injected(source, { cfg })).sample, undefined);
  assert.equal((await injected(observer(pin), { cfg }, true)).sample, undefined);
  const instance = await injected(source, { cfg }, true);
  await instance.load();
  assert.equal(instance.sample().waiting, "binary");
  await assert.rejects((await injected(source, {}, true)).load(), /gateway changed/);
});

test("a trusted driver shares watchdog, abort and cleanup with stock mode", async () => {
  const controller = new AbortController(), child = fakeBrowser();
  let folder;
  const result = await probe(request, () => {}, {
    controller, admission: () => 8192, verify: async () => pin, launch: f => { folder = f; return child; },
    run: async args => {
      assert.equal(args.signal, controller.signal);
      assert.equal(args.pin, pin);
      assert.equal(args.c, request);
      assert.equal(args.rows.length, request.clients);
      assert.equal(args.admission(), 8192);
      assert.ok(args.pipe instanceof SessionPipe);
      args.rows[0].passed = true;
      controller.abort(new ProbeError("test cancellation"));
    },
  });
  assert.equal(result.error, "test cancellation");
  assert.ok(result.results.every(r => !r.passed && r.error === "test cancellation"));
  assert.ok(result.clean && !existsSync(folder));
});

test("one launch, two storage contexts, full overlapping hold, no user input and no remaining profile", async () => {
  const events = [], calls = new Map(), profiles = [];
  const child = fakeBrowser(id => {
    const current = (calls.get(id) ?? 0) + 1;
    calls.set(id, current);
    if (id.endsWith("2") && current === 1) return { count: null, waiting: "preload" };
    return { count: current * (id.endsWith("1") ? 5 : 10) };
  });
  const result = await probe(request, row => events.push(row), {
    admission: () => 8192, verify: async () => pin,
    launch: folder => {
      profiles.push(folder);
      assert.equal(statSync(folder).mode & 0o077, 0);
      return child;
    },
  });
  assert.deepEqual([result.event, result.clean, result.error], ["complete", true, undefined]);
  assert.equal(profiles.length, 1);
  assert.equal(existsSync(profiles[0]), false);
  const contexts = child.calls.filter(c => c.method === "Target.createTarget");
  assert.equal(new Set(contexts.map(c => c.params.browserContextId)).size, 2);
  assert.equal(child.calls.filter(c => c.method === "Browser.close").length, 1);
  assert.ok(!child.calls.some(c => c.method.startsWith("Input.")));
  assert.ok(child.calls.filter(c => c.method === "Page.navigate").every(c => c.params.url === pin.origin + "/native/"));
  const hold = events.find(e => e.event === "hold");
  assert.equal(hold.presenting, 2);
  assert.equal(events.filter(e => e.event === "client").length, 2);
  for (const row of result.results) {
    assert.ok(row.passed && row.frames > 0 && row.started <= row.first_frame && row.last_frame <= row.ended);
    assert.ok(row.first_frame <= hold.at && row.last_frame - hold.at >= request.seconds);
  }
  assert.ok(result.results[1].started - result.results[0].started >= 0.018);
});

test("guard rejection, admission failure and early exits can never pass", async () => {
  for (const code of [0, 75, 78]) {
    const result = await probe(request, () => {}, {
      admission: () => 8192, verify: async () => pin,
      launch: () => peer((cmd, reply, child) => queueMicrotask(() => child.close(code))),
    });
    assert.equal(result.guard_exit, code || undefined);
    if (code) assert.ok(result.clean);
    assert.ok(result.error);
    assert.ok(result.results.every(r => !r.passed && r.error));
  }
  let launched = false;
  const result = await probe(request, () => {}, {
    admission: () => { throw Error("PRIVATE"); },
    launch: () => { launched = true; },
  });
  assert.equal(launched, false);
  assert.ok(!JSON.stringify(result).includes("PRIVATE"));
  assert.ok(result.results.every(r => !r.passed && !r.started));
});

test("no synthetic readiness from page-only activity, and guards cap hung startups", async () => {
  let now = 100;
  const rows = [{ index: 0, frames: 0, passed: false }];
  await runCohort({ ...request, clients: 1 }, rows, async () => () => ({ waiting: "preload", count: null }),
    new AbortController().signal, () => {}, {
      clock: () => now, pause: ms => { now += ms / 1000; }, admission: () => 8192,
    });
  assert.match(rows[0].error, /timeout at preload/);
  assert.equal(rows[0].passed, false);
});

test("a repeated browser context identity is rejected before opening another page", async () => {
  const child = fakeBrowser();
  const pipe = new SessionPipe(child, () => {});
  pipe.contexts.add("context-1");
  await assert.rejects(pipe.open(pin), /client identity/);
  assert.equal(child.calls.length, 1);
  child.close(0);
});

test("cancellation releases a stuck request and still allows the single controlled browser shutdown", async () => {
  const controller = new AbortController();
  const child = peer(({ method }, reply, proc) => {
    if (method === "Browser.close") {
      reply({});
      queueMicrotask(() => proc.close(0));
    } else queueMicrotask(() => controller.abort(new ProbeError("operator interrupted")));
  });
  const result = await probe(request, () => {}, {
    controller, admission: () => 8192, verify: async () => pin, launch: () => child,
  });
  assert.equal(result.error, "operator interrupted");
  assert.ok(result.clean && result.results.every(r => !r.passed));
  assert.deepEqual(child.calls.map(c => c.method), ["Browser.getVersion", "Browser.close"]);
});

test("a stopped or failed engine cannot be credited after a sibling reaches the hold", async () => {
  const rows = [0, 1].map(index => ({ index, frames: 0, passed: false }));
  const counts = [0, 0], events = [];
  let now = 50;
  await runCohort({ ...request, stagger_ms: 0 }, rows, async i => () => {
    counts[i]++;
    if (i === 1 && counts[1] === 3) return { failure: "native client stopped" };
    return { count: counts[i] };
  }, new AbortController().signal, e => events.push(e), {
    clock: () => now, pause: ms => { now += ms / 1000; }, admission: () => 8192,
  });
  assert.equal(rows[0].passed, true);
  assert.equal(rows[1].passed, false);
  assert.equal(rows[1].error, "native client stopped");
  assert.equal(events.filter(e => e.event === "hold").length, 1);
});

test("128 simulated clients retain per-session receipts across a single simultaneous launch", async () => {
  const calls = new Map(), events = [];
  const child = fakeBrowser(id => {
    const current = (calls.get(id) ?? 0) + 1;
    calls.set(id, current);
    return { count: current * Number(id.split("-").at(-1)) };
  });
  const plan = { ...request, clients: 128, stagger_ms: 0, timeout_s: 12 };
  const result = await probe(plan, e => events.push(e), {
    admission: () => 8192, verify: async () => pin, launch: () => child,
  });
  assert.ok(result.clean && !result.error);
  assert.equal(calls.size, 128);
  assert.equal(result.results.length, 128);
  assert.equal(events.find(e => e.event === "hold").presenting, 128);
  assert.equal(events.filter(e => e.event === "client").length, 128);
  for (const row of result.results) {
    const stride = row.index + 1;
    assert.ok(row.passed && row.frames > 0);
    assert.equal(row.frames, stride * (calls.get("session-target-context-" + stride) - 1));
  }
});

test("memory pressure terminates the cohort and removes the profile before returning", async () => {
  let reads = 0, folder, frames = 0;
  const child = fakeBrowser(() => ({ count: ++frames }));
  const result = await probe({ ...request, clients: 1, seconds: 3,
    reserve_mib: 4096, rss_per_client_mib: 1200 }, () => {}, {
    admission: () => ++reads > 3 ? 3500 : 8192,
    verify: async () => pin, launch: f => { folder = f; return child; },
  });
  assert.equal(result.error, "memory reserve reached");
  assert.equal(result.results[0].passed, false);
  assert.ok(result.clean && !existsSync(folder));
  assert.equal(child.calls.filter(c => c.method === "Browser.close").length, 1);
});

test("wrong selected galaxy and wrong bytes each block the launch itself", async () => {
  for (const change of [
    { cfg: { ...config, selectedServer: { host: "10.23.0.7", port: 45003 } } },
    { module: "foreign" },
  ]) {
    let launches = 0;
    const result = await probe(request, () => {}, {
      admission: () => 8192,
      verify: (c, signal) => preflight(c, signal, fixture(change)),
      launch: () => launches++,
    });
    assert.equal(launches, 0);
    assert.match(result.error, /mismatch/);
    assert.ok(result.results.every(r => !r.passed && r.started === null && r.frames === 0));
  }
});

const budget = { ...request, reserve_mib: 3072, rss_per_client_mib: 900 };

test("a memory budget must be a complete bounded pair with the minimum reserve", () => {
  assert.equal(validate(budget), budget);
  assert.equal(validate(request), request);
  assert.throws(() => validate({ ...request, reserve_mib: 4096 }));
  assert.throws(() => validate({ ...request, rss_per_client_mib: 100 }));
  for (const changes of [
    { reserve_mib: 2047 }, { reserve_mib: "3072" }, { reserve_mib: Infinity }, { reserve_mib: 2147483648 },
    { rss_per_client_mib: true }, { rss_per_client_mib: 0 }, { rss_per_client_mib: 1.5 },
    { rss_per_client_mib: 2147483648 },
  ]) assert.throws(() => validate({ ...budget, ...changes }), /memory budget/);
});

test("reserve plus 4/3 projected RSS remains protected through startup, presentation and completion", () => {
  const rows = [{}, {}];
  let free = 5472;
  const check = memoryAdmission(budget, rows, () => free);
  assert.equal(check(), 5472); // 3072 + 2 * 900 / 0.75
  rows[0].started = 1;
  free -= 900;
  assert.equal(check(), 4572); // 3072 + 1200 not launched + 300 margin for the loading slot
  free--;
  assert.throws(check, /reserve reached/);
  free = 4272;
  rows[0].first_frame = 2;
  assert.equal(check(), 4272);
  rows[1].started = 3;
  free = 3372;
  assert.equal(check(), 3372);
  free = 3072;
  rows[1].first_frame = 4;
  assert.equal(check(), 3072);
  free--;
  assert.throws(check, /reserve reached/);
});

test("pending credit never funds a future launch, survives no rebound and retires with its slot", () => {
  const rows = [{}, {}, {}];
  let free = 6672;
  const check = memoryAdmission({ ...budget, clients: 3 }, rows, () => free);
  assert.equal(check(), 6672);
  rows[0].started = 1;
  rows[1].started = 2;
  free = 4872;
  assert.equal(check(), 4872);
  free = 6672;
  assert.equal(check(), 6672);
  rows[0].ended = 3;
  free = 5472;
  assert.equal(check(), 5472);
  free = 4571;
  assert.throws(check, /reserve reached/);
  free = 4271;
  rows[1].first_frame = 4;
  assert.throws(check, /reserve reached/);
  free = 4272;
  assert.equal(check(), 4272);
});

test("fractional forecasts round up, malformed telemetry fails closed and old plans keep their floor", () => {
  const admit = (c, mib) => memoryAdmission(c, [{}], () => mib);
  assert.throws(admit({ ...budget, rss_per_client_mib: 1 }, 3073.99), /reserve reached/);
  assert.equal(admit({ ...budget, rss_per_client_mib: 1 }, 3074)(), 3074);
  assert.throws(admit(request, NaN), /telemetry unavailable/);
  assert.throws(admit(request, 2047.99), /reserve reached/);
  assert.equal(admit(request, 2048)(), 2048);
});

test("memory lost during preflight blocks the browser, loss at the next launch aborts the existing context", async () => {
  for (const failAt of [1, 2, 3, 4]) {
    let reads = 0, launches = 0;
    const child = fakeBrowser(() => ({ count: 80 }));
    const result = await probe(budget, () => {}, {
      admission: () => (++reads === failAt ? 4000 : 8192),
      verify: async () => pin, launch: () => { launches++; return child; },
    });
    assert.equal(launches, Number(failAt > 2));
    assert.equal(child.calls.filter(c => c.method === "Target.createTarget").length, Number(failAt === 4));
    assert.equal(result.error, "memory reserve reached");
    assert.ok(result.clean && result.results.every(r => !r.passed));
  }
});

test("a supervisor signal or nonzero exit quarantines the claim except explicit guard refusal before handshake", async () => {
  for (const handshake of [false, true]) {
    for (const [code, signal] of [[1, null], [75, null], [78, null], [139, null], [null, "SIGTERM"], [null, "SIGKILL"]]) {
      const child = peer(({ method }, reply, proc) => {
        if (handshake && method === "Browser.getVersion") return reply({});
        queueMicrotask(() => proc.close(code, signal));
      });
      const result = await probe(request, () => {}, {
        admission: () => 8192, verify: async () => pin, launch: () => child,
      });
      const refused = !handshake && [75, 78].includes(code);
      assert.equal(result.clean, refused);
      assert.equal(result.cleanup.status, refused ? "guard_refusal" : signal ? "signal" : "nonzero_exit");
      assert.equal(result.cleanup.profile_removed, true);
      assert.equal(result.guard_exit, refused ? code : undefined);
      assert.ok(result.error && result.results.every(r => !r.passed));
    }
  }
});

test("a pre-launch executable rejection leaves a clean, failed claim", async () => {
  let folder;
  const result = await probe(request, () => {}, {
    admission: () => 8192, verify: async () => pin,
    launch: f => { folder = f; throw new ProbeError("browser executable unavailable"); },
  });
  assert.ok(result.clean && !existsSync(folder));
  assert.equal(result.error, "browser executable unavailable");
  assert.ok(result.results.every(r => !r.passed));
});

// Simulate the measured width-six shutdown without launching any programs.
// Only the supervisor is signalable, and time advances via Node's mock clock.
function closingBrowser({ width = 6, onDispose, onClose, onSignal } = {}) {
  const controller = new AbortController(), signals = [];
  let created = 0, folder;
  const child = peer(({ method, params }, reply, proc) => {
    if (method === "Target.createBrowserContext") return reply({ browserContextId: "owned" + (++created) });
    if (method === "Target.disposeBrowserContext" && onDispose) return onDispose(params, reply, proc);
    if (method === "Browser.close") return onClose(reply, proc);
    reply({});
  });
  child.kill = signal => { signals.push(signal); onSignal?.(signal, child); return true; };
  const result = probe({ ...request, clients: width }, () => {}, {
    controller, admission: () => 8192, verify: async () => pin, launch: path => { folder = path; return child; },
    run: async ({ pipe }) => {
      await Promise.all(Array.from({ length: width }, () => createContext(pipe)));
    },
  });
  return { child, result, controller, signals, folder: () => folder };
}

const turn = () => new Promise(resolve => setImmediate(resolve));

test("six renderers drain before the single close and a slow natural exit is never signalled", async t => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  let inFlight = 0, peak = 0;
  const run = closingBrowser({
    onDispose(_, reply) {
      peak = Math.max(peak, ++inFlight);
      queueMicrotask(() => { --inFlight; reply({}); });
    },
    onClose(reply, proc) {
      reply({});
      setTimeout(() => proc.close(0), 4700);
    },
  });
  await turn();
  const commands = run.child.calls;
  const disposed = commands.filter(c => c.method === "Target.disposeBrowserContext");
  assert.equal(disposed.length, 6);
  assert.deepEqual(disposed.map(c => c.params.browserContextId).sort(), Array.from({ length: 6 }, (_, i) => "owned" + (i+1)));
  assert.equal(peak, 2);
  assert.equal(commands.at(-1).method, "Browser.close");
  assert.ok(!commands.some(c => c.method === "Target.getBrowserContexts"));
  t.mock.timers.tick(4600);
  await turn();
  assert.deepEqual(run.signals, []);
  assert.ok(existsSync(run.folder()));
  t.mock.timers.tick(100);
  const out = await run.result;
  assert.equal(out.clean, true);
  assert.equal(out.cleanup.status, "closed");
  assert.equal(out.cleanup.contexts, 6);
  assert.equal(out.cleanup.disposed, 6);
  assert.equal(out.cleanup.close_requested, true);
  assert.equal(out.cleanup.close_ack, true);
  assert.equal(out.cleanup.profile_removed, true);
  assert.ok(out.cleanup.elapsed_ms >= out.cleanup.wait_ms);
  assert.deepEqual(run.signals, []);
  assert.equal(existsSync(run.folder()), false);
});

test("only owned contexts are eligible for disposal, at most once, including after abort", async () => {
  const child = peer(({ method }, reply) => reply(method === "Target.createBrowserContext" ?
    { browserContextId: "ours" } : {}));
  const pipe = new SessionPipe(child, () => {});
  const id = await createContext(pipe);
  await assert.rejects(pipe.call("Target.disposeBrowserContext", { browserContextId: "unrelated" }), /identity/);
  pipe.interrupt();
  await assert.rejects(disposeContext(pipe, "unrelated", 500), /identity/);
  await assert.rejects(pipe.call("Target.disposeBrowserContext", { browserContextId: "unrelated" }), /stopping/);
  await assert.rejects(pipe.call("Runtime.evaluate"), /stopping/);
  await disposeContext(pipe, id, 500);
  await assert.rejects(disposeContext(pipe, id, 500), /identity/);
  assert.equal(pipe.disposed, 1);
  assert.deepEqual(child.calls.map(c => c.method), ["Target.createBrowserContext", "Target.disposeBrowserContext"]);
  child.close(0);
});

test("lost disposal acknowledgment needs a genuine exit even if Browser.close never replies", async t => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  const run = closingBrowser({
    width: 1, onDispose() {},
    onClose(_, proc) { queueMicrotask(() => proc.close(0)); },
  });
  await turn();
  t.mock.timers.tick(1800);
  const out = await run.result;
  assert.equal(out.clean, true);
  assert.equal(out.cleanup.disposed, 0);
  assert.equal(out.cleanup.contexts, 1);
  assert.equal(out.cleanup.close_ack, false);
  assert.equal(out.cleanup.close_requested, true);
  assert.equal(out.cleanup.status, "closed");
  assert.deepEqual(run.signals, []);
});

test("a zero exit during context drain cannot masquerade as requested shutdown", async () => {
  const run = closingBrowser({
    width: 1, onDispose(_, reply, proc) { proc.close(0); },
    onClose() { assert.fail("late close"); },
  });
  const out = await run.result;
  assert.equal(out.clean, false);
  assert.equal(out.cleanup.status, "early_exit");
  assert.equal(out.cleanup.close_requested, false);
  assert.equal(out.cleanup.profile_removed, true);
  assert.ok(out.results.every(r => !r.passed && r.error));
});

test("malformed replies do not become positive cleanup acknowledgments", async () => {
  const run = closingBrowser({
    width: 1, onDispose(_, reply) { reply([]); },
    onClose(reply, proc) { reply(false); queueMicrotask(() => proc.close(1)); },
  });
  const out = await run.result;
  assert.equal(out.cleanup.status, "nonzero_exit");
  assert.equal(out.cleanup.disposed, 0);
  assert.equal(out.cleanup.close_ack, false);
  assert.equal(out.clean, false);
});

test("expiry after a close acknowledgment quarantines even a forced zero exit", async t => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  const run = closingBrowser({
    onClose(reply) { reply({}); },
    onSignal(_, child) { child.close(0); },
  });
  await turn();
  t.mock.timers.tick(8999);
  await turn();
  assert.deepEqual(run.signals, []);
  t.mock.timers.tick(1);
  const out = await run.result;
  assert.deepEqual(run.signals, ["SIGTERM"]);
  assert.equal(out.clean, false);
  assert.equal(out.cleanup.status, "forced_term");
  assert.equal(out.cleanup.close_ack, true);
  assert.ok(out.results.every(r => !r.passed && r.error));
});

test("late cancellation shortens grace and escalation stays isolated to the owned child", async t => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  const run = closingBrowser({
    onClose() {},
    onSignal(signal, child) { if (signal === "SIGKILL") child.close(null, signal); },
  });
  await turn();
  run.controller.abort(new ProbeError("operator interrupted"));
  t.mock.timers.tick(4400);
  await turn();
  assert.deepEqual(run.signals, ["SIGTERM"]);
  t.mock.timers.tick(1600);
  const out = await run.result;
  assert.deepEqual(run.signals, ["SIGTERM", "SIGKILL"]);
  assert.equal(out.clean, false);
  assert.equal(out.cleanup.status, "forced_kill");
  assert.equal(out.cleanup.profile_removed, true);
  assert.equal(out.error, "operator interrupted");
});

test("profile space uses only user-available blocks and rounds down", () => {
  const value = profileMiB((dir, options) => {
    assert.ok(dir && options.bigint);
    return { bsize: 4096n, bavail: 511n, bfree: 999999n };
  });
  assert.equal(value, 1);
  for (const [bsize, bavail] of [[0n, 1n], [1n, -1n], [1, 1n], [1n, 2]]) {
    assert.throws(() => profileMiB(() => ({ bsize, bavail })), /disk telemetry/);
  }
});

test("one disk forecast covers pending launches without spending the reserve twice", () => {
  const rows = [{}, {}, {}];
  const env = { SWG_WEB_DISK_RESERVE_MIB: "4096", SWG_WEB_DISK_PER_CLIENT_MIB: "100" };
  let free = 4396, now = 0;
  const gate = diskAdmission(rows, { read: () => free, clock: () => now, env });
  assert.equal(gate(), 4396);
  rows[0].started = rows[1].started = 1;
  now += 2;
  free -= 200;
  assert.equal(gate(), 4196); // Already spent by two starting clients.
  free--;
  assert.throws(gate, /disk reserve/); // Client three is still waiting.
  free += 201;
  assert.equal(gate(), 4396);
  rows[0].first_frame = 3;
  free -= 100;
  assert.equal(gate(), 4296);
  rows[1].ended = 4;
  free = 4195;
  assert.throws(gate, /disk reserve/);
  rows[2].started = 5;
  rows[2].first_frame = 6;
  free = 4096;
  assert.equal(gate(), 4096);
  free--;
  assert.throws(gate, /disk reserve/);
});

test("rapid launches preserve the measured runway and a stable window clears it", () => {
  let free = 2168, now = 0;
  const gate = diskAdmission([{ first_frame: 1 }], { read: () => free, clock: () => now, env: {} });
  gate();
  for (let step = 1; step <= 20; step++) {
    now = step / 10;
    free--;
    gate();
  }
  // At 10 MiB/s the remaining 100 MiB funds exactly ten seconds.
  now = 2.1;
  free--;
  assert.throws(gate, /disk runway/);
  now = 4;
  assert.equal(gate(), 2147);
  now = 3.9;
  assert.throws(gate, /disk telemetry/);
});

test("malformed local disk policy, clock and measurements fail closed", () => {
  for (const env of [
    { SWG_WEB_DISK_RESERVE_MIB: "2047" }, { SWG_WEB_DISK_PER_CLIENT_MIB: "0" },
    { SWG_WEB_DISK_PER_CLIENT_MIB: "2147483648" }, { SWG_WEB_DISK_PER_CLIENT_MIB: "1.5" },
    { SWG_WEB_DISK_PER_CLIENT_MIB: "" }, { SWG_WEB_DISK_RESERVE_MIB: " 4096" },
  ]) assert.throws(diskAdmission([{}], { read: () => 65536, env }), /invalid disk budget/);
  for (const value of [1.5, NaN, Infinity, undefined, false, "8192", -1, 2 ** 53]) {
    assert.throws(diskAdmission([{}], { read: () => value, env: {} }), /disk telemetry/);
  }
  assert.throws(diskAdmission([{}], { read: () => 65536, clock: () => NaN, env: {} }), /disk telemetry/);
});

test("disk pressure stops preflight, browser or next launch at the corresponding boundary", async () => {
  for (const failAt of [1, 2, 3, 4]) {
    let reads = 0, launches = 0;
    const child = fakeBrowser(() => ({ count: 80 }));
    const result = await probe(request, () => {}, {
      admission: () => 8192, disk: { read: () => ++reads === failAt ? 2047 : 8192, env: {} },
      verify: async () => pin, launch: () => { launches++; return child; },
    });
    assert.equal(launches, Number(failAt > 2));
    assert.equal(child.calls.filter(c => c.method === "Target.createTarget").length, Number(failAt === 4));
    assert.equal(result.error, "disk reserve reached");
    assert.ok(result.clean && result.results.every(r => !r.passed));
  }
});

test("loss of profile telemetry during the hold stops the worker without leaking paths", async () => {
  let reads = 0, folder, frames = 0;
  const child = fakeBrowser(() => ({ count: ++frames }));
  const result = await probe({ ...request, clients: 1, seconds: 3 }, () => {}, {
    admission: () => 8192, disk: { env: {}, read: () => {
      if (++reads > 3) throw Error("PRIVATE");
      return 8192;
    } },
    verify: async () => pin, launch: f => { folder = f; return child; },
  });
  assert.equal(result.error, "disk telemetry unavailable");
  assert.ok(result.clean && !result.results[0].passed && !existsSync(folder));
  assert.equal(child.calls.filter(c => c.method === "Browser.close").length, 1);
  assert.ok(!JSON.stringify(result).includes("PRIVATE"));
});
