"""Signed private temporary board, simulated server. Never connect to any endpoint."""
from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import fresh_queue as q
from swg_test_studio.pull_rehearsal import Sandbox
from swg_test_studio.pull_board import transaction,fingerprint

MED="Controller-P03-727"
WALK="Controller-P01-77"


class Queue(TestCase):
    def setUp(self):
        self.tmp=Path(self.enterContext(TemporaryDirectory())).resolve()
        self.s=s=Sandbox(self.tmp)
        self.ctx={w:(s.root,w,s.keys/w) for w in ("W1","W2","W3","W7","W8")}
        self.w1=self.ctx["W1"]
        self.files={}
        with transaction(*self.w1) as (_,state):
            for case,(v,status) in q.SOURCES.items():
                d=q.requirements(case,{})
                who=d["tester"]
                self.files[case]=s.file(f"assignments/{case}.json",dict(tester=who,recipe=d["recipe"]))["path"]
                report=dict(outcome="partial",evidence=s.file(f"evidence/{case}/earlier.txt","observed"))
                j=dict(id=case,case=case.split("-",1)[1],version=v,source=s.file("inbox/"+case+".md","synthetic"),
                       status=status,requester=case.split("-",1)[0],report=report,report_sha256=fingerprint(report),
                       driver_active=False,tester=who,locks=[],world=False,plan=dict(kind="protocol"),history=[])
                if status=="quarantined":
                    j.update(driver_active=True,bindings=dict(actor="beta"),locks=["slot:beta"],attempt="b"*32,
                             tester_detached=dict(disposition="tester-only",source=61,category="before-seal"))
                if status=="parked":
                    prev=dict(version=133)
                    j.update(tester=None,bindings=dict(actor="eta"),locks=["slot:eta"],attempt="e"*32,
                             retired766=dict(prior=prev,actor_released=False,checkpoint=fingerprint(prev)))
                state["jobs"][case]=j
            self.pre=deepcopy(state["jobs"])

    def request(self,case=MED):
        return q.request(self.w1,case,q.SOURCES[case][0],self.files[case])

    def test_request_only_and_original_holds(self):
        self.assertRaises(ValueError,q.request,self.ctx["W3"],MED,10,self.files[MED])
        self.assertRaises(ValueError,q.request,self.w1,MED,9,self.files[MED])
        for k in q.SOURCES:
            self.assertEqual(self.request(k),self.request(k))
        self.assertEqual(len(q.status(self.w1)),4)
        self.assertEqual(len(q.status(self.ctx["W3"])),1)
        with transaction(*self.w1) as (_,s):
            self.assertEqual(s["jobs"],self.pre)
            self.assertTrue(all(k["status"]=="queued" and "attempt" not in k for k in s["fresh766"].values()))

    def test_parallel_dedup(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            results=list(pool.map(self.request,[MED]*4))
        self.assertEqual(len({r["request_sha"] for r in results}),1)
        self.assertEqual(len(q.status(self.w1)),1)
        self.assertRaises(ValueError,q.request,self.w1,MED,10,self.files[WALK])


    def deployment(self):
        import fresh_service
        import fresh_exchange
        with transaction(*self.w1) as (_,state):
            state["realm"]["build"]=fresh_exchange.NATIVE
        self.stub=self.enterContext(patch.object(fresh_service,"accepted",return_value=
                     dict(member="b"*64,marker="c"*64,player="d"*64)))
        self.code=self.enterContext(patch.object(q,"_code",return_value="e"*64))

    def offer(self,case=MED):
        return q.assign(self.w1,case,self.request(case)["request_sha"])

    def test_concurrent_assignment(self):
        self.deployment()
        cases=list(q.SOURCES)
        with ThreadPoolExecutor(max_workers=5) as pool:
            results=list(pool.map(self.offer,cases+[MED]))
        self.assertEqual(len({r["attempt"] for r in results}),4)
        self.assertEqual(len({r["bindings"]["actor"] for r in results}),4)
        duty=self.s.call("W1","idle")
        self.assertTrue(all(x["tester"] not in duty["idle"] for x in results))
        self.assertEqual(duty["occupied"]["W3"]["attempt"],results[0]["attempt"])
        j=results[0]
        for user in ("W1","W8"):
            self.assertRaises(ValueError,q.begin,self.ctx[user],MED,j["attempt"])
        o=self.ctx["W3"],MED,j["attempt"]
        q.begin(*o)
        self.assertRaises(ValueError,q.begin,*o)
        with transaction(*self.w1) as (_,state):
            self.assertEqual(state["jobs"],self.pre)
            self.assertEqual(q._resources(state)[0],4)
        self.assertEqual(q.check(*o)["stage"],"creating")

    def test_decline_old_and_stale_or_full(self):
        with self.assertRaises(ValueError):
            self.offer()
        self.deployment()
        with transaction(*self.w1) as (_,state):
            state["holds"]["busy"]={"locks":["slot:qa%02d"%i for i in range(1,11)]}
        self.assertRaises(ValueError,self.offer)
        with transaction(*self.w1) as (_,state):
            del state["holds"]["busy"]
        j=self.offer()
        with transaction(*self.w1) as (_,state):
            state["realm"]["observed"]-=901
        self.assertRaises(ValueError,q.begin,self.ctx["W3"],MED,j["attempt"])

    def test_retire_and_replacement_only_after_real_change(self):
        self.deployment()
        j=self.offer()
        w=self.ctx["W3"]
        args=w,MED,j["attempt"]
        q.begin(*args)
        report=q.observed(*args,dict(measured=False,issue="creation-refused"))
        collect=self.w1,MED,report["expected"]
        self.assertRaises(ValueError,q.collect,*collect,"pass","unverified outcome")
        self.assertEqual(q.collect(*collect,"partial","Creation refused")["requester"],"Controller")
        q.retired(*args,dict(process_ended=True,ordinary_logout=False,world_entered=False))
        self.assertRaises(ValueError,q.corrected,*collect)
        self.stub.return_value["member"]="f"*64
        k=q.corrected(*collect)
        self.assertNotEqual(j["attempt"],k["attempt"])
        self.assertRaises(ValueError,q.begin,*args)
        with transaction(*self.w1) as (_,state):
            self.assertEqual(state["jobs"],self.pre)
            self.assertEqual(state["fresh766"][MED]["history"][0]["prior"]["attempt"],j["attempt"])

    def test_reload_same_reservation(self):
        import json
        self.deployment()
        self.offer()
        with transaction(*self.w1) as (_, state):
            row = state["fresh766"][MED]
            old = json.loads(json.dumps(row))
            self.assertIsNot(row, old)
            q._check(self.w1[0], state, old)
            self.assertEqual(q._resources(state, old), q._resources(state, row))
            self.assertRaises(ValueError, q._check, self.w1[0], state, dict(old, version=0))
            other = json.loads(json.dumps(row))
            state["fresh766"]["other"] = other
            self.assertRaises(ValueError, q._check, self.w1[0], state, old)
            del state["fresh766"]["other"]
