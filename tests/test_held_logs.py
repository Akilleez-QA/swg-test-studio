"""Regression for held_launcher itself. No subprocess, container or game."""
import json
from pathlib import Path
from queue import Queue
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import MagicMock, patch

from swg_test_studio import backend


class HeldLogTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / "protocol-driver").mkdir()
        (self.root / "protocol-driver/actor.json").write_text("{}")
        driver = MagicMock()
        driver.fixture.return_value = ("example", None, None)
        driver.validate_binary.return_value = ("unused", None)
        driver.identity.return_value = dict(player="123", station="1", account="test", character="Owner")
        env = dict(folder=str(self.root), binary="unused")
        with patch.object(backend, "load_tool") as load:
            load.return_value.active.return_value.library_path = ""
            launch, cleanup = backend.held_launcher(env, {"owner": "actor"}, self.root, driver)
        self.addCleanup(cleanup)
        peer = backend.HeldPeer
        self.starts = 0

        def start(role):
            with patch.object(backend, "HeldPeer", side_effect=lambda *a: peer(*a, popen=self.popen)):
                return launch(role)

        self.pool = backend.HeldPool(start)
        self.addCleanup(self.pool.close)

    def popen(self, *args, **kwargs):
        self.starts += 1
        child, lines = MagicMock(), Queue()
        child.poll.return_value = None
        child.stdout.__iter__.return_value = iter(lines.get, None)
        lines.put("DRIVER " + json.dumps(dict(schema_version=1, event="scene_ready",
                                              character="123", attempt=self.starts)) + "\n")

        def close(line):
            if line == "logout\n":
                lines.put('DRIVER {"schema_version":1,"event":"logout_accepted"}\n')
            child.poll.return_value = 0
            lines.put(None)

        child.stdin.write.side_effect = close
        return child

    def cycle(self):
        self.pool.perform(dict(kind="session_hold", role="owner"))
        result = self.pool.perform(dict(kind="session_release", role="owner"))
        self.assertEqual(result["closed"]["mode"], "logout")

    def test_repeat_hold_retains_each_log(self):
        self.cycle()
        first = self.root / "held-owner.log"
        original = first.read_bytes()
        self.cycle()
        self.assertEqual(first.read_bytes(), original)
        self.assertIn('"attempt": 2', (self.root / "held-owner-2.log").read_text())
        self.assertEqual(self.starts, 2)

    def test_existing_second_log_is_never_overwritten(self):
        self.cycle()
        second = self.root / "held-owner-2.log"
        second.write_text("prior evidence")
        with self.assertRaises(FileExistsError) as blocked:
            self.pool.perform(dict(kind="session_hold", role="owner"))
        self.assertEqual(Path(blocked.exception.filename), second)
        self.assertEqual(second.read_text(), "prior evidence")
        self.assertEqual(self.starts, 1)
