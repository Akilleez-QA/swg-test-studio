"""Ten fake players, one coordinator. No server, game assets or real accounts."""
from contextlib import redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import threading
import unittest
from unittest.mock import patch

import test_actions as sim
from swg_test_studio import actions, cli, gameplay, parity
from swg_test_studio.store import read_json, write_json


class SlotPool(unittest.TestCase):
    def setUp(self):
        self.node = shutil.which("node")
        if not self.node or int(subprocess.check_output([self.node,"-p","process.versions.node.split('.')[0]"])) < 24:
            self.skipTest("Synthetic Node modules need Node 24+")
        self.t = sim.TestActions()
        self.t.setUp()
        self.addCleanup(self.t.doCleanups)
        self.f = self.t.f
        for i, slot in enumerate(parity.POOL[4:],5):
            write_json(self.f.root/(slot+".json"),dict(username="fake"+str(i), characterId=str(i),scene="tatooine"))
        self.proofs = {}
        self.number = 0

    def plan(self, doc):
        f = self.f
        self.number += 1
        write_json(f.queue_path,doc,replace=True)
        f.queue = parity.prepare_node(f.queue_path)
        f.plan = parity.preview(f.queue)
        f.permit = f.root / ("ticket"+str(self.number)+".json")

    def run_queue(self, emit):
        f = self.f
        with patch.object(parity, "runtime", return_value=self.node), patch.object(parity,"RELEASE_SECONDS",4):
            report = parity.run_node(f.queue, f.permit, f.root/"work", emit)
        root = Path(report["evidence"])
        return root, report

    def admit(self, *names, passed=True):
        self.plan(parity.admission(names))
        self.f.issue()
        root, report = self.run_queue(self.t.emit)
        self.assertEqual(report["passed"],passed,report)
        self.assertTrue(report["lease_released"])
        if passed:
            self.assertEqual(report["admitted"],list(names))
            self.proofs.update(dict.fromkeys(names,root.name))
        return root

    def prepare(self, clients, jobs):
        self.plan(dict(actions.template(), clients=clients, runs=jobs))
        f = self.f
        self.t.fixtures = gameplay.fixture_template(f.queue)
        for job in f.queue.jobs:
            sim.approved(job,self.t.fixtures[job["id"]])
        data = f.root/"fixtures.json"
        write_json(data,self.t.fixtures,replace=True)
        f.issue(fixtures_sha256=hashlib.sha256(data.read_bytes()).hexdigest(),
                authorized_actions={k:v["suite"] for k,v in self.t.fixtures.items()},
                admissions={k:v for k,v in self.proofs.items() if k in f.queue.clients})

    def test_ten_clients_one_pair_and_eight_singles_backfill_before_pair_finishes(self):
        self.admit("alpha","beta")
        for slot in parity.POOL[2:]:
            self.admit(slot)
        jobs = [sim.run("pair","trade_cancel","alpha","beta")]
        jobs += [sim.run(slot,"equip_return",slot) for slot in parity.POOL[2:]]
        jobs.append(sim.run("again","equip_return","kappa",depends_on=["kappa"]))
        self.prepare(10,jobs)
        all_ready = threading.Barrier(9,timeout=8)
        successor_ready = threading.Event()

        def operator(event):
            if event["event"]=="verify_action_stage" and event["stage"]=="ready":
                if event["job"]=="again":
                    successor_ready.set()
                else:
                    all_ready.wait()
                    if event["job"]=="pair":
                        self.assertTrue(successor_ready.wait(8))
            self.t.emit(event)
        root, report = self.run_queue(operator)
        rows = {r["id"]:r for r in read_json(root/"batch-result.json")["runs"]}
        self.assertTrue(report["passed"],rows)
        self.assertTrue(report["lease_released"])
        self.assertEqual(len(list(root.glob("*/released.json"))),11)
        self.assertEqual({s for r in rows.values() for s in r["clients"].values()},set(parity.POOL))
        first = [r for k,r in rows.items() if k!="again"]
        self.assertLess(max(r["start_ns"] for r in first),min(r["end_ns"] for r in first))
        released = rows["kappa"]["members"]["wearer"]["released"]["monotonic_ns"]
        assigned = rows["again"]["members"]["wearer"]["assigned"]["monotonic_ns"]
        self.assertLess(released,assigned)
        self.assertLess(assigned,rows["pair"]["end_ns"])

    def test_pair_requires_current_reciprocal_admission_and_does_not_block_unrelated_work(self):
        self.admit("alpha","beta")
        self.admit("kappa")
        self.admit("beta")
        self.prepare(["alpha","beta","kappa"],[sim.run("trade","trade_cancel","alpha","beta"),
                                                sim.run("wear","equip_return","kappa")])
        root, report = self.run_queue(self.t.emit)
        self.assertFalse(report["passed"])
        first,second = read_json(root/"batch-result.json")["runs"]
        self.assertTrue(first["skipped"])
        self.assertTrue(second["passed"])
        self.assertFalse((root/"trade").exists())

    def test_unknown_partner_cannot_authorize_pair_or_reuse_old_admission(self):
        self.admit("alpha")
        self.admit("alpha","kappa",passed=False)
        self.assertNotIn("operation",read_json(parity.admission_file(self.f.root,"alpha")))
        self.prepare(["alpha"],[sim.run("wear","equip_return","alpha")])
        with self.assertRaisesRegex(ValueError,"No current slot"):
            parity.preflight(self.f.queue,self.f.permit)

    def test_named_single_requires_only_the_one_profile(self):
        (self.f.root/"alpha.json").unlink()
        self.admit("kappa")
        self.prepare(["kappa"],[sim.run("wear","equip_return","kappa")])
        self.assertTrue(self.run_queue(self.t.emit)[1]["passed"])

    def test_changed_profile_at_release_never_creates_admission(self):
        self.plan(parity.admission(["eta"]))
        self.f.issue()

        def operator(event):
            if event["event"] == "verify_save_and_unload":
                write_json(self.f.root/"eta.json",dict(username="different",characterId="7",scene="tatooine"),
                           replace=True)
            self.t.emit(event)
        _, report = self.run_queue(operator)
        self.assertFalse(report["passed"])
        self.assertTrue(report["lease_released"])
        self.assertNotIn("operation", read_json(parity.admission_file(self.f.root,"eta")))

    def test_missing_approval_skips_only_affected_roles(self):
        self.admit("iota")
        self.prepare(["iota","eta"],[sim.run("absent","equip_return","eta"),
                                    sim.run("ready","equip_return","iota")])
        root, report = self.run_queue(self.t.emit)
        self.assertFalse(report["passed"])
        rows = read_json(root/"batch-result.json")["runs"]
        self.assertTrue(rows[0]["skipped"])
        self.assertTrue(rows[1]["passed"])
        self.assertFalse((root/"absent").exists())

    def test_public_templates_never_duplicate_pairs_or_start_an_expanded_barrier(self):
        def template(*args):
            with redirect_stdout(io.StringIO()) as output:
                self.assertEqual(cli.main(list(args)), 0)
            return json.loads(output.getvalue())
        self.assertEqual(template("node-template"), parity.admission(["alpha"]))
        self.assertEqual(template("node-template","--slot","iota","--visibility","--slot","kappa"),
                         parity.admission(["iota","kappa"]))
        for kind in ("actions-template","gameplay-template"):
            for count in (1,2,3,4,7,10):
                doc = template(kind, "--clients", str(count))
                self.plan(doc)
                self.assertEqual(len(self.f.queue.clients),count)
                names = [j["suite"] for j in doc["runs"]]
                self.assertEqual(len(set(names)),len(names))
                self.assertTrue(all(len(j["suite"]["roles"]) <= min(2,count) for j in self.f.queue.jobs))

    def test_pool_limits_and_no_expanded_live_barrier(self):
        for clients in (0,11,True,[],["alpha","alpha"],["alien"],None):
            with self.assertRaises(ValueError):
                self.plan(dict(actions.template(),clients=clients))
        with self.assertRaises(ValueError):
            self.plan(dict(parity.template(),clients=10))
        with self.assertRaises(ValueError):
            parity.admission(["alpha","beta","gamma"])
