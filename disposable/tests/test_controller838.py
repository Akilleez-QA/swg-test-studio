"""Synthetic B838 envelopes. No clients, files, network or board."""
from copy import deepcopy
from hashlib import sha256
import json
from unittest import TestCase
from unittest.mock import patch

from controller838 import Pair838
from steps825 import KEYS, CRC, COMMAND


def h(value):
    return sha256(value.encode()).hexdigest()


class Memory:
    def __init__(self, fixture, role):
        self.f, self.role = fixture, role

    def pair(self, members):
        self.limit = 0

    def chain(self):
        return tuple(range(self.limit))

    def member(self):
        return deepcopy(self.f.members[self.role])

    def publish(self, name, arm):
        self.limit = 14 if name=="inside" else 24
        f = self.f
        f.assertEqual(f.records[-1][0], name)
        f.assertEqual(f.records[-1][1]["arm_sha"], h(arm))
        f.assertEqual(arm.split("|")[4:6], [h(f.previous[k]) for k in KEYS])
        f.writes.append((self.role, name, arm))
        if self.role == "partner":
            if f.fail == "publication":
                raise TimeoutError("private diagnostic")
            f.assertEqual(f.writes[-2][2], arm)
            f.ready(name, arm)
        return h(arm)

    def receive(self, name):
        return self.f.replies[self.role, name]


class Control(TestCase):
    def setUp(self):
        self.now = 1900000000000
        clock = patch("controller838._now", side_effect=lambda: self.now)
        clock.start()
        self.addCleanup(clock.stop)
        self.records, self.writes, self.casts = [], [], []
        self.replies, self.previous, self.members = {}, {}, {}
        self.fail, self.authorized, self.ended = None, True, "-"
        self.t = t = dict(id="Controller-P09-400", tester="W2", scene="tatooine", generation=h("gen"),
                          authorization_sha=h("auth"), attempt="d"*32, bindings={}, births={}, profiles={})
        for i, k in enumerate(KEYS):
            ident = str(4400330011110+i)
            t["bindings"][k] = slot = "qa0"+str(i+1)
            t["profiles"][k] = dict(characterId=ident)
            t["births"][k] = dict(slot=slot, actor=h("actor"+k), account=h("account"+k),
                                  profile=h("profile"+k), attempt=t["attempt"], status="created",
                                  roster_confirmed=True, created_ms=self.now-20000)
            self.members[k] = dict(actor=ident, recipe="burst400", tester="W2", generation=t["generation"],
                                   attempt=t["attempt"], nonce="ab"[i]*32, permit_sha=h(k), proof_sha=h(k+"proof"),
                                   issued_ms=self.now-1000+i, expires_ms=self.now+179000-i, created_ms=self.now-20000)
            self.previous[k] = self.emit(k, "setup", paired=True)
        self.m, self.a = [self.members[k]["actor"] for k in KEYS]
        self.cb = Pair838(t, {k:Memory(self,k) for k in KEYS}, lambda:self.authorized, self.record)
        self.assertIs(self.cb.handle("setup", {}), True)

    def record(self, phase, info):
        self.records.append((phase, info))
        return None if self.fail == "record" else h("auth"+phase)

    def emit(self, k, name, **fields):
        m = self.members[k]
        row = {f:m[f] for f in ("actor", "recipe", "generation", "attempt", "nonce")}
        raw = json.dumps(dict(row, status="ready", request_sha=m["permit_sha"],
                              observed_ms=self.now, **fields), separators=(",",":"))
        self.replies[k, name] = raw
        return raw

    def ready(self, phase, arm):
        n, peer = arm.split("|")[-2:]
        self.link = dict(sequence=int(n), peer_sha=peer, arm_sha=h(arm))
        pair = h("B825|"+h("actor")+"|"+h("partner")+"|2484|4775")
        i,step,d,go = (6,"ready-in",10,"goin") if phase == "inside" else (11,"ready-out",20,"goout")
        prior = h("prev"+phase)
        r = dict(self.link, medic=self.m, ally=self.a, medic_xyz=[2484,2,4775], ally_xyz=[2484,2,4775+d],
                 prior=prior, ended=self.ended, pair=pair, step=step, intent=h(f"{pair}|{i}|{step}|{prior}|{self.ended}"),
                 command=COMMAND, rank=1, action=900, distance=d, radius=15, max_range=48,
                 medic_max=1800, ally_max=1800, medic_health=1080, ally_health=1080,
                 medic_health_regen=0, ally_health_regen=0)
        self.parents = {k:h(self.emit(k, phase, **r)) for k in KEYS}
        self.emit("actor", go, sequence=int(n), arm_sha=h(arm), medic_ready_sha=self.parents["actor"],
                  ally_ready_sha=h("stale") if self.fail == "marker" else self.parents["partner"])

    def arm(self, outside=False):
        p = dict(life=1, xyz=[2484,2,4775],health=1440,maxHealth=1800,action=900,maxAction=1200,
                 revision=10,maxRevision=4,positions=2)
        fixed = dict(phase="outside" if outside else "inside", actor=self.m, target=self.a, command=COMMAND,
                     crc=CRC, sequence=0x40000040 if outside else 0x40000020, attempt=self.t["attempt"],
                     generation=self.t["generation"],scope=self.t["authorization_sha"],
                     step="ready-out" if outside else "ready-in")
        r = self.cb.handle("arm", dict(fixed, medic=p, ally=dict(p,xyz=[2484,2,4785])))
        return dict(fixed,pair=r["pair"],intent=r["intent"],receipt=r["receipt_sha"],
                    arm_sha=r["arm_sha"],peer_sha=r["peer_sha"],stamp=h("observed"))

    def finish(self, outside=False, included=False):
        phase = "outside" if outside else "inside"
        self.assertIs(self.cb.handle("issue", self.arm(outside)), True)
        both = not outside or included
        d = 20 if outside else 10
        c = dict(kind="coverage", sequence=self.link["sequence"], generation=self.t["generation"],scene="tatooine",
                 crc=CRC, caster=self.m, selected=self.a, preArea=self.a, friendlyEligible=True, complete=True,
                 noOtherHealing=True, terminated=True, lineOfSight=True, radius=15, maxRange=48,
                 applied=[self.m, self.a] if both else [self.m], distance=d)
        for k in KEYS:
            self.previous[k] = self.emit(k,"endout" if outside else "endin",
                                         parent_sha=self.parents[k],coverage=c,**self.link)
        proof = self.cb.handle("effects",dict(phase=phase))
        self.assertEqual(proof["server"], c)
        if not outside:
            self.ended = proof["ended"]
        def player(hit):
            def sample(i):
                return dict(source="owner-pool+medical+fly",elapsed_ms=30.5+i*2000,
                            health_before=1080+180*i,health_after=1260+180*i,heal_delta=180,capped=False)
            a,b = (sample(0),sample(1)) if hit else (None,None)
            return dict(before=1080,max=1800,after=1440 if hit else 1080,pool_possibly_mixed=False,
                        initial=a,tick=b,direct_initial=a,direct_later=b)
        self.casts.append(dict(window_m=d,distance_m=d,rank=1,command=COMMAND,sequence=self.link["sequence"],
                               selected="ally",pre_area="ally",applied=["medic","ally"] if both else ["medic"],
                               excluded=[] if both else ["ally"],complete=True,limitations=[],
                               players=dict(medic=player(True),ally=player(both))))
        return dict(recipe="burst400",stage="done" if outside else "outside",measured=outside,issue=None,
                    issue_uncertain=False,attempted=len(self.casts),sent=len(self.casts),casts=deepcopy(self.casts))

    def complete(self, outside=False, included=False):
        report = self.finish(outside, included)
        phase = "outside" if outside else "inside"
        ack = self.cb.handle("complete",dict(phase=phase,report=report))
        self.assertEqual(ack, dict(stage=report["stage"], measured=outside, issue=None))
        return report

    def test_both_roles_and_measured_exclusion(self):
        self.complete()
        report = self.complete(True)
        self.assertEqual(self.cb.result(report),report)
        self.assertEqual([r[0] for r in self.records], ["inside","outside"])
        self.assertEqual(len(self.writes),4)
        self.assertNotIn(self.m,json.dumps([report,self.records]))
        self.assertNotIn(self.a,json.dumps([report,self.records]))
        self.assertRaises(ValueError, self.arm, True)

    def test_unexpected_application_preserved(self):
        self.complete()
        out = self.cb.result(self.complete(True,True))
        self.assertTrue(out["measured"])
        self.assertEqual(out["casts"][-1]["excluded"],[])

    def test_signed_refusal_stops_prior_to_either_publication(self):
        self.fail = "record"
        self.assertRaises(ValueError,self.arm)
        self.assertFalse(self.writes)
        self.assertRaises(ValueError,self.arm)
        self.assertEqual(len(self.records),1)

    def test_unknown_publication_no_replay(self):
        self.fail = "publication"
        self.assertRaises(ValueError,self.arm)
        self.assertRaises(ValueError,self.arm)
        self.assertEqual(len(self.writes),2)
        self.assertFalse(self.cb.result(None)["measured"])

    def test_mismatched_go(self):
        self.fail = "marker"
        self.assertRaises(ValueError,self.arm)
        self.assertRaises(ValueError,self.arm)

    def test_target_changed_after_arm(self):
        gate = self.arm()
        self.assertRaises(ValueError,self.cb.handle,"issue",dict(gate,target=self.m))
        self.assertRaises(ValueError,self.cb.handle,"issue",gate)

    def test_member_changed_before_issue(self):
        gate = self.arm()
        self.members["actor"]["proof_sha"] = h("new")
        self.assertRaises(ValueError,self.cb.handle,"issue",gate)

    def test_guard_lost(self):
        gate = self.arm()
        self.authorized = False
        self.assertRaises(ValueError,self.cb.handle,"issue",gate)

    def test_original_deadline(self):
        gate = self.arm()
        self.now += 178999
        self.assertRaises(ValueError,self.cb.handle,"issue",gate)

    def test_issue_not_proof_of_send(self):
        self.cb.handle("issue",self.arm())
        out = self.cb.result(None)
        self.assertIsNone(out["sent"])
        self.assertTrue(out["issue_uncertain"])
        self.assertFalse(out["measured"])

    def test_second_window_blocked_on_incomplete_owner_effect(self):
        report = self.finish()
        report["casts"][0]["players"]["ally"]["tick"]["heal_delta"] = 0
        self.assertRaises(ValueError,self.cb.handle,"complete",dict(phase="inside",report=report))
        self.assertRaises(ValueError,self.arm,True)
        self.assertFalse(self.cb.result(report)["measured"])

    def test_partial_drops_unverified_payload_retains_first(self):
        earlier = self.complete()
        report = self.finish(True)
        report["casts"][-1]["players"]["medic"]["initial"]["source"] = self.m
        self.assertRaises(ValueError,self.cb.handle,"complete",dict(phase="outside",report=report))
        report["issue"] = self.a
        out = self.cb.result(report)
        self.assertEqual(out["casts"],earlier["casts"])
        self.assertNotIn(self.a,json.dumps(out))
        self.assertNotIn(self.m,json.dumps(out))
        self.assertFalse(out["measured"])

    def test_final_echo_must_be_exact(self):
        self.complete()
        report = self.complete(True)
        report["casts"][0]["selected"] = self.m
        out = self.cb.result(report)
        self.assertFalse(out["measured"])
        self.assertNotIn(self.m,json.dumps(out))
