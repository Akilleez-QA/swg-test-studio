"""Offline integration with the local CLI and real SQLite transactions."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from swg_test_studio.pull_board import fingerprint, initialize, pinned, snapshot
from swg_test_studio.pull_rehearsal import Sandbox, setup

ROOT = Path(__file__).resolve().parents[1]


def command(sim, who, *args, ok=True):
    proc = subprocess.run([sys.executable, ROOT/"swg-tests.py", "pull", "--board", sim.root, "--actor", who,
                           "--key-file", sim.keys/who, *args], text=True, capture_output=True, timeout=15)
    if ok != (proc.returncode == 0):
        raise AssertionError((args, proc.stdout, proc.stderr))
    return json.loads(proc.stdout)


class PullTest(unittest.TestCase):
    def make(self, **kwargs):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.sim = Sandbox(tmp.name, **kwargs)
        return self.sim

    def test_four_cli_workers_one_original_server_three_preflights(self):
        s = self.make(online=False)
        s.request("Controller-shared-realm", kind="startup", world=True)
        for key in ("W3-738-bandolier", "W4-1017-radar-pair", "W5-1185-outpost"):
            s.request(key, kind="preflight")
        with self.assertRaisesRegex(ValueError, "accepted generation"):
            s.request("W5-too-early")
        order = {"W2":"Controller-shared-realm", "W3":"W5-1185-outpost",
                 "W7":"W3-738-bandolier", "W8":"W4-1017-radar-pair"}
        assignments = s.keys/"wave"
        assignments.write_text(json.dumps({w:dict(id=k,version=2) for w,k in order.items()}))
        offers = command(s, "W1", "assign", "--file", assignments)
        command(s,"W1","assign","--file",assignments,ok=False)
        for bad in ("W1","W3"):
            command(s, bad, "claim", "--id", order["W2"], "--attempt", offers["W2"]["attempt"],ok=False)
        self.assertEqual(command(s,"W1","idle")["idle"], [])
        def claim(actor):
            job = command(s, actor, "claim","--id",order[actor],"--attempt",offers[actor]["attempt"])
            if "id" not in job:
                return job
            return command(s, actor, "start", "--id", job["id"], "--attempt", job["attempt"])
        with ThreadPoolExecutor(4) as workers:
            jobs = list(workers.map(claim, ("W2","W3","W7","W8")))
        self.assertEqual(4, len({j["id"] for j in jobs}))
        self.assertTrue(all(j["bindings"] == {} and j["tester"] != j["requester"] for j in jobs))
        j = next(j for j in jobs if j["world"])
        who = j["tester"]
        params = ["--id", j["id"], "--attempt", j["attempt"]]
        doc = s.proof(j, "before")
        def file(key, data):
            path = s.keys/key
            path.write_text(json.dumps(data))
            return path
        check = file("ref", doc)
        response = command(s, who, "inspect-service", *params, "--file", check)
        self.assertEqual("start-existing-once", response["action"])
        command(s, who, "inspect-service", *params, "--file", check, ok=False)
        report = s.report(j)
        report["evidence"] = s.proof(j, "after")
        done = command(s, who, "finish", *params, "--file", file("report", report))
        self.assertFalse(s.call("W1", "status")["healthy"])
        command(s, "W1", "collect", "--id", j["id"], "--expect", done["report_sha256"],
                "--reason", "synthetic verification")
        self.assertTrue(s.call("W1","status")["healthy"])
        for x in jobs:
            if x != j:
                s.finish(x)
        self.assertFalse(s.call("W1","status")["holds"])

    def test_no_wrong_instance_endpoint_build_start_count_health_or_generation(self):
        s = self.make(online=False)
        s.request("Controller-shared-realm", kind="startup", world=True)
        j = s.take("W2")
        gen = fingerprint(["c"*64, "2026-01-01T00:00:00Z"])
        self.assertEqual("adopt", s.inspect(j, state="healthy",generation=gen)["action"])
        report = s.report(j)
        for i, bad in enumerate((dict(instance="f"*64), dict(endpoint="localhost"), dict(build="e"*64),
                                 dict(starts=1),dict(login_healthy=False),dict(generation="e"*64),
                                 dict(scenes=["endor"]))):
            report["evidence"] = s.proof(j, "after"+str(i), **dict({"starts":0}, **bad))
            with self.assertRaises(ValueError):
                s.call("W2","finish", j["id"], attempt=j["attempt"], data=report)
        self.assertFalse(s.call("W1","status")["healthy"])

    def test_abandoned_legacy_and_stale_claim_stay_fenced(self):
        s = self.make(legacy=True)
        key = "W5-1185-outpost"
        nonce = s.call("W1","status")["holds"][key]["nonce"]
        with self.assertRaises(ValueError):
            s.call("W1","configure", data=setup())
        proof = s.file("evidence/legacy.json", dict(id=key, nonce=nonce, tester="W2", released=True,
                                                     observations="unloaded"))
        s.call("W2","hold-proof",key,attempt=nonce,data=proof)
        s.call("W1","unhold",key,attempt=nonce,expected=proof["sha256"])
        s.call("W1","configure", data=setup())
        s.call("W1","resume", data=s.clear)
        s.request("W5-other", kind="offline")
        j = s.take("W2")
        with patch("time.time", return_value=j["deadline"]+1):
            with self.assertRaises(ValueError):
                s.call("W2","heartbeat",j["id"],attempt=j["attempt"])
        self.assertEqual("quarantined",s.call("W1","show",j["id"])["status"])
        with self.assertRaises(ValueError):
            s.call("W1","recover",j["id"],attempt=j["attempt"], expected="4",reason="no")
        recovery=s.report(j,outcome="aborted",tester="W3")
        rec=s.call("W3","reconcile",j["id"],attempt=j["attempt"],data=recovery)
        s.call("W1","recover",j["id"],attempt=j["attempt"],expected=str(rec["version"]),reason="reviewed")

    def test_resources_and_pair_policy(self):
        s=self.make()
        roles={"owner":["alpha"], "peer":["beta"]}
        with self.assertRaisesRegex(ValueError,"two-player"):
            s.request("W5-insufficient",roles=roles)
        s.request("W5-trade",roles=roles, interaction="Mutual exchange",necessity="Each party must confirm")
        a=s.take("W2")
        self.assertEqual({"owner":"alpha","peer":"beta"},a["bindings"])
        s.request("W5-blocked",roles={"owner":["beta"]})
        s.request("W5-other",roles={"owner":["gamma"]})
        self.assertIn("held",s.call("W1","why")["W3"]["W5-blocked"])
        b=s.take("W3")
        self.assertEqual(b["id"],"W5-other")
        s.finish(a)
        self.assertEqual(s.take("W7")["id"],"W5-blocked")
        self.assertEqual(s.call("W1","show",b["id"])["status"],"running")


    def test_competing_assignments_missed_message_and_late_accept(self):
        s=self.make(online=False)
        s.request("W5-test",kind="preflight")
        def compete(who):
            try:
                return (who,s.call("W1","assign",data={who:dict(id="W5-test",version=2)})[who])
            except ValueError:
                return None
        with ThreadPoolExecutor(2) as workers:
            won=list(filter(None,workers.map(compete,("W2","W3"))))
        self.assertEqual(len(won),1)
        who,j=won[0]
        self.assertEqual(s.call("W1","idle")["occupied"][who]["attempt"],j["attempt"])
        s.call("W1","withdraw",j["id"],attempt=j["attempt"],reason="no delivery")
        new=s.assign(who,j["id"])
        with self.assertRaises(ValueError):
            s.call(who,"claim",j["id"],attempt=j["attempt"])
        s.call(who,"claim",j["id"],attempt=new["attempt"])
        with self.assertRaises(ValueError):
            s.call("W1","withdraw",j["id"],attempt=new["attempt"],reason="already accepted")
