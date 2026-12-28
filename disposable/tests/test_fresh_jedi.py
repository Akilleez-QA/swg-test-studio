"""Isolated synthetic transcripts. No service, sockets, actors or active grants."""
import json
import unittest
from unittest.mock import Mock,patch
import test_fresh_exchange as fixtures

import fresh_jedi as j
from swg_test_studio.pull_board import fingerprint


class Pair(unittest.TestCase):
    def setUp(self):
        f=self.f=fixtures.FreshExchange()
        self.addCleanup(f.doCleanups)
        f.setUp()
        f.inputs("Controller-P02-89",actor="83002846846378915")
        f.ex.arm()
        self.ready=f.receipt()
        self.task=dict(id=f.t["id"],mode="jedi89",kind="ordinary",scope766="C766AUTO",plan_kind="protocol",
            setup=f.t["setup"],slot=f.t["slot"],scope=f.t["authorization_sha"],tester=f.t["tester"],
            generation=f.t["generation"],attempt=f.t["attempt"],build=f.t["build"],expires=f.t["expires"],
            player_utility="f"*64,profile=f.b["profile"],actor_binding=f.b["actor"][6:],scene="tatooine",digest="e"*64)
        self.sent=[]
        self.steps=[]
        self.adjust=None
        self.error=None
        self.responses=[]
        self.now=j.fresh._ms()
        self.peer=Mock(matched_clocks=2)
        self.peer.send.side_effect=self.send
        self.peer.receive.side_effect=lambda *a:self.responses.pop(0)

    def send(self,line):
        prefix,raw=line.split(" ",1)
        r=json.loads(raw)
        if prefix=="jedi-yes":
            self.assertEqual({k:r[k] for k in self.gate},self.gate)
            self.sent.append(r["action"])
            self.responses.append(dict(event="step",sent=True,sequence=r["sequence"]))
            return
        self.assertEqual(prefix,"next")
        op=r["op"]
        if op=="ready501":
            v=dict(ordinary=True,ready=True,stopped=False)
        elif op=="clear501":
            v=dict(ordinary=True,clear=True,stopped=False)
        elif op=="target501":
            self.assertEqual(r["npc"],self.ready["npc"])
            self.assertEqual(r["weapon"],self.ready["weapon"])
            self.assertEqual(r["site"]["actorHealth"],self.ready["actorHealth"])
            v=dict(bound=True)
        elif op=="pair501":
            v=dict(pair=True)
        elif op=="compare501":
            v=dict(bound=True)
        elif op=="status":
            v={k:k!="stopped" for k in j.wire.STATUS}
        elif op=="attack":
            label=list(j._STEPS)[len(self.sent)]
            act=j._STEPS[label]
            self.gate=dict(actor=self.ready["actor"],npc=self.ready["npc"],weapon=self.ready["weapon"],
                           action=act,scope=j._scope(self.task,label),actionCrc=j.wire.CRC[act],
                           sequence=0x40000001+len(self.sent))
            self.responses.append(dict(self.gate,event="jedi_gate"))
            return
        elif op=="observe":
            ack=dict(kind="command",sequence=self.gate["sequence"],actor=self.gate["actor"],result=0)
            v=dict(self.gate,ack=ack,fault=None,sent=True,displays=[])
        else:
            raise AssertionError(op)
        self.responses.append(dict(event="step",**v))

    def hits(self,fields):
        base=fields["scope"]==j._scope(self.task,"base")
        extra=dict(critical_chance=3.5 if base else 4.5,critical_line=0 if base else 1,
            damage_line=0 if base else 2,pre_multiplier=235,lo_exclusive=42,
            hi_inclusive=77 if base else 87,expertise_sum=0 if base else 2,
            multiplier=1.0 if base else 1.02,critical_decrease=0,auto_aim=False)
        def hit(i):
            return dict(action=fields["action"],invocation=11+len(self.sent),ms=fields["start_ms"]+500,
                        roll=i,phase="direct",direction="outgoing",success=True,damage=156,elemental=0,
                        hate_before=i*156,hate_after=(i+1)*156,listed_before=i>0,listed_after=True,
                        isolated=None,critical=False,tethered=False,qa89=dict(extra))
        data={k:fields[k] for k in ("actor","weapon","npc","scope")}
        data["hits"]=[hit(i) for i in range(1 if fields["action"]=="fs_dm_1" else 3)]
        if self.adjust:
            self.adjust(data)
        return json.dumps(data)

    def perform(self):
        io=Mock()
        io.origin=None
        def arm(fields):
            self.fields=fields
            return fingerprint(fields)
        io.arm.side_effect=arm
        io.collect.side_effect=lambda *a:self.hits(self.fields)
        io.now.side_effect=lambda:self.now
        def pause(n):
            self.now+=int(n*1000)
        def decision(step,data):
            self.steps.append(step)
            if step=="bonus":
                self.f.reply_once("bonus")
            return fingerprint(data)
        # Mock only the J442 clock and read. Use the full synthetic setup and bonus exchange.
        def acquire(task,exchange):
            io.origin=exchange.binding()
            return io
        with patch.object(j,"_Windows",side_effect=acquire), patch.object(j.time,"sleep",side_effect=pause):
            return j.run(self.task,self.peer,self.f.ex,decision)

    def test_three_genuine_receipt_shapes_one_bonus_and_no_threat(self):
        out=self.perform()
        self.assertIsNone(out["issue"],out)
        self.assertEqual(self.sent,["fs_flurry_1","fs_dm_1","fs_flurry_1"])
        self.assertEqual(self.steps,["base","bonus","strike","flurry"])
        self.assertTrue(out["measured"])
        self.assertFalse(out["threat_measured"])
        self.assertEqual(out["comparison"]["damage_lines"],[[0,0,0],[2],[2,2,2]])
        self.assertIs(out["windows"][2]["effective_visibility"],True)
        self.assertIs(out["windows"][2]["setup_sight"],False)
        self.assertEqual(out["comparison"]["critical_delta"],[1,1,1])
        self.assertTrue(out["comparison"]["critical_once"])
        self.assertNotIn(self.ready["actor"],json.dumps(out))
        self.assertNotIn(self.f.p["username"],json.dumps(out))
        self.peer.close.assert_not_called()
        self.assertEqual(self.responses,[])

    def test_duplicate_roll_cannot_advance(self):
        self.adjust=lambda d:d["hits"][1].update(roll=0)
        out=self.perform()
        self.assertEqual(out["issue"],"base-join")
        self.assertEqual(self.steps,["base"])
        self.assertFalse(out["measured"])
        self.assertTrue(out["windows"][0]["retired"])

    def test_mismatch_after_strike_preserves_earlier_measurements(self):
        def drift(d):
            if len(self.sent)==3:
                d["npc"]="87654"
        self.adjust=drift
        out=self.perform()
        self.assertFalse(out["measured"])
        self.assertEqual(out["issue"],"flurry-join")
        self.assertTrue(out["windows"][1]["observation"]["measured"])
        self.assertEqual(len(self.sent),3)

    def test_nullable_or_missing_is_not_a_measurement(self):
        self.adjust=lambda d:d["hits"][0]["qa89"].update(critical_chance=None)
        out=self.perform()
        self.assertFalse(out["measured"])
        self.assertEqual(out["issue"],"measurement")
        self.assertIsNone(out["windows"][0]["observation"]["hits"][0]["qa89"]["critical_chance"])

    def test_actual_unexpected_values_are_observations(self):
        self.adjust=lambda d:d["hits"][0]["qa89"].update(expertise_sum=7)
        out=self.perform()
        self.assertTrue(out["measured"])
        self.assertFalse(out["comparison"]["single_application"])

    def test_miss_preserved_but_not_counted_as_damage(self):
        def miss(d):
            if len(d["hits"])==3:
                h=d["hits"][0]
                h.update(success=False,damage=0)
                h["qa89"].update({k:None for k in j._DAMAGE})
        self.adjust=miss
        out=self.perform()
        self.assertTrue(out["measured"])
        self.assertFalse(out["windows"][0]["observation"]["hits"][0]["success"])
        self.assertEqual(out["comparison"]["damage_lines"],[[0,0],[2],[2,2]])

    def test_clipped_interval_not_measured(self):
        self.adjust=lambda d:d["hits"][0]["qa89"].update(hi_inclusive=44)
        out=self.perform()
        self.assertFalse(out["measured"])
        self.assertFalse(out["comparison"]["unclipped"])

    def test_wrong_actor_never_reserves(self):
        self.task["actor_binding"]="d"*64
        self.assertEqual(self.perform()["issue"],"setup")
        self.assertFalse(self.steps or self.sent)

    def test_window_only_isolated_fixed_leaves(self):
        # Fake volume invokes only the isolated pure Python child in a temp directory.
        self.assertIs(j.volume220.subprocess,self.f.channel)
        self.f.ex.setup()
        io=j._Windows(self.task,self.f.ex)
        folder=self.f.root/"studioJedi442"
        folder.mkdir(mode=0o700)
        start=io.now()
        fields=dict(ticket="89",scope=j._scope(self.task,"base"),actor=self.ready["actor"],
                    npc=self.ready["npc"],weapon=self.ready["weapon"],action="fs_flurry_1",
                    start_ms=start,end_ms=start+1000,build=self.task["build"])
        # Drive only the synthetic child's time. Exercise both sides of
        # expiry without coupling the result to the host scheduler.
        def at(ms):
            stamp="now = int(time.time()*1000)"
            self.assertEqual(j._CHILD.count(stamp),1)
            return patch.object(j,"_CHILD",j._CHILD.replace(stamp,"now = "+str(ms)))
        with at(start):
            permit=io.arm(fields)
        leaf=folder/(fields["scope"]+".hits.json")
        leaf.write_text(self.hits(fields))
        leaf.chmod(0o600)
        with at(fields["end_ms"]-1),self.assertRaises(ValueError):
            io.collect(permit,fields["scope"])
        with at(fields["end_ms"]):
            self.assertEqual(io.collect(permit,fields["scope"]),leaf.read_text())
            self.assertTrue((folder/(fields["scope"]+".permit")).is_file())
            self.assertFalse((self.f.root/"studioJedi501").exists())
            with self.assertRaises(ValueError):
                io.collect(permit,fields["scope"])
