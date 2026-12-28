"""Pure synthetic arithmetic and commitments. No assignment or actor creation."""
from copy import deepcopy
from unittest import TestCase

import fresh_capacity as c
from fresh_requirements import requirements
from swg_test_studio.pull_board import fingerprint

CASES = ("Controller-P03-727","Controller-P01-77","W3-1002-scout","Controller-P02-89")
ATTEMPT = "a" * 32


def fixture():
    # Hypothetical SWG-400 layout in memory only. No supported recipe, source,
    # admission or server setup is added by an allocation test.
    source = fingerprint(["simulated interaction only"])
    proof = dict(kind="player_interaction", action="observe_partner",
                 roles=["actor","partner"], source_sha=source)
    spec = dict(case="Synthetic-SWG-400", recipe="fictional-pair", tester="W2",
                actors=2, ordinary=True, fresh=True, scope="C766AUTO", proof=proof)
    policy = dict(case=spec["case"], recipe=spec["recipe"], source_sha=source,
                  proof_sha=fingerprint(proof), owners={"actor":"W2","partner":"W8"})
    return spec, policy


def birth(slot, suffix):
    return dict(slot=slot, status="created", attempt=ATTEMPT, roster_confirmed=True,
                actor="actor_"+fingerprint(["actor",suffix]),
                account="account_"+fingerprint(["account",suffix]),
                profile=fingerprint(["profile",suffix]), created_ms=1800000000000,
                creation_receipt_sha=fingerprint([slot,suffix]))


class Capacity(TestCase):
    def setUp(self):
        self.spec, self.policy = fixture()
        self.pair = c.reserve(self.spec, 2, {"qa01","slot:qa03","slot:beta"},interaction=self.policy)
        self.births = {r:birth(s,r) for r,s in self.pair.items()}

    def bind(self, role, seen=(), **changes):
        return c.bind(self.spec,self.pair,role,self.policy["owners"][role],ATTEMPT,
                      dict(self.births[role],**changes),seen,interaction=self.policy)

    def test_original_four_are_single_actor_only(self):
        for case in CASES:
            spec=requirements(case,{})
            self.assertEqual(c.reserve(spec,1,{"slot:qa01","qa02","eta"}),{"actor":"qa03"})
            self.assertRaises(ValueError,c.reserve,spec,10,[],interaction=self.policy)
            policy=dict(self.policy,case=case,recipe=spec["recipe"])
            two=dict(spec,actors=2,proof=self.spec["proof"])
            self.assertRaises(ValueError,c.reserve,two,10,[],interaction=policy)
        self.assertRaises(ValueError,requirements,self.spec["case"],{})

    def test_both_or_neither_and_no_overcommit(self):
        self.assertEqual(self.pair,{"actor":"qa02","partner":"qa04"})
        occupied=set(c.SLOTS[:-1])
        for available in (0,1,True,-1,11,2.0):
            self.assertRaises(ValueError,c.reserve,self.spec,available,[],interaction=self.policy)
        self.assertRaises(ValueError,c.reserve,self.spec,2,occupied,interaction=self.policy)
        self.assertEqual(occupied,set(c.SLOTS[:-1]))
        # Simulate the signed queue serializing the two reservations.
        blocked=set()
        for i in range(5):
            b=c.reserve(self.spec,10-2*i,blocked,interaction=self.policy)
            self.assertTrue(blocked.isdisjoint(b.values()))
            blocked.update(b.values())
        self.assertEqual(blocked,set(c.SLOTS))
        self.assertRaises(ValueError,c.reserve,requirements(CASES[0],{}),1,blocked)
        self.assertEqual(c.reserve(self.spec,2,occupied-{"qa01"},interaction=self.policy),
                         {"actor":"qa01","partner":"qa10"})

    def test_request_cannot_self_authorize_partner_or_third(self):
        spec, policy=self.spec,self.policy
        for bad in (None,{},True,dict(policy,proof_sha="b"*64),
                    dict(policy,source_sha="f"*64),dict(policy,recipe="other"),
                    dict(policy,owners={"actor":"W2","partner":"W1"}),
                    dict(policy,owners={"actor":"W2","partner":"W8","third":"W3"})):
            self.assertRaises(ValueError,c.reserve,spec,10,[],interaction=bad)
        for patch in (dict(actors=3),dict(actors=True),dict(ordinary=1),dict(fresh=False),
                      dict(tester="W3"),dict(proof=dict(spec["proof"],action="other"))):
            self.assertRaises(ValueError,c.reserve,dict(spec,**patch),10,[],interaction=policy)
        for proof in (dict(spec["proof"],roles=["actor","actor"]),dict(spec["proof"],kind="self")):
            self.assertRaises(ValueError,c.reserve,dict(spec,proof=proof),10,[],
                              interaction=dict(policy,proof_sha=fingerprint(proof)))

    def test_single_role_commitment_and_permanent_reuse_exclusion(self):
        spec=requirements(CASES[0],{})
        allocation=c.reserve(spec,10,[])
        first=birth("qa01","first")
        args=spec,allocation,"actor","W3",ATTEMPT
        pin=c.bind(*args,first,[])
        self.assertTrue(c.ready(spec,allocation,ATTEMPT,{"actor":first},{"actor":pin}))
        for k in ("actor","account","profile","creation_receipt_sha"):
            prior=dict(birth("qa04","previous"),attempt="d"*32,**{k:first[k]})
            self.assertRaises(ValueError,c.bind,*args,first,[prior])
        self.assertRaises(ValueError,c.bind,*args,birth("qa01","changed"),[first])

    def test_pair_complete_unique_same_attempt_under_original_owners(self):
        original=deepcopy(self.births)
        pins={"actor":self.bind("actor"),"partner":self.bind("partner",[original["actor"]])}
        args=self.spec,self.pair,ATTEMPT
        self.assertTrue(c.ready(*args,self.births,pins,interaction=self.policy))
        for changed in ({"actor":original["actor"]},dict(original,partner=original["actor"]),
                        dict(original,partner=birth("qa04","different"))):
            self.assertRaises(ValueError,c.ready,*args,changed,pins,interaction=self.policy)
        swapped=dict(self.policy,owners=dict(actor="W2",partner="W7"))
        self.assertRaises(ValueError,c.ready,*args,self.births,pins,interaction=swapped)
        self.assertRaises(ValueError,c.bind,self.spec,self.pair,"partner","W2",ATTEMPT,
                          original["partner"],[],interaction=self.policy)
        # A single assigned tester may own two distinct disposables only if
        # the independently supplied interaction specification says so.
        own=dict(self.policy,owners=dict(actor="W2",partner="W2"))
        self.assertTrue(c.bind(self.spec,self.pair,"partner","W2",ATTEMPT,
                               original["partner"],[original["actor"]],interaction=own))
        self.assertEqual(original,self.births)

    def test_colliding_roles_caught_even_when_certified_separately(self):
        a=self.births["actor"]
        for key in ("actor","account","profile","creation_receipt_sha"):
            bad={key:a[key]}
            self.assertRaises(ValueError,self.bind,"partner",[a],**bad)
            pins=dict(actor=self.bind("actor"),partner=self.bind("partner",**bad))
            altered=dict(self.births,partner=dict(self.births["partner"],**bad))
            self.assertRaises(ValueError,c.ready,self.spec,self.pair,ATTEMPT,altered,
                              pins,interaction=self.policy)
        for change in (dict(status="failed"),dict(roster_confirmed=1),dict(attempt="f"*32),
                       dict(slot="qa02"),dict(actor="actor_legacy"),dict(extra=True)):
            self.assertRaises(ValueError,self.bind,"partner",[],**change)

    def test_retire_only_observed_ends_and_keep_unknown_peer_reserved(self):
        actor=dict(process_ended=True,ordinary_logout=True,frame="loggedOut")
        for pending in (None,{},dict(process_ended=False),dict(process_ended=1)):
            d=c.disposition(self.pair,{"actor":actor,"partner":pending})
            self.assertEqual(d["retired"],{"actor":"qa02"})
            self.assertEqual(d["quarantined"],{"partner":"qa04"})
            self.assertEqual(d["ordinary_logout"],{"actor":True,"partner":None})
        ended=dict(process_ended=True,ordinary_logout=False,frame="disconnected")
        d=c.disposition(self.pair,{"actor":actor,"partner":ended})
        self.assertEqual(d["retired"],self.pair)
        self.assertFalse(d["quarantined"])
        self.assertIs(d["ordinary_logout"]["partner"],False)
        self.assertRaises(ValueError,c.disposition,self.pair,dict(third=actor))
        self.assertRaises(ValueError,c.disposition,{"actor":"qa01","partner":"qa01"},{})

    def test_optional_profile_only_on_manual_roster(self):
        spec=requirements(CASES[0],{})
        b=birth('qa01','one')
        args=spec,{'actor':'qa01'},'actor','W3',ATTEMPT,b,[]
        slot=dict(actor='LEGACY',account='MANUAL',roles=['actor'])
        self.assertTrue(c.bind(*args,roster=[slot]))
        for key in ('actor','account','profile'):
            with self.subTest(key=key):
                self.assertRaises(ValueError,c.bind,*args,roster=[dict(slot,**{key:b[key].upper()})])
        prior=birth('qa02','two')
        del prior['profile']
        self.assertRaises(ValueError,c.bind,*args[:-1],[prior])
