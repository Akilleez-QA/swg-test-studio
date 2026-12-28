/**
 * Studio login-only harness for the local Cekis Source gateway. Node 22+.
 * One line of JSON in, one JSON record per event out. One disposable headless
 * Chromium process per cohort, one storage context per WASM instance.
 * Never types into the game, records page contents or uses an existing profile.
 */
import { spawn, execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { accessSync, constants, mkdtempSync, readFileSync, rmSync, statfsSync } from "node:fs";
import { isIPv4 } from "node:net";
import { isAbsolute, join } from "node:path";
import { homedir, tmpdir } from "node:os";
import { pathToFileURL } from "node:url";
import { setTimeout as sleep } from "node:timers/promises";
import { setMaxListeners } from "node:events";

const MiB = 1024 * 1024;
const epoch = () => (performance.timeOrigin + performance.now()) / 1000;
const endpoint = c => "http://127.0.0.1:" + c.port;
const slots = c => Array.from({ length: c.clients }, (_, index) => ({
  index, passed: false, started: null, ended: null, first_frame: null, last_frame: null, frames: 0,
}));
export class ProbeError extends Error {}
function check(valid, message) {
  if (!valid) throw new ProbeError(message);
}
// Do not serialize arbitrary browser, page or OS messages into the evidence stream.
const diagnostic = e => e instanceof ProbeError ? e.message : "probe execution failed";

// Match plan.validate_server. No URLs, host aliases, or plan-directed destinations.
function deploymentTarget() {
  check(!process.env.SWG_PULL_BOARD, "shared board forbids independent web clients");
  const target = process.env.SWG_WEB_TEST_SERVER;
  const match = /^([0-9.]{7,15}):([1-9][0-9]{3,4})$/.exec(target ?? "");
  check(match && isIPv4(match[1]) && Number(match[2]) >= 1024 && Number(match[2]) <= 65535,
    "private test server required");
  const [a, b] = match[1].split(".").map(Number);
  check(a === 10 || a === 127 || (a === 172 && b >= 16 && b <= 31) ||
    (a === 192 && b === 168) || (a === 100 && b >= 64 && b <= 127), "private test server required");
  return target;
}

export function validate(c) {
  const keys = ["port", "wasm_sha256", "server", "seconds", "clients", "stagger_ms", "timeout_s"];
  // The original one-line contract is still accepted. A partial budget is
  // never interpreted as an instruction to fall back to the legacy floor.
  const budgeted = c && (Object.hasOwn(c, "reserve_mib") || Object.hasOwn(c, "rss_per_client_mib"));
  if (budgeted) keys.push("reserve_mib", "rss_per_client_mib");
  check(c && typeof c === "object" && !Array.isArray(c) &&
    Object.keys(c).length === keys.length && keys.every(k => Object.hasOwn(c, k)), "invalid request shape");
  const inRange = (n, min, max) => Number.isSafeInteger(n) && n >= min && n <= max;
  if (budgeted) check(inRange(c.reserve_mib, 2048, 2147483647) &&
    inRange(c.rss_per_client_mib, 1, 2147483647), "invalid memory budget");
  check(inRange(c.port, 1024, 65535) && c.server === deploymentTarget(), "dedicated test gateway required");
  check(typeof c.wasm_sha256 === "string" && /^[a-f0-9]{64}$/.test(c.wasm_sha256), "invalid WASM digest");
  check(inRange(c.clients, 1, 128) && inRange(c.stagger_ms, 0, 60000), "invalid cohort");
  check(inRange(c.seconds, 1, 1500) && inRange(c.timeout_s, 2, 1740) &&
    c.seconds * 1000 + (c.clients - 1) * c.stagger_ms < c.timeout_s * 1000, "invalid run budget");
  return c;
}

// Also injected into this test process so the actual boot is checked against
// the gateway preflight. This intentionally rejects the other lab galaxies.
export function expectedGateway(config, origin, isChild, server) {
  return config?.ready === true && config.edition === "source" && config.memory64 === true &&
    (isChild ? config.sharedGpu === true && config.present === "draw" : config.sharedGpu !== true) &&
    config.entry === "SwgClient.mjs" && config.archives === true &&
    typeof config.selectedServer?.host === "string" && Number.isSafeInteger(config.selectedServer.port) &&
    config.selectedServer.host + ":" + config.selectedServer.port === server &&
    typeof config.bootId === "string" && /^[a-f0-9]{32}$/.test(config.bootId) &&
    config.udp === "ws://" + new URL(origin).host + "/udp";
}

export async function preflight(c, signal, request = fetch, isChild = false) {
  validate(c);
  const origin = endpoint(c), server = c.server;
  async function read(file, limit, consume) {
    const resource = origin + "/native/" + file;
    const response = await request(resource, {
      signal: AbortSignal.any([signal, AbortSignal.timeout(30000)]),
      redirect: "error", credentials: "omit", cache: "no-store",
    });
    if (response.status !== 200 || !response.body || response.url !== resource ||
        Number(response.headers.get("content-length")) > limit) {
      await response.body?.cancel();
      throw new ProbeError("invalid gateway response for " + file);
    }
    let size = 0;
    for await (const chunk of response.body) {
      size += chunk.byteLength;
      check(size <= limit, "oversized " + file);
      consume(chunk);
    }
    check(size > 0, "empty " + file);
    return response.headers;
  }
  const pieces = [];
  await read("config.json", MiB, chunk => pieces.push(chunk));
  let config;
  try { config = JSON.parse(Buffer.concat(pieces).toString("utf8")); }
  catch { throw new ProbeError("invalid gateway metadata"); }
  check(expectedGateway(config, origin, isChild, server), "gateway selection mismatch");
  const hash = createHash("sha256");
  const headers = await read("SwgClient.wasm", 256 * MiB, chunk => hash.update(chunk));
  const digest = hash.digest();
  check(digest.toString("hex") === c.wasm_sha256, "WASM build mismatch");
  // lib/native-app.js builds a strong ETag from the bytes of each native file.
  const tag = '"' + digest.toString("base64url") + '"';
  check(headers.get("etag") === tag, "WASM entity tag mismatch");
  return { tag, boot: config.bootId, origin, server };
}

// Read the SWPF v1 header documented in public/native/perf.mjs. No address
// scanning or page-frame fallback. A positive count is an engine present.
export function frameCount(memory, base) {
  const buffer = memory?.buffer;
  if (!Number.isSafeInteger(base) || base < 4 || base % 4 ||
      !(buffer instanceof SharedArrayBuffer) || base + 48 > buffer.byteLength) return null;
  const words = new Uint32Array(buffer, base, 4);
  const cap = words[2];
  if (words[0] !== 0x46505753 || words[1] !== 1 || cap < 64 || cap > 65536 ||
      (cap & (cap - 1)) || base + 48 + 12 * cap > buffer.byteLength) return null;
  return Atomics.load(words, 3) >>> 0;
}

// Installed before the project's own boot module, in the disposable browser
// context only. Keep booleans and a numeric frame count, never messages.
function installMeter(pin, matches, count, isChild) {
  if (location.origin !== pin.origin) return;
  if (isChild ? window.parent !== top || window === top ||
      location.pathname + location.search !== "/native/?sharedGpu=1" : window !== top) return;
  let configured = false, loaded = false, preloaded = false, read, failure;
  const fail = reason => { failure ??= reason; };
  const get = globalThis.fetch;
  globalThis.fetch = async function (...args) {
    const response = await get.apply(this, args);
    if (!response.url) return response;
    const url = new URL(response.url);
    if (url.pathname === "/native/config.json") {
      const c = await response.clone().json();
      configured = url.origin === pin.origin && c.bootId === pin.boot && matches(c, pin.origin, isChild, pin.server);
      if (!configured) {
        fail("gateway changed while starting");
        throw Error("gateway changed");
      }
    }
    if (url.pathname === "/native/SwgClient.wasm") {
      loaded = configured && url.origin === pin.origin && response.status === 200 &&
        response.headers.get("etag") === pin.tag;
      if (!loaded) {
        fail("client binary changed while starting");
        throw Error("client binary changed");
      }
    }
    return response;
  };
  for (const key of ["instantiate", "instantiateStreaming"]) {
    const original = WebAssembly[key];
    WebAssembly[key] = async function (...args) {
      const result = await original.apply(this, args);
      const exports = (result.instance ?? result).exports;
      if (typeof exports?.swg_perf_block === "function") {
        const memory = args[1]?.env?.memory ?? exports.memory;
        let address;
        read = () => count(memory, address ??= Number(exports.swg_perf_block()));
      }
      return result;
    };
  }
  for (const method of ["log", "warn", "error"]) {
    const original = console[method];
    console[method] = function (...values) {
      for (const line of values) {
        if (typeof line !== "string") continue;
        if (line.includes("Preloading took")) preloaded = true;
        if (/WinMain returned|^Aborted|^FATAL|Uncaught RuntimeError|WebGL context lost/i.test(line)) {
          fail("native client stopped");
        }
      }
      return original.apply(this, values);
    };
  }
  addEventListener("error", () => fail("client exception"));
  addEventListener("unhandledrejection", () => fail("client rejection"));
  addEventListener("webglcontextlost", () => fail("lost graphics context"), true);
  globalThis.__studioLoginSample = () => {
    const status = document.getElementById("status");
    const canvas = document.getElementById("canvas");
    const text = status?.textContent || "";
    if (status?.classList.contains("error") || /exited|stopped|crashed|failed to start/i.test(text)) {
      fail("client reported failure");
    }
    const visible = document.visibilityState === "visible" && canvas?.clientWidth > 0 && canvas?.clientHeight > 0;
    const waiting = !configured ? "gateway" : !loaded ? "binary" : !read ? "meter" :
      !preloaded ? "preload" : !visible ? "visibility" : !/^Running\b/.test(text) ? "status" : null;
    return { failure, waiting, count: waiting ? null : read() };
  };
}

export function observer(pin, isChild = false) {
  return "(" + installMeter.toString() + ")(" + JSON.stringify(pin) + "," +
    expectedGateway.toString() + "," + frameCount.toString() + "," + JSON.stringify(isChild === true) + ");";
}

// The only IDs eligible for disposal are those returned by our private pipe
// for this process. Never enumerate browser contexts or select by URL or PID.
export async function createContext(pipe) {
  const { browserContextId } = await pipe.call("Target.createBrowserContext", { disposeOnDetach: true });
  check(typeof browserContextId === "string" && browserContextId.length > 0 &&
    !pipe.contexts.has(browserContextId) && !pipe.retiring.has(browserContextId), "duplicate or missing client identity");
  pipe.contexts.add(browserContextId);
  return browserContextId;
}

export async function disposeContext(pipe, browserContextId, timeout) {
  check(pipe.contexts.has(browserContextId) && !pipe.retiring.has(browserContextId),
    "duplicate or missing client identity");
  pipe.retiring.add(browserContextId);
  const result = await pipe.call("Target.disposeBrowserContext", { browserContextId }, undefined, timeout);
  check(result && typeof result === "object" && !Array.isArray(result), "cleanup unconfirmed");
  pipe.contexts.delete(browserContextId);
  pipe.disposed++;
}

// Each message has both a global request number and (for page calls) a session.
export class SessionPipe {
  constructor(child, onFailure) {
    this.child = child;
    this.next = 0;
    this.pending = new Map();
    this.detached = new Set();
    this.contexts = new Set();
    this.retiring = new Set();
    this.disposed = 0;
    this.targets = new Set();
    this.sessions = new Set();
    this.failed = false;
    let buffer = "";
    const broken = () => {
      if (this.failed) return;
      this.failed = true;
      for (const finish of this.pending.values()) finish(null);
      onFailure();
    };
    child.on("error", broken);
    child.once("exit", broken);
    child.stdio[3].on("error", broken);
    const input = child.stdio[4];
    input.setEncoding("utf8");
    input.on("error", broken).on("end", broken);
    input.on("data", chunk => {
      if (this.failed) return;
      buffer += chunk;
      if (buffer.length > 4 * MiB) return broken();
      for (let pos; (pos = buffer.indexOf("\0")) >= 0;) {
        const part = buffer.slice(0, pos);
        buffer = buffer.slice(pos + 1);
        if (!part) continue;
        let msg;
        try { msg = JSON.parse(part); } catch { return broken(); }
        if (msg?.id) this.pending.get(msg.id)?.(msg);
        else if (msg?.method === "Target.detachedFromTarget" && msg.params?.sessionId) this.detached.add(msg.params.sessionId);
        else if (msg?.method === "Inspector.targetCrashed" && msg.sessionId) this.detached.add(msg.sessionId);
      }
    });
  }

  interrupt() {
    this.interrupted = true;
    for (const finish of this.pending.values()) finish(null);
  }

  call(method, params = {}, sessionId, timeout = 15000) {
    return new Promise((resolve, reject) => {
      check(!this.failed && !this.detached.has(sessionId), "browser or client disconnected");
      check(!this.interrupted || method === "Browser.close" ||
        (method === "Target.disposeBrowserContext" && this.contexts.has(params.browserContextId)), "browser stopping");
      if (method === "Target.disposeBrowserContext") {
        check(this.contexts.has(params.browserContextId) && this.retiring.has(params.browserContextId),
          "duplicate or missing client identity");
      }
      const id = ++this.next;
      const timer = setTimeout(() => {
        this.pending.delete(id);
        reject(new ProbeError(method + " timed out"));
      }, timeout);
      this.pending.set(id, message => {
        clearTimeout(timer);
        this.pending.delete(id);
        if (!message || message.error || message.sessionId !== sessionId) {
          reject(new ProbeError(method + " failed"));
        } else resolve(message.result);
      });
      this.child.stdio[3].write(JSON.stringify({ id, method, params, sessionId }) + "\0");
    });
  }

  async open(pin) {
    check(pin?.server === deploymentTarget(), "gateway selection mismatch");
    const claim = (keys, key) => {
      check(typeof key === "string" && key.length > 0 && !keys.has(key), "duplicate or missing client identity");
      keys.add(key);
    };
    const browserContextId = await createContext(this);
    const { targetId } = await this.call("Target.createTarget", {
      url: "about:blank", browserContextId, newWindow: true, background: false,
    });
    claim(this.targets, targetId);
    const { sessionId } = await this.call("Target.attachToTarget", { targetId, flatten: true });
    claim(this.sessions, sessionId);
    const rpc = (method, params) => this.call(method, params, sessionId);
    await rpc("Page.enable");
    await rpc("Emulation.setDeviceMetricsOverride", { width: 1024, height: 768, deviceScaleFactor: 1, mobile: false });
    await rpc("Page.addScriptToEvaluateOnNewDocument", { source: observer(pin) });
    const navigation = await rpc("Page.navigate", { url: pin.origin + "/native/" });
    check(!navigation.errorText, "gateway navigation failed");
    return async () => {
      const response = await rpc("Runtime.evaluate", {
        expression: "globalThis.__studioLoginSample?.()", returnByValue: true,
      });
      check(!response.exceptionDetails, "engine telemetry unavailable");
      return response.result?.value ?? null;
    };
  }
}

// Cgroup pressure can be much greater than the host's MemAvailable suggests.
export function availableMiB(platform = process.platform, read = f => readFileSync(f, "utf8"),
                             vmstat = () => execFileSync("/usr/bin/vm_stat", [], { encoding: "utf8", timeout: 1500 })) {
  if (platform === "darwin") {
    const vm = vmstat();
    const size = Number(/page size of (\d+) bytes/.exec(vm)?.[1]);
    const pages = name => Number(new RegExp("Pages " + name + ":\\s*(\\d+)").exec(vm)?.[1]);
    return size * (pages("free") + pages("inactive") + pages("speculative")) / MiB;
  }
  check(platform === "linux", "unsupported platform");
  let available = Number(/^MemAvailable:\s+(\d+) kB/m.exec(read("/proc/meminfo"))?.[1]) / 1024;
  const cgroup = /^0::([^\n]+)/m.exec(read("/proc/self/cgroup"))?.[1];
  if (!cgroup) return available;
  let dir = "/sys/fs/cgroup";
  const levels = cgroup.split("/").filter(part => part && part !== "." && part !== "..");
  for (const part of ["", ...levels]) {
    if (part) dir = join(dir, part);
    try {
      const limit = read(dir + "/memory.max").trim();
      if (limit !== "max") available = Math.min(available, (Number(limit) - Number(read(dir + "/memory.current"))) / MiB);
    } catch (error) {
      if (error.code !== "ENOENT") throw error;
    }
  }
  return available;
}

// One account for the entire process tree. The unstarted slots always need
// reserve + ceil(remaining * RSS / 0.75) free now. Starting slots keep their
// forecast through first presentation. A fall in available memory can cover
// up to the nominal RSS of those slots, never the safety margin or the cost
// of another launch. This bounded estimate uses aggregate headroom, not PID
// attribution. A rebound or completion retires the corresponding credit.
function startupForecast(rows, cost) {
  let previous, unfinished = rows.length, credit = 0;
  return free => {
    let remaining = 0, pending = 0;
    for (const row of rows) {
      if (row.ended != null || row.first_frame != null) continue;
      if (row.started == null) remaining++;
      else pending++;
    }
    const count = remaining + pending;
    const spent = (previous ?? free) - free;
    const retired = (unfinished - count) * cost;
    credit = Math.max(0, Math.min(pending * cost, credit + spent - retired));
    previous = free;
    unfinished = count;
    return { count, credit };
  };
}

export function memoryAdmission(c, rows, read = availableMiB) {
  const reserve = c.reserve_mib ?? 2048, rss = c.rss_per_client_mib ?? 0;
  const forecast = startupForecast(rows, rss);
  return () => {
    const observed = read();
    check(Number.isFinite(observed), "memory telemetry unavailable");
    const free = Math.floor(observed);
    const { count, credit } = forecast(free);
    check(free >= reserve + Math.ceil(4 * count * rss / 3) - credit, "memory reserve reached");
    return free;
  };
}

// Measure the volume backing the disposable profile as the worker account.
// bavail excludes privileged blocks and BigInt avoids rounding up a byte short.
export function profileMiB(stat = statfsSync) {
  const { bavail, bsize } = stat(tmpdir(), { bigint: true });
  check(typeof bavail === "bigint" && bavail >= 0n && typeof bsize === "bigint" && bsize > 0n,
    "disk telemetry unavailable");
  return Number(bavail * bsize / BigInt(MiB));
}

// Both modes share one profile and reservation. Measure the trend in space
// left *after* startup commitments, so a write already forecast for a pending
// slot neither debits it twice nor inflates the projected rate of loss.
export function diskAdmission(rows, { read = profileMiB, clock = epoch, env = process.env } = {}) {
  const reserve = env.SWG_WEB_DISK_RESERVE_MIB ?? "2048";
  const perClient = env.SWG_WEB_DISK_PER_CLIENT_MIB ?? "64";
  const valid = v => typeof v === "string" && /^[1-9][0-9]{0,9}$/.test(v) && Number(v) <= 2147483647;
  let forecast, anchor, last, runway = 0;
  return () => {
    check(valid(reserve) && Number(reserve) >= 2048 && valid(perClient), "invalid disk budget");
    forecast ??= startupForecast(rows, Number(perClient));
    let free, now;
    try { free = read(); now = clock(); }
    catch { throw new ProbeError("disk telemetry unavailable"); }
    check(Number.isSafeInteger(free) && free >= 0 && Number.isFinite(now) && now >= 0 && now >= (last ?? 0),
      "disk telemetry unavailable");
    last = now;
    const { count, credit } = forecast(free);
    const spare = free - Number(reserve) - (count * Number(perClient) - credit);
    check(spare >= 0, "disk reserve reached");
    // Do not extrapolate a single block change across adjacent launch calls.
    // Retain the last complete interval's forecast through a burst of starts.
    anchor ??= { now, spare };
    const elapsed = now - anchor.now;
    if (elapsed >= 1) {
      runway = Math.ceil(10 * Math.max(0, anchor.spare - spare) / elapsed);
      anchor = { now, spare };
    }
    check(spare >= runway, "disk runway exhausted");
    return free;
  };
}

export function browserCommand(profile, platform = process.platform, override = process.env.SWG_CHROMIUM) {
  const linux = platform === "linux";
  check(linux || platform === "darwin", "unsupported platform");
  const exe = override || (linux ? join(homedir(), ".local/bin/chromium-automation")
    : "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome");
  check(isAbsolute(exe) && !exe.includes("\0"), "absolute browser executable required");
  const args = [
    "--headless=new", "--remote-debugging-pipe", "--user-data-dir=" + profile,
    "--no-first-run", "--no-default-browser-check", "--disable-background-networking",
    "--disable-extensions", "--mute-audio", "--window-size=1024,768",
    "--no-proxy-server", "--disable-sync", "--disable-component-update",
    "--disable-background-timer-throttling", "--disable-renderer-backgrounding",
    "--disable-backgrounding-occluded-windows", "--autoplay-policy=no-user-gesture-required",
    ...(linux ? ["--ozone-platform=headless", "--use-gl=angle", "--use-angle=swiftshader"] : ["--enable-gpu"]),
    "about:blank",
  ];
  return { exe, args };
}

function openBrowser(profile) {
  const { exe, args } = browserCommand(profile);
  try { accessSync(exe, constants.X_OK); }
  catch { throw new ProbeError("browser executable unavailable"); }
  const env = { ...process.env };
  delete env.SWG_WEB_TEST_SERVER;
  delete env.DISPLAY;
  delete env.WAYLAND_DISPLAY;
  return spawn(exe, args, { env, stdio: ["ignore", "ignore", "ignore", "pipe", "pipe"] });
}

const failures = new Set(["gateway changed while starting", "client binary changed while starting",
  "native client stopped", "client exception", "client rejection", "lost graphics context", "client reported failure"]);
const stages = new Set(["gateway", "binary", "meter", "preload", "visibility", "status"]);
export function observeFrame(row, state, sample, now) {
  check(!sample?.failure, failures.has(sample?.failure) ? sample.failure : "native client failed");
  const n = sample?.count;
  if (n == null) {
    check(state.previous == null, "visible game telemetry lost");
    return;
  }
  check(Number.isInteger(n) && n >= 0 && n <= 0xffffffff, "invalid engine count");
  if (state.previous == null) {
    state.previous = n;
    state.changed = now;
    return;
  }
  const delta = (n - state.previous) >>> 0;
  check(delta <= 1000000, "engine counter restarted");
  check(now - state.changed < 10, "engine stall or observation gap");
  if (!delta) return;
  row.first_frame ??= state.changed;
  row.last_frame = now;
  row.frames += delta;
  state.previous = n;
  state.changed = now;
}

// First arrivals stay active through later launches. A full overlapping hold
// begins only once every slot is accounted for (presenting or failed).
export async function runCohort(c, rows, open, signal, emit, {
  clock = epoch, pause = ms => sleep(ms, undefined, { signal }), admission = memoryAdmission(c, rows),
} = {}) {
  let waiting = rows.length;
  let holdStarted;
  let lastLaunch = -Infinity;
  const start = clock();
  // One launch queue avoids synchronized bursts if the host stalled.
  let queue = Promise.resolve();
  await Promise.all(rows.map(async row => {
    let settled = false;
    function settle() {
      if (settled) return;
      settled = true;
      if (--waiting === 0) {
        holdStarted = clock();
        emit({ event: "hold", at: holdStarted, presenting: rows.filter(r => r.first_frame != null && !r.error).length });
      }
    }
    try {
      queue = queue.then(async () => {
        signal.throwIfAborted();
        const remaining = c.stagger_ms - (clock() - lastLaunch) * 1000;
        if (remaining > 0) await pause(Math.ceil(remaining));
        signal.throwIfAborted();
        const available_mib = admission();
        row.started = lastLaunch = clock();
        emit({ event: "starting", index: row.index, at: row.started, available_mib });
      });
      await queue;
      const sample = await open(row.index);
      const state = {};
      while (true) {
        signal.throwIfAborted();
        const snapshot = await sample();
        signal.throwIfAborted();
        const now = clock();
        const stage = !snapshot ? "document" : stages.has(snapshot.waiting) ? snapshot.waiting :
          snapshot.count == null ? "counter" : "ready";
        if (state.stage !== stage && !snapshot?.failure && stage !== "ready") {
          emit({ event: "waiting", index: row.index, at: now, stage });
        }
        state.stage = stage;
        observeFrame(row, state, snapshot, now);
        if (!settled && row.first_frame != null) {
          emit({ event: "presenting", index: row.index, at: now });
          settle();
        }
        if (!settled && now - start > c.timeout_s - c.seconds) throw new ProbeError("login readiness timeout at " + stage);
        if (holdStarted != null && row.last_frame != null && row.last_frame - holdStarted >= c.seconds) {
          row.passed = true;
          break;
        }
        await pause(500);
      }
    } catch (error) {
      row.error = diagnostic(signal.aborted ? signal.reason : error);
    } finally {
      row.ended = clock();
      settle();
      emit({ event: "client", ...row });
    }
  }));
}

async function waitForExit(ended, ms, signal) {
  // Keep the original timer too. A cancellation can shorten the deadline
  // even after Browser.close was sent, but can never extend it.
  let timer, cancelTimer, cancel;
  const expired = new Promise(resolve => {
    timer = setTimeout(() => resolve(false), ms);
    cancel = () => { cancelTimer = setTimeout(() => resolve(false), 4400); };
    if (signal?.aborted) cancel();
    else signal?.addEventListener("abort", cancel, { once: true });
  });
  try { return await Promise.race([ended, expired]); }
  finally {
    clearTimeout(timer);
    clearTimeout(cancelTimer);
    signal?.removeEventListener("abort", cancel);
  }
}

// Release renderer contexts after measurement, before asking the GPU process
// and browser to exit. Cap the whole drain, including a wedged renderer, at
// 1.8s regardless of width. Unacknowledged contexts still have disposeOnDetach.
async function drainContexts(pipe, signal) {
  const queue = [...pipe.contexts].filter(id => !pipe.retiring.has(id));
  const deadline = performance.now() + 1800;
  const drain = async () => {
    while (queue.length && !pipe.failed && !signal.aborted) {
      const left = Math.floor(deadline - performance.now());
      if (left <= 0) break;
      try { await disposeContext(pipe, queue.pop(), left); }
      catch { /* final browser exit remains mandatory */ }
    }
  };
  await Promise.all([drain(), drain()]);
}

const alive = child => child.exitCode === null && !child.signalCode;
async function shutdown(child, pipe, ended, signal, info) {
  if (pipe) {
    info.contexts = pipe.disposed + pipe.contexts.size;
    if (alive(child)) await drainContexts(pipe, signal);
    info.disposed = pipe.disposed;
  }
  if (!alive(child)) return;
  const start = performance.now();
  if (pipe && !pipe.failed) {
    info.close_requested = true;
    // The reply can be lost during a normal pipe shutdown. The child's exit
    // event, not the RPC reply, is the conclusive process observation.
    pipe.call("Browser.close", {}, undefined, 1300).then(result => {
      info.close_ack = !!result && typeof result === "object" && !Array.isArray(result);
    }, () => {});
  }
  const exited = await waitForExit(ended, 9000, signal);
  info.wait_ms = Math.floor(performance.now() - start);
  if (exited || !alive(child)) return;
  // Signal only the directly spawned child. Once escalation begins, even a
  // subsequent zero exit cannot certify the cohort or release a reservation.
  info.status = "forced_term";
  child.kill("SIGTERM");
  if (await waitForExit(ended, 1600) || !alive(child)) return;
  info.status = "forced_kill";
  child.kill("SIGKILL");
  await waitForExit(ended, 1200);
}

function defaultRun({ c, rows, pipe, pin, signal, emit, admission }) {
  return runCohort(c, rows, () => pipe.open(pin), signal, emit, { admission });
}

// The driver's entry point selects a trusted implementation at import time.
// An input request can never specify executable code, paths, URLs or flags.
export async function probe(request, emit, { launch = openBrowser, admission: readMemory = availableMiB, run = defaultRun,
                                             disk, verify = preflight, controller = new AbortController() } = {}) {
  const c = validate(request);
  const rows = slots(c);
  const { signal } = controller;
  setMaxListeners(c.clients + 12, signal);
  const stop = reason => controller.abort(new ProbeError(reason));
  const gate = memoryAdmission(c, rows, readMemory);
  const storage = diskAdmission(rows, disk);
  const admission = () => {
    try { storage(); return gate(); }
    catch (error) { stop(diagnostic(error)); throw error; }
  };
  const budget = setTimeout(() => stop("cohort timeout"), c.timeout_s * 1000);
  let profile, child, pipe, ended, closing = false, clean = true, watchdog, failure;
  let browserReady = false, browserCode, browserSignal, guardExit, cleanup;
  const onAbort = () => {
    // Unblock any RPC awaiting a hung renderer. The cleanup path still owns
    // the child and confirms termination before it releases the profile.
    if (!closing) pipe?.interrupt();
  };
  signal.addEventListener("abort", onAbort);
  try {
    signal.throwIfAborted();
    admission();
    const pin = await verify(c, signal);
    signal.throwIfAborted();
    check(pin?.server === deploymentTarget() && pin.server === c.server && pin.origin === endpoint(c),
      "gateway selection mismatch");
    admission();
    emit({ event: "verified", at: epoch(), wasm_sha256: c.wasm_sha256, clients: c.clients });
    profile = mkdtempSync(join(tmpdir(), "studio-web-fleet-"));
    child = launch(profile);
    ended = new Promise(resolve => {
      child.once("exit", (code, sig) => { browserCode = code; browserSignal = sig; resolve(true); });
      child.once("error", () => { if (!child.pid) resolve(true); });
    });
    pipe = new SessionPipe(child, () => { if (!closing) stop("browser exited early"); });
    watchdog = setInterval(() => {
      try { admission(); } catch { /* admission already cancelled the cohort */ }
    }, 1800);
    await pipe.call("Browser.getVersion");
    browserReady = true;
    signal.throwIfAborted();
    await run({ c, rows, pipe, pin, signal, emit, admission });
    signal.throwIfAborted();
  } catch (e) {
    failure = diagnostic(signal.aborted ? signal.reason : e);
  } finally {
    closing = true;
    clearInterval(watchdog);
    clearTimeout(budget);
    signal.removeEventListener("abort", onAbort);
    const start = performance.now();
    if (child?.pid) {
      cleanup = { status: "unconfirmed", contexts: 0, disposed: 0, close_requested: false, close_ack: false,
        wait_ms: 0, elapsed_ms: 0, profile_removed: false };
      try {
        await shutdown(child, pipe, ended, signal, cleanup);
        if (cleanup.status === "unconfirmed") {
          if (browserSignal || child.signalCode) cleanup.status = "signal";
          else if (!browserReady && (browserCode === 75 || browserCode === 78)) cleanup.status = "guard_refusal";
          else if (browserCode === 0) cleanup.status = cleanup.close_requested ? "closed" : "early_exit";
          else if (browserCode != null) cleanup.status = "nonzero_exit";
        }
      } catch { /* a failed shutdown never certifies a browser */ }
      if (signal.aborted) failure ??= diagnostic(signal.reason);
    } else if (child) failure ??= "browser executable unavailable";
    if (profile && (!child?.pid || !alive(child))) {
      try {
        rmSync(profile, { recursive: true, force: true, maxRetries: 4 });
        if (cleanup) cleanup.profile_removed = true;
      } catch {
        clean = false;
        if (cleanup) cleanup.status = "profile_failed";
      }
    }
    if (cleanup) {
      cleanup.elapsed_ms = Math.floor(performance.now() - start);
      clean = cleanup.profile_removed && (cleanup.status === "closed" || cleanup.status === "guard_refusal");
      if (clean && cleanup.status === "guard_refusal") {
        guardExit = browserCode;
        failure = guardExit === 75 ? "browser admission deferred" : "browser guard blocked launch";
      }
    }
    if (!clean) failure ??= "cleanup unconfirmed";
  }
  for (const row of rows) {
    if (failure) {
      row.error ??= failure;
      row.passed = false;
    }
    row.ended ??= epoch();
  }
  return { event: "complete", clean, results: rows, ...(cleanup && { cleanup }), ...(failure && { error: failure }),
    ...(guardExit != null && { guard_exit: guardExit }) };
}

export async function oneRequest(stream, signal = AbortSignal.timeout(15000)) {
  stream.setEncoding("utf8");
  let line = "";
  const cancel = () => stream.destroy(new ProbeError("request interrupted"));
  signal.throwIfAborted();
  signal.addEventListener("abort", cancel, { once: true });
  try {
    for await (const chunk of stream) {
      line += chunk;
      check(line.length <= 4096, "request too large");
      if (line.includes("\n")) break;
    }
  } finally {
    signal.removeEventListener("abort", cancel);
  }
  const [first, ...other] = line.split("\n");
  check(!other.join("").trim(), "expected one request");
  try { return validate(JSON.parse(first)); } catch (e) {
    throw e instanceof ProbeError ? e : new ProbeError("invalid request JSON");
  }
}

export async function main(probeImpl = probe) {
  const controller = new AbortController();
  const interrupt = () => controller.abort(new ProbeError("operator interrupted"));
  for (const name of ["SIGTERM", "SIGINT", "SIGHUP"]) process.on(name, interrupt);
  const emit = event => process.stdout.write(JSON.stringify(event) + "\n");
  process.stdout.on("error", interrupt);
  let result;
  try {
    deploymentTarget();
    const request = await oneRequest(process.stdin, AbortSignal.any([controller.signal, AbortSignal.timeout(15000)]));
    result = await probeImpl(request, emit, { controller });
  } catch (error) {
    result = { event: "complete", clean: true, results: [], error: diagnostic(error) };
  }
  emit(result);
  process.exitCode = result.guard_exit ?? (result.clean && !result.error && result.results.every(r => r.passed) ? 0 : 1);
}

if (process.argv[1] && pathToFileURL(process.argv[1]).href === import.meta.url) await main();
