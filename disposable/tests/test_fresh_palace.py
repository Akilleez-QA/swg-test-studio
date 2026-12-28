"""All observations here are in-memory, including the private A766 reader."""
import copy
import json
import time
from types import SimpleNamespace
import unittest

import fresh_palace as p


class Fresh(unittest.TestCase):
    def setUp(self):
        self.task = dict.fromkeys(("scope","digest","build","setup","generation","profile","player_utility"), "c"*64)
        self.task.update(id=p.CASE, attempt="1"*32,tester="W8",slot="qa08",kind="ordinary",
                         plan_kind="protocol",scope766="C766AUTO",cohort="unclassified",scene="tatooine",
                         mode="palace723",actor_binding=p.fingerprint(["object","917651"]),expires=int(time.time())+1000)
        x,y,z=p._SPAWN["world_xyz"]
        self.first=dict(status="ready",scene="tatooine",recipe="palace77",generation=self.task["generation"],
                        actor="917651",attempt=self.task["attempt"],request_sha="f"*64,nonce="2"*32,
                        observed_ms=int(time.time()*1000),posture=0,parent="0",x=x,y=y,z=z,
                        theme_park_jabba=False,space_access_jabba=False)
        self.leg=-1
        self.log=[]
        self.window=SimpleNamespace(guard=lambda:None)
        self.matched_clocks=2
        self.response=self.block=None
        self.parents=[]
        fresh=dict(dict.fromkeys(p._FLAGS,False),revision=4,old_warning=None,holiday=None,offers=None)
        self.progress=dict(stage="walk",phase="SITE",cohort="fresh",before=fresh,after=None,
                           issue=None,rooms=[],entered=[],warnings=[],last=None)

    def setup(self):
        self.log.append("setup")
        return self.first

    def self(self,n):
        self.assertEqual(n,self.leg+1)
        self.log.append("self")
        self.assertEqual(n,len(self.parents)+1)
        cell=p._PROOF["cells"][self.leg]
        room,parent=p._ROUTE[cell]
        self.parents.append(parent)
        if n==2 and self.block=="timeout":
            raise TimeoutError("private")
        xyz=p._SPAWN["world_xyz"]
        r=dict(self.first,index=n,observed_ms=self.first["observed_ms"]+n,read_sha=p.fingerprint(n),
               parent=parent,local=xyz,world=xyz,yaw=0)
        if n==2:
            if self.block=="actor":
                r.update(actor="111111")
            if self.block=="present":
                r.update(theme_park_jabba=True)
            if self.block=="replay":
                r.update(index=1)
        return r

    def end(self):
        self.log.append("end")
        if self.block=="end":
            raise ValueError("private")

    def record(self,stage,observation):
        self.assertEqual(stage,"walk")
        self.assertEqual(observation,dict(cohort="fresh",cell=0,parent="0"))
        self.assertEqual(self.log,["setup","approach","self"])
        self.log.append("signed")
        return self.block!="denied"

    def quiet(self):
        return self.response is None

    def receive(self,event,timeout):
        row,self.response=self.response,None
        self.assertIn(row["event"],event)
        return copy.deepcopy(row)

    def send(self,line):
        self.assertTrue(self.quiet())
        verb,content=line.split(" ",1)
        value=json.loads(content)
        if verb=="next":
            self.leg+=1
            self.assertEqual(value,dict(op="walk" if self.leg else "approach"))
            self.log.append(value["op"])
            action="near" if self.block=="near" else "self"
            self.response=dict(event="quest_step",serial=self.leg+1,action=action)
            return
        self.assertEqual(verb,"quest-reply")
        serial=self.leg+1
        self.assertEqual(value["serial"],serial)
        pose=value["pose"]
        self.assertTrue("actor" not in pose and "nonce" not in pose)
        cell=p._PROOF["cells"][self.leg]
        room,parent=p._ROUTE[cell]
        self.assertEqual((pose["phase"],pose["scene"],pose["parent"]),("SITE","terrain/tatooine.trn",parent))
        r=self.progress
        r.update(last=dict(serial=serial,room=room,cell=cell))
        if self.leg==0 and self.block=="missing":
            r.update(stage="approach",cohort="unclassified",issue="history")
            r["before"]["clone_relics_active"]=None
        elif self.leg==1 and self.block=="present":
            self.assertEqual(pose["legacy"],"present-unknown")
            r.update(after=dict(r["before"],legacy=True),issue="history-changed")
        elif self.leg==1 and self.block=="warning":
            r.update(warnings=[dict(key="jabba",stage="walk",leg=0,serial=1)],issue="warning")
        elif self.leg==1 and self.block=="unknown":
            r.update(issue="private")
        elif self.leg:
            r["rooms"].append(dict(r["last"],parent=parent,returning=False))
            if self.block=="forged":
                r["rooms"][-1]["parent"]="917651"
            if cell in (2,16,22,36,19,34):
                r["entered"].append(room)
            if self.leg==16:
                r.update(stage="done",after=r["before"])
        self.response=dict(event="step",**r)

    def observe(self):
        r=p.run(self.task,self,self,self.record)
        for private in ("917651","private",self.first["nonce"],str(self.first["z"])):
            self.assertNotIn(private,json.dumps(r))
        return r

    def test_one_way_with_only_read_callbacks_and_one_signed_action(self):
        r=self.observe()
        self.assertTrue(r["measured"])
        self.assertIsNone(r["issue"])
        self.assertEqual(self.log.count("signed"),1)
        self.assertEqual(self.log.count("end"),1)
        self.assertEqual(self.log.count("walk"),16)
        self.assertEqual(r["reads"],17)
        self.assertEqual(r["progress"]["entered"],[v["room"] for v in p._PROOF["required_passages"]])
        self.assertNotIn("restored",json.dumps(r))

    def test_old_ticket_or_alias_denied_before_setup(self):
        for kw in (dict(slot="kappa"),dict(scope762="C762POOL"),dict(command="other"),dict(scope766=None)):
            with self.assertRaises(ValueError):
                p.run(dict(self.task,**kw),self,self,self.record)
        self.assertFalse(self.log)

    def test_unverified_start_blocks_first_action(self):
        self.first.update(x=0)
        self.assertFalse(self.observe()["measured"])
        self.assertEqual(self.log,["setup"])

    def test_missing_or_changed_prerequisite_never_starts(self):
        for block in ("missing","denied","near"):
            with self.subTest(block=block):
                self.setUp()
                self.block=block
                self.assertFalse(self.observe()["measured"])
                self.assertNotIn("walk",self.log)

    def test_no_false_success_or_replay_for_missing_or_wrong_read(self):
        for block in ("timeout","actor","replay","forged","unknown","end"):
            with self.subTest(block=block):
                self.setUp()
                self.block=block
                r=self.observe()
                self.assertFalse(r["measured"])
                self.assertTrue(r["issue"])
                self.assertLessEqual(self.log.count("end"),1)
                self.assertEqual(self.log.count("walk"),16 if block=="end" else 1)

    def test_observed_contradiction_is_preserved(self):
        for block in ("warning","present"):
            with self.subTest(block=block):
                self.setUp()
                self.block=block
                r=self.observe()
                self.assertEqual(self.log.count("walk"),1)
                self.assertTrue(r["measured"])
                self.assertTrue(r["progress"]["warnings"] or r["progress"]["after"]["legacy"] is True)
                self.assertNotIn("pass",json.dumps(r))
