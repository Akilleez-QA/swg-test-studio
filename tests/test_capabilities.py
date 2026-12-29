"""Offline authoring and fixture checks only. No board, account or game process."""
from copy import deepcopy
import io
import json
from pathlib import Path
import unittest

from swg_test_studio import capabilities, capture, gameplay, parity, protocol_read, pull_board


class CapabilityTests(unittest.TestCase):
    def test_roles_and_private_readback(self):
        run = dict(id="arbitrary", suite="trade_gift", bindings=dict(first="beta", second="alpha"),
                   characters=dict(first=dict(level=12, species="human"), second=dict(level=71)))
        draft = capabilities.compose([run], ["beta", "alpha"])
        queue = parity.prepare_data(draft)
        self.assertEqual(draft["clients"], ["beta", "alpha"])
        setup = capabilities.setup_requests(queue)
        self.assertEqual([r["requirements"]["level"] for r in setup["requests"]], [12, 71])
        self.assertEqual([r["slot"] for r in setup["requests"]], ["beta", "alpha"])
        self.assertEqual(setup["queue_sha256"], parity.preview(queue)["queue_sha256"])
        job = queue.jobs[0]
        fixture = gameplay.fixture_template(queue)["arbitrary"]
        self.assertFalse(fixture["approved"])
        profiles = dict(alpha=dict(characterId="38"), beta=dict(characterId="91"))
        for role, obs in fixture["observations"].items():
            self.assertTrue(all(v is None for v in obs["values"].values()))
            obs.update(characterId=profiles[run["bindings"][role]]["characterId"],
                       values=deepcopy(run["characters"][role]), evidence_sha256="a"*64)
        verified = capabilities.verified_fixture(job, fixture, profiles)
        self.assertNotIn("observations", verified)
        self.assertFalse(verified["approved"])
        run["characters"]["second"]["level"] += 1
        other = parity.prepare_data(capabilities.compose([run], ["beta", "alpha"]))
        self.assertNotEqual(parity.preview(queue)["queue_sha256"], parity.preview(other)["queue_sha256"])
        with self.assertRaises(ValueError):
            capabilities.verified_fixture(other.jobs[0], fixture, profiles)
        fixture["observations"]["second"]["characterId"] = "91"
        with self.assertRaises(ValueError):
            capabilities.verified_fixture(job, fixture, profiles)
        with self.assertRaises(ValueError):
            capabilities.compose([dict(run, bindings=dict(first="alpha", second="alpha"))], 2)
        for bad in (True, 0, 91, "3"):
            run["characters"]["first"]["level"] = bad
            with self.assertRaises(ValueError):
                capabilities.compose([run], 2)

    def test_inventory_uses_supplied_menu_and_private_item(self):
        entry = dict(id="inspect_tool", suite="inventory_menu", bindings={"holder":"alpha"},
                     inspection=dict(menu=23, expected="absent", source_sha256="b"*64))
        queue = parity.prepare_data(capabilities.compose([entry], 1))
        fixture = gameplay.fixture_template(queue)["inspect_tool"]
        fixture.update(approved=True, scene="naboo", evidence_sha256="a"*64, server_sha256="c"*64)
        member = fixture["members"]["holder"]
        member["characterId"] = "44"
        item = member["controls"]["holder"]
        item.update(key="sample_tool", template="object/tangible/shared_sample.iff", itemId="72",
                    checks=[dict(key="volume", value="1")])
        def bind():
            return gameplay.bind_job(queue.jobs[0], fixture, dict(server_sha256="c"*64),
                                     dict(alpha=dict(characterId="44", scene="naboo")), {})
        self.assertEqual(bind()["holder"]["controls"]["holder"]["menu"], (23, "absent"))
        item["checks"] = []
        with self.assertRaises(ValueError):
            bind()
        for bad in (False, -1, 65535):
            entry["inspection"]["menu"] = bad
            with self.assertRaises(ValueError):
                capabilities.compose([entry], 1)

    def test_inspections_have_no_requester_dependency(self):
        for mode in ("ship", "city"):
            plan = dict(inspection=mode, roles={"viewer":["delta"]}, kind="protocol", node=None,
                        surface=None, world=False, scenes=["naboo"])
            job = dict(id="custom", plan=plan, bindings={"viewer":"delta"})
            self.assertEqual(protocol_read.bound_slot(job), "delta")
            with self.assertRaises(ValueError):
                protocol_read.bound_slot(dict(job, bindings={"viewer":"gamma"}))
            with self.assertRaises(ValueError):
                protocol_read.bound_slot(dict(job, id=next(iter(protocol_read.CASES))))
        plan.update(inspection="ship", resources=[], ship_templates={"device": "object/intangible/ship/shared_custom.iff"})
        self.assertEqual(protocol_read.bound_slot(job), "delta")
        plan["resources"].append("ship_terminal")
        with self.assertRaises(ValueError):
            protocol_read.bound_slot(job)
        for n in range(2, 12):
            self.assertTrue(pull_board.tester(f"W{n}"))
        for name in ("W1", "Controller", "W12", None):
            self.assertFalse(pull_board.tester(name))

    def test_capture_names_and_catalog(self):
        for family in ("communication", "contact-idle", "contact-active", "crossing", "outpost"):
            row = dict(family=family, attempt="sample", evidence_sha256="b"*64, build="a"*64,
                       complete=False, data={})
            self.assertEqual(capture.review_stream(io.BytesIO(json.dumps(row).encode()))["verdict"], "incomplete")
        self.assertEqual(capabilities.catalog()["suites"]["trade_gift"]["roles"], ["first", "second"])
        for module in ("actions.py", "gameplay.py", "protocol_read.py", "capabilities.py",
                       "capture.py", "capture.mjs", "parity.py"):
            self.assertNotRegex(Path(capabilities.__file__).with_name(module).read_text(),
                                r"(?:SWG-|swg_|W\d+-|Controller-P\d+-)\d+")
