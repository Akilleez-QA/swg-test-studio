"""One isolated directory per synthetic attempt. No client, keys or real profiles."""
import json
from pathlib import Path
import tempfile
import time
from unittest import TestCase
from unittest.mock import patch

import birth825 as b
from fresh_create import _invoke as invoke_child


class Birth825(TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory(
            dir=Path(__file__).resolve().parent))).resolve()
        self.actor = dict(id="Controller-P09-400", recipe="burst400", tester="W2",
                          board="/synthetic", role="actor", slot="qa04", profession="medic_1a",
                          expires=int(time.time())+120, authorization_sha="1"*64, attempt="2"*32,
                          build="3"*64, setup="4"*64, generation="5"*64)
        self.partner = dict(self.actor, role="partner", profession=None, slot="qa05")
        self.recorded = []
        self.calls = []
        self.responses = ["3001", "3002"]
        self.invoke = self.enterContext(patch.object(b.birth, "_invoke", side_effect=self.fake))
        self.choice = self.enterContext(patch.object(b.birth.secrets, "choice",
                                                    side_effect=lambda values: values[len(self.calls)]))

    def ticket(self, role):
        return {"actor":self.actor, "partner":self.partner}[role].copy()

    def fake(self, library, data):
        t = data["ticket"]
        self.assertTrue((self.folder / (t["slot"] + ".create")).is_file())
        self.assertEqual(len(self.recorded), len(self.calls))
        self.calls.append(t["role"])
        value = self.responses.pop(0)
        if isinstance(value, dict):
            return value
        return dict(status="created", verified=True, created_ms=int(time.time()*1000), characterId=value)

    def record(self, role, receipt, profile):
        self.assertEqual(receipt["profile"], b.fingerprint(profile))
        self.assertEqual(receipt["actor"], "actor_"+b.fingerprint(["object",profile["characterId"]]))
        self.assertEqual(profile["scene"], "tatooine")
        self.recorded.append(role)

    def create(self, record=None):
        return b.provision(self.folder, None, self.ticket, record or self.record)

    def test_pair_saves_each_before_next_and_never_resumes(self):
        out = self.create()
        self.assertEqual((out["status"], self.calls, self.recorded),
                         ("created", ["actor","partner"], ["actor","partner"]))
        self.assertEqual(set(out["births"]), {"actor","partner"})
        for field in ("profile","actor","account","slot"):
            self.assertNotEqual(out["births"]["actor"][field], out["births"]["partner"][field])
        self.assertEqual(set(b.parity.profile_set(self.folder, ["qa04","qa05"])), {"qa04","qa05"})
        for text in ("characterId","username","qaaaaaaaaaaaaaa",'"3001"','"3002"'):
            self.assertNotIn(text, json.dumps(out))
        self.assertEqual(self.create()["status"], "blocked")
        self.assertEqual(self.invoke.call_count, 2)

    def test_one_lock_both_slots_preflight(self):
        path = self.folder / "qa05.json"
        path.write_bytes(b"must remain")
        out = self.create()
        self.assertEqual((out["status"],out["role"]), ("blocked","partner"))
        self.assertEqual(path.read_bytes(), b"must remain")
        self.invoke.assert_not_called()
        self.assertFalse((self.folder / "qa04.create").exists())

    def test_overlap_does_not_attempt_ally(self):
        def overlap(*args):
            self.assertEqual(self.create()["reason"], "slot-exists")
            return self.fake(*args)
        self.invoke.side_effect = overlap
        self.assertEqual(self.create()["status"], "created")
        self.assertEqual(self.calls, ["actor","partner"])

    def test_unconfirmed_actor_stops_pair(self):
        self.responses[0] = dict(status="uncertain", reason="roster")
        self.assertEqual(self.create()["status"], "uncertain")
        self.assertEqual((self.calls, self.recorded), (["actor"], []))
        self.assertFalse((self.folder / "qa05.create").exists())
        self.assertEqual(self.create()["status"], "blocked")

    def test_partner_refusal_keeps_confirmed_actor(self):
        self.responses[1] = dict(status="rejected", reason="creation-refused")
        result = self.create()
        self.assertEqual((result["status"],result["role"],self.recorded), ("rejected","partner",["actor"]))
        self.assertEqual(result["births"]["actor"]["status"], "created")
        self.assertFalse((self.folder / "qa05.json").exists())
        self.assertEqual(self.create()["status"], "blocked")

    def test_child_receives_exact_starter_fields(self):
        wire = self.folder / "public.js"
        wire.write_bytes(b"synthetic")
        with patch.object(b.parity,"HASHES",{"public.js":b.birth.hashlib.sha256(wire.read_bytes()).hexdigest()}), \
                patch.object(b.parity,"runtime",return_value="inert"), \
                patch.object(b.birth.subprocess,"run") as send:
            send.return_value.stdout = b'{"status":"blocked","reason":"expired"}'
            for ticket in (self.actor, self.partner):
                invoke_child(self.folder, dict(ticket=ticket, username="synthetic", name="Synthetic"))
                data = json.loads(send.call_args.kwargs["input"])
                self.assertEqual(data["ticket"], {k:ticket[k] for k in
                                 ("id","profession","expires","role","recipe","tester")})

    def test_storage_failure_keeps_first_result(self):
        def fail_on_second(*args):
            if self.recorded:
                raise OSError
            return self.fake(*args)
        self.invoke.side_effect = fail_on_second
        result = self.create()
        self.assertEqual((result["status"],result["role"]), ("uncertain","partner"))
        self.assertEqual(result["births"]["actor"]["status"], "created")
        self.assertEqual(self.recorded, ["actor"])

    def test_partner_unknown_identity_no_confirmed_pair(self):
        self.responses[1] = self.responses[0]
        result = self.create()
        self.assertEqual(result["status"], "uncertain")
        self.assertEqual(result["births"]["actor"]["status"], "created")
        self.assertEqual(result["births"]["partner"]["reason"], "protocol")
        self.assertEqual(self.recorded, ["actor"])
        self.assertFalse((self.folder / "qa05.json").exists())

    def test_same_alias_stops_before_second_submission(self):
        self.choice.side_effect = lambda values: values[0]
        self.assertEqual(self.create()["status"], "blocked")
        self.assertEqual(self.calls, ["actor"])

    def test_record_or_recheck_failure_stops_before_partner(self):
        def changed(*args):
            self.record(*args)
            self.partner["generation"] = "f"*64
        out = self.create(changed)
        self.assertEqual((out["status"], out["reason"],self.recorded), ("blocked","assignment",["actor"]))
        self.assertEqual(self.calls, ["actor"])

    def test_record_failure_leaves_actual_creation_intact(self):
        out = self.create(lambda *args: False)
        self.assertEqual(out["status"], "uncertain")
        self.assertEqual(out["births"]["actor"]["status"], "created")
        self.assertEqual(self.calls, ["actor"])

    def test_strict_request_shape_and_exact_roles(self):
        for change in (dict(id="other"), dict(tester="W7"),dict(slot="qa04"),dict(role="actor"),
                       dict(attempt="c"*32),dict(recipe="cache68imperial"),dict(generation="e"*64),
                       dict(authorization_sha="b"*64),dict(username="old"), dict(profession="medic_1a")):
            with self.subTest(change=change), patch.dict(self.partner,change), self.assertRaises(ValueError):
                self.create()
        with self.assertRaises(ValueError):
            b.birth.create(self.partner, self.folder, None)
        self.invoke.assert_not_called()
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_cache_branches_only_on_separate_approved_attempts(self):
        self.actor.update(id="Controller-P09-68", tester="W7", recipe="cache68imperial", profession=None)
        self.assertEqual(self.create()["status"], "created")
        first = self.folder / "qa04.json"
        before = first.read_bytes()
        self.actor.update(recipe="cache68rebel", attempt="7"*32, authorization_sha="8"*64)
        self.assertEqual(self.create()["status"], "blocked")
        self.folder = self.folder / "new-attempt"
        self.folder.mkdir(mode=0o700)
        self.assertEqual(self.create()["status"], "created")
        self.assertEqual(self.calls, ["actor","actor"])
        self.assertEqual(first.read_bytes(), before)
        self.assertNotEqual((self.folder / "qa04.json").read_bytes(), before)
