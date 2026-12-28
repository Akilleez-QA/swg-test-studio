"""Hardware-free, current task and a synthetic typed Scout pipe."""
import hashlib
import json
import time
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

import fresh_scout as scout
from swg_test_studio.pull_board import fingerprint


class FreshScout(unittest.TestCase):
    def setUp(self):
        self.actor = "1001011"
        self.task = t = dict(id="W3-1002-scout", scope766="C766AUTO", mode="scout1002",
            kind="ordinary", plan_kind="protocol", tester="W7", slot="qa01", attempt="b"*32,
            scene="tatooine", expires=int(time.time())+420, generation="8"*64, build="a"*64,
            setup="c"*64, scope="4"*64, digest="5"*64, player_utility="6"*64, profile="3"*64,
            actor_binding=fingerprint(["object", self.actor]))
        self.r = dict(actor=self.actor, item="222200", bag="79972", recipe="scout1002", status="ready",
            key=scout.KEY, attempt=t["attempt"], generation=t["generation"],
            level=90, pvp_type=1, alignment=-615855020, pending=True, no_trade=True)
        stamp = "d"*64
        self.exchange = SimpleNamespace(setup=lambda:self.r, setup_sha=stamp)
        piece = hashlib.sha256((t["attempt"]+":"+self.r["item"]).encode()).hexdigest()
        fixed = {k:t[k] for k in ("id","tester","slot","attempt","generation","build","expires")}
        fixed.update(event="scout_gate", actorHash=t["actor_binding"], action="worn", item=piece,
                     previous=stamp, piece="gloves_camo")
        self.status = dict(event="step",in_combat=False,ordinary=True,eligible=True,combat_known=True,
                           no_transfer=True,no_open_prompts=True,direct=True)
        page = "e"*64
        self.transfer = dict(fixed,step="transfer")
        self.answer = dict(fixed,step="answer",page=page,reply="Yes")
        self.out = dict(event="step", action="worn", item=piece, previous=stamp, piece="gloves_camo",
                        reply="Yes", page=page, prompt_binding="object", regular_slots=["gloves"],
                        before=dict(link="pending", no_trade=True), after=dict(link="wearer", no_trade=True),
                        transfer_attempted=True,answer_attempted=True,wearer_matches=True,
                        no_trade=True,no_open_prompts=True,no_transfer=True,exclusive_clean_ordinary=True)
        self.queue = [self.status, self.transfer, self.answer, self.out]
        self.sent = []
        self.record = Mock(return_value="f"*64)
        self.peer = SimpleNamespace(matched_clocks=2, window=Mock(),quiet=lambda:True,send=self.sent.append,
                                    receive=lambda kind, timeout:self.queue.pop(0))

    def operate(self):
        result = scout.run(self.task,self.peer,self.exchange,self.record)
        for identity in (self.actor,self.r["item"],self.r["bag"]):
            self.assertNotIn('"'+identity+'"',json.dumps(result))
        return result

    def test_one_regular_equip_and_confirm(self):
        result = self.operate()
        self.assertIs(result["measured"],True)
        self.assertEqual(result["regular_slot"],"gloves")
        self.assertEqual([c.args[0] for c in self.record.call_args_list],["equip","confirm"])
        self.assertEqual([json.loads(v[5:])["op"] for v in self.sent[:2]], ["status","worn"])
        self.assertEqual(self.sent[2:],["scout-yes","scout-yes"])
        self.assertNotIn("owner_step",result)

    def test_owner_preserves_first_obstruction_without_revealing_payloads(self):
        for changes, absent, field, value, reason in (
            (dict(issue="unavailable",no_open_prompts=False,eligible=False), "in_combat", "in_combat", "missing", None),
            (dict(in_combat=None,combat_known=False,eligible=False,reason="combat-delta"), None, "in_combat", "unknown", "combat-delta"),
            (dict(in_combat=True,eligible=False), None, "in_combat", True, None),
            (dict(ordinary=False,reason="owner-admin"), None, "ordinary", False, "owner-admin"),
            (dict(no_open_prompts=False,eligible=False,reason="prompt-choice"), None, "no_open_prompts", False, "prompt-choice"),
            (dict(direct="private",reason="private"), None, "direct", "invalid", None),
            (dict(combat_known=False), None, "combat_known", False, None),
            (dict(eligible=False,reason="posture"), None, "eligible", False, "posture")
        ):
            f = FreshScout()
            f.setUp()
            f.status.update(changes)
            if absent:
                del f.status[absent]
            result=f.operate()
            self.assertEqual((result["issue"],result["owner_step"]),("owner","status-check"))
            self.assertEqual(result["owner_field"],field)
            self.assertEqual(result["owner_value"],value)
            self.assertEqual(result.get("owner_reason"),reason)
            self.assertNotIn("private",json.dumps(result))
            self.assertFalse(result["equip_authorized"] or result["confirm_authorized"])
            self.assertEqual(len(f.sent),1)
            f.record.assert_not_called()

    def test_owner_pipe_and_guards_are_distinct(self):
        for stage in ("status-guard","status-send","status-receive","worn-guard","worn-send"):
            f=FreshScout()
            f.setUp()
            if stage.endswith("guard"):
                f.peer.quiet=Mock(side_effect=[True]+([True] if stage=="worn-guard" else [])+[False])
            if stage.endswith("send"):
                f.peer.send=Mock(side_effect=([None] if stage=="worn-send" else [])+[OSError("private")])
            if stage=="status-receive":
                f.peer.receive=Mock(side_effect=TimeoutError("private"))
            result=f.operate()
            self.assertEqual((result["issue"],result["owner_step"]),("owner",stage))
            self.assertNotIn("owner_field",result)
            self.assertNotIn("private",json.dumps(result))
            f.record.assert_not_called()

    def test_setup_and_gate_rejected_before_send(self):
        self.r["pending"]=False
        self.assertEqual(self.operate()["issue"], "setup")
        self.assertFalse(self.sent)
        self.r["pending"]=True
        self.transfer["item"]="0"*64
        self.assertEqual(self.operate()["issue"], "equip")
        self.assertNotIn("scout-yes",self.sent)
        self.record.assert_not_called()

    def test_no_second_approval_after_wrong_answer_or_unknown_parent(self):
        self.answer["reply"]="No"
        result=self.operate()
        self.assertEqual(result["issue"],"confirm")
        self.assertFalse(result["measured"])
        self.assertEqual(self.sent.count("scout-yes"),1)
        self.assertIsNone(result["confirmed"])

    def test_post_evidence_cannot_be_inferred_or_reissued(self):
        self.out["after"]["no_trade"]=False
        result=self.operate()
        self.assertEqual(result["issue"],"wear")
        self.assertIs(result["measured"],False)
        self.assertIs(result["confirm_authorized"],True)
        self.assertIsNone(result["no_trade"])

    def test_new_tester_only_without_retained_actor(self):
        self.task["slot"]="eta"
        self.assertEqual(self.operate()["issue"],"scope")
        self.assertFalse(self.sent)

class TransferStops(unittest.TestCase):
    def test_exclusive_receipt_without_delivery_or_wear(self):
        for reason in ("association", "callback", "buttons", "prompt-unrelated", "incomplete", "private"):
            f=FreshScout()
            f.setUp()
            f.queue[2]=dict(event="step",issue="unverified",checkpoint="prompt",detail=reason,
                            command="accepted",page_seen=True,payload="private",page="private")
            row=f.operate()
            self.assertEqual(row["issue"],"confirm")
            self.assertEqual(row["control_step"],"terminal")
            self.assertEqual(row["transfer_checkpoint"],"prompt")
            self.assertEqual(row["transfer_command"],"accepted")
            self.assertTrue(row["transfer_page_seen"])
            self.assertNotIn("private",json.dumps(row))
            self.assertFalse(row["confirm_authorized"])
            self.assertIsNone(row["wearer_matches"])
            self.assertEqual(f.sent.count("scout-yes"),1)
            self.assertEqual(f.record.call_count,1)

    def test_post_grant_uncertainty_keeps_authorization_spent(self):
        f=FreshScout()
        f.setUp()
        f.peer.quiet=Mock(side_effect=[True, True, True, True, True, True, False])
        row=f.operate()
        self.assertTrue(row["confirm_authorized"])
        self.assertEqual(row["control_step"],"send-guard")
        self.assertEqual(f.sent.count("scout-yes"),1)
        self.assertFalse(row["measured"])
