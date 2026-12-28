"""Shared queue and standalone web measurements have separate authority and evidence."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from swg_test_studio import cli
from swg_test_studio.pull_board import MANAGER, TESTERS, fingerprint
from swg_test_studio.release_trace import released
from swg_test_studio.web_fleet import cli as fleet_cli, runner
from swg_test_studio.web_fleet.coverage import summarize_coverage
from swg_test_studio.web_fleet.world import summarize_world


class SharedBoardTests(unittest.TestCase):
    def setUp(self):
        context = patch.dict(os.environ, {"SWG_PULL_BOARD": "synthetic-board"})
        context.start()
        self.addCleanup(context.stop)

    def test_no_independent_launch_or_recovery_from_named_board(self):
        commands = (
            ["run", "--file", "plan.json", "--target", "worker=local", "--output", "run"],
            ["rehearse", "--file", "demo.json", "--output", "demo"],
            ["recover", "--owner", "example", "--reason", "example"],
        )
        with patch.object(fleet_cli, "execute") as dispatch, patch.object(cli, "emit") as emit:
            for who in (MANAGER, *TESTERS):
                for command in commands:
                    with self.subTest(actor=who, operation=command[0]):
                        os.environ["SWG_PULL_ACTOR"] = who
                        self.assertEqual(cli.main(["web-fleet", *command]), 1)
                        self.assertIn("Shared board", emit.call_args.args[0]["error"])
            dispatch.assert_not_called()

    def test_runner_refuses_before_inspecting_plan_or_allocating_slots(self):
        plan, store = Mock(), Mock()
        with self.assertRaisesRegex(ValueError, "Shared board"):
            runner.run(plan, None, store, bindings=[])
        self.assertEqual(plan.mock_calls, [])
        self.assertEqual(store.mock_calls, [])

    def test_offline_template_needs_no_board_or_claim(self):
        with patch.object(cli, "emit") as emit, patch("swg_test_studio.pull.operate") as operation:
            self.assertEqual(cli.main(["web-fleet", "template"]), 0)
            self.assertEqual(emit.call_args.args[0]["kind"], "simulation")
            operation.assert_not_called()

    def test_report_and_ledger_destinations_stay_outside_shared_board(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            board = root / "board"
            board.mkdir()
            os.environ["SWG_PULL_BOARD"] = str(board)
            targets = [board, root / "other" / ".." / "board" / "report"]
            try:
                (root / "alias").symlink_to(board, target_is_directory=True)
            except (NotImplementedError, OSError):
                pass
            else:
                targets.append(root / "alias" / "nested")
            # Some macOS filesystems preserve spelling and fold case for lookup.
            folded = root / "BOARD"
            if folded.exists() and folded.samefile(board):
                targets.append(folded / "output")
            for target in targets:
                workspace = ["--workspace", str(target)]
                commands = [
                    [*workspace, "web-fleet", "claims"],
                    [*workspace, "ticket-workflow", "list"],
                    [*workspace, "ticket-workflow", "show", "SWG-99999"],
                    [*workspace, "ticket-workflow", "record", "--file", "missing.json"],
                    [*workspace, "ticket-workflow", "adopt", "--file", "missing.json"],
                ]
                for verb in ("world", "import-coverage", "import"):
                    commands.append(["web-fleet", verb, "missing.json", "--output", str(target)])
                for args in commands:
                    with self.subTest(command=args), patch.object(cli, "emit") as emit:
                        self.assertEqual(cli.main(args), 1)
                        self.assertIn("board", emit.call_args.args[0]["error"].lower())
                self.assertEqual(list(board.iterdir()), [])
            # Creating missing parents along this spelling must leave the board untouched.
            indirect = board / "new" / ".." / ".." / "outside"
            with patch.object(cli, "emit"):
                cli.main(["--workspace", str(indirect), "web-fleet", "claims"])
            self.assertEqual(list(board.iterdir()), [])
            with patch.object(cli, "emit") as emit:
                self.assertEqual(cli.main(["--workspace", str(root / "board-extra"),
                                           "web-fleet", "claims"]), 0)
                emit.assert_called_once_with({"claims": []})
            self.assertEqual(list(board.iterdir()), [])

    def test_native_reviews_and_release_cannot_substitute_for_world_proof(self):
        # A fresh observation may be collected while its process is still active.
        ref = {"path": "evidence/synthetic/record.json", "sha256": "a"*64}
        report = {"id": "sample", "outcome": "pass", "evidence": ref}
        ordinary = dict(id="sample", requester="requester", revision=ref, report=report,
                        review="Reviewed", report_sha256=fingerprint(report))
        fresh = dict(id="sample", requester="requester", revision=ref, report=ref, tickets=[],
                     review=dict(outcome="pass", expected="b"*64, reviewer=MANAGER,
                                 summary="Reviewed"))
        kinds = ("session_in", "pending", "session_out", "persisted", "released")
        trace = [dict(alias="slot", attempt="sample", actor="actor", authority="realm",
                      kind=kind, seq=i) for i, kind in enumerate(kinds)]
        trace[-1].update(complete=True, unload_originated=True, client_clear=True, world_clear=True,
                         pending_clear=True, transfer=False, reconnect=False)
        self.assertTrue(released(trace))
        for evidence in (ordinary, fresh, trace):
            for review in (summarize_world, summarize_coverage):
                with self.subTest(reader=review.__name__), self.assertRaises(ValueError):
                    review(evidence)


if __name__ == "__main__":
    unittest.main()
