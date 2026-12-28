"""Disposable synthetic board only. No client, enrollment, service or real lease."""
from copy import deepcopy
import os
import sys
import time
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

import fresh
import fresh_exchange
import fresh_queue as q
import fresh826 as c
import test_fresh_queue as fixtures
from swg_test_studio.pull_board import fingerprint

CASE=c.CASE


class Scout826(TestCase):
    def setUp(self):
        self.f=f=fixtures.Queue()
        self.addCleanup(f.doCleanups)
        f.setUp()
        f.deployment()
        self.w1=f.w1
        self.w7=f.ctx["W7"]
        self.offer=f.request(CASE)
        f.code.return_value=c.PRIOR
        with q.transaction(*self.w1) as (_,s):
            j=s["fresh766"][CASE]
            j.update(version=26,history=[dict(attempt="7"*32,disposition="expired-unclaimed")])
        with patch.object(q,"secrets",SimpleNamespace(token_hex=lambda n:"44bc69c7"+"a"*24)):
            a=q.assign(self.w1,CASE,self.offer["request_sha"])
        self.attempt=a["attempt"]
        old=self.w7,CASE,self.attempt
        q.begin(*old)
        receipt,profile=self.synthetic(a,"4")
        q.birth(*old,receipt,profile)
        owner=dict(operation="b"*32,pool=[a["bindings"]["actor"]], pid=111,
                   server_sha256=fresh_exchange.NATIVE, monotonic_ns=10000, utc="2026-12-28T06:48:55+00:00")
        q.supervisor(*old,owner)
        q.record(*old,"equip",dict(item="c"*64,receipt="d"*64,step="transfer",page=None))
        obs=dict(mode="scout1002",piece="gloves_camo",measured=False,issue="confirm",
                 equip_authorized=True,confirm_authorized=False,pending=True,confirmed=None,
                 regular_slot=None,wearer_matches=None,no_trade=None)
        result=dict(observation=obs,measured=False,issue="confirm",
                    receipts=dict(request_sha="1"*64,setup_sha="2"*64,cast_sha=None,bonus_sha=None))
        report=q.observed(*old,result)
        with patch("swg_test_studio.driver_claim.leave"):
            closed=q.retired(*old,dict(ordinary_logout=True,world_entered=True,frame="loggedOut",process_ended=True),owner)
        self.assertEqual(closed["version"],31)
        self.expected=report["expected"]
        sha=report["report"]["sha256"]
        self.assertEqual(len({self.attempt[:8],sha[:8],self.expected[:8]}),3)
        self.enterContext(patch.object(c,"EVIDENCE_PREFIX",sha[:8]))
        self.enterContext(patch.object(c,"REPORT",self.expected))
        self.args=self.w1,CASE,self.expected
        f.code.return_value=fingerprint("new operator code")
        c._adapter()

    def synthetic(self,offer,suffix):
        profile=dict(username="qa"+suffix*13,characterId=suffix*6,scene="tatooine")
        return dict(slot=offer["bindings"]["actor"],attempt=offer["attempt"],status="created",
                    roster_confirmed=True,profile=fingerprint(profile),
                    actor="actor_"+fingerprint(["object",profile["characterId"]]),
                    account="account_"+fingerprint(["user",profile["username"]]),
                    created_ms=int(time.time()*1000)),profile

    def collect(self):
        q.collect(*self.args,"partial","Equip authorization spent. No Confirm or observed wear.")
        with q.transaction(*self.w1) as (_,s):
            self.prior=deepcopy(s["fresh766"][CASE])

    def test_signed_once_history_custody_and_distinct_birth(self):
        self.collect()
        self.assertRaises(ValueError,q.corrected,*self.args)
        root,who,key=self.w1
        env=dict(SWG_PULL_BOARD=str(root),SWG_PULL_ACTOR=who,SWG_PULL_KEY_FILE=str(key))
        with patch.dict(os.environ,env),patch.object(sys,"argv",["fresh.py","scout826","--case",CASE,"--expected",self.expected]):
            offer=fresh.main()
        self.assertEqual((offer["version"],offer["status"],offer["tester"]),(32,"assigned","W7"))
        self.assertNotEqual(offer["attempt"],self.attempt)
        self.assertRaises(ValueError,c.scout826,*self.args)
        self.assertRaises(ValueError,q.begin,self.w7,CASE,self.attempt)
        with q.transaction(*self.w1) as (_,s):
            self.assertEqual(s["jobs"],self.f.pre)
            j=s["fresh766"][CASE]
            self.assertFalse(j["action"])
            self.assertEqual(j["events"],[])
            h=j["history"][-1]
            self.assertEqual(dict(h["prior"],history=j["history"][:-1]),self.prior)
            self.assertIs(h["action"],True)
            self.assertEqual(h["scope"],"C826SCOUT")
            q.verify(root,h["receipt"],{"returns"})
            q.verify(root,h["prior"]["report"],{"evidence"})
            self.assertEqual(s["fresh_actors"][self.attempt],self.prior["birth"])
        now=self.w7,CASE,offer["attempt"]
        q.begin(*now)
        self.assertRaises(ValueError,q.birth,*now,*self.synthetic(offer,"4"))
        q.birth(*now,*self.synthetic(offer,"6"))
        with q.transaction(*self.w1) as (_,s):
            self.assertEqual(len(s["fresh_actors"]),2)
            self.assertEqual(s["fresh_actors"][self.attempt],self.prior["birth"])

    def test_wrong_actor_or_approval_or_code(self):
        self.assertRaises(ValueError,c.scout826,*self.args)
        self.collect()
        for bad in ((self.w7,CASE,self.expected),(self.w1,fixtures.MED,self.expected),(self.w1,CASE,"a"*64)):
            self.assertRaises(ValueError,c.scout826,*bad)
        with patch.object(c,"WORKER","0"*64):
            self.assertRaises(ValueError,c.scout826,*self.args)
        with patch.object(c,"ADAPTER","0"*64):
            self.assertRaises(ValueError,c.scout826,*self.args)
        self.f.code.return_value=c.PRIOR
        self.assertRaises(ValueError,c.scout826,*self.args)
        self.f.code.return_value=fingerprint("new operator code")
        self.f.stub.return_value["member"]="e"*64
        self.assertRaises(ValueError,c.scout826,*self.args)

    def test_mismatch_blocks_and_no_partial_assignment(self):
        self.collect()
        for name,value in (("version",30),("action",False),("member","7"*64),("status","running"),
                           ("driver_active",True),("events",self.prior["events"]+[{"step":"confirm"}]),
                           ("exit",dict(self.prior["exit"],ordinary_logout=False)),
                           ("generation","5"*64),("revision","d"*64)):
            with self.subTest(name=name):
                with q.transaction(*self.w1) as (_,s):
                    s["fresh766"][CASE][name]=value
                self.assertRaises(ValueError,c.scout826,*self.args)
                with q.transaction(*self.w1) as (_,s):
                    s["fresh766"][CASE]=deepcopy(self.prior)
        with q.transaction(*self.w1) as (_,s):
            s["holds"]["busy"]=dict(locks=["slot:"+x for x in q.SLOTS])
        self.assertRaises(ValueError,c.scout826,*self.args)
        with q.transaction(*self.w1) as (_,s):
            self.assertEqual(s["fresh766"][CASE],self.prior)

    def test_changed_report_refused(self):
        self.collect()
        (self.w1[0]/self.prior["report"]["path"]).write_text("{}")
        self.assertRaises(ValueError,c.scout826,*self.args)

    def test_reused_nonce_or_changed_birth_cannot_allocate(self):
        self.collect()
        for spent in (self.attempt, "7"*32):
            with patch.object(c,"secrets",SimpleNamespace(token_hex=lambda n:spent)):
                self.assertRaises(ValueError,c.scout826,*self.args)
        with q.transaction(*self.w1) as (_,s):
            for birth in [s["fresh766"][CASE]["birth"],s["fresh_actors"][self.attempt]]:
                birth["actor"]="actor_"+fingerprint("other")
        self.assertRaises(ValueError,c.scout826,*self.args)

    def test_same_generation_refresh_and_distinct_identifiers(self):
        self.collect()
        with patch.object(c,"ATTEMPT_PREFIX",c.EVIDENCE_PREFIX):
            self.assertRaises(ValueError,c.scout826,*self.args)
        with patch.object(c,"EVIDENCE_PREFIX",self.expected[:8]):
            self.assertRaises(ValueError,c.scout826,*self.args)
        with q.transaction(*self.w1) as (_,state):
            r=state["realm"]
            r["observed"]=state["now"]
            r["receipt"]=self.f.s.file("evidence/H832/status.json",dict(verified=True))
            self.assertNotEqual(r["receipt"],self.prior["realm"]["receipt"])
            self.assertEqual(q.realm.baseline(r),self.prior["baseline"])
        row=c.scout826(*self.args)
        self.assertEqual(row["version"],32)
        with q.transaction(*self.w1) as (_,state):
            j=state["fresh766"][CASE]
            self.assertEqual(j["realm"]["receipt"]["path"],"evidence/H832/status.json")
            self.assertEqual(j["history"][-1]["prior"]["realm"],self.prior["realm"])
            self.assertEqual(j["history"][-1]["prior"]["attempt"],self.attempt)
