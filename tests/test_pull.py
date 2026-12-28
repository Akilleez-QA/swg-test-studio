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

    def test_atomic_wave_conflict_and_independent_gui_protocol(self):
        s=self.make()
        s.request("W5-gui",kind="gui",surface="left",resources=["wineFiles"])
        s.request("W6-same",kind="gui",surface="same",roles={"owner":["beta"]})
        s.request("W6-independent",kind="protocol",roles={"owner":["beta"]})
        bad={"W2":dict(id="W5-gui",version=2),"W3":dict(id="W6-same",version=2)}
        with self.assertRaisesRegex(ValueError,"input:mac"):
            s.call("W1","assign",data=bad)
        self.assertEqual({},s.call("W1","idle")["occupied"])
        gui=s.take("W2")
        protocol=s.take("W3")
        self.assertEqual("W6-independent",protocol["id"])
        s.request("W6-world",world=True,roles={"owner":["delta"]})
        s.request("W5-lock",kind="offline",resources=["winefiles"])
        s.request("W5-free",kind="offline")
        why=s.call("W1","why")["W8"]
        self.assertIn("input:mac",why["W6-same"])
        self.assertIn("world",why["W6-world"])
        self.assertIn("resource:winefiles",why["W5-lock"])
        self.assertEqual("W5-free",s.take("W8")["id"])
        s.finish(gui)
        s.finish(protocol)
        self.assertEqual("W6-same",s.take("W7")["id"])

    def test_requester_receipt_and_signed_advancement_sequential_roles(self):
        s=self.make()
        key="W5-1185-outpost"
        s.request(key,kind="preflight")
        j=s.take("W3")
        done=s.finish(j)
        receipt=s.call("W1","collect",key,expected=done["report_sha256"],reason="Reviewed prerequisite")
        self.assertEqual(receipt,s.call("W5","deliver",key))
        with self.assertRaises(ValueError):
            s.call("W6","ack",key,expected=receipt["receipt"])
        ack=s.call("W5","ack",key,expected=receipt["receipt"])
        amendments=dict(id=key,requester="W5",prior_attempt=j["attempt"],report_sha256=done["report_sha256"],
                        scope="Two distinct actors, sequential only",authority="Synthetic offline exercise")
        advance=dict(expected=str(ack["version"]),reason="Reviewed scope")
        with self.assertRaises(ValueError):
            s.call("W1","advance",key,**advance,data=s.file("approvals/mismatch.json",
                                                         dict(amendments,requester="W6")))
        updated=s.call("W1","advance",key,**advance,data=s.file("approvals/next.json",amendments))
        realm=s.call("W1","status")["realm"]
        plan=dict(j["plan"],kind="manual",roles={"owner":["beta"]},sequence=["beta","alpha"],
                  world=True,generation=realm["generation"],scenes=["tatooine"])
        s.call("W1","ready",key,expected=str(updated["version"]),data=plan)
        next_job=s.take("W7")
        self.assertEqual({"owner":"beta"},next_job["bindings"])
        self.assertTrue({"slot:alpha","slot:beta"}<=set(next_job["locks"]))
        token=next_job["attempt"]
        with self.assertRaises(ValueError):
            s.call("W7","switch",key,attempt=token,data=j["plan"]["procedure"])
        proof=dict(id=key,tester="W7",bindings=next_job["bindings"],attempt=token,step=0,
                   verified_logout=True,restored=True)
        ref=s.file("evidence/"+token+"/switch.json",proof)
        after=s.call("W7","switch",key,attempt=token,data=ref)
        self.assertEqual({"owner":"alpha"},after["bindings"])
        with self.assertRaises(ValueError):
            s.call("W7","refresh",key,attempt=token,data=next_job["checked"])
        s.call("W7","refresh",key,attempt=token,data=s.proof(after,"next",step=1))
        with self.assertRaises(ValueError):
            s.call("W7","switch",key,attempt=token,data=ref)
        self.assertEqual("submitted",s.finish(after)["status"])
        self.assertEqual(1,len(after["history"]))

    def test_protected_maintenance_generation_and_expired_health(self):
        s=self.make()
        old=s.call("W1","status")["realm"]
        target={key:old[key] for key in ("endpoint","realm","setup","build","scenes")}
        target.update(scenes=["tatooine","endor"],setup="f"*64)
        s.request("W5-live")
        first=s.take("W2")
        key="Controller-maintenance"
        s.request(key,kind="maintenance",world=True,designated="W7",generation=old["generation"],
                  approval=s.file("approvals/change.md","Approved synthetic change"),
                  rollback=s.file("procedures/rollback.md","Restore original baseline"),target=target)
        with self.assertRaisesRegex(ValueError,"world"):
            s.assign("W7",key)
        s.finish(first)
        with self.assertRaisesRegex(ValueError,"designated"):
            s.assign("W8",key)
        j=s.take("W7")
        s.request("W6-reads",kind="offline")
        read=s.take("W3")
        s.inspect(j,state="healthy",generation=old["generation"],drained=True,rollback_verified=True)
        report=s.report(j)
        stamp="2026-01-02T00:00:00Z"
        new=fingerprint([old["instance"],stamp])
        report["evidence"]=s.proof(j,"after",**target,started_utc=stamp,generation=new,
                                   verified_target=True,rollback_available=True)
        done=s.call("W7","finish",key,attempt=j["attempt"],data=report)
        self.assertFalse(s.call("W1","status")["healthy"])
        s.call("W1","collect",key,expected=done["report_sha256"],reason="Verified change")
        current=s.call("W1","status")["realm"]
        self.assertEqual(new,current["generation"])
        self.assertEqual(["tatooine","endor"],current["scenes"])
        s.finish(read)
        with self.assertRaisesRegex(ValueError,"generation"):
            s.request("W5-stale",setup="f"*64,generation=old["generation"])
        s.request("W5-next",setup="f"*64)
        with patch("time.time",return_value=current["observed"]+901):
            with self.assertRaisesRegex(ValueError,"expired"):
                s.assign("W2","W5-next")
            s.request("Controller-ready",kind="health",roles={},generation=new,setup="f"*64)
            health=s.take("W8")
            report=s.report(health)
            report["evidence"]=s.proof(health,"after",**target,started_utc=stamp,generation=new)
            done=s.call("W8","finish",health["id"],attempt=health["attempt"],data=report)
            s.call("W1","collect",health["id"],expected=done["report_sha256"],reason="Verified recent health")
            s.assign("W2","W5-next")

    def test_stale_documents_roles_and_duplicate_requests_fail_closed(self):
        s=self.make()
        s.request("W5-probe",kind="preflight")
        with self.assertRaises(FileExistsError):
            initialize(s.root,s.keys/"W1",snapshot(s.root)["manifest"])
        with self.assertRaisesRegex(ValueError,"duplicate"):
            s.request("W6-probe",kind="preflight")
        with self.assertRaises(ValueError):
            s.call("W2","assign",data={"W3":dict(id="W5-probe",version=2)})
        offer=s.assign("W2","W5-probe")
        s.file("inbox/W5-probe.md","changed")
        with self.assertRaisesRegex(ValueError,"Changed board"):
            s.call("W2","claim","W5-probe",attempt=offer["attempt"])
        with self.assertRaisesRegex(ValueError,"Duplicate legacy"):
            snapshot(s.root)

    def test_dirty_finish_requires_verified_worker_recovery(self):
        s=self.make()
        s.request("W5-case")
        a=s.take("W2")
        self.assertEqual("quarantined",s.finish(a,clean=False)["status"])
        s.request("W6-locked")
        s.request("W6-disjoint",roles={"owner":["delta"]})
        self.assertEqual("W6-disjoint",s.take("W7")["id"])
        clean=s.report(a,outcome="aborted")
        with self.assertRaises(ValueError):
            s.call("W1","reconcile",a["id"],attempt=a["attempt"],data=clean)
        verified=s.call("W2","reconcile",a["id"],attempt=a["attempt"],data=clean)
        with self.assertRaises(ValueError):
            s.assign("W8","W6-locked")
        s.call("W1","recover",a["id"],attempt=a["attempt"],expected=str(verified["version"]),
               reason="Verified precise resource recovery")
        s.assign("W8","W6-locked")
