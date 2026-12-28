"""Disposable tests only. No endpoint, connection, actual member or driver."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
import time

from swg_test_studio import parity
from swg_test_studio.pull_board import transaction
import test_intake825
import intake825 as intake
import fresh_service
import fresh_create
import fresh_queue as q
import fresh_operator as op
import phase825

BURST, CACHE = intake.BURST, intake.CACHE


class Phases(TestCase):
    def setUp(self):
        f = self.f = test_intake825.Intake()
        self.addCleanup(f.doCleanups)
        f.online = True
        f.setUp()
        self.mgr = f.w1
        self.ctx = {CACHE: f.w7, BURST: (f.s.root, "W2", f.s.keys / "W2")}
        self.root = f.s.root.parent
        self.request = {case: f.submit(case)["request_sha"] for case in self.ctx}
        self.deploy = dict(member="a"*64, marker="b"*64, player="c"*64,
                           recipes=["burst400","cache68imperial","cache68rebel"])
        self.enterContext(patch.object(fresh_service, "accepted", return_value=self.deploy))
        self.enterContext(patch.object(parity, "LEASE", self.root/"lease"))
        self.serial = 210000
        def synthetic(lib, wire):
            self.serial += 1
            return dict(status="created",verified=True,characterId=str(self.serial),
                        created_ms=int(time.time()*1000))
        self.signup = self.enterContext(patch.object(fresh_create,"_invoke",side_effect=synthetic))

    def assign(self, case):
        return q.assign(self.mgr, case, self.request[case])

    def start(self, case, offer=None):
        args = self.ctx[case],case,(offer or self.assign(case))["attempt"]
        return args,q.begin(*args)

    def birth(self, args):
        folder = self.root / args[-1]
        folder.mkdir(mode=0o700)
        result = phase825.provision(*args,folder,None)
        self.assertEqual(result["status"],"created",result)
        j = q.check(*args)
        return j,parity.profile_set(folder,list(j["bindings"].values()))

    def end(self,args,owner=None,quarantine=False):
        j=q.observed(*args,dict(issue="fixture",measured=False))
        exits={k:dict(process_ended=not (quarantine and k=="partner"),
                      ordinary_logout=False) for k in j["bindings"]}
        row=q.retired(*args,exits,owner)
        q.collect(self.mgr,args[1],row["expected"],"partial","Synthetic observation only")
        return row

    def test_no_unimplemented_member_or_other_manager(self):
        self.deploy.pop("recipes")
        for case in self.ctx:
            self.assertRaisesRegex(ValueError,"does not implement",self.assign,case)
            self.assertRaises(ValueError,q.assign,self.ctx[case],case,self.request[case])
            self.assertEqual(q.status(self.mgr,case),[])

    def test_distinct_actor_and_same_request_race(self):
        with ThreadPoolExecutor(3) as pool:
            a,b,c = pool.map(self.assign,(BURST,CACHE,BURST))
        self.assertEqual(a,c)
        self.assertEqual(len(set(a["bindings"].values())|set(b["bindings"].values())),3)
        self.assertRaises(ValueError,q.begin,self.ctx[CACHE],BURST,a["attempt"])
        with transaction(*self.mgr) as (_,s):
            self.assertEqual(q._resources(s)[0],4)  # three active plus the retained beta slot
            self.assertEqual(s["fresh825"][CACHE]["status"],"queued")

    def test_fresh_creation_rechecked(self):
        args,_=self.start(BURST)
        job,profiles=self.birth(args)
        self.assertEqual(job["stage"],"created")
        self.assertEqual(len(set(b["actor"] for b in job["births"].values())),2)
        self.assertRaises(ValueError,phase825.provision,*args,self.root/args[-1],None)
        with transaction(*self.mgr) as (_,s):
            self.assertTrue(phase825.ready(s,job))
            job["births"]["partner"]=job["births"]["actor"]
            self.assertRaises(ValueError,phase825.ready,s,job)
        self.assertEqual(self.signup.call_count,2)

    def test_imperial_must_precede_rebel_and_new_birth(self):
        args,_=self.start(CACHE)
        one,_=self.birth(args)
        self.assertEqual(one["recipe"],"cache68imperial")
        self.assertRaises(ValueError,q.assign,self.mgr,CACHE,"0"*64)
        j,profiles=one,parity.profile_set(self.root/args[-1],list(one["bindings"].values()))
        owner,guard=op.admit_profiles(args[0],j,profiles)
        self.assertTrue(guard())
        q.record(*args,"arrival",{"mask":2})
        old=self.end(args,owner)
        self.assertRaises(ValueError,self.assign,CACHE)
        offer=q.assign(self.mgr,CACHE,old["expected"])
        self.assertNotEqual(args[-1],offer["attempt"])
        self.assertEqual(q.assign(self.mgr,CACHE,old["expected"]),offer)
        args2,_=self.start(CACHE,offer)
        two,_=self.birth(args2)
        self.assertEqual(two["recipe"],"cache68rebel")
        self.assertNotEqual(one["births"]["actor"]["actor"],two["births"]["actor"]["actor"])
        self.assertEqual(two["history"][0]["previous825"]["attempt"],args[-1])
        self.assertEqual(self.f.submit(CACHE)["request_sha"],self.request[CACHE])
        with transaction(*self.mgr) as (_,s):
            s["fresh766"][CACHE]["history"][0]["previous825"]["events"].append({})
        self.assertRaises(ValueError,q.check,*args2)

    def test_same_service_two_peers_one_member_and_independent_solo(self):
        pair,_=self.start(BURST)
        solo,_=self.start(CACHE)
        j,profiles=self.birth(pair)
        k,one=self.birth(solo)
        self.assertRaises(ValueError,op.admit_profiles,pair[0],j,one)
        lost=deepcopy(profiles)
        del lost[j["bindings"]["partner"]]
        self.assertRaises(ValueError,op.admit_profiles,pair[0],j,lost)
        with patch.object(parity,"stamp",return_value={}):
            po,pg=op.admit_profiles(pair[0],j,profiles)
            so,sg=op.admit_profiles(solo[0],k,one)
        self.assertTrue(pg() and sg())
        self.assertEqual(len(op.driver_claim.manifest(parity.LEASE)["members"]),2)
        self.assertRaises(ValueError,q.record,*pair,"outside",{})
        q.record(*pair,"inside",{"fixture":1})
        self.assertRaises(ValueError,q.record,*pair,"inside",{})
        q.record(*pair,"outside",{"fixture":2})
        self.assertTrue(pg())
        row=self.end(pair,po)
        self.assertRaises(ValueError,q.corrected,self.mgr,BURST,row["expected"])
        self.assertTrue(sg())
        self.assertEqual(len(op.driver_claim.manifest(parity.LEASE)["members"]),1)
        self.end(solo,so)
        self.assertFalse(parity.LEASE.exists())

    def test_setup_correction_requires_changed_support_and_zero_actions(self):
        args,_=self.start(BURST)
        self.birth(args)
        row=self.end(args)
        self.assertRaises(ValueError,q.corrected,self.mgr,BURST,row["expected"])
        self.deploy["member"]="f"*64
        retry=q.corrected(self.mgr,BURST,row["expected"])
        self.assertNotEqual(args[-1],retry["attempt"])
        self.assertEqual(set(retry["bindings"]),{"actor","partner"})
        self.assertRaises(ValueError,q.begin,*args)

    def test_unresolved_peer_preserves_both_and_other_work_moves(self):
        args,_=self.start(BURST)
        j,profiles=self.birth(args)
        owner,_=op.admit_profiles(args[0],j,profiles)
        row=self.end(args,owner,True)
        self.assertEqual(row["status"],"quarantined")
        self.assertRaises(ValueError,q.corrected,self.mgr,BURST,row["expected"])
        next_job=self.assign(CACHE)
        self.assertTrue(set(next_job["bindings"].values()).isdisjoint(j["bindings"].values()))
        self.assertIn(owner["operation"],op.driver_claim.manifest(parity.LEASE)["members"])

    def test_cross_role_or_stale_owner_does_not_enter(self):
        args,_=self.start(BURST)
        j,profiles=self.birth(args)
        first,second=(op._task(j,r) for r in ("actor","partner"))
        for field in ("slot","actor_binding","profile","digest","role"):
            self.assertNotEqual(first[field],second[field])
        for field in ("id","attempt","scope","mode","expires","generation","tester"):
            self.assertEqual(first[field],second[field])
        a,b=j["bindings"].values()
        profiles[a],profiles[b]=profiles[b],profiles[a]
        self.assertRaises(ValueError,op.admit_profiles,args[0],j,profiles)
        self.assertFalse(parity.LEASE.exists())

    def test_refused_partner_does_not_admit_the_medic_or_reissue(self):
        args,_=self.start(BURST)
        folder=self.root/args[-1]
        folder.mkdir(mode=0o700)
        first=self.signup.side_effect
        self.signup.side_effect=lambda lib,data: (first(lib,data) if data["ticket"]["role"]=="actor"
                                                   else dict(status="blocked",reason="login-rejected"))
        res=phase825.provision(*args,folder,None)
        self.assertEqual(res["role"],"partner")
        j=q.check(*args)
        self.assertEqual(set(j["births"]),{"actor"})
        self.assertFalse(j["driver_active"])
        self.assertRaises(ValueError,phase825.provision,*args,folder,None)
        self.assertEqual(self.signup.call_count,2)
        self.assertRaises(ValueError,q.supervisor,*args,dict(pool=list(j["bindings"].values())))
        self.end(args)

    def test_no_space_for_a_pair_does_not_consume_the_last_slot(self):
        with transaction(*self.mgr) as (_,s):
            s["holds"]["test-count"]=dict(world=False,locks=[f"slot:qa{i:02d}" for i in range(1,9)])
        self.assertRaises(ValueError,self.assign,BURST)
        self.assertEqual(q.status(self.mgr,BURST),[])
        self.assertEqual(len(self.assign(CACHE)["bindings"]),1)

    def test_legacy_manual_slot_and_two_unentered_record_corrections(self):
        # Historical manual slots legitimately contain only actor, account, roles.
        # The prior validator tried to require a profile from every such row.
        import fresh_capacity as c
        with transaction(*self.mgr) as (_,state):
            state['setup']['slots']['legacy-b']=dict(actor='original_b',account='original_b',roles=['actor'])
            q.pull.configure(state['setup'])
        originals={}
        check=c.bind
        def old(*args, roster, interaction):
            return check(*args[:-1],list(roster)+args[-1],interaction=interaction)
        for case in (CACHE,BURST):
            with patch.object(q,'_code',return_value='3'*64), patch.object(c,'bind',side_effect=old):
                args,job=self.start(case)
                folder=self.root/args[-1]
                folder.mkdir(mode=0o700)
                failed=phase825.provision(*args,folder,None)
                self.assertEqual((failed["status"],failed["reason"],failed["record_stage"]),
                                 ("uncertain","record","signed-commit"))
                self.assertEqual(list(failed["births"]),["actor"])
                r=q.observed(*args,dict(issue="creation-record",measured=False,role="actor",creation_state="uncertain"))
                exits={k:dict(process_ended=True,world_entered=False,ordinary_logout=None,frame="notStarted")
                       for k in job["bindings"]}
                stop=q.retired(*args,exits)
                self.assertEqual(stop["version"],4)
                q.collect(self.mgr,case,r["expected"],"partial","No signed birth")
                self.assertRaises(ValueError,q.corrected,self.mgr,case,r["expected"])
                originals[case]=(args,r,failed["births"]["actor"])
        duties=[]
        for case,(prev,r,failed) in originals.items():
            offer=q.corrected(self.mgr,case,r["expected"])
            self.assertEqual(offer['request_sha'],self.request[case])
            self.assertRaises(ValueError,q.begin,*prev)
            args,_=self.start(case,offer)
            job,profiles=self.birth(args)
            self.assertEqual(job['phase825'],0)
            self.assertEqual(job['history'][-1]['prior']['attempt'],prev[-1])
            self.assertNotEqual(job['attempt'],prev[-1])
            if case==CACHE:
                self.assertEqual(job["recipe"],"cache68imperial")
            for b in job['births'].values():
                for key in ('actor','account','profile'):
                    self.assertNotEqual(b[key],failed[key])
            duties.append((args,*op.admit_profiles(args[0],job,profiles)))
        self.assertTrue(all(guard() for _,_,guard in duties))
        for args,owner,_ in duties:
            self.end(args,owner)
        self.assertEqual(self.signup.call_count,5)
