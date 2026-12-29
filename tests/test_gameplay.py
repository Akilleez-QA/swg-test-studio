"""Simulated private profiles, decoded game events and offline worker processes."""
import hashlib
import json
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

import test_parity as simulated
from swg_test_studio import gameplay, parity
from swg_test_studio.store import read_json, write_json


def two_pair_fixture():
    # Legacy four-player concurrency regression, isolated synthetic modules only.
    example = gameplay.template()
    example["runs"].insert(1,
        {"id": "second_pair", "suite": "peer_menu", "bindings": {"first": "gamma", "second": "delta"}})
    return example


def gameplay_modules():
    modules = dict(simulated.MODULES)
    modules["lib/entities.js"] = """
export class EntityIndex {
  constructor(resolve) { this.resolve = resolve; this.items = new Map() }
  get(id) { return this.items.get(id) }
  clear() { this.items.clear() }
  children(id) { return [...this.items.values()].filter(e => e.parent === id) }
  apply(e) {
    this.items.set(e.id, {...e, life:this.items.size+1, ready:true, template:this.resolve(e.template)})
  }
}
"""
    modules["lib/world.js"] = """
import {existsSync} from 'node:fs'
const wire = {
  parseWorld: packet => packet,
  menuRequest: (actor, id, sequence) => ({type:'menu', id, sequence}),
  attributeRequest: (actor, id, sequence) => ({type:'attributes', id})
}
""" + modules["lib/world.js"].replace("  #actor\n  #phase = 'ready'\n  #peer", """
  #sequence = 0
  #scene = {}
  #peer = {send: request => {
    const entries = [{item:1,parent:0,type:7,flags:1,label:'private label'}]
    if (['902','904'].includes(request.id)) entries.push({item:2,parent:0,type:157,flags:3,label:'hidden'})
    const rows = [['volume','1']]
    if (request.id !== '903') rows.push(['no_trade',''],['no_trade_removable',''])
    setTimeout(() => this.receive({...request, entries, rows}), 25)
  }}
  #phaseChange() {}
  #phase = 'ready'
  #actor""").replace("    this.emit({type:'chat'", """
    this.#phaseChange('ready', this.#scene);
    for (let i=1; i<=4; ++i) {
      const x = this.user.startsWith('far') && i === 2 ? 25 : i
      this.receive({type:'object', id:String(i), parent:'0', present:true,
        position:[x,0,0], template:'object/creature/player/shared_human_male.iff'})
    }
    this.receive({type:'object', id:'888', present:true, parent:this.#actor.id,
      template:'object/tangible/inventory/shared_character_inventory.iff'})
    const ids = this.#actor.id === '3' ? ['903','904'] : ['901','902']
    for (const id of ids) this.receive({type:'object', id, present:true, parent:'888', template:77})
    if (this.#actor.id === '2' && !this.user.startsWith('stale')) {
      const clock = this.peer.clock.bind(this.peer)
      this.peer.clock = (...args) => {
        if (existsSync('../../observe_reuse/pending.json')) {
          this.receive({type:'object', id:'1', present:false})
          this.receive({type:'object', id:'1', parent:'0', present:true, position:[1,0,0]})
          this.peer.clock = clock
        }
        clock(...args)
      }
    }
    this.emit({type:'chat'""")
    return modules


class GameplayTests(unittest.TestCase):
    def setUp(self):
        f = self.f = simulated.ParityTests()
        self.addCleanup(f.doCleanups)
        with patch.object(simulated, "MODULES", gameplay_modules()):
            f.setUp()
        self.players = {slot: str(i+1) for i, slot in enumerate(parity.SLOTS)}
        self.queue(two_pair_fixture())
        self.controls = gameplay.fixture_template(f.queue)
        for fixture in self.controls.values():
            fixture.update(approved=True, scene="tatooine", server_sha256="a"*64, evidence_sha256="b"*64)
            for i, (role, member) in enumerate(fixture["members"].items()):
                slot = member["slot"] or parity.SLOTS[i]
                identity = self.players[slot]
                member.update(slot=slot, characterId=identity)
                for name, item in member.get("controls", {}).items():
                    if not item["key"]:
                        continue
                    item.update(itemId="902" if name == "saved" else "901", templates={"77":item["template"]})
                    if "empty" in item:
                        item["empty"] = True
                    item["checks"].append({"key":"volume", "value":"1"})

    def queue(self, data):
        f = self.f
        write_json(f.queue_path, data, replace=True)
        f.queue = parity.prepare_node(f.queue_path)
        f.plan = parity.preview(f.queue)

    def approve(self, keys):
        f = self.f
        path = f.root / "fixtures.json"
        write_json(path, {k:self.controls[k] for k in keys}, replace=True)
        f.permit = f.root / "game.json"
        proof = f.root / "validated.json"
        operation = read_json(proof)["operation"] if proof.exists() else "0"*32
        f.issue(fixtures_sha256=hashlib.sha256(path.read_bytes()).hexdigest(), visibility_operation=operation)

    def validate(self):
        self.queue(parity.template(visibility=True))
        self.f.issue()
        self.f.execute()
        self.assertTrue(self.f.result["passed"], self.f.rows)
        self.f.events.clear()

    def test_four_visibility_then_two_simultaneous_reciprocal_pairs(self):
        f = self.f
        self.validate()
        self.assertEqual(f.result["visible_pairs"], [["alpha","beta"],["gamma","delta"]])
        self.queue(two_pair_fixture())
        self.approve(["first_pair","second_pair"])
        f.execute()
        a, b, *blocked = f.rows
        self.assertTrue(a["passed"] and b["passed"], f.rows)
        self.assertLess(max(a["start_ns"], b["start_ns"]), min(a["end_ns"], b["end_ns"]))
        self.assertEqual(f.result["pair_overlap_ns"],
                         min(a["end_ns"], b["end_ns"]) - max(a["start_ns"], b["start_ns"]))
        self.assertTrue(all(r["skipped"] for r in blocked))
        self.assertFalse(f.result["passed"])  # partial coverage must stay visible
        self.assertTrue(f.result["lease_released"])
        self.assertEqual(len(list(f.evidence.glob("*/released.json"))), 4)
        self.assertEqual({r["interaction"]["menu"] for row in (a,b) for r in row["members"].values()},
                         {"enabled"})
        self.assertNotIn("private label", json.dumps(f.events))

    def test_unseen_partner_blocks_both_roles_but_other_pair_runs(self):
        self.f.profiles("far")
        self.validate()
        self.assertEqual(self.f.result["visible_pairs"], [["gamma","delta"]])
        self.queue(two_pair_fixture())
        self.approve(["first_pair","second_pair"])
        self.f.execute()
        self.assertTrue(self.f.rows[0]["skipped"])
        self.assertTrue(self.f.rows[1]["passed"])
        self.assertEqual(len(list(self.f.evidence.glob("*/released.json"))), 2)

    def test_stale_target_does_not_prove_replacement_visibility(self):
        self.f.profiles("stale")
        self.validate()
        self.assertEqual(self.f.result["visible_pairs"], [["gamma", "delta"]])

    def test_observation_permit_cannot_enable_gameplay_or_swap_targets(self):
        f = self.f
        f.issue()
        with self.assertRaises(ValueError):
            parity.operator(f.queue, f.permit)
        self.approve(["bandolier"])
        write_json(f.root / "fixtures.json", {}, replace=True)
        with self.assertRaisesRegex(ValueError, "digest differs"):
            parity.roster(f.queue, f.permit, read_json(f.permit), parity.profile_set(f.root))

    def test_build_scene_actor_and_duplicate_item_gates(self):
        for change in ({"scene":"endor"}, {"server_sha256":"0"*64}, {"source":"other"}):
            old = self.controls["bandolier"]
            self.controls["bandolier"] = dict(old, **change)
            self.assert_blocked()
            self.controls["bandolier"] = old
        member = self.controls["bandolier"]["members"]["partner"]
        member["characterId"] = "3"
        self.assert_blocked()
        member.update(characterId="2")
        saved = self.controls["bandolier"]["members"]["owner"]["controls"]["saved"]
        for field, value in (("itemId", "901"), ("empty", False), ("key", "wrong_item"),
                             ("template", "object/tangible/shared_other.iff")):
            old = saved[field]
            saved[field] = value
            self.assert_blocked()
            saved[field] = old

    def assert_blocked(self):
        f = self.f
        self.approve(["bandolier"])
        permit = dict(read_json(f.permit), visible_pairs=[["alpha","beta"]])
        queue, tasks = parity.roster(f.queue, f.permit, permit, parity.profile_set(f.root))
        self.assertFalse(tasks)
        self.assertTrue(all(j["blocked"] for j in queue.jobs))

    def test_assertion_failure_drains_pair_then_reuses_verified_slot(self):
        self.validate()
        f = self.f
        data = two_pair_fixture()
        data["runs"] = [{"id":"bandolier","suite":"bandolier_pair"},
                        {"id":"dependent","suite":"bandolier_saved","depends_on":["bandolier"]},
                        {"id":"recheck","suite":"bandolier_saved"}]
        self.queue(data)
        for key in ("dependent","recheck"):
            self.controls[key] = dict(self.controls["bandolier"], suite="bandolier_saved",
                                      members={"saved":dict(slot="alpha", characterId="1",
                                          controls={"saved":self.controls["bandolier"]["members"]["owner"]
                                                    ["controls"]["saved"]})})
        self.approve(self.controls.keys() & {"bandolier","dependent","recheck"})
        f.execute()
        pair, dependent, later = f.rows
        self.assertEqual(pair["members"]["owner"]["interaction"]["controls"]["fresh"]["examine"], "mismatch")
        self.assertTrue(pair["members"]["owner"]["interaction"]["controls"]["saved"]["passed"])
        self.assertTrue(pair["members"]["partner"]["passed"])
        self.assertEqual(pair["members"]["partner"]["interaction"]["menu"], "unavailable")
        self.assertFalse(pair["cleanup_failed"])
        self.assertTrue(dependent["skipped"])
        self.assertTrue(later["passed"], later)
        self.assertEqual(later["clients"], {"saved":"alpha"})
        self.assertLess(max(r["released"]["monotonic_ns"] for r in pair["members"].values()),
                        later["members"]["saved"]["assigned"]["monotonic_ns"])
        self.assertNotIn("no_trade", json.dumps(f.events))
        self.assertNotIn("shared_test", json.dumps(f.events))

    def test_failed_revalidation_revokes_previous_visibility(self):
        self.validate()
        f = self.f
        f.permit = f.root / "repeat.json"
        f.issue()
        f.execute(cancel=True)
        self.assertFalse(f.result["passed"])
        self.assertNotIn("binding", read_json(f.root / "validated.json"))

    def test_stale_or_expired_visibility_rejected(self):
        self.validate()
        f = self.f
        self.queue(two_pair_fixture())
        self.approve(["first_pair"])
        path = f.root / "validated.json"
        receipt = read_json(path)
        for changed in ({"operation":"f"*32}, {"mode":"validate"}, {"expires":1}):
            write_json(path, dict(receipt, **changed), replace=True)
            with self.assertRaisesRegex(ValueError, "visibility operation"):
                parity.operator(f.queue, f.permit)

    def test_broken_control_pipe_revokes_only_that_team_before_sibling_send(self):
        window = Mock(pairs=None)
        broken = parity.Team({"first":{}, "second":{}}, window)
        other = parity.Team({"first":{}, "second":{}}, window)
        first, second, third = Mock(), Mock(), Mock()
        first.send.side_effect = BrokenPipeError()
        with self.assertRaises(BrokenPipeError):
            broken.issue(first)
        # The other thread can resume even before run_peer aborts the barrier.
        with self.assertRaises(parity.BrokenBarrierError):
            broken.issue(second)
        broken.abort()
        with self.assertRaises(parity.BrokenBarrierError):
            broken.issue(second)
        second.send.assert_not_called()
        other.issue(third)
        third.send.assert_called_once_with("interact")

    def test_banner_needs_explicit_unplaced_city_binding(self):
        f = self.f
        fixture = self.controls["city_banner"]
        item = fixture["members"]["mayor"]["controls"]["mayor"]
        key = "item_pgc_jedi_banner"
        item.update(key=key, template=gameplay.ITEMS[gameplay.BANNER][key], itemId="903",
                    checks=[{"key":"volume", "value":"1"}], city_id=0, unplaced=True, buildable=True)
        for update in ({}, {"city_id":1}, {"city_id":False}, {"unplaced":False}, {"buildable":None}):
            orig = item.copy()
            item.update(update)
            self.approve(["city_banner"])
            _, tasks = parity.roster(f.queue, f.permit, read_json(f.permit), parity.profile_set(f.root))
            self.assertEqual("city_banner" in tasks, not update)
            item.update(orig)

    def test_disjoint_owner_control_comparisons_keep_separate_outcomes(self):
        self.validate()
        f = self.f
        data = two_pair_fixture()
        data["runs"] = data["runs"][2:4]
        self.queue(data)
        deed = self.controls["ship_deed"]["members"]
        deed["owner"].update(slot="gamma", characterId="3")
        deed["partner"].update(slot="delta", characterId="4")
        for role, item in deed["owner"]["controls"].items():
            item.update(itemId="903" if role == "fresh" else "904")
        self.approve(["bandolier", "ship_deed"])
        f.execute()
        bandolier, deed = f.rows
        self.assertFalse(bandolier["passed"])
        self.assertTrue(deed["passed"])
        self.assertEqual(set(bandolier["clients"].values()) | set(deed["clients"].values()), set(parity.SLOTS))
        self.assertTrue(set(bandolier["resources"]).isdisjoint(deed["resources"]))
        self.assertTrue(f.result["lease_released"])
        self.assertNotIn("yt2400", json.dumps(f.events))

    def test_missing_one_release_quarantines_pair_and_prevents_backfill(self):
        self.validate()
        f = self.f
        data = two_pair_fixture()
        first = data["runs"][0]
        data["runs"] = [first, dict(first, id="next_pair")]
        self.queue(data)
        self.controls["next_pair"] = self.controls["first_pair"]
        self.approve(["first_pair", "next_pair"])
        close = parity.Peer.close
        def unresolved(peer):
            closed = close(peer)
            return closed and peer.slot != "beta"
        with patch.object(parity.Peer, "close", unresolved):
            f.execute()
        self.assertTrue(f.rows[0]["cleanup_failed"])
        self.assertTrue(f.rows[1]["skipped"])
        self.assertFalse(f.result["lease_released"])
        self.assertTrue(f.lease.is_dir())
        self.assertEqual(len(list(f.evidence.glob("*/pending.json"))), 1)
