"""Low frame rate, misdirected hotkeys and interrupted input with synthetic observations."""
from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from swg_test_studio.cli import main
from swg_test_studio.web_fleet.drafts import read_drafts


RUN, BUILD = "a" * 32, "b" * 64
EMPTY, COMMAND = (sha256(v).hexdigest() for v in (b"", b"/example"))
PINS = dict(expected_run=RUN, expected_sha=BUILD)


def pair(width):
    plan = dict(schema="swg-draft-plan-v1", run=RUN, sha256=BUILD, cases=[])
    data = dict(schema="swg-drafts-v1", run=RUN, sha256=BUILD, traces=[])
    for actor in range(1, width + 1):
        plan["cases"].append(dict(case=actor, actor=actor, surface=actor, controller=actor,
                                  draft_sha256=COMMAND))
        frames = []
        for i, phase in enumerate(("before", "ready", "typed", "effect", "clear")):
            frames.append(dict(phase=phase, ms=1 + i * 500, frame=10+i, selected=actor,
                               surface=actor, controller=actor, chat=i in (1, 2),
                               draft_sha256=COMMAND if i == 2 else EMPTY,
                               submits=int(i >= 3), effects=int(i >= 3),
                               panel_changes=0, item_actions=0))
        data["traces"].append(dict(case=actor, frames=frames))
    return plan, data


class DraftTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.plan = self.root / "plan.json"
        self.source = self.root / "input.json"

    def review(self, plan, data):
        self.plan.write_text(json.dumps(plan), encoding="utf-8")
        self.source.write_text(json.dumps(data), encoding="utf-8")
        return read_drafts(self.source, plan=self.plan, **PINS)

    def test_slow_frames_across_independent_surfaces(self):
        for n in (1, 10, 20, 30, 128):
            report = self.review(*pair(n))
            self.assertEqual((report["cases"], report["confirmed"], report["held"]), (n, n, 0))
            self.assertNotIn("passed", report)

    def test_no_false_confirmation_on_misdirected_or_partial_input(self):
        for index, key, value, reason in (
            (0, "draft_sha256", COMMAND, "draft"), (1, "chat", False, "chat_focus"),
            (2, "draft_sha256", sha256(b"/").hexdigest(), "draft"),
            (2, "draft_sha256", sha256(b"/Example").hexdigest(), "draft"),
            (2, "draft_sha256", None, "draft"), (2, "chat", False, "chat_focus"),
            (3, "selected", 2, "focus"), (3, "controller", 2, "focus"),
            (3, "surface", 2, "focus"), (3, "effects", 0, "effect"),
            (4, "draft_sha256", COMMAND, "draft"), (4, "submits", 2, "submission"),
            (4, "effects", 2, "effect"), (4, "chat", True, "chat_focus"),
        ):
            with self.subTest(index=index, key=key, value=value):
                plan, data = pair(2)
                data["traces"][0]["frames"][index][key] = value
                report = self.review(plan, data)
                self.assertEqual(report["confirmed"], 1)
                self.assertEqual(report["holds"], [{"case": 1, "reason": reason}])

    def test_hotkeys_and_duplicate_submissions_remain_visible_after_recovery(self):
        for key, value, reason in (("panel_changes", 2, "side_effect"),
                                   ("item_actions", 1, "side_effect"),
                                   ("submits", 1, "submission")):
            plan, data = pair(1)
            for frame in data["traces"][0]["frames"][2:]:
                frame[key] = value
            self.assertEqual(self.review(plan, data)["reasons"], {reason: 1})
        for value in (0, 2):
            plan, data = pair(1)
            for frame in data["traces"][0]["frames"][3:]:
                frame["submits"] = value
            self.assertEqual(self.review(plan, data)["reasons"], {"submission": 1})

    def test_interrupted_prefix_and_bad_data_never_earn_credit(self):
        for n in range(5):
            plan, data = pair(1)
            del data["traces"][0]["frames"][n:]
            self.assertEqual(self.review(plan, data)["reasons"], {"interrupted": 1})
        for key, wrong in (("ms", 501), ("ms", 9_000), ("frame", 11), ("frame", True),
                           ("phase", "effect"), ("chat", 1), ("selected", True),
                           ("draft_sha256", "private"), ("submits", 0.0), ("raw", "private")):
            plan, data = pair(1)
            data["traces"][0]["frames"][2][key] = wrong
            with self.assertRaises(ValueError):
                self.review(plan, data)
        plan, data = pair(1)
        data["traces"][0]["frames"][1]["item_actions"] = 1
        with self.assertRaises(ValueError):
            self.review(plan, data)

    def test_plan_order_reuse_conflicts_and_frame_replay(self):
        plan, data = pair(2)
        plan["cases"][1].update(actor=1, surface=1, controller=1)
        second = data["traces"][1]["frames"]
        for f in second:
            f.update(selected=1, surface=1, controller=1)
        with self.assertRaisesRegex(ValueError, "Overlapping"):
            self.review(plan, data)
        for f in second:
            f["ms"] += 3000
        with self.assertRaisesRegex(ValueError, "Reused"):
            self.review(plan, data)
        for f in second:
            f["frame"] += 5
        data["traces"].reverse()
        self.assertEqual(self.review(plan, data)["confirmed"], 2)
        plan["cases"][1]["controller"] = 2
        with self.assertRaises(ValueError):
            self.review(plan, data)
        for which, field, value in (("cases", "case", 1), ("traces", "case", 1),
                                    ("traces", "case", 3), ("cases", "draft_sha256", EMPTY)):
            plan, data = pair(2)
            (plan if which == "cases" else data)[which][1][field] = value
            with self.assertRaises(ValueError):
                self.review(plan, data)
        plan, data = pair(2)
        data["traces"].pop()
        with self.assertRaises(ValueError):
            self.review(plan, data)

    def test_cli_no_writes_or_dispatch_and_no_private_data(self):
        plan, data = pair(1)
        self.review(plan, data)
        args = ["--workspace", str(self.root / "unused"), "web-fleet", "drafts",
                str(self.source), "--plan", str(self.plan), "--expected-run", RUN, "--expected-sha", BUILD]
        def invoke(status):
            output = StringIO()
            before = {p: p.read_bytes() for p in self.root.iterdir()}
            with redirect_stdout(output), patch("subprocess.Popen") as launch, \
                    patch("socket.create_connection") as connect:
                self.assertEqual(main(args), status)
            launch.assert_not_called()
            connect.assert_not_called()
            self.assertEqual(before, {p: p.read_bytes() for p in self.root.iterdir()})
            for private in ("private", RUN, COMMAND, str(self.root)):
                self.assertNotIn(private, output.getvalue())
            return json.loads(output.getvalue())
        self.assertEqual(invoke(0)["confirmed"], 1)
        data["traces"][0]["frames"].pop()
        self.review(plan, data)
        self.assertEqual(invoke(1)["held"], 1)
        for which in (self.source, self.plan):
            raw = which.read_bytes()
            for blob in (b'{"run":"private",' + raw[1:], raw.replace(RUN.encode(), b"c"*32),
                         raw.replace(BUILD.encode(), b"c"*64), b"\xff"):
                which.write_bytes(blob)
                self.assertEqual(invoke(1)["event"], "error")
            which.write_bytes(raw)
