"""Only the literal A766 private file protocol on temporary synthetic folders."""
from unittest import TestCase
import json
import exchange838 as c
import fresh_exchange as x
import test_fresh_exchange


class Lanes(TestCase):
    def setUp(self):
        f=self.f=test_fresh_exchange.FreshExchange()
        self.addCleanup(f.doCleanups)
        f.setUp()

    def lane(self,pair=False,other=False):
        f=self.f
        p=dict(f.p,characterId="333" if other else "222")
        if other:
            p["username"]="qa"+"7"*13
        t=dict(f.t,id="Controller-P09-400" if pair else "Controller-P09-68",
               role="partner" if other else "actor",slot="qa02" if other else "qa01",
               tester="W2" if pair else "W7",recipe="burst400" if pair else "cache68imperial",
               profession="medic_1a" if pair and not other else None)
        b=dict(f.b,profile=x.fingerprint(p),slot=t["slot"],
               actor="actor_"+x.fingerprint(["object",p["characterId"]]),
               account="account_"+x.fingerprint(["user",p["username"]]))
        return c.Lane(t,p,b,f.guard)

    def emit(self,lane,name,**change):
        self.f.folder=self.f.root/"studioAuto766"/lane._actor
        row=dict(status="ready",actor=lane._actor,attempt=lane._ticket["attempt"],
                 recipe=lane._ticket["recipe"],generation=lane._ticket["generation"],
                 nonce=lane._nonce,request_sha=lane.request_sha,observed_ms=x._ms())
        if name in c.ACTIVE:
            self.f.write(name+".used",lane._arm)
            row.update(arm_sha=x._sha(lane._arm),peer_sha=lane._arm.split("|")[-1])
        elif name=="setup":
            self.f.write("setup.used",lane._permit)
        row.update(change)
        raw=json.dumps(row,separators=(",",":"))
        self.f.write(name+".json",raw)
        return raw

    def setup(self,lane):
        lane.arm()
        self.assertEqual(lane.member()["permit_sha"],lane.request_sha)
        raw=self.emit(lane,"setup")
        self.assertEqual(lane.receive("setup"),raw)
        return raw

    def cave(self,lane):
        return "|".join(("C838",lane.request_sha,lane._nonce,"cave",lane.setup_sha,
                         "1f08","0007","a"*64))

    def walk(self,lane):
        def reply():
            path=self.f.folder/"read.1.arm"
            out=path.with_suffix(".json")
            if path.exists() and not out.exists():
                self.f.write(out.name,json.dumps(dict(status="ready",recipe=lane._ticket["recipe"],
                    actor=lane._actor,nonce=lane._nonce,request_sha=lane.request_sha,
                    generation=lane._ticket["generation"],attempt=lane._ticket["attempt"],
                    index=1,read_sha=x._sha(path.read_text()),scene="tatooine",parent="0",yaw=0,
                    observed_ms=x._ms(),posture=0,local=[1,2,3],world=[1,2,3])))
        self.f.respond=reply
        self.assertRaises(ValueError,lane.self,2)
        self.assertEqual(lane.self(1)["world"],[1,2,3])
        self.assertRaises(ValueError,lane.self,1)

    def test_two_exact_arms_and_ordered_return(self):
        lane=self.lane()
        self.setup(lane)
        self.walk(lane)
        first=self.cave(lane)
        lane.publish("cave",first)
        self.assertRaises(ValueError,lane.publish,"cave",first)
        self.assertRaises(ValueError,lane.self,2)
        raw=self.emit(lane,"cave")
        self.assertEqual(lane.receive("cave"),raw)
        second="|".join(("C838",lane.request_sha,lane._nonce,"return",x._sha(raw),
                         "1e08","0107","b"*64))
        lane.publish("return",second)
        raw=self.emit(lane,"return")
        self.assertEqual(lane.receive("return"),raw)
        self.assertRaises(ValueError,lane.publish,"return",second)

    def test_refuse_other_generation_and_spent_attempt(self):
        lane=self.lane()
        self.assertRaises(ValueError,c.Lane,dict(lane._ticket,generation=c.M820),*lane._inputs[1:],self.f.guard)
        lane.arm()
        self.emit(lane,"setup",nonce="1"*32)
        self.assertRaises(ValueError,lane.receive,"setup")
        self.assertRaises(ValueError,lane.receive,"setup")
        self.assertRaises(ValueError,self.lane().arm)

    def test_changed_predecessor_and_no_partial_reuse(self):
        lane=self.lane()
        self.setup(lane)
        (self.f.folder/"setup.json").write_text("{}")
        self.assertRaises(ValueError,lane.publish,"cave",self.cave(lane))
        self.assertFalse((self.f.folder/"cave.arm").exists())
        self.assertRaises(ValueError,lane.publish,"cave",self.cave(lane))

    def test_bad_masks_and_missing_used(self):
        lane=self.lane()
        self.setup(lane)
        self.assertRaises(ValueError,lane.publish,"cave",self.cave(lane).replace("1f08","1e08"))
        self.assertFalse((self.f.folder/"cave.arm").exists())

    def test_missing_used_never_proves_delivery(self):
        lane=self.lane()
        lane.arm()
        self.f.write("setup.json",'{"status":"ready"}')
        self.assertRaises(ValueError,lane.receive,"setup")

    def test_both_participants_both_ready_medic_only_go_and_real_ends(self):
        m,a=self.lane(True),self.lane(True,True)
        from test_burst_chain838 import journal838,fields838
        mr,ar=self.setup(m),self.setup(a)
        members=dict(actor=m.member(),partner=a.member())
        actors=[m._actor,a._actor]
        for t in (m,a):
            t.pair(members)
        for step,go,end,n in [("inside","goin","endin",1),("outside","goout","endout",2)]:
            arm="|".join(("B838",m.request_sha,a.request_sha,step,x._sha(mr),x._sha(ar),str(n),"4"*64))
            for t in (m,a):
                self.assertEqual(t.publish(step,arm),x._sha(arm))
            if n==1:
                inside=arm
                start=x._ms()
                files=journal838(actors,inside,now=start)
            else:
                files=journal838(actors,inside,arm,now=(start,x._ms()))
            for t in (m,a):
                self.f.folder=self.f.root/"studioAuto766"/t._actor
                for k,v in files.items():
                    if not (self.f.folder/k).exists():
                        self.f.write(k,v)
            mready=self.emit(m,step,**fields838(actors,arm,files))
            aready=self.emit(a,step,**fields838(actors,arm,files))
            ready=self.emit(m,go)
            self.assertEqual(m.receive(step),mready)
            self.assertEqual(a.receive(step),aready)
            self.assertRaises(ValueError,a.receive,go)
            self.assertRaises(ValueError,m.receive,end)
            self.assertEqual(m.receive(go),ready)
            mr,ar=self.emit(m,end),self.emit(a,end)
            self.assertEqual(m.receive(end),mr)
            self.assertEqual(a.receive(end),ar)
