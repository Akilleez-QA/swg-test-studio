"""Offline single-measurement reporting. No operator, lease, credentials or World."""
import json
import time
import unittest
from unittest.mock import patch

import medic725 as m


class Medic725(unittest.TestCase):
    def setUp(self):
        binding = m.fingerprint(["object", "87654"])
        self.task = dict.fromkeys(["profile","digest","build","setup","scope","player_utility","generation"], "a"*64)
        self.task.update(actor_binding=binding, attempt="c"*32,command=m.COMMAND,plan_kind="protocol",
                id="Controller-P03-727",kind="ordinary",slot="epsilon",mode="medic725",tester="W2",
                scene="tatooine",expires=int(time.time())+60)
        self.gate = {k:self.task[k] for k in ("scope","command","attempt","generation")}
        self.before = dict(health=2100,action=40,maxAction=1100,maxHealth=2100)
        self.gate.update(self.before, actor="87654",sequence=0x40000002,life=3,revision=7,maxRevision=9)
        self.status = dict.fromkeys(m.CONDITIONS,True)
        self.status.update(eligible=True,issue=None)
        self.flags = dict.fromkeys(m.CHECKS,True)
        self.observation = dict(command=m.COMMAND,requestedRank=1,timerRank=1,
            ack=dict(wait=.25,detail=0,result=0,us=300),failed=False,startRevision=7,endRevision=9,
            maxRevision=9,cooldown=dict(current=0,maximum=3,us=200),
            feedback=dict(key="spam:plus_action",gain=1000,us=600),before=dict(self.before),
            changes=[dict(field="health",value=1000,us=400),dict(field="action",value=1040,us=500)],
            after=dict(self.before,health=1000,action=1040),delta=dict(healthSpent=1100,actionGained=1000),
            laterPoolWrites=1,interference="unknown",fault=None,windowUs=1000)
        self.ops = []
        self.issued = 0
        self.enterContext(patch.object(m.time,"sleep"))

    def step(self,op,approve=None):
        self.ops.append(op)
        if op == "status":
            return self.status
        if op == "cast":
            self.assertEqual(approve(dict(self.gate)),dict(self.gate,**self.flags))
            self.issued += 1
            return dict(attempted=True,sent=True)
        self.assertEqual(op,"finish")
        return self.observation

    def run_case(self):
        return m.run(self.task,self,lambda gate:self.flags)

    def test_one_private_gate_and_one_public_measurement(self):
        out=self.run_case()
        self.assertEqual(self.ops,["status","cast","finish"])
        self.assertEqual(self.issued,1)
        self.assertEqual(out["measurement"],self.observation)
        self.assertNotIn("87654",json.dumps(out))
        self.assertNotIn("pass",json.dumps(out))
        self.assertIsNone(out["issue"])

    def test_unsafe_setup_no_send(self):
        self.status.update(health_above_cost=False,eligible=False)
        self.assertEqual(self.run_case()["issue"],"setup")
        self.assertEqual(self.ops,["status"])

    def test_changed_actor_and_unknown_controls_stop(self):
        self.gate["actor"]="11"
        self.assertEqual(self.run_case()["issue"],"unverified")
        self.gate["actor"]="87654"
        self.flags["noSickness"]=None
        self.assertEqual(self.run_case()["issue"],"unverified")
        self.assertEqual(self.issued,0)

    def test_absent_timer_is_not_derived_from_queue_wait(self):
        self.observation.update(cooldown=None,timerRank=None,failed=None)
        result=self.run_case()["measurement"]
        self.assertIsNone(result["cooldown"])
        self.assertIsNone(result["timerRank"])
        self.assertEqual(result["ack"]["wait"],.25)

    def test_mismatched_time_series_and_extraneous_fields_suppress_readout(self):
        self.observation["before"]["action"]=120
        self.assertIsNone(self.run_case()["measurement"])
        self.observation["before"]=self.before
        self.observation["feedback"]["raw"]="untrusted"
        out=self.run_case()
        self.assertTrue(out["sent"])
        self.assertIsNone(out["measurement"])
        self.assertNotIn("untrusted",json.dumps(out))

    def test_iota_rank_measurements_and_protect_exact_precast(self):
        self.task.update(tester="W3",slot="iota",command=m.FAMILY)
        self.status.pop("rank_one")
        for name,(n,gain,cost) in m.RANKS.items():
            self.status["rank"]=n
            self.before.update(health=cost+1,maxHealth=cost+1,action=0,maxAction=gain)
            self.gate.update(self.before, command=name)
            self.observation.update(command=name,requestedRank=n,timerRank=n,before=self.before,
              after=dict(self.before,health=1,action=gain),delta=dict(healthSpent=cost,actionGained=gain),
              changes=[dict(field="health",value=1,us=400),dict(field="action",value=gain,us=500)],
              feedback=dict(key="spam:plus_action",gain=gain,us=600))
            self.assertEqual(self.run_case()["measurement"]["timerRank"],n)
            for changed in ({"action":1},{"health":cost}):
                with self.assertRaises(ValueError):
                    m._gate(self.task,dict(self.gate,**changed))
        self.assertEqual(self.issued,6)
        self.status["rank"]=1
        self.assertEqual(self.run_case()["issue"],"unverified")
        self.assertEqual(self.issued,6)
        self.task["slot"]="kappa"
        self.assertRaises(ValueError,self.run_case)

    def test_e754_preserve_actual_failure_stage_without_claiming_a_current_rank(self):
        self.task.update(tester="W3",slot="iota",command=m.FAMILY)
        self.status.pop("rank_one")
        self.status.update(eligible=False,rank=None,learned=False,expertise=False,posture_ok=False,
                           room=None,health_above_cost=None,issue="frame")
        historic=self.run_case()
        self.assertNotIn("posture",historic["status"])
        self.assertNotIn("frame_stage",historic["status"])
        for stage in m.FRAME_STAGES:
            self.status.update(frame_stage=stage,posture="seated")
            out=self.run_case()
            self.assertEqual(out["issue"],"frame")
            self.assertEqual(out["status"],self.status)
            self.assertFalse(out["attempted"])
        self.assertEqual(set(self.ops),{"status"})
        for delta in ({"frame_stage":"unknown text"},{"posture":"raw text"},{"posture":"permitted"},
                      {"frame_stage":None},{"issue":None},{"extra":"raw text"}):
            with self.assertRaises(ValueError):
                m._status(dict(self.status,**delta),True)
