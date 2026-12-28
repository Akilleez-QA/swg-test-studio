"""Private wire doubles only. No process, service, filesystem or real session."""
import copy
import json
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import fresh_medic as f
import test_medic725


class Fresh(unittest.TestCase):
    def setUp(self):
        row = test_medic725.Medic725()
        self.addCleanup(row.doCleanups)
        row.setUp()
        self.task = dict(row.task,slot="qa01",tester="W3",scope766="C766AUTO")
        self.before = dict(row.gate,health=3500,maxHealth=3500,action=2179,maxAction=2179,revision=6)
        self.gate = dict(self.before,action=979,revision=7)
        self.measurement = dict(row.observation, before=dict(health=3500,maxHealth=3500,action=979,maxAction=2179),
            after=dict(health=2400,maxHealth=3500,action=1979,maxAction=2179),laterPoolWrites=0,
            changes=[dict(field="health",value=2400,us=400),dict(field="action",value=1979,us=500)])
        self.first = dict(status="ready",recipe="medic727",command=f.medic.COMMAND,level=26,
            profession="medic_1a",expertise="expertise_me_reckless_stimulation_1",
            actor=self.before["actor"],attempt=self.task["attempt"],generation=self.task["generation"],
            nonce="3"*32,request_sha="6"*64,observed_ms=int(time.time()*1000),
            health=3500,max_health=3500,action=2179,max_action=2179,health_regen=1,action_regen=1)
        self.first.update(row.flags)
        self.live = dict(self.first,action=979,health_regen=0,action_regen=0)
        self.window = SimpleNamespace(guard=lambda:None)
        self.matched_clocks = 2
        self.state = dict(row.status,rank=1,frame_stage=None,posture="permitted")
        self.state.pop("rank_one")
        self.setup756 = dict(phase="learned",issue=None,eligible=False,level=26,medic=True,rank=1,
                             attempted=False,sent=False,unspent=0,ground=True,posture=None)
        self.armed = False
        self.reply = None
        self.log,self.signed=[],{}
        self.block = None
        self.confirm=self.enterContext(patch.object(f.ordinary727,"_current_flags",return_value={}))

    def setup(self):
        self.log.append("setup.json")
        return self.first

    def cast(self,arm):
        self.assertEqual(arm,self.before)
        self.assertFalse(self.armed)
        self.assertIn("arm",self.signed)
        self.log.append("cast.arm")
        self.armed=True
        return self.live

    def quiet(self):
        return self.reply is None

    def record(self,stage,public):
        self.assertNotIn(stage,self.signed)
        self.assertEqual(set(public),{"command","health","action","maxHealth","maxAction"})
        self.log.append("signed-"+stage)
        self.signed[stage]=public
        return self.block!=stage

    def receive(self,event,timeout):
        row,self.reply=self.reply,None
        self.assertIn(row["event"],(event,) if type(event) is str else event)
        return copy.deepcopy(row)

    def send(self,line):
        self.assertTrue(self.quiet())
        verb,data=line.split(" ",1)
        msg=json.loads(data)
        if verb=="medic-yes":
            self.assertIn("cast",self.signed)
            self.assertEqual(msg,dict(self.gate,**dict.fromkeys(f.medic.CHECKS,True)))
            self.log.append(verb)
            if self.block=="lost":
                raise ValueError("private actor")
            self.reply=dict(event="step",attempted=True,sent=True)
            return
        self.assertEqual(verb,"next")
        op=msg["op"]
        self.log.append(op)
        if op=="status":
            self.reply=dict(self.state,event="step",eligible=self.armed,room=self.armed)
        elif op=="setup":
            self.reply=dict(self.setup756,event="step")
        elif op=="arm":
            self.reply=dict(self.before,event="step")
        elif op=="cast":
            self.reply=dict(self.gate,event="medic_gate")
        else:
            self.assertEqual(op,"finish")
            self.reply=dict(event="step",observation=self.measurement)

    def invoke(self):
        return f.run(self.task,self,self,self.record)

    def test_setup_context_uses_only_public_block_categories(self):
        for issue in ("context-peer","context-choice","context-consequential","context-page-order","context-page"):
            row=dict(self.setup756,phase="blocked",issue=issue)
            self.assertEqual(f._setup(row),row)
            with self.assertRaises(ValueError):f._setup(dict(row,phase="learned"))
        with self.assertRaises(ValueError):f._setup(dict(row,issue="private"))
        self.setup756.update(phase="blocked",issue="context-choice")
        self.assertFalse(self.invoke()["attempted"])
        self.assertNotIn("arm",self.log)

    def test_measured_once_each_side_of_arm(self):
        result=self.invoke()
        self.assertIsNone(result["issue"])
        self.assertTrue(result["sent"])
        self.assertEqual(result["measurement"],self.measurement)
        self.assertEqual(self.log,["setup.json","status","setup","arm","signed-arm","cast.arm",
                                   "status","setup","cast","signed-cast","medic-yes","finish"])
        self.confirm.assert_not_called()
        text=json.dumps([result,self.signed])
        for private in (self.first["actor"],self.first["nonce"],self.first["request_sha"]):
            self.assertNotIn(private,text)

    def test_e793_only_fixed_skill_labels_reach_observation_without_arm(self):
        for stage in ("delta","profession","fields","sibling","armed","counter","op","name",
                      "replay","member","tail","private-sentinel"):
            self.log.clear()
            self.state.update(issue="frame", frame_stage="skills-"+stage)
            result=self.invoke()
            self.assertEqual(self.log,["setup.json","status"])
            self.assertFalse(result["attempted"])
            self.assertFalse(result["sent"])
            if stage=="private-sentinel":
                self.assertIsNone(result["status"])
                self.assertNotIn(stage,json.dumps(result))
            else:
                self.assertEqual(result["issue"],"frame")
                self.assertEqual(result["status"]["frame_stage"],"skills-"+stage)

    def test_no_controls_without_actual_authority(self):
        self.live.pop("cleanModifiers")
        self.assertFalse(self.invoke()["attempted"])
        self.confirm.assert_not_called()
        self.assertNotIn("cast",self.signed)
        self.assertNotIn("medic-yes",self.log)

    def test_unclean_setup_stops_before_arm(self):
        self.first.update(uncontended=False)
        self.assertFalse(self.invoke()["attempted"])
        self.assertEqual(self.log,["setup.json"])

    def test_absent_controls_need_current_confirmation(self):
        for k in f.medic.CHECKS:
            del self.live[k]
        self.assertFalse(self.invoke()["attempted"])
        self.confirm.assert_called_once()
        self.assertNotIn("medic-yes",self.log)

    def test_real_confirmation_allows_missing_server_checks(self):
        for k in f.medic.CHECKS:
            del self.live[k]
        self.confirm.return_value=dict.fromkeys(f.medic.CHECKS,True)
        self.assertTrue(self.invoke()["sent"])
        self.confirm.assert_called_once()

    def test_alias_or_incomplete_clocks_fail_before_receipt(self):
        for field,val in (("slot","iota"),("scope766","C741POOL"),("command","me_reckless_stimulation_6")):
            with self.assertRaises(ValueError):
                f.run(dict(self.task,**{field:val}),self,self,self.record)
        self.matched_clocks=1
        self.assertFalse(self.invoke()["attempted"])
        self.assertEqual(self.log,[])

    def test_bad_initial_binding_no_cast_arm(self):
        self.first["actor"]="987654"
        self.assertFalse(self.invoke()["attempted"])
        self.assertEqual(self.log,["setup.json"])

    def test_bad_readback_no_client_request(self):
        self.live["action_regen"]=0.5
        self.assertFalse(self.invoke()["attempted"])
        self.assertNotIn("cast",self.log)

    def test_known_wrong_level_is_distinct_from_missing_proof(self):
        self.setup756.update(phase="blocked",issue="level",level=25)
        with patch.object(f.time,"monotonic",side_effect=[1,10]):
            result=self.invoke()
        self.assertEqual(result["setup756"]["issue"],"level")
        self.assertEqual(result["setup756"]["level"],25)
        self.assertNotIn("arm",self.log)

    def test_gate_changed_after_receipt(self):
        self.gate["revision"]+=1
        result=self.invoke()
        self.assertFalse(result["attempted"])
        self.assertNotIn("cast",self.signed)
        self.assertNotIn("medic-yes",self.log)

    def test_denied_arm_record_does_not_change_pool(self):
        self.block="arm"
        self.assertFalse(self.invoke()["attempted"])
        self.assertNotIn("cast.arm",self.log)

    def test_denied_cast_record_does_not_cast(self):
        self.block="cast"
        self.assertFalse(self.invoke()["attempted"])
        self.assertNotIn("medic-yes",self.log)

    def test_lost_send_confirmation_is_not_a_second_action(self):
        self.block="lost"
        result=self.invoke()
        self.assertIsNone(result["attempted"])
        self.assertIsNone(result["sent"])
        self.assertEqual(self.log.count("medic-yes"),1)
        self.assertNotIn("private actor",json.dumps(result))

    def test_missing_feedback_not_synthesized(self):
        self.measurement.update(ack=None,cooldown=None,feedback=None,timerRank=None)
        result=self.invoke()
        self.assertEqual(result["measurement"],self.measurement)
        self.assertNotIn("pass",json.dumps(result))
