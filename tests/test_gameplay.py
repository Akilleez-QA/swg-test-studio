"""Simulated private profiles, decoded game events and offline worker processes."""
import hashlib
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import test_parity as simulated
from swg_test_studio import gameplay, parity
from swg_test_studio.store import read_json, write_json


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
""" + modules["lib/world.js"].replace("  #actor", """
  #sequence = 0
  #scene = {}
  #peer = {send: request => {
    const entries = [{item:1,parent:0,type:7,flags:1,label:'private label'}]
    if (request.id === '902') entries.push({item:2,parent:0,type:157,flags:3,label:'hidden'})
    const rows = [['volume','1'],['no_trade',''],['no_trade_removable','']]
    setTimeout(() => this.receive({...request, entries, rows}), 25)
  }}
  #phaseChange() {}
  receive(packet) {
    const event = wire.parseWorld(packet, this.#actor);
  }
  #actor""").replace("    this.emit({type:'chat'", """
    this.#phaseChange('ready', this.#scene);
    for (let i=1; i<=4; ++i) {
      const x = this.user.startsWith('far') && i === 2 ? 25 : i
      this.receive({type:'object', id:String(i), parent:'0', present:true,
        position:[x,0,0], template:'object/creature/player/shared_human_male.iff'})
    }
    this.receive({type:'object', id:'888', present:true, parent:this.#actor.id,
      template:'object/tangible/inventory/shared_character_inventory.iff'})
    this.receive({type:'object', id:'90'+this.#actor.id, present:true, parent:'888', template:77})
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
        self.queue(gameplay.template())
        self.controls = gameplay.fixture_template(f.queue)
        for fixture in self.controls.values():
            fixture.update(approved=True, scene="tatooine", server_sha256="a"*64, evidence_sha256="b"*64)
            for i, (role, member) in enumerate(fixture["members"].items()):
                slot = member["slot"] or parity.SLOTS[i]
                identity = self.players[slot]
                member.update(slot=slot, characterId=identity)
                if "itemId" in member:
                    path = "object/tangible/wearables/shared_test.iff"
                    member.update(itemId="90"+identity, template=path, templates={"77":path})
                    member["checks"].append({"key":"volume", "value":"1"})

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
        f.issue(fixtures_sha256=hashlib.sha256(path.read_bytes()).hexdigest())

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
        self.queue(gameplay.template())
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
        self.queue(gameplay.template())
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
        self.approve(["swg_738"])
        write_json(f.root / "fixtures.json", {}, replace=True)
        with self.assertRaisesRegex(ValueError, "digest differs"):
            parity.roster(f.queue, f.permit, read_json(f.permit), parity.profile_set(f.root))

    def test_build_scene_actor_and_duplicate_item_gates(self):
        for change in ({"scene":"endor"}, {"server_sha256":"0"*64}, {"source":"other"}):
            old = self.controls["swg_738"]
            self.controls["swg_738"] = dict(old, **change)
            self.assert_blocked()
            self.controls["swg_738"] = old
        member = self.controls["swg_738"]["members"]["saved"]
        member["characterId"] = "3"
        self.assert_blocked()
        member.update(characterId="2", itemId="901")
        self.assert_blocked()

    def assert_blocked(self):
        f = self.f
        self.approve(["swg_738"])
        permit = dict(read_json(f.permit), visible_pairs=[["alpha","beta"]])
        queue, tasks = parity.roster(f.queue, f.permit, permit, parity.profile_set(f.root))
        self.assertFalse(tasks)
        self.assertTrue(all(j["blocked"] for j in queue.jobs))

    def test_assertion_failure_drains_pair_then_reuses_verified_slot(self):
        self.validate()
        f = self.f
        data = gameplay.template()
        data["runs"] = [{"id":"swg_738","suite":"bandolier_pair"},
                        {"id":"dependent","suite":"bandolier_saved","depends_on":["swg_738"]},
                        {"id":"recheck","suite":"bandolier_saved"}]
        self.queue(data)
        for key in ("dependent","recheck"):
            self.controls[key] = dict(self.controls["swg_738"], suite="bandolier_saved",
                                      members={"saved": self.controls["swg_738"]["members"]["saved"]})
        self.approve(self.controls.keys() & {"swg_738","dependent","recheck"})
        f.execute()
        pair, dependent, later = f.rows
        self.assertEqual(pair["members"]["fresh"]["interaction"]["examine"], "mismatch")
        self.assertTrue(pair["members"]["saved"]["passed"])
        self.assertFalse(pair["cleanup_failed"])
        self.assertTrue(dependent["skipped"])
        self.assertTrue(later["passed"], later)
        self.assertEqual(later["clients"], {"saved":"beta"})
        self.assertLess(max(r["released"]["monotonic_ns"] for r in pair["members"].values()),
                        later["members"]["saved"]["assigned"]["monotonic_ns"])
        self.assertNotIn("no_trade", json.dumps(f.events))
        self.assertNotIn("shared_test", json.dumps(f.events))
