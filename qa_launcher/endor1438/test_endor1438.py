"""No network, database or client startup. Synthetic transfer and receipt identities."""
import json
import threading
import unittest
from types import SimpleNamespace as NS
from unittest.mock import patch
import endor1438 as d
import fresh_exchange as x
import fresh_requirements as plans
import fresh_operator as host

CASE="Controller-P16-1202"

class TestEndor(unittest.TestCase):
    def test_ticket(self):
        spec=plans.requirements(CASE,{})
        self.assertEqual((spec["recipe"],spec["tester"],spec["actors"]),("endor1202","W8",1))
        for change in ({"tester":"W3"},{"recipe":"dearic1194"},{"actors":2},{"proof":{"route":"ADCBD"}}):
            self.assertRaises(ValueError,plans.requirements,CASE,change)
        self.assertEqual(host.RECIPES["endor1202"][0],"endor1438")

    def test_transfer(self):
        sha=d.digest
        permit="A766|W8|endor1202|22|a|b|c|d|1|2|100|proof"
        child=x._program([None,None,None,None,permit]).decode("ascii")
        compile(child,"channel","exec")
        self.assertIn("def channel1438(",child)
        self.assertNotIn("def channel1335(",child)
        f={}
        f["endor.out"]=a="10|11|12|0.8|"+sha(permit)
        f["endor.in"]=b=sha(a)+"|-1108|65|1624|3"
        f["endor.land"]=sha(b)
        f["read.49.json"]="previous"
        f["read.50.arm"]=f["read.50.used"]=arm="|".join(("A766",sha(permit),"d",sha("previous"),"50"))
        f["endor.back"]=req="|".join(map(sha,(a,sha(b),"previous",arm)))
        f["endor.home"]=home=sha(req)+"|10|11|12|77"
        f["endor.end"]=sha(home)
        d.check_transfer(f,permit,[10,11,12],True)
        for k in f:
            self.assertRaises((ValueError,KeyError),d.check_transfer,f|{k:"wrong"},permit,[10,11,12],True)
        self.assertRaises(ValueError,d.check_transfer,f,permit.replace("W8","W3"),[10,11,12],True)

    def test_holds(self):
        for reason in ("endor-preflight-overlap","endor-home-check-radius","other"):
            e=object.__new__(d.Exchange)
            e._lock=threading.Lock()
            e._ticket=dict(generation="G",recipe="endor1202",attempt="A")
            e._start,e._end,e._phase=1,100,"setup"
            e._actor,e._nonce,e.request_sha="2","N","R"
            raw=json.dumps(dict(e._ticket,status="hold",reason=reason,actor="2",nonce="N",
                                request_sha="R",observed_ms=3))
            e._call=lambda *args:(raw,True)
            with patch.object(x,"_ms",return_value=5):
                out=d.run({"build":"B"},None,e,None)
                self.assertEqual(out["issue"],"endor-hold-"+(reason if reason in d.PUBLIC else "unknown"))
                self.assertEqual(out["stage"],"setup")
                self.assertRaises(ValueError,e.frame,0,None)

    def test_summary(self):
        task=dict(build="1"*64,generation="2"*64)
        peer=NS()
        def frame(n,arm):
            self.assertEqual(arm,None if not n else str(n))
            u=min(n,36)/36 if n<=37 else min(n-37,11)/11
            pos=[-1108+48*u,70,1624] if n<=37 else [-1060+8*u,70,1624-12*u]
            row=dict(observed_ms=n,index=n,city=True,local=pos,world=pos)
            if n==37:row.update(body=.6,back_sight=True)
            if n==49:
                for k,id_,p in (("controller",-940748906,[-977,73,1554]),("port",6705352,[-977.59,73,1554.06])):
                    row[k]=dict(source=id_,xyz=p,city=True,circle=True,exterior=True)
            return json.dumps(row)
        def send(line):
            peer.i=json.loads(line[5:])["n"]
        def recv(*args):
            if peer.i<50:return dict(event="step",n=peer.i+1,arm=str(peer.i+1))
            points=[dict(point=k,xyz=json.loads(frame(i,str(i) if i else None))["local"],city=True)
                    for k,i in zip("ADO",(0,37,49))]
            row=json.loads(frame(49,"49"))
            return dict(event="step",report=dict(task,points=points,held=None,home=True,body=.6,backSight=True,
                controller=row["controller"],port=row["port"],pedestrianOnly=True,room=None,landings=None,
                foliage=None,placementApproved=False))
        peer.send,peer.receive=send,recv
        out=d.run(task,peer,NS(frame=frame,_start=0,_end=100),None)
        self.assertTrue(host._receipt("endor1202",out))
        self.assertEqual(len(out["frames"]),50)
        self.assertEqual(len(out["receipts"]),51)
        self.assertEqual(out["anchorComparison"]["controller"]["distance"],0)
        self.assertFalse(d.complete(out|dict(frames=out["frames"][:-1])))
        for k,v in (("controller",None),("room",True),("backSight",False),("home",False)):
            self.assertFalse(d.complete(out|dict(report=out["report"]|{k:v})))
