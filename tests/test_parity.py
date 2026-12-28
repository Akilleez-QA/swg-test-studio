"""Offline Node adapter regressions. No real client library, network or server."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
from threading import Barrier
import time
import unittest
from unittest.mock import patch

from swg_test_studio import cli, parity
from swg_test_studio.store import read_json, write_json


# This synthetic ES module graph has no socket access. Use the same observation
# sites as the pinned GamePeer to exercise the worker and the supervisor pipe.
MODULES = {
    "lib/exchange.js": """
export async function exchange(target, {username}, options) {
  if (target.host !== '127.0.0.1' || target.port !== 44453) throw Error()
  const galaxy = {name:'swg', status:'Online', id:1}
  const character = {id:username.match(/[0-9]+$/)[0], galaxyId:1}
  return options ? {galaxy, character, gamePort:44463, username}
                 : {galaxies:[galaxy], characters:[character]}
}
""",
    "lib/game-peer.js": """
export class GamePeer {
  #socket
  #offset
  #clockSent
  constructor(port) {
    this.#socket = {address:()=>({port}), remoteAddress:()=>({address:'127.0.0.1',port:44463})}
  }
  clock(now, packet) {
    this.#clockSent = now;
    if (packet) this.reflect(packet)
  }
  reflect(packet) {
    this.#offset = packet.readUInt32BE(4) - (performance.now() + this.#clockSent) / 2;
  }
}
""",
    "lib/world.js": """
import {GamePeer} from './game-peer.js'
export class World {
  #actor
  update(event) {
    if (event.id === this.#actor.id) { return }
  }
  constructor(ticket, emit, end) {
    this.#actor = ticket.character
    this.emit = emit
    this.end = end
    this.user = ticket.username
    this.peer = new GamePeer(this.user.startsWith('collision') ? 44444 : 10000 + process.pid % 50000)
  }
  start() {
    for (const phase of ['connecting','authorizing','selecting','loading','ready']) {
      this.emit({type:'state',phase,scene:'terrain/tatooine.trn',position:[1,2,3]})
    }
    this.emit({type:'chat',text:'must-never-be-logged'})
    this.emit({type:'objects',count:4})
    this.timer = setInterval(()=>this.peer.clock(performance.now(),
      this.user.startsWith('cancel') ? null : Buffer.alloc(8)),20)
    if (this.user === 'drop2') setTimeout(() => {
      this.update({type:'object',id:this.#actor.id,present:false})
    }, 800)
  }
  action({kind}) {
    if (kind !== 'leave' || this.left) throw Error()
    this.left = true
    this.emit({type:'state',phase:'leaving'})
    clearInterval(this.timer)
    if (this.user.startsWith('cancelPending')) this.peer.reflect(Buffer.alloc(8))
    if (this.user.startsWith('cancelNew')) this.peer.clock(performance.now(), Buffer.alloc(8))
    setTimeout(()=>this.end(this.user.startsWith('lost') ? 'closed' : 'loggedOut'),
      this.user === 'drop2' ? 800 : 15)
  }
}
"""
}


class ParityTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.permit = self.root / "window.json"
        self.queue_path = self.root / "queue.json"
        write_json(self.queue_path, parity.template())
        self.queue = parity.prepare_node(self.queue_path)
        self.plan = parity.preview(self.queue)
        # The fake pre-cutover driver exercises lower-level scheduling without
        # a live board. Real claim enforcement has separate integration tests.
        for field, value in (("require_pull_claim", dict(group="d"*64, attempt="synthetic",
                                                       locks=[], generation="e"*64, world=True)),
                             ("end_claim", None), ("check_grant", None), ("check_receipt", None)):
            gate = patch.object(parity, field, return_value=value)
            gate.start()
            self.addCleanup(gate.stop)
        self.lease = self.root / "lease"
        self.events = []
        self.profiles()
        hashes = {}
        for key, source in MODULES.items():
            p = self.root / key
            p.parent.mkdir(exist_ok=True)
            p.write_text(source)
            hashes[key] = hashlib.sha256(p.read_bytes()).hexdigest()
        for name, value in (("LEASE", self.lease), ("HASHES", hashes), ("RELEASE_SECONDS", .5)):
            mock = patch.object(parity, name, value)
            mock.start()
            self.addCleanup(mock.stop)
        self.issue()

    def profiles(self, prefix="privateUser"):
        for i, slot in enumerate(parity.SLOTS, 1):
            write_json(self.root / (slot + ".json"),
                       {"username": prefix + str(i), "characterId": str(i), "scene": "tatooine"},
                       replace=True)

    def issue(self, **kw):
        data = {"operator": "W2", "expires": int(time.time()) + 120, "server_sha256": "a"*64,
                "queue_sha256": self.plan["queue_sha256"], "web_client": str(self.root),
                "exclusive": True, "dedicated": True}
        write_json(self.permit, dict(data, **kw), replace=True)

    def execute(self, *, approve=True, cancel=False, delay=False):
        node = shutil.which("node")
        if not node or int(subprocess.check_output([node, "-p", "process.versions.node.split('.')[0]"])) < 24:
            self.skipTest("Simulated worker requires Node 24 or newer")
        def emit(event):
            self.events.append(event)
            if event["event"] == "verify_save_and_unload":
                if cancel:
                    (Path(event["attempt"]).parent / "cancel").touch()
                if delay and event["slot"] == "alpha":
                    time.sleep(.6)
                if approve:
                    parity.confirm(Path(event["attempt"]), "a"*64)
        with patch.object(parity, "runtime", return_value=node):
            self.result = parity.run_node(self.queue, self.permit, self.root / "work", emit)
        self.evidence = Path(self.result["evidence"])
        self.rows = read_json(self.evidence / "batch-result.json")["runs"]

    def test_concurrent_release_requests_remain_one_json_document_per_line(self):
        class Unbuffered(io.StringIO):
            def write(self, chunk):
                count = super().write(chunk)
                if chunk.endswith("}"):
                    time.sleep(.01)  # give the next writer a turn before print writes its newline
                return count

        events = [{"event": "verify_save_and_unload", "slot": slot} for slot in parity.SLOTS]
        ready = Barrier(len(events), timeout=3)
        def report(event):
            ready.wait()
            cli.emit(event)
        with redirect_stdout(Unbuffered()) as output, ThreadPoolExecutor(len(events)) as workers:
            list(workers.map(report, events))
        self.assertCountEqual([json.loads(line) for line in output.getvalue().splitlines()], events)

    def test_four_matched_peers_and_replacement_after_cleanup_only(self):
        self.execute()
        self.assertTrue(self.result["passed"], self.rows)
        self.assertFalse(self.lease.exists())
        self.assertTrue((self.root / "validated.json").is_file())
        self.assertEqual([r["clients"]["actor"] for r in self.rows], [*parity.SLOTS, "alpha"])
        self.assertLess(self.rows[0]["released"]["monotonic_ns"], self.rows[-1]["assigned"]["monotonic_ns"])
        for wave in range(2):
            proof = read_json(self.evidence / f"overlap-{wave}.json")
            self.assertEqual(proof["distinct_udp_peers"], 4)
            self.assertGreater(proof["end_ns"], proof["start_ns"])
            self.assertIn("observe_reuse" if wave else "observe_alpha", proof["jobs"])
        self.assertEqual(len(list(self.evidence.glob("*/released.json"))), 5)
        evidence = json.dumps(self.events) + "".join(p.read_text() for p in self.evidence.rglob("*") if p.is_file())
        for token in ("privateUser", "must-never-be-logged", "characterId"):
            self.assertNotIn(token, evidence)
        with self.assertRaises(FileExistsError):
            self.execute()  # one-use permit

        # A later queue needs the exact validated roster and build, its own
        # permit and normal scheduling fields. No Stage 5 profile is loaded.
        runs = [{"id": "first", "suite": "observe", "bindings": {"actor": "gamma"}},
                {"id": "later", "suite": "observe", "depends_on": ["first"]}]
        write_json(self.queue_path, dict(parity.template(), mode="observe", runs=runs), replace=True)
        self.queue = parity.prepare_node(self.queue_path)
        self.plan = parity.preview(self.queue)
        self.permit = self.root / "later.json"
        self.issue(server_sha256="b" * 64)
        with self.assertRaises(ValueError):
            parity.operator(self.queue, self.permit)
        self.issue()
        self.execute()
        self.assertTrue(self.result["passed"], self.rows)
        self.assertEqual(self.rows[0]["clients"], {"actor": "gamma"})
        self.assertLess(self.rows[0]["released"]["monotonic_ns"], self.rows[1]["assigned"]["monotonic_ns"])

    def test_missing_release_quarantines_window_and_prevents_reuse(self):
        self.execute(approve=False)
        self.assertFalse(self.result["passed"])
        self.assertTrue(self.lease.is_dir())
        self.assertTrue(self.rows[0]["cleanup_failed"])
        self.assertTrue(self.rows[4]["skipped"])
        self.permit = self.root / "another.json"
        self.issue()
        with self.assertRaises(FileExistsError):
            self.execute()

    def test_missing_logout_and_duplicate_sockets_cannot_prove_overlap(self):
        self.profiles("collision")
        self.execute()
        self.assertFalse(self.result["passed"])
        self.assertFalse((self.evidence / "overlap-0.json").exists())
        self.assertTrue(self.rows[4]["skipped"])
        self.assertFalse(self.lease.exists())
        self.permit = self.root / "another.json"
        self.issue()
        self.profiles("lost")
        self.execute()
        self.assertTrue(self.rows[0]["cleanup_failed"])
        self.assertTrue(self.rows[4]["skipped"])
        self.assertFalse(self.result["lease_released"])

    def test_cancel_while_awaiting_release_drains_without_fifth(self):
        self.execute(cancel=True)
        self.assertTrue(self.result["interrupted"])
        self.assertTrue(self.rows[4]["skipped"])
        self.assertTrue(self.result["lease_released"])

    def test_cancel_clock_in_flight_and_fresh_clock_during_logout(self):
        for case in ("cancelPending", "cancelNew"):
            self.profiles(case)
            self.permit = self.root / (case + ".json")
            self.issue()
            def interrupt(peer, index):
                peer.send("1" * 32)
                time.sleep(.15)  # synthetic peer ticks every 20 ms
                (peer.window.root / "cancel").touch()
                peer.window.guard()
            with patch.object(parity.Peer, "sample", interrupt):
                self.execute()
            self.assertTrue(self.result["interrupted"])
            self.assertTrue(self.result["lease_released"], self.rows)
            self.assertEqual(len(list(self.evidence.glob("*/released.json"))), 4)
            self.assertTrue(self.rows[4]["skipped"])
            self.assertFalse((self.evidence / "overlap-0.json").exists())

    def test_cancel_after_fifth_submission_wakes_remaining_peers(self):
        original = parity.run_peer
        def interrupt(job, window, *args):
            if job["id"] == "observe_reuse":
                (window.root / "cancel").touch()
            return original(job, window, *args)
        # Bound a regression even if the underlying barrier is broken.
        original_wait = parity.Window.rendezvous
        def short_wait(window, timeout=180):
            return original_wait(window, timeout=5)
        start = time.monotonic()
        with patch.object(parity.Window, "rendezvous", short_wait), patch.object(parity, "run_peer", interrupt):
            self.execute()
        self.assertLess(time.monotonic() - start, 5)
        self.assertTrue(self.result["interrupted"])
        self.assertTrue(self.result["lease_released"])
        self.assertEqual(self.rows[4]["clients"], {"actor": "alpha"})
        self.assertTrue(self.rows[4]["skipped"])
        self.assertEqual(len(list(self.evidence.glob("*/released.json"))), 4)

    def test_preflight_rejects_aliases_unknown_library_and_permit_mismatch(self):
        for change in ({"exclusive": False}, {"expires": 1}, {"queue_sha256": "b"*64}):
            self.issue(**change)
            with self.assertRaises(ValueError):
                parity.operator(self.queue, self.permit)
        self.issue()
        beta = self.root / "beta.json"
        for change in ({"username": "PRIVATEUSER1"}, {"characterId": "1"}, {"characterId": 2}):
            write_json(beta, dict(read_json(beta), **change), replace=True)
            with self.assertRaises(ValueError):
                parity.operator(self.queue, self.permit)
            self.profiles()
        (self.root / "lib/world.js").write_text("// modified")
        with self.assertRaises(ValueError):
            parity.operator(self.queue, self.permit)

    def test_failure_buffered_before_delayed_exit_prevents_replacement(self):
        self.profiles("drop")
        self.execute(delay=True)
        self.assertTrue((self.evidence / "overlap-0.json").is_file())
        self.assertTrue(self.rows[4]["skipped"])
        self.assertFalse((self.evidence / "observe_reuse").exists())
        self.assertTrue(self.rows[1]["cleanup_failed"])
        self.assertFalse(self.result["lease_released"])

    def test_alpha_report_failure_aborts_waiting_peers(self):
        def fail_alpha(path, data, **kwargs):
            if path.name == "result.json" and path.parent.name == "observe_alpha":
                raise OSError("synthetic write error")
            write_json(path, data, **kwargs)
        with patch.object(parity, "write_json", fail_alpha):
            self.execute()
        self.assertTrue(self.rows[0]["cleanup_failed"])
        self.assertFalse(self.result["lease_released"])
        self.assertTrue(self.rows[4]["skipped"])

    def test_release_matches_current_attempt_only(self):
        folder = self.root / "example" / "observe_alpha"
        self.lease.mkdir()
        write_json(self.lease / "owner.json", {"operation": "example"})

        def stale(_):
            request = read_json(folder / "release-request.json")
            write_json(folder / "release.json", dict(request, nonce="old", evidence_sha256="a"*64))

        self.assertFalse(parity.verify_release(folder, "alpha", stale))
        write_json(self.lease / "owner.json", {"operation": "next"}, replace=True)
        with self.assertRaisesRegex(ValueError, "Stale"):
            parity.confirm(folder, "a"*64)

    def test_no_arbitrary_commands_or_validation_shortcut(self):
        for change in ({"suite": "create"}, {"argv": ["run"]}, {"exclusive": True}):
            data = parity.template()
            data["runs"][0].update(change)
            write_json(self.queue_path, data, replace=True)
            with self.assertRaises(ValueError):
                parity.prepare_node(self.queue_path)
