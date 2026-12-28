"""The real operator and private registry on a synthetic signed queue only."""
from unittest import TestCase
from unittest.mock import patch
from types import SimpleNamespace
import time
import json

import fresh_operator as op
import fresh_queue as q
import test_fresh_queue as fixtures
import test_fresh_medic
from swg_test_studio import parity
from swg_test_studio.store import read_json

CASE=fixtures.MED


class Operator(TestCase):
    def setUp(self):
        s=self.s=fixtures.Queue()
        self.addCleanup(s.doCleanups)
        s.setUp()
        s.deployment()
        self.ctx=s.ctx["W3"]
        self.offer=j=s.offer()
        self.work=s.tmp/"operator"
        self.work.mkdir(mode=0o700)
        self.route=self.enterContext(patch.object(op.fresh_create,"local_route"))
        self.local=self.enterContext(patch.object(op,"_local"))
        self.args=self.ctx,CASE,j["attempt"],self.work,s.tmp
        for obj,k,v in ((parity,"LEASE",s.tmp/"lease"),(parity,"HASHES",{}),
                        (parity,"runtime",lambda:"fake"),
                        (op.volume220,"_descriptor",lambda root:dict(generation=j["generation"]))):
            self.enterContext(patch.object(obj,k,v))
        def register(lib,data):
            return dict(status="created",verified=True,characterId="87654",created_ms=int(time.time()*1000))
        self.reg=self.enterContext(patch.object(op.fresh_create,"_invoke",side_effect=register))
        p=self.peer=test_fresh_medic.Fresh()
        self.addCleanup(p.doCleanups)
        p.setUp()
        p.arm=lambda:None
        p.process=SimpleNamespace(poll=lambda:0)
        p.exit_frame="loggedOut"
        def hello(row):
            t=row["task"]
            for m in (p.first,p.live,p.before,p.gate):
                for k in ("generation","attempt","scope"):
                    if k in m:
                        m[k]=t[k]
        p.observe=hello
        self.enterContext(patch.object(op.fresh_exchange,"Exchange",return_value=p))
        self.enterContext(patch.object(op,"_peer",return_value=p))
        self.enterContext(patch("fresh_peer._end",return_value=True))
        self.enterContext(patch.object(op.fresh_input,"select",return_value={}))
        original=q.record
        def record(*args):
            signed=original(*args)
            p.record(*args[-2:])
            return signed
        self.enterContext(patch.object(q,"record",side_effect=record))

    def test_unavailable_udp_keeps_same_attempt_unspent(self):
        self.route.side_effect=ValueError("local-udp-denied")
        with self.assertRaisesRegex(ValueError,"local-udp-denied"):
            op.run(*self.args)
        self.assertEqual(q.status(self.ctx,CASE),[self.offer])
        self.assertFalse(self.reg.called)
        self.assertFalse(list(self.work.iterdir()))

    def test_driver_mismatch_cannot_spend_the_offer_or_create_any_actor(self):
        from fresh_peer import _grant
        with q.transaction(*self.ctx) as (_,state):
            grant=_grant(state,state["fresh766"][CASE])
        owner={"operation":"a"*32}
        other=dict(grant,attempt="b"*32,locks=["slot:qa10"])
        for conflict,reason in ((dict(other,group="c"*64),"different-driver-group"),
                                (dict(other,attempt=grant["attempt"]),"held-driver-resource"),
                                (dict(other,locks=grant["locks"]),"held-driver-resource"),
                                (dict(other,world=True),"held-driver-resource")):
            with self.subTest(conflict=reason):
                op.driver_claim.enter(parity.LEASE,owner,conflict,{},[])
                before=op.driver_claim.manifest(parity.LEASE)
                with self.assertRaisesRegex(ValueError,reason):
                    op.run(*self.args)
                self.assertEqual(before,op.driver_claim.manifest(parity.LEASE))
                self.assertEqual(q.status(self.ctx,CASE),[self.offer])
                self.assertFalse(self.reg.called)
                self.assertFalse(list(self.work.iterdir()))
                op.driver_claim.leave(parity.LEASE,owner,conflict["attempt"])
        op.driver_claim.enter(parity.LEASE,owner,other,{},[])
        before=op.driver_claim.manifest(parity.LEASE)
        self.assertTrue(op.run(*self.args)["exit"]["ordinary_logout"])
        self.assertEqual(op.driver_claim.manifest(parity.LEASE),before)
        op.driver_claim.leave(parity.LEASE,owner,other["attempt"])

    def test_login_rejection_can_replace_only_on_a_corrected_revision(self):
        self.reg.side_effect=lambda a,b:dict(status="blocked",reason="login-rejected")
        out=op.run(*self.args)
        self.assertEqual(out["issue"],"creation-login-rejected")
        self.assertFalse(out["exit"]["world_entered"])
        q.collect(self.s.w1,CASE,out["expected"],"partial","No character creation packet")
        self.assertRaises(ValueError,q.corrected,self.s.w1,CASE,out["expected"])
        self.s.code.return_value="c"*64
        new=q.corrected(self.s.w1,CASE,out["expected"])
        self.assertNotEqual(new["attempt"],out["attempt"])
        self.assertRaises(ValueError,op.run,*self.args)
        self.assertEqual(self.reg.call_count,1)

    def test_real_operator_single_measurement(self):
        out=op.run(*self.args)
        self.assertEqual(out["status"],"submitted")
        with q.transaction(*self.ctx) as (_,state):
            j=state["fresh766"][CASE]
            result=read_json(self.ctx[0]/j["report"]["path"])["result"]
            self.assertTrue(result["measured"],result)
            self.assertEqual(result["observation"]["measurement"]["delta"],dict(healthSpent=1100,actionGained=1000))
            self.assertTrue(j["exit"]["ordinary_logout"])
            self.assertEqual(state["jobs"],self.s.pre)
            self.assertNotIn("87654",json.dumps(j))
        self.assertRaises(ValueError,op.run,*self.args)
        self.assertEqual(self.reg.call_count,1)
        self.assertFalse(parity.LEASE.exists())
        q.collect(self.s.w1,CASE,out["expected"],"pass","Single rank one cast met both quantities.")

    def test_lost_send_never_creates_a_replacement(self):
        self.peer.block="lost"
        out=op.run(*self.args)
        with q.transaction(*self.ctx) as (_,state):
            j=state["fresh766"][CASE]
            self.assertTrue(j["action"],out)
            self.assertFalse(j["driver_active"])
        q.collect(self.s.w1,CASE,out["expected"],"partial","No current result after authorization")
        self.s.code.return_value="c"*64
        self.assertRaises(ValueError,q.corrected,self.s.w1,CASE,out["expected"])

    def test_no_profile_when_creation_uncertain(self):
        self.reg.side_effect=lambda a,b:dict(status="uncertain",reason="roster")
        out=op.run(*self.args)
        self.assertEqual(out["issue"],"creation-roster")
        self.assertFalse((self.work/("fresh-"+out["attempt"])/"qa01.json").exists())
        self.assertEqual(self.peer.log,[])


    def test_refused_terminal_before_birth_leaves_unspent_offer(self):
        self.local.side_effect=ValueError("no foreground")
        self.assertRaises(ValueError,op.run,*self.args)
        self.assertEqual(q.status(self.ctx,CASE),[self.offer])
        self.assertFalse(self.reg.called)
        self.assertFalse(parity.LEASE.exists())

class WorldEvents(TestCase):
    def test_unexpected_event_is_scoped_to_startup(self):
        class Base:
            matched_clocks=0
            def receive(self,event,timeout):
                if self.item not in event: raise ValueError("invalid")
                return {"event":self.item,"reason":getattr(self,"reason","private"),"payload":"unavailable"}
        class Peer(op._WorldFrames,Base): pass
        p=Peer()
        p.item="loading"
        self.assertEqual(p.receive("loading")["event"],"loading")
        p.item="failed"
        with self.assertRaises(ValueError):p.receive("ready")
        self.assertEqual((p.world_expected,p.world_received),("ready","failed"))
        self.assertEqual(p.world_stop,"other")
        p.reason="placement"
        with self.assertRaises(ValueError):p.receive("reply")
        self.assertEqual(p.world_stop,"placement")
        p.item="sensitive"
        with self.assertRaises(ValueError):p.receive("ready")
        self.assertEqual(p.world_received,"unknown")
        self.assertNotIn("unavailable",vars(p).values())
        p.matched_clocks=2
        p.item="step"
        self.assertEqual(p.receive("step")["event"],"step")

    def test_ended_child_drains_after_broken_pipe(self):
        import fresh_peer
        def closed(line):raise BrokenPipeError()
        p=SimpleNamespace(record=lambda *a,**kw:None,send=closed,buffer=b"",
             process=SimpleNamespace(returncode=1,communicate=lambda **kw:(b'{"event":"disconnected"}',None)))
        self.assertFalse(fresh_peer._end(p))
        self.assertEqual(p.exit_frame,"disconnected")
