// Offline regression for a completed, same-origin about:blank iframe that
// keeps its global object when the browser commits the real game document.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import vm from 'node:vm';
import { multiObserver } from '../swg_test_studio/web_fleet/multi_probe.mjs';

const origin = 'http://127.0.0.1:48002';
const pin = { origin, server: "10.23.0.7:45001", boot: '1'.repeat(32), tag: 'tag' };
const hostURL = origin + '/native/multi.html';
const childURL = origin + '/native/?sharedGpu=1';
const configURL = origin + '/native/config.json';
const binaryURL = origin + '/native/SwgClient.wasm';
const config = {
  ready: true, edition: 'source', sharedGpu: true, present: 'draw', memory64: true,
  entry: 'SwgClient.mjs', archives: true, bootId: pin.boot, udp: 'ws://127.0.0.1:48002/udp',
  selectedServer: { host: '10.23.0.7', port: 45001 },
};
const source = new vm.Script(multiObserver(pin, 2, 250));

function fixture({ committed = false, before, cfg = config, tag = pin.tag } = {}) {
  let installs = 0;
  const wire = [];
  const owner = { location: new URL(hostURL), document: {} };
  const frame = { src: childURL, ownerDocument: owner.document, isConnected: true };
  const original = frame.contentDocument = {readyState: 'complete'};
  const panel = { current: committed ? frame : null };
  owner.__studioMulti = { owns: el => el === panel.current && el.isConnected };
  const native = async function(...args) {
    const response = {
      url: args[0], status: 200, headers: { get() {return tag;} },
      clone() {return {json:async()=>cfg};},
    };
    wire.push({ receiver: this, args, response });
    return response;
  };
  const context = vm.createContext({
    URL, parent: owner, top: owner, document: original, frameElement: frame,
    location: new URL(committed ? childURL : 'about:blank'),
    console: { log() {}, warn() {}, error() {} }, fetch: native,
    addEventListener(name) { if (name === 'error') installs++; },
  });
  const view = frame.contentWindow = vm.runInContext('globalThis.window = globalThis', context);
  before?.({ owner, frame, view, panel });
  source.runInContext(context);
  return {
    view, owner, frame, original, panel, wire, native,
    commit() {
      view.location = new URL(childURL);
      frame.contentDocument = view.document = {
        readyState: 'interactive', visibilityState: 'visible', getElementById() {},
      };
      panel.current = frame;
    },
    installs() { return installs; },
  };
}

test('a reused blank window arms once, observes the first native request and preserves exact fetch arguments and response', async () => {
  const f = fixture();
  assert.equal(f.original.readyState, 'complete');
  assert.equal(f.view.__studioLoginSample, undefined);
  assert.equal(f.wire.length, 0);
  const captured = f.view.fetch;
  f.commit();
  assert.notEqual(f.view.document, f.original);
  const opts = { cache: 'no-store' };
  const first = await captured.call(f.view, configURL, opts);
  assert.equal(f.wire.length, 1);
  assert.equal(f.wire[0].receiver, f.view);
  assert.equal(first, f.wire[0].response);
  assert.equal(f.wire[0].args[0], configURL);
  assert.equal(f.wire[0].args[1], opts);
  assert.equal(f.view.__studioLoginSample().waiting, 'binary');
  assert.equal(f.installs(), 1);
  const second = await captured.call(f.view, binaryURL);
  assert.equal(f.wire.length, 2);
  assert.equal(second, f.wire[1].response);
  assert.equal(f.view.__studioLoginSample().waiting, 'meter');
  await f.view.fetch(configURL);
  assert.equal(f.wire.length, 3);
  assert.equal(f.installs(), 1);
});

test('a fully registered document starts immediately and a foreign provisional window remains untouched', () => {
  assert.equal(fixture({ committed: true }).installs(), 1);
  for (const before of [
    ({owner}) => {owner.location = new URL(hostURL + '#else');},
    ({owner}) => {delete owner.__studioMulti;},
    ({frame}) => {frame.ownerDocument = {};},
    ({frame}) => {frame.src = childURL + '#else';},
    ({frame}) => {frame.contentDocument = {};},
    ({view}) => {view.parent = {};},
    ({view}) => {view.frameElement = null;},
    ({view}) => {view.location = new URL(origin+'/native/');},
    ({view}) => {view.location = new URL('http://127.0.0.1:48001/native/?sharedGpu=1');},
    ({owner}) => {Object.defineProperty(owner,'location',{get(){throw Error('denied');}});},
  ]) {
    const f = fixture({before});
    assert.equal(f.view.fetch, f.native);
    assert.equal(f.installs(), 0);
  }
});

test('another document, host, URL or panel at commit cannot gain an observer', async () => {
  for (const change of [
    f => { f.view.location = new URL(childURL + '#other'); },
    f => { f.view.location = new URL(origin + '/native/'); },
    f => { f.view.parent = {}; },
    f => { f.owner.location = new URL(hostURL + '?other'); },
    f => { f.owner.location = new URL('http://127.0.0.1:48001/native/multi.html'); },
    f => { f.owner.__studioMulti = { owns: () => true }; },
    f => { f.frame.src = 'about:blank'; },
    f => { f.frame.contentDocument = {}; },
    f => { f.frame.contentWindow = {}; },
    f => { f.frame.isConnected = false; },
    f => { f.frame.ownerDocument = {}; },
    f => { f.view.document = {}; },
    f => { f.view.frameElement = null; },
    f => { f.panel.current = {}; },
    f => { Object.defineProperty(f.owner, 'location', { get() { throw Error('denied'); } }); },
  ]) {
    const f = fixture();
    f.commit();
    change(f);
    const result = await f.view.fetch(configURL);
    assert.equal(f.view.fetch, f.native);
    assert.equal(f.view.__studioLoginSample, undefined);
    assert.equal(f.installs(), 0);
    assert.equal(f.wire.length, 1);
    assert.equal(result, f.wire[0].response);
  }
});

test('the ordinary build, digest and server checks still run on a reused window', async () => {
  for (const changes of [{bootId:'2'.repeat(32)}, {sharedGpu:false},
      {selectedServer:{host:'10.23.0.7',port:45002}}]) {
    const f = fixture({cfg:{...config,...changes}});
    f.commit();
    await assert.rejects(f.view.fetch(configURL), /gateway changed/);
    assert.equal(f.view.__studioLoginSample().failure, 'gateway changed while starting');
    assert.equal(f.wire.length, 1);
  }
  const bad = fixture({ tag: 'different' });
  bad.commit();
  await bad.view.fetch(configURL);
  await assert.rejects(bad.view.fetch(binaryURL), /client binary changed/);
  assert.equal(bad.view.__studioLoginSample().failure, 'client binary changed while starting');
  assert.equal(bad.wire.length, 2);
});
