"""Synthetic projected receipts only. No real files, transport, authority or peer."""
import json
from unittest import TestCase
from hashlib import sha256
from steps825 import Steps825

def h(s):
    return sha256(s.encode()).hexdigest()

class Sequence(TestCase):
    def make(self, mutate=None):
        self.now, self.log, self.deny = 1900000000000, [], None
        self.t = t = dict(id="Controller-P09-400", tester="W2", scene="tatooine", generation=h("gen"),
                          authorization_sha=h("authority"), attempt="d"*32, bindings={}, births={}, profiles={})
        self.members = members = {}
        for i, k in enumerate(("actor","partner")):
            ident = str(i+77)
            t["bindings"][k] = slot = "qa0"+str(i+1)
            t["profiles"][k] = dict(characterId=ident)
            t["births"][k] = dict(slot=slot,actor=h("actor"+k),account=h("account"+k),profile=h("profile"+k),
                                  attempt=t["attempt"],status="created",roster_confirmed=True,created_ms=self.now-20000)
            members[k] = dict(actor=ident, recipe="burst400", tester="W2", generation=t["generation"],
                              attempt=t["attempt"], nonce="ab"[i]*32, permit_sha=h(k), proof_sha=h(k+"proof"),
                              issued_ms=self.now-1000+i, expires_ms=self.now+179000-i, created_ms=self.now-20000)
        if mutate:
            mutate(t, members)
        def verify(stage, data):
            self.log.append((stage, data))
            return stage != self.deny
        self.p = Steps825(t,members,verify,lambda:self.now)
        self.casts = []


    def encode(self,k,**kwargs):
        m = self.members[k]
        return json.dumps(dict(status="ready",recipe="burst400",generation=self.t["generation"],
                               actor=m["actor"],attempt=self.t["attempt"],nonce=m["nonce"],
                               observed_ms=self.now,request_sha=m["permit_sha"],**kwargs),separators=(",",":"))

    def setup(self):
        self.parents = {k:self.encode(k,paired=True) for k in self.members}
        self.p.setup(self.parents)
        self.ended = "-"

    def launch(self, outside=False):
        self.seq = 0x40000040 if outside else 0x40000020
        phase = "outside" if outside else "inside"
        prior = h("previous "+phase)
        peer = h("peer "+phase)
        arm = self.p.arm(self.seq, peer)
        self.assertEqual(arm, f'B838|{h("actor")}|{h("partner")}|{phase}|{h(self.parents["actor"])}|{h(self.parents["partner"])}|{self.seq}|{peer}')
        pair = h("B825|"+h("actor")+"|"+h("partner")+"|2484|4775")
        i,step,d = (11,"ready-out",20) if outside else (6,"ready-in",10)
        self.link = dict(sequence=self.seq, arm_sha=h(arm), peer_sha=peer)
        self.r = dict(self.link,medic="77", ally="78",medic_xyz=[2484,2,4775],ally_xyz=[2484,2,4775+d],
                      prior=prior,ended=self.ended,pair=pair,step=step,
                      intent=h(f"{pair}|{i}|{step}|{prior}|{self.ended}"),
                      command="me_hot_ae_1",rank=1,action=900,distance=d,radius=15,max_range=48,
                      medic_max=1800,ally_max=1810,medic_health=1080,ally_health=1090,
                      medic_health_regen=0,ally_health_regen=0)

    def ready(self,adjust=None):
        self.replies = {k:self.encode(k,**self.r) for k in self.members}
        go = dict(sequence=self.seq,arm_sha=self.link["arm_sha"],
                  medic_ready_sha=h(self.replies["actor"]),ally_ready_sha=h(self.replies["partner"]))
        if adjust: adjust(self.replies,go)
        text = self.encode("actor",**go)
        r = self.p.ready(self.replies,text.encode("ascii"))
        self.assertEqual(r["receipt_sha"],h(text))
        self.assertEqual(r["go"],go)
        self.assertEqual((r["issued_ms"],r["expires_ms"]),(self.now-999,self.now+178999))
        self.assertEqual(r["ended"],self.ended)

    def close(self,change=None):
        first = not self.casts
        coverage = dict(kind="coverage",sequence=self.seq, generation=self.t["generation"],scene="tatooine",
                        crc=1120184167,caster="77",selected="78",preArea="78",friendlyEligible=True,
                        complete=True,noOtherHealing=True,terminated=True,lineOfSight=True,
                        applied=["77","78"] if first else ["77"],radius=15,maxRange=48,distance=10 if first else 20)
        if change: coverage.update(change)
        self.parents = {k:self.encode(k,parent_sha=h(text),coverage=coverage,**self.link)
                        for k,text in self.replies.items()}
        proof = self.p.end(self.parents)
        self.assertEqual(proof["server"],coverage)
        if first:
            self.ended = h("E838|"+h(self.parents["actor"])+"|"+h(self.parents["partner"]))
            self.assertEqual(proof["ended"],self.ended)
        self.casts.append(dict(sequence=self.seq,complete=True,command="me_hot_ae_1",limitations=[],
                               selected="ally",pre_area="ally",applied=["medic","ally"] if first else ["medic"],
                               excluded=[] if first else ["ally"]))
        n = len(self.casts)
        return dict(stage="outside" if first else "done",measured=not first, issue=None, issue_uncertain=False,
                    attempted=n, sent=n, casts=self.casts)

    def test_chain(self):
        self.make()
        self.setup()
        for outside in (False,True):
            self.launch(outside)
            self.ready()
            self.p.complete(self.close())
        self.assertEqual([x[0] for x in self.log],["bind","setup"]+["consume-arm","ready","end","complete"]*2)
        with self.assertRaises(ValueError):
            self.p.arm(0x40000060,h("third"))

    def test_original_windows_bind_both_scopes(self):
        for update in [dict(actor="77"),dict(nonce="a"*32),dict(permit_sha=h("actor")),
                       dict(proof_sha=h("actorproof")),dict(generation=h("next")),dict(tester="W3"),
                       dict(issued_ms=1900000000001),dict(expires_ms=1900000180000)]:
            with self.assertRaises(ValueError):
                self.make(lambda t,m:m["partner"].update(update))
        self.make()
        self.setup()
        self.now += 178999
        with self.assertRaises(ValueError):
            self.launch()

    def test_no_reissue_for_lost_or_refused_dispatch(self):
        for denied in ("consume-arm",None):
            self.make()
            self.setup()
            self.deny = denied
            if denied:
                with self.assertRaises(ValueError): self.launch()
            else:
                self.launch()
            self.deny = None
            with self.assertRaises(ValueError): self.launch()
            self.assertEqual(sum(stage=="consume-arm" for stage,_ in self.log),1)

    def test_setup_corruption(self):
        for change in [lambda s:s+'\n',lambda s:s.replace('"ready"','"hold"'),
                       lambda s:s.replace('"paired":true','"paired":true,"paired":false'),
                       lambda s:s.replace('"actor":"78"','"actor":"77"'),
                       lambda s:s.replace('1900000000000','1900000000001'),
                       lambda s:s.replace(h("partner"),h("actor"))]:
            self.make()
            with self.assertRaises(ValueError):
                self.p.setup({k:change(self.encode(k,paired=True)) if k=="partner"
                              else self.encode(k,paired=True) for k in self.members})

    def test_real_ready_intent_geometry_and_go(self):
        for change in [dict(prior=h("other")),dict(intent=h("wrong")),dict(ended=h("early")),
                       dict(pair=h("another")),dict(medic_health=1100),dict(ally_xyz=[2484,2,4795]),
                       dict(action=674),dict(ally_health_regen=1),dict(sequence=123)]:
            self.make()
            self.setup()
            self.launch()
            self.r.update(change)
            with self.assertRaises(ValueError): self.ready()
        for change in [lambda r,g:g.update(sequence=1),lambda r,g:g.update(ally_ready_sha=h("old")),
                       lambda r,g:g.update(arm_sha=h("unrelated")),lambda r,g:r.update(partner=r["actor"])]:
            self.make()
            self.setup()
            self.launch()
            with self.assertRaises(ValueError): self.ready(change)

    def test_no_outside_on_incomplete_or_conflicting_first_coverage(self):
        for change in [dict(selected="77"),dict(preArea="77"),dict(noOtherHealing=False),
                       dict(sequence=32),dict(terminated=False),dict(applied=["77"]),{}]:
            self.make()
            self.setup()
            self.launch()
            self.ready()
            with self.assertRaises(ValueError):
                report = self.close(change)
                if not change: report["issue_uncertain"] = True
                self.p.complete(report)
            with self.assertRaises(ValueError): self.launch(True)

    def test_cannot_arm_outside_before_matching_both_ends_and_client(self):
        for mode in ("ready","pending","reused","rejected","wrong-parent","missing-expiry"):
            self.make()
            self.setup()
            self.launch()
            self.ready()
            if mode=="wrong-parent":
                self.replies["actor"] = self.replies["partner"]
                with self.assertRaises(ValueError): self.close()
                continue
            if mode!="ready":
                report = self.close()
                if mode!="pending": self.p.complete(report)
            if mode=="reused":
                with self.assertRaises(ValueError): self.p.arm(self.seq,h("new"))
            elif mode=="missing-expiry":
                self.ended = h("substitute")
                self.launch(True)
                with self.assertRaises(ValueError): self.ready()
            else:
                if mode=="rejected": self.deny="consume-arm"
                with self.assertRaises(ValueError): self.launch(True)
