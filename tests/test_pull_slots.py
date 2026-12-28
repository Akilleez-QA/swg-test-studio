"""Only temporary synthetic accounts, lifecycle evidence and Node peers."""
import json
import unittest

from test_pull import command
import test_pull_driver
from swg_test_studio import driver_claim
from swg_test_studio.pull_board import sha
from swg_test_studio.pull_rehearsal import setup, profile
from swg_test_studio.store import write_json


class Extend(unittest.TestCase):
    def setUp(self):
        t = self.t = test_pull_driver.WorkerDriverTests()
        self.addCleanup(t.doCleanups)
        t.setUp()
        s = self.s = t.s
        s.call("W1","pause",reason="Create synthetic initial single-pilot roster")
        conf=setup()
        conf["slots"]={"delta":conf["slots"]["delta"]}
        s.call("W1","configure",data=conf)
        s.call("W1","resume",data=s.clear)
        s.request("W4-pilot",kind="gui",surface="left",roles={"viewer":["delta"]},resources=["ship"])
        pilot=s.take("W7")
        self.hold=s.finish(pilot,clean=False,outcome="partial")
        self.assertEqual(self.hold["status"],"quarantined")
        self.source=s.file("approvals/disjoint.md","Synthetic separate slots only")
        s.call("W1","authorize",data=dict(actor="W8",fingerprint=sha((s.keys/"W8").read_bytes()),
               capabilities=["preflight","node","slot_proof","bind738"], slots=["alpha","beta","gamma"],
               surfaces=[],authorization=self.source))
        self.roster=command(s,"W1","roster")
        for slot in ["alpha","beta","gamma"]:
            write_json(s.keys/(slot+".json"),profile(slot))

    def prove(self,slot):
        receipt=command(self.s,"W8","slot-proof","--slot",slot,"--directory",self.s.keys)
        self.assertNotIn("synthetic",json.dumps(receipt))
        self.assertEqual(set(receipt),{"slot","profile","proof"})
        receipt.pop("slot")
        return dict(receipt,roles=["actor","fresh"])

    def extend(self,entries,who="W1",ok=True):
        payload={k:v for k,v in self.roster.items() if k!="registered"}
        f=self.s.keys/"change"
        f.write_text(json.dumps(dict(payload,source=self.source,disjoint=True,add=entries)))
        return command(self.s,who,"extend","--file",f,ok=ok)

    def test_one_held_pilot_health_renewal_and_two_independent_claims(self):
        s,t=self.s,self.t
        s.request("Controller-renew",kind="health",roles={})
        health=s.take("W2")
        jobs={"alpha":self.prove("alpha"),"beta":self.prove("beta")}
        self.extend(jobs,"W8",False)
        result=self.extend(jobs)
        self.assertEqual(result["epoch"],self.roster["epoch"])
        self.assertEqual(result["generation"],self.roster["generation"])
        self.extend(jobs,ok=False)
        report=s.report(health)
        report["evidence"]=s.proof(health,"same")
        submitted=s.call("W2","finish",health["id"],attempt=health["attempt"],data=report)
        s.call("W1","collect",health["id"],expected=submitted["report_sha256"],reason="Same service")
        slow=t.prepare("W3","W5-slow","beta")
        fast=t.prepare("W8","W6-fast","alpha")
        a,resume_beta=t.launch_paused_beta(slow)
        t.wait_for(slow,a,"ready")
        b=t.launch(fast)
        t.wait_for(fast,b,"ready")
        self.assertEqual(len(driver_claim.manifest(t.lease)["members"]),2)
        first=t.release(fast,b)
        self.assertIsNone(a.poll())
        resume_beta()
        second=t.release(slow,a)
        self.assertLess(second["ready"],first["loggedOut_and_exited"])
        self.assertEqual(self.hold,s.call("W1","show","W4-pilot"))
        for label,opts in (("world",dict(world=True)),("resource",dict(resources=["ship"])),
                           ("input",dict(surface="same")),("pilot",dict(roles={"actor":["delta"]}))):
            key="W5-check-"+label
            s.request(key,**dict({"roles":{"actor":["alpha"]}},**opts))
            self.assertNotEqual(s.call("W1","why")["W2"][key],"eligible")

    def test_original_and_duplicate_identity(self):
        s=self.s
        s.request("W3-738-bandolier",kind="preflight",requires=["bind738"],designated="W8")
        j=s.take("W8")
        proof=command(s,"W8","bind-738","--slot","alpha","--directory",s.keys,
                      "--id",j["id"],"--attempt",j["attempt"])
        s.finish(j)
        role=dict(roles=["actor"],proof="original738",profile=proof["profile"])
        self.extend({"beta":role},ok=False)
        self.extend({"alpha":dict(role,profile="a"*64)},ok=False)
        self.extend({"delta":role},ok=False)
        self.assertEqual(self.extend({"alpha":role})["registered"],["alpha","delta"])
        self.roster=command(s,"W1","roster")
        for field in ("username","characterId"):
            fake=dict(profile("gamma"),**{field:profile("beta")[field]})
            write_json(s.keys/"gamma.json",fake,replace=True)
            self.extend({"gamma":self.prove("gamma"),"beta":self.prove("beta")},ok=False)
        self.assertEqual(self.roster,command(s,"W1","roster"))
        self.assertEqual(self.hold,s.call("W1","show","W4-pilot"))
