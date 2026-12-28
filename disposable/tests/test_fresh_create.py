"""No actual service. Only per-test temporary owner folders."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch

import fresh_create as c
from fresh_requirements import requirements


class Create(unittest.TestCase):
    def setUp(self):
        self.d=Path(self.enterContext(TemporaryDirectory())).resolve()
        self.t=dict(slot="qa01",attempt="a"*32,id="Controller-P03-727",tester="W3",profession="medic_1a",
                    build="c"*64,setup="e"*64,generation="d"*64,expires=int(time.time())+240)
        self.invoke=self.enterContext(patch.object(c,"_invoke",side_effect=self.reply))

    def reply(self,library,data):
        self.assertTrue((self.d/(data["ticket"]["slot"]+".create")).exists())
        return dict(status="created",verified=True,created_ms=int(time.time()*1000),characterId="9007199254740993")

    def test_confirmed_private_binding_and_birth(self):
        ticket=dict(self.t,board="/test",authorization_sha="f"*64,recipe="medic727")
        out=c.create(ticket,self.d,None)
        self.assertEqual(out["status"],"created")
        profile=c.parity.profile_set(self.d,["qa01"])["qa01"]
        self.assertEqual(out["account"],"account_"+c.fingerprint(["user",profile["username"]]))
        self.assertRegex(profile["username"],"^qa[0-9a-f]{28}$")
        self.assertEqual(out["actor"],"actor_"+c.fingerprint(["object",profile["characterId"]]))
        self.assertEqual(out["profile"],c.fingerprint(profile))
        self.assertTrue(out["roster_confirmed"])
        self.assertNotIn(profile["username"],json.dumps(out))
        self.assertNotIn(profile["characterId"],json.dumps(out))
        self.assertEqual(json.loads((self.d/"qa01.create.result").read_text()),out)
        self.assertEqual(c.create(ticket,self.d,None)["reason"],"slot-exists")
        self.invoke.assert_called_once()

    def test_occupied_and_interrupted(self):
        for leaf in ("qa01.create","qa01.json","qa01.create.result"):
            p=self.d/leaf
            p.write_bytes(b"existing")
            self.assertEqual(c.create(self.t,self.d,None)["reason"],"slot-exists")
            self.assertEqual(p.read_bytes(),b"existing")
            p.unlink()
        self.invoke.assert_not_called()

    def test_one_marker_on_concurrent_entry(self):
        def overlap(library,data):
            self.assertEqual(c.create(self.t,self.d,None)["reason"],"slot-exists")
            return self.reply(library,data)
        self.invoke.side_effect=overlap
        self.assertEqual(c.create(self.t,self.d,None)["status"],"created")
        self.invoke.assert_called_once()

    def test_uncertain_stays_spent(self):
        for idx,variant in enumerate([dict(verified=False),dict(verified=1),dict(created_ms=1),
                                      dict(characterId="1"),dict(secret="must-not-leak")],1):
            ticket=dict(self.t,slot=f"qa{idx:02d}")
            self.invoke.side_effect=lambda *a:dict(self.reply(*a),**variant)
            out=c.create(ticket,self.d,None)
            self.assertEqual(out["status"],"uncertain")
            self.assertNotIn("must-not-leak",str(out))
            self.assertFalse((self.d/(ticket["slot"]+".json")).exists())
            self.assertEqual(c.create(ticket,self.d,None)["reason"],"slot-exists")

    def test_failure_preserves_original(self):
        self.invoke.side_effect=None
        self.invoke.return_value=dict(status="blocked",reason="account-not-empty")
        self.assertEqual(c.create(self.t,self.d,None)["reason"],"account-not-empty")
        self.assertFalse((self.d/"qa01.json").exists())
        self.assertEqual(c.create(self.t,self.d,None)["reason"],"slot-exists")
        self.invoke.assert_called_once()

    def test_case_scope(self):
        for change in [dict(slot="beta"),dict(tester="W1"),dict(slot="qa11"),dict(expires=1),
                       dict(attempt="0"*32),dict(id="other"),dict(profession="force_sensitive_1a"),
                       dict(username="existing"),dict(recipe="other")]:
            with self.assertRaises(ValueError):
                c.create(dict(self.t,**change),self.d,None)
        self.invoke.assert_not_called()
        self.assertFalse(list(self.d.iterdir()))
        for n,case in enumerate(["W3-1002-scout","Controller-P02-89","Controller-P01-77"],1):
            prof=requirements(case,{})["setup"]["profession"]
            self.assertEqual(c.create(dict(self.t,id=case,profession=prof,slot=f"qa{n:02d}"),self.d,None)["status"],"created")
