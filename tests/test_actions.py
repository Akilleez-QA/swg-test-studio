"""Synthetic private peers through the actual queue, worker and action controller."""
from copy import deepcopy
from pathlib import Path
import shutil
import subprocess
from threading import Barrier
import time
import unittest
from unittest.mock import patch

import test_action_guard as guard
import test_parity as simulation
from swg_test_studio import actions, gameplay, graphical, parity
from swg_test_studio.store import read_json, write_json

BAG = "object/tangible/inventory/shared_character_inventory.iff"
RGB = b"\x00\x00\x00\xff\xff\xff"*2048


def modules():
    data = dict(simulation.MODULES)
    data["lib/entities.js"] = """
export class EntityIndex {
  items = new Map()
  life = 0
  get(key) {return this.items.get(key)}
  clear() {this.items.clear()}
  values() {return this.items.values()}
  children(key) {return [...this.items.values()].filter(e=>e.parent === key)}
  apply(e) {
    if (e.type === 'object' && !e.present) this.items.delete(e.id)
    else if (e.type === 'object') this.items.set(e.id,{...e,life:++this.life,ready:true})
    else Object.assign(this.get(e.id),e)
  }
}
"""
    driver = Path(__file__).with_name("offline_actions.mjs").read_text()
    data["lib/world.js"] = driver + data["lib/world.js"].replace("  #actor", """
  #sequence = 0
  #scene = {}
  #peer = {send: p => this.scenario.send(p)}
  #phaseChange() {}
  receive(packet) {
    const event = wire.parseWorld(packet, this.#actor);
  }
  #actor""").replace("    this.emit({type:'chat'", """
    this.#phaseChange('ready', this.#scene);
    this.scenario = new Scenario(this.#actor.id, p=>this.receive(p))
    this.emit({type:'chat'""").replace("    this.left = true", """
    clearInterval(this.scenario.timer)
    this.left = true""")
    return data


def run(name, case, *slots, **extra):
    roles = actions.CATALOG[case][2]
    return dict(id=name, suite=case, bindings=dict(zip(roles, slots)), **extra)


def approved(job, fixture):
    case = job["intent"]
    control, _ = guard.fixture(case)
    fixture.update(approved=True, dedicated=True, scene="tatooine", server_sha256="a"*64,
                   evidence_sha256="b"*64)
    opt = fixture["options"]
    if job["action"] == "trade":
        opt.update(credits={"first":10,"second":12},transferable=True, empty=True, return_capacity=True,
                   items={k:actions.BOUQUET if v["item"] else None for k,v in control["baseline"].items()})
    if job["action"] == "equip":
        opt.update(unmodified_bouquet=True, return_capacity=True,
                   slots={actions.BOUQUET:[[],[],[],[],["hold_r"]], BAG:[["inventory"]]})
    if job["action"] == "combat":
        opt.update(neutral=True, ground_only=True, no_interference=True, nonlethal=True)
        if case == "strike":
            opt.update(single_target_max_damage=9, no_followup=True, no_other_targets=True,
                       weapon="33", action_crc=0xcb8b47ef)
    for role, member in fixture["members"].items():
        actor = str(1+parity.POOL.index(member["slot"]))
        member.update(consent_sha256=format(int(actor), "x")*64)
        row = member["baseline"] = control["baseline"][role]
        row["actor"] = actor
        if "item" in row:
            row["inventory"] = row["parent"] = "1"+actor
            if row["item"]:
                row["item"] = "2"+actor
        if role == "viewer":
            binding = dict(pid=1, window=2, launch_ms=3, executable="/fixture/wine", title_sha256="c"*64,
                           width=64, height=64)
            row.update(surface=graphical.surface_id(binding), panel=graphical.digest(RGB))
            opt.update(platform="mac", binding=binding, region=[0,0,64,64], surface_approved=True)
    return fixture


def final_receipt(path):
    expected = read_json(path/"action-request.json")
    row = receipt(expected)
    row["nonce"] = read_json(path/"final-request.json")["nonce"]
    return row


def receipt(expected):
    case, base = expected["case"], expected["baseline"]
    row, _ = guard.fixture(case)
    row.update(expected, final=deepcopy(base), evidence_sha256="f"*64)
    action = row["action"]
    if expected["kind"] == "trade":
        row["credits"] = {"first":10,"second":12}
    if case == "equip":
        wearer = base["wearer"]
        action.update(state=dict(wearer=dict(wearer,parent=wearer["actor"],arrangement=4,hold_r=[wearer["item"]])))
    if case == "capture":
        viewer = base["viewer"]
        action.update(actor=viewer["actor"], surface=viewer["surface"], panel=viewer["panel"],
                      comparison=dict(verdict="match", changed=0, pixels=4096))
    if case in ("duel","strike"):
        a,b = base["attacker"],base["target"]
        action["state"]["attacker"].update(actor=a["actor"], duels=[b["actor"]])
        action["state"]["target"].update(actor=b["actor"], duels=[a["actor"]])
        if case == "strike":
            action.update(source=a["actor"], defender=b["actor"])
    return row


class TestActions(unittest.TestCase):
    def setUp(self):
        self.f = simulation.ParityTests()
        self.addCleanup(self.f.doCleanups)
        with patch.object(simulation, "MODULES", modules()):
            self.f.setUp()
        self.dirty = self.stale = self.rendezvous = None

    def prepare(self, *entries):
        f = self.f
        write_json(f.queue_path, dict(actions.template(), runs=list(entries)), replace=True)
        f.queue = parity.prepare_node(f.queue_path)
        f.plan = parity.preview(f.queue)
        self.fixtures = gameplay.fixture_template(f.queue)
        for j in f.queue.jobs:
            approved(j,self.fixtures[j["id"]])
        ref = f.root / (graphical.digest(RGB)+".rgb")
        ref.write_bytes(RGB)
        ref.chmod(0o600)

    def permit(self):
        f = self.f
        path = f.root / "fixtures.json"
        write_json(path,self.fixtures)
        f.issue(fixtures_sha256=graphical.digest(path.read_bytes()), visibility_operation="1"*32,
                authorized_actions={k:v["suite"] for k,v in self.fixtures.items()})
        # Synthetic earlier visibility receipt. Nothing on disk outside the fixture.
        write_json(f.root / "validated.json",dict(mode="visibility",operation="1"*32,
                   binding=parity.generation(parity.profile_set(f.root),"a"*64),
                   expires=int(time.time())+90,visible_pairs=[["alpha","beta"],["gamma","delta"]]))

    def emit(self,event):
        self.f.events.append(event)
        if "attempt" not in event:
            return
        path = Path(event["attempt"])
        if event["event"] == "verify_save_and_unload":
            parity.confirm(path, graphical.digest(path.name.encode()))
        if event["event"] == "verify_action_stage":
            stage = event["stage"]
            if stage == "ready" and self.rendezvous and event["job"] != "reuse":
                self.rendezvous.wait(timeout=5)
            request = read_json(path / (stage+"-request.json"))
            if stage == self.stale:
                request["nonce"] = "wrong"
            write_json(path/(stage+".json"),dict(request,evidence_sha256=graphical.digest((path.name+"/"+stage).encode())))
        if event["event"] == "verify_action_and_restoration":
            row = final_receipt(path)
            row["evidence_sha256"] = graphical.digest((path.name+"/final").encode())
            if self.dirty == event["job"]:
                row.update(settled=False)
            write_json(path / "action-receipt.json",row)

    def execute(self):
        node = shutil.which("node")
        if not node or int(subprocess.check_output([node,"-p","process.versions.node.split('.')[0]"])) < 24:
            self.skipTest("Synthetic action workers require Node 24+")
        f = self.f
        self.permit()
        with patch.object(parity, "runtime", return_value=node), patch.object(graphical, "swift",return_value=RGB):
            result = parity.run_node(f.queue, f.permit, f.root / "work", self.emit)
        self.root = Path(result["evidence"])
        self.rows = {r["id"]:r for r in read_json(self.root/"batch-result.json")["runs"]}
        return result["passed"]

    def test_concurrent_gift_return_equipment_and_capture_then_reuse(self):
        self.prepare(run("gift","trade_gift","alpha","beta"), run("equip","equip_return","delta"),
                     run("frame","render_panel","gamma"),
                     run("reuse","duel_clear","alpha","beta", depends_on=["gift"]))
        self.rendezvous = Barrier(3)
        self.assertTrue(self.execute(), self.rows)
        rows = [self.rows[k] for k in ("gift","equip","frame")]
        self.assertEqual(sum(len(r["clients"]) for r in rows), 4)
        self.assertGreater(min(r["end_ns"] for r in rows), max(r["start_ns"] for r in rows))
        prior = max(r["released"]["monotonic_ns"] for r in self.rows["gift"]["members"].values())
        self.assertTrue(all(r["assigned"]["monotonic_ns"] > prior for r in self.rows["reuse"]["members"].values()))
        self.assertGreater(self.rows["reuse"]["start_ns"], self.rows["gift"]["end_ns"])
        self.assertEqual(self.rows["frame"]["comparison"]["pixels"],4096)
        self.assertFalse(self.f.lease.exists())

    def test_two_pairs_roundtrip_and_bounded_hit(self):
        self.prepare(run("swap","trade_roundtrip","alpha","beta"),run("hit","duel_strike","gamma","delta"))
        self.rendezvous = Barrier(2)
        self.assertTrue(self.execute(),self.rows)
        self.assertGreater(min(r["end_ns"] for r in self.rows.values()),
                           max(r["start_ns"] for r in self.rows.values()))
        self.assertEqual(len((self.root / "hit.jsonl").read_text().splitlines()),4)

    def test_pre_accept_abort_and_occupied_without_displacement(self):
        self.prepare(run("cancelled","trade_cancel","alpha","beta"),run("occupied","equip_occupied","alpha"))
        self.assertTrue(self.execute(), self.rows)
        self.assertFalse((self.root / "occupied.jsonl").exists())
        self.assertEqual(len((self.root / "cancelled.jsonl").read_text().splitlines()),5)

    def test_wrong_stage_blocks_return_and_dirty_state_quarantines(self):
        self.prepare(run("gift","trade_gift","alpha","beta"),run("next","equip_return","alpha"))
        self.stale, self.dirty = "received","gift"
        self.assertFalse(self.execute())
        self.assertTrue(self.rows["gift"]["cleanup_failed"])
        self.assertTrue(self.rows["next"]["skipped"])
        self.assertTrue(self.f.lease.exists())
        self.assertEqual(len((self.root / "gift.jsonl").read_text().splitlines()),7)

    def test_repeated_hit_cannot_pass_or_trigger_retry(self):
        self.prepare(run("repeat","duel_strike","alpha","beta"))
        self.assertFalse(self.execute())
        self.assertFalse(self.rows["repeat"]["passed"])
        self.assertEqual(len((self.root / "repeat.jsonl").read_text().splitlines()),3)

    def test_actor_slot_approval_and_authority_gates(self):
        with self.assertRaises(ValueError):
            self.prepare(run("alpha_test","render_panel","alpha"),run("beta_test","equip_return","alpha"))
        self.prepare(run("alpha_test","trade_gift","alpha","beta"),run("beta_test","duel_strike","gamma","delta"))
        self.fixtures["alpha_test"]["members"]["second"]["baseline"]["item"] = "42"
        self.fixtures["beta_test"]["options"]["single_target_max_damage"] = 100
        self.permit()
        f = self.f
        permit,profiles,_ = parity.operator(f.queue,f.permit)
        prepared,tasks = parity.roster(f.queue,f.permit,permit,profiles)
        self.assertFalse(tasks)
        self.assertTrue(all(j["blocked"] for j in prepared.jobs))

    def test_reused_consent_missing_bag_and_transitive_blocks(self):
        self.prepare(run("one","equip_return","alpha"),run("two","equip_return","beta"),
                     run("three","equip_return","gamma",depends_on=["two"]),
                     run("four","equip_return","gamma",depends_on=["three"]),
                     run("five","equip_return","delta"))
        self.fixtures["two"]["members"]["wearer"]["consent_sha256"] = "1"*64
        del self.fixtures["five"]["options"]["slots"][BAG]
        self.permit()
        f = self.f
        reasons = parity.preflight(f.queue, f.permit)["eligibility"]
        self.assertIsNone(reasons[0]["blocked"])
        self.assertIn("Consent",reasons[1]["blocked"])
        for row in reasons[2:4]:
            self.assertIn("Prerequisite",row["blocked"])
        self.assertIn("arrangement",reasons[4]["blocked"])

    def test_clean_failure_releases_but_does_not_pass_or_run_dependents(self):
        self.prepare(run("first","equip_return","alpha"),
                     run("needs_pass","equip_return","alpha",depends_on=["first"]),
                     run("second","equip_return","alpha"))
        original = self.emit
        def intervene(event):
            if event.get("job") == "first" and event["event"] == "verify_action_stage":
                self.stale = "ready"
            elif event.get("job") == "second":
                self.stale = None
            if event.get("job") == "first" and event["event"] == "verify_action_and_restoration":
                path = Path(event["attempt"])
                row = final_receipt(path)
                write_json(path / "action-receipt.json",dict(row,outcome="aborted",action=None))
                return
            original(event)
        self.emit = intervene
        self.assertFalse(self.execute())
        self.assertTrue(self.rows["first"]["restored"])
        self.assertFalse((self.root/"first.jsonl").exists())
        self.assertTrue(self.rows["needs_pass"]["skipped"])
        self.assertTrue(self.rows["second"]["passed"])
        self.assertFalse(self.f.lease.exists())

    def test_cancel_on_final_receipt_can_clean_but_never_pass(self):
        self.prepare(run("frame","render_panel","gamma"))
        original = self.emit
        def cancel(event):
            if event["event"] == "verify_action_and_restoration":
                (Path(event["attempt"]).parent / "cancel").touch()
            original(event)
        self.emit = cancel
        self.assertFalse(self.execute())
        self.assertTrue(self.rows["frame"]["restored"])
        self.assertFalse(self.rows["frame"]["passed"])
        self.assertFalse(self.f.lease.exists())

    def test_duplicate_trade_receipt_and_transient_pvp_change_fail_closed(self):
        self.prepare(run("duplicate","trade_cancel","alpha","beta"),
                     run("flicker","duel_strike","gamma","delta"))
        self.assertFalse(self.execute())
        self.assertFalse(self.rows["duplicate"]["passed"])
        self.assertFalse(self.rows["flicker"]["passed"])
        self.assertEqual(len((self.root/"flicker.jsonl").read_text().splitlines()),2)
        self.assertTrue(any(e["event"]=="reconcile_bound_action" for e in self.f.events))

    def test_operator_window_rejects_reused_proof_and_late_reads(self):
        from swg_test_studio.action_run import wait_for
        window = parity.Window(self.f.root,False,lambda:False,time.time()+30)
        window.claim_proof("7"*64)
        with self.assertRaises(ValueError):
            window.claim_proof("7"*64)
        with patch("swg_test_studio.action_run.time.monotonic", side_effect=[0,1,91]):
            with self.assertRaises(TimeoutError):
                wait_for(self.f.queue_path,90,lambda:None)

    def test_frame_cli_binds_approved_bytes_and_blocks_scope_changes(self):
        from contextlib import redirect_stdout
        import io
        from swg_test_studio import cli
        self.prepare(run("frame","render_panel","gamma"))
        path = self.f.root / "review.json"
        request = dict(surface="a"*64,window_only=True,width=64,height=64,region=[0,0,64,64],
                       image_sha256=graphical.digest(RGB), panel_sha256=graphical.digest(RGB),
                       encoding="rgb",max_same=0,min_changed=3,tolerance=[0,0,0],expect="same")
        write_json(path, request)
        approval = graphical.digest(path.read_bytes())
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(cli.main(["review-frame","--file",str(path),"--approved-sha256",approval]),0)
        self.assertNotIn(request["surface"], output.getvalue())
        for edit in (dict(surface="c"*64),dict(expect="changed"),dict(window_only=False)):
            write_json(path,dict(request,**edit),replace=True)
            with self.assertRaises(ValueError):
                graphical.offline(path,approval)

    def test_windows_scoped_bridge_uses_one_claim_and_known_rendered_delta(self):
        from types import SimpleNamespace
        self.prepare(run("escape","close_panel","gamma"))
        job = self.fixtures["escape"]
        row,opt = job["members"]["viewer"]["baseline"],job["options"]
        binding = dict(hwnd=12,pid=11,created_100ns=10,executable=r"C:\Fixture\SwgClient_r.exe",
                       width=64,height=64,desktop="TestDesktop")
        row["surface"] = graphical.surface_id(binding)
        overlay = RGB[::-1]
        opt.update(platform="win32",binding=binding,overlay_sha256=graphical.digest(overlay),
                   overlay_approved=True)
        folder = self.f.root / "bridge"
        folder.mkdir(mode=0o700)
        for raw in (RGB,overlay):
            (folder/(graphical.digest(raw)+".rgb")).write_bytes(raw)
        write_json(folder.parent/"owner.json",{"operation":"synthetic"})
        req = dict(nonce="1"*32,case="escape",operation="synthetic",options=opt,
                   baseline=row,expires=int(time.time())+20)
        path = folder/"surface-request.json"
        write_json(path,req)
        digest = graphical.digest(path.read_bytes())
        write_json(folder/"surface-armed.json",dict(nonce=req["nonce"],approved_sha256=digest))
        with patch.object(graphical,"sys",SimpleNamespace(platform="win32")), \
                patch.object(graphical.surface,"capture",side_effect=[overlay,RGB]), \
                patch.object(graphical.surface,"key") as key:
            self.assertTrue(graphical.serve(folder,digest)["passed"])
            with self.assertRaises(FileExistsError):
                graphical.serve(folder,digest)
            key.assert_called_once()
            write_json(path,dict(req,operation="swapped"),replace=True)
            with self.assertRaises(ValueError):
                graphical.serve(folder,digest)

    def test_last_remote_money_event_revokes_before_final_verify(self):
        from swg_test_studio.action_run import ActionTeam
        self.prepare(run("veto","trade_gift","alpha","beta"))
        arm = ActionTeam.arm
        def intervene(team, sender):
            token = arm(team,sender)
            root = team.window.root
            # The recipient is about to send its final verify. The parked
            # sender observes a disqualifying money message after arming.
            if len(list(root.glob("*.spent"))) == 6:
                (root/"money").touch()
                end = time.monotonic()+2
                while time.monotonic()<end and not (root/(token+".revoked")).exists():
                    time.sleep(.005)
            return token
        with patch.object(ActionTeam,"arm",intervene):
            self.assertFalse(self.execute())
        self.assertEqual(len(list(self.root.glob("*.revoked"))),1)
        self.assertEqual(len((self.root/"veto.jsonl").read_text().splitlines()),6)
        self.assertTrue(any(e["event"]=="reconcile_bound_action" for e in self.f.events))

    def test_trade_wrong_final_balance_retains_lease(self):
        self.prepare(run("gift","trade_gift","alpha","beta"))
        original = self.emit
        def intervene(event):
            if event["event"] == "verify_action_and_restoration":
                folder = Path(event["attempt"])
                r = final_receipt(folder)
                r["credits"]["second"] += 1
                write_json(folder/"action-receipt.json",r)
                return
            original(event)
        self.emit = intervene
        self.assertFalse(self.execute())
        self.assertTrue(self.rows["gift"]["cleanup_failed"])
        self.assertTrue(self.f.lease.exists())

    def check_nearby_change(self, name, expected):
        self.prepare(run(name,"equip_return","alpha"))
        original = self.emit
        def notify(event):
            if event.get("stage") == "ready":
                parent = Path(event["attempt"]).parent
                (parent/"witness").touch()
                end = time.monotonic()+2
                while time.monotonic()<end and not (parent/"witness_seen").exists():
                    time.sleep(.01)
                self.assertTrue((parent/"witness_seen").exists())
            original(event)
        self.emit = notify
        self.assertEqual(self.execute(),expected)
        self.assertEqual((self.root/(name+".jsonl")).exists(),expected)

    def test_unrelated_wearer_change_does_not_retire_bound_hand_observation(self):
        self.check_nearby_change("nearby",True)

    def test_attachment_change_to_bound_wearer_retires_hand_before_send(self):
        self.check_nearby_change("nearby_interference",False)
