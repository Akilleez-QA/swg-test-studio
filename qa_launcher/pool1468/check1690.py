"""Offline reload regression for the shared fresh queue."""
import json
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reservation1690 import available, current


class Reload(unittest.TestCase):
    def setUp(self):
        self.original = dict(id="first", tester="tester", version=2, action=False,
                             spec=dict(actors=2), bindings=dict(actor="a", partner="b"))
        self.state = json.loads(json.dumps(dict(fresh766={"first": self.original})))
        self.live = self.state["fresh766"]["first"]
        self.capabilities = ["protocol"]
        self.resources = (8, set())

    def check_available(self):
        def resources(state, exclude):
            self.assertIs(exclude, self.live)
            return self.resources

        return available(None, self.state, self.original,
                         member=lambda *_: dict(capabilities=self.capabilities),
                         held=lambda s, testers: s["fresh766"].values(),
                         resources=resources, fingerprint=lambda role: role["capabilities"])

    def test_equivalent(self):
        self.assertIsNot(self.original, self.live)
        self.assertIs(current(self.state, self.original), self.live)
        self.assertEqual(self.check_available(), (["protocol"], set()))

    def test_changed(self):
        for edit in (dict(version=3), dict(action=0), dict(bindings={}), dict(id="other")):
            with self.assertRaises(ValueError):
                current(self.state, dict(self.original, **edit))

    def test_distinct_equal_row_still_competes(self):
        self.state["fresh766"]["other"] = dict(self.live)
        with self.assertRaisesRegex(ValueError, "competing"):
            self.check_available()

    def test_capability(self):
        self.capabilities = []
        with self.assertRaisesRegex(ValueError, "capability"):
            self.check_available()

    def test_resources(self):
        for self.resources in ((9, set()), (0, {"driver:local-node"})):
            with self.assertRaises(ValueError):
                self.check_available()


if __name__ == "__main__":
    unittest.main()
