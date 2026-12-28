"""Synthetic named assignments sharing one accepted temporary service."""
from test_pull import command
import json
from concurrent.futures import ThreadPoolExecutor
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from swg_test_studio.pull_rehearsal import Sandbox
from swg_test_studio.pull_board import fingerprint
from swg_test_studio import pull_window, pull_realm as service


class NamedWorker(unittest.TestCase):
    def start(self,who,key):
        s=self.s
        token=s.assign(who,key)["attempt"]
        s.call(who,"claim",key,attempt=token)
        return s.call(who,"start",key,attempt=token)


class StableRealm(NamedWorker):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        s=self.s=Sandbox(tmp.name)
        self.key=pull_window.CASE
        old=s.call("W1","status")["realm"]
        target=dict(service.baseline(old), scenes=["tatooine","endor"],setup="e"*64,build="9"*64)
        window=dict(target=target,registry="6"*64,approval=s.file("approvals/event.md","Outpost"),
                    rollback=s.file("procedures/revert.md","Original setup"))
        s.request(self.key,kind="gui",surface="left",sequence=["alpha","delta"],world=True,
                  resources=["outpost"],scenes=target["scenes"],designated="W2",window=window)
        self.owner=self.start("W2",self.key)
        self.begin("stage")
        self.accept("stage")
        realm=s.call("W1","status")["realm"]
        self.owner=s.call("W2","refresh",self.key,attempt=self.owner["attempt"],
                          data=s.proof(self.owner,"stable",**self.fresh))
        self.setup=realm["setup"]

    def before(self,phase):
        j=self.owner
        return self.s.proof(j,phase+"before",phase=phase,bindings=j["bindings"],switch_count=0,
                            generation=j["realm"]["generation"],drained=True,rollback_verified=True,
                            actors_ordinary=True,sessions_closed=True,**dict.fromkeys(service.CHECKS,True))

    def begin(self,phase,ref=None):
        self.decision=self.s.call("W2","begin-change",self.key,attempt=self.owner["attempt"],
                                  data=ref or self.before(phase))

    def accept(self,phase):
        s,j=self.s,self.owner
        stamp="2026-01-0"+("2" if phase=="stage" else "3")+"T00:00:00Z"
        self.fresh=dict(self.decision["target"],started_utc=stamp,generation=fingerprint([j["realm"]["instance"],stamp]))
        after=s.proof(j,"after"+phase,**self.fresh,action=phase,phase=phase,
                      previous=self.decision["previous"],local_only=True,guards_checked=True,
                      registry="6"*64,effective_read=True,callbacks_checked=True)
        s.call("W2","end-change",self.key,attempt=j["attempt"],data=after)
        self.assertFalse(s.call("W1","status")["healthy"])
        s.call("W1","review-change",self.key,attempt=j["attempt"],expected=after["sha256"],reason="Same realm")

    def test_stable_window_protects_only_its_resources(self):
        s=self.s
        for name,opts in [("same",dict(kind="gui",surface="same")),("event",dict(resources=["OUTPOST"])),
                          ("operator",dict(roles={"owner":["delta"]})),("change",dict(world=True))]:
            s.request("W6-"+name,**dict(dict(setup=self.setup,roles={"owner":["beta"]}),**opts))
            with self.assertRaises(ValueError):
                s.assign("W3","W6-"+name)
        s.request("W6-holiday-vendor",kind="protocol",setup=self.setup,roles={"actor":["beta"]},resources=["vendorMenu"])
        s.request("W6-ship-speed",kind="gui",surface="right",setup=self.setup,roles={"owner":["gamma"]},
                  resources=["shipSpeed","testShip"])
        with ThreadPoolExecutor(2) as pool:
            vendor,speed=pool.map(lambda args:self.start(*args),[("W3","W6-holiday-vendor"),("W7","W6-ship-speed")])
        for who,j in [("W3",vendor),("W7",speed)]:
            s.call(who,"refresh",j["id"],attempt=j["attempt"],data=s.proof(j,"refresh",**self.fresh))
        self.assertEqual(vendor["baseline"],service.baseline(self.owner["realm"]))
        self.assertEqual(s.call("W1","status")["change_blockers"][self.key],["W6-holiday-vendor","W6-ship-speed"])
        self.assertEqual(s.call("W1","show",self.key),self.owner)
        ref=self.before("reload")
        with self.assertRaisesRegex(ValueError,"W6-holiday-vendor"):
            self.begin("reload",ref)
        # A previous CLI has no Python peer check. Its commit must still fail.
        with patch.object(pull_window,"blockers",return_value=[]),self.assertRaises(sqlite3.IntegrityError):
            self.begin("reload",ref)
        s.finish(vendor,outcome="partial")
        with self.assertRaisesRegex(ValueError,"W6-ship-speed"):
            self.begin("reload",ref)
        s.finish(speed,outcome="partial")
        self.begin("reload",ref)
        s.request("W6-other",kind="protocol",setup=self.setup,roles={"actor":["beta"]})
        with self.assertRaises(ValueError):
            s.assign("W7","W6-other")
        self.accept("reload")
        with self.assertRaisesRegex(ValueError,"generation"):
            s.assign("W7","W6-other")
        s.request("W6-new",kind="protocol",setup=self.setup,roles={"actor":["beta"]})
        self.start("W7","W6-new")

    def test_same_assignment_resumes_before_the_operator_finishes(self):
        s,key=self.s,"W6-vendor"
        s.request(key,kind="protocol",roles={"actor":["beta"]},setup=self.setup)
        j=self.start("W3",key)
        token=j["attempt"]
        old=s.proof(j,"first",**self.fresh)
        s.call("W3","refresh",key,attempt=token,data=old)
        point=dict(last="Checked stock",next="Read price",generation=self.fresh["generation"],
                   disconnected=True,changes_pending=False)
        for who,data in [("W1",point),("W7",point),("W3",dict(point,changes_pending=True)),
                         ("W3",dict(point,disconnected=False))]:
            with self.assertRaises(ValueError):
                s.call(who,"checkpoint",key,attempt=token,data=data)
        path=s.root.parent/"step.json"
        path.write_text(json.dumps(point))
        saved=command(s,"W3","checkpoint","--id",key,"--attempt",token,"--file",path)
        self.assertEqual(saved["status"],"parked")
        self.assertEqual(s.call("W1","status")["parked"][key]["next"],point["next"])
        s.request("W6-conflict",roles={"actor":["beta"]},setup=self.setup)
        with self.assertRaises(ValueError):
            s.assign("W7","W6-conflict")
        with patch("swg_test_studio.pull.HELD", {"assigned","claimed","running"}), self.assertRaises(sqlite3.IntegrityError):
            s.assign("W7","W6-conflict")
        self.begin("reload")
        with self.assertRaises(ValueError):
            s.call("W3","refresh",key,attempt=token,data=old)
        s.request("W6-paper",kind="offline")
        read=self.start("W7","W6-paper")
        self.accept("reload")
        with self.assertRaises(ValueError):
            s.call("W3","refresh",key,attempt=token,data=old)
        self.assertEqual(s.call("W1","show",key)["status"],"parked")
        path.write_text(json.dumps(s.proof(j,"again",**self.fresh)))
        resumed=command(s,"W3","refresh","--id",key,"--attempt",token,"--file",path)
        for name in ("attempt","tester","bindings","locks","started"):
            self.assertEqual(resumed[name],j[name])
        self.assertEqual(resumed["checkpoints"][-1]["checked"],old)
        self.assertEqual(resumed["checkpoints"][-1]["next"],"Read price")
        self.assertEqual(resumed["realm"]["generation"],self.fresh["generation"])
        self.assertEqual(s.call("W1","show",self.key)["status"],"running")
        self.assertEqual(s.call("W1","status")["change_blockers"][self.key],[key])
        s.finish(resumed,outcome="partial")
        s.finish(read)

    def test_change_and_assignment_have_one_winner(self):
        s=self.s
        s.request("W6-holiday-vendor",kind="protocol",setup=self.setup,roles={"actor":["beta"]})
        before=self.before("reload")
        def race(fn):
            try:
                fn()
                return True
            except ValueError:
                return False
        with ThreadPoolExecutor(2) as pool:
            winners=list(pool.map(race,[lambda:self.begin("reload",before),lambda:s.assign("W7","W6-holiday-vendor")]))
        self.assertEqual(sum(winners),1)


class TheedWindow(NamedWorker):
    def test_only_the_named_pair_holds_the_two_actors_during_shared_play(self):
        from swg_test_studio import pull_rehearsal
        conf=pull_rehearsal.setup()
        for alias, original in (("legacy-a","alpha"),("legacy-b","delta")):
            conf["slots"][alias]=conf["slots"].pop(original)
        with tempfile.TemporaryDirectory() as tmp, patch.object(pull_rehearsal,"setup",return_value=conf):
            s=Sandbox(tmp)
            key=pull_window.THEED
            prior=dict(launch_guard="a"*64,options=conf["setup"])
            new=dict(launch_guard="c"*64,options="d"*64)
            scenes=["naboo","tatooine"]
            pins=s.file("evidence/prepared/scene-pins.json",dict(id=key,tester="W2",rollback=prior,
                         exact_inverse=prior,proposed=new,scenes=scenes))
            original=s.call("W1","status")["realm"]
            approval=s.file("approvals/theed.md","Consent and one nonlethal duel")
            target=dict(service.baseline(original),scenes=scenes,setup=new["options"])
            window=dict(approval=approval,rollback=s.procedure,scene_pins=pins,target=target)
            with patch.object(pull_window,"THEED_APPROVAL",approval["sha256"]), \
                 patch.object(pull_window,"THEED_SCENES",pins["sha256"]):
                roles=dict(first=["legacy-a"],second=["legacy-b"])
                ready=s.request(key,kind="gui",surface="left",world=True,designated="W2",scenes=["naboo"],
                    resources=["tieDefender426","groundControl426"],roles=roles,requires=["protocol"],
                    interaction="Observe movement against consenting ground player",
                    necessity="Both roles must be in combat at the same time",window=window)
                for changed in (dict(designated="W3"),dict(roles=dict(roles,second=["beta"])),
                                dict(window=dict(window,target=dict(target,scenes=list(reversed(scenes)))))):
                    with self.assertRaises(ValueError):
                        s.call("W1","ready",key,expected=str(ready["version"]),data=dict(ready["plan"],**changed))
                self.s=s
                j=self.start("W2",key)
                self.assertEqual(j["bindings"],dict(first="legacy-a",second="legacy-b"))
                t=j["attempt"]
                with self.assertRaises(ValueError):
                    s.call("W2","refresh",key,attempt=t,data=s.proof(j,"early"))
                for phase,inputs,expected in [("stage",prior,new),("restore",new,prior)]:
                    before=s.proof(j,phase+"0",phase=phase,drained=True,rollback_verified=True,
                        actors_ordinary=True,sessions_closed=True,bindings=j["bindings"],scene_inputs=inputs,
                        generation=j["realm"]["generation"],**dict.fromkeys(service.CHECKS,True))
                    if phase=="restore":
                        with self.assertRaisesRegex(ValueError,"W6-unrelated"):
                            s.call("W2","begin-change",key,attempt=t,data=before)
                        s.finish(other)
                    change=s.call("W2","begin-change",key,attempt=t,data=before)
                    stamp="2026-01-0"+("2" if phase=="stage" else "3")+"T00:00:00Z"
                    live=dict(change["target"],started_utc=stamp,generation=fingerprint([original["instance"],stamp]))
                    facts=dict(**live,phase=phase,action=phase,previous=change["previous"],
                               local_only=True,guards_checked=True,original_configuration_restored=True)
                    wrong=s.proof(j,phase+"wrong",scene_inputs=inputs,**facts)
                    with self.assertRaisesRegex(ValueError,"launch guard"):
                        s.call("W2","end-change",key,attempt=t,data=wrong)
                    proof=s.proof(j,phase+"1",scene_inputs=expected,**facts)
                    s.call("W2","end-change",key,attempt=t,data=proof)
                    s.call("W1","review-change",key,attempt=t,expected=proof["sha256"],reason="Actual inputs")
                    if phase=="stage":
                        j=s.call("W2","refresh",key,attempt=t,data=s.proof(j,"fresh",**live))
                        for label,slot in [("pilot","legacy-a"),("ground","legacy-b"),("unrelated","beta")]:
                            s.request("W6-"+label,kind="protocol",roles={"actor":[slot]},setup=new["options"])
                            if slot!="beta":
                                with self.assertRaises(ValueError):
                                    s.assign("W3","W6-"+label)
                        other=self.start("W3","W6-unrelated")
                        other=s.call("W3","refresh",other["id"],attempt=other["attempt"],
                                     data=s.proof(other,"peer",**live))
                self.assertEqual(s.finish(j)["status"],"submitted")
                self.assertEqual(service.baseline(s.call("W1","status")["realm"]),service.baseline(original))
