"""Synthetic named assignments sharing one accepted temporary service."""
from concurrent.futures import ThreadPoolExecutor
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from swg_test_studio.pull_rehearsal import Sandbox
from swg_test_studio.pull_board import fingerprint
from swg_test_studio import pull_window, pull_realm as service


class StableRealm(unittest.TestCase):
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

    def start(self,who,key):
        s=self.s
        token=s.assign(who,key)["attempt"]
        s.call(who,"claim",key,attempt=token)
        return s.call(who,"start",key,attempt=token)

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
