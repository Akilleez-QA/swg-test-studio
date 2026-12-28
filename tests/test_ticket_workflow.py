"""End-to-end workflow receipts. Uses synthetic connector data and temporary local ledgers."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import sqlite3
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from swg_test_studio.cli import main
from swg_test_studio.ticket_workflow import TicketLedger, template


KEY = "SWG-99999"
ACCOUNT = "712020:synthetic-id"
BASE = "a" * 40
TREE = "b" * 40
COMMIT = "c" * 40


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.home = Path(root.name)
        self.workspace = self.home / "worker space"
        self.ledger = TicketLedger(self.workspace)
        self.start = time.time_ns() // 1_000_000 - 10_000
        self.steps = {s["event"]: s for s in template()}

    def receipt(self, action, rev=None):
        item = deepcopy(template(adopt=True) if action == "adopt" else self.steps[action])
        if rev is not None:
            item["revision"] = rev
        jira = item["jira"]
        jira.update(source="atlassian-connector", key=KEY, current_user_id=ACCOUNT,
                    assignee_id=None if action == "reserve" else ACCOUNT,
                    read_ms=self.start + item["revision"], labels=["implementation", "from-investigation"])
        if action == "adopt":
            item["prior"].update(account_id=ACCOUNT, key=KEY, claimed_ms=self.start - 3_600_000)
        return item

    def through(self, stage):
        for event in self.steps:
            state = self.ledger.record(self.receipt(event))
            if event == stage:
                return state
        self.fail("Missing test stage")

    def assert_rejected(self, item, *, adopt=False):
        before = self.ledger.list()
        with self.assertRaises(ValueError):
            (self.ledger.adopt if adopt else self.ledger.record)(item)
        self.assertEqual(self.ledger.list(), before)

    def test_complete_flow_redacts_raw_account_and_preserves_history(self):
        state = self.through("done")
        self.assertEqual(state["next"], [])
        self.assertEqual(state["revision"], 8)
        log = TicketLedger(self.workspace).show(KEY)
        self.assertEqual(log["current"]["status"], "Done")
        self.assertEqual([row["event"] for row in log["history"]], list(self.steps))
        self.assertEqual(state["targets"]["swg-source/dsrc"]["published"], COMMIT)
        self.assertNotIn(ACCOUNT, json.dumps(log))
        self.assertNotIn(ACCOUNT.encode(), self.ledger.path.read_bytes())
        self.assert_rejected(self.receipt("reserve", 8))
        self.assert_rejected(self.receipt("done", 8))

    def test_one_step_transition_and_resume_after_assignment(self):
        initial = self.receipt("reserve")
        initial["jira"]["assignee_id"] = "legacy-owner"
        state = self.ledger.record(initial)
        self.assertFalse(state["assigned_to_me"])
        self.assertNotIn("tested", state["next"])
        still_todo = self.receipt("claimed", 1)
        still_todo["jira"]["status"] = "To Do"
        self.assert_rejected(still_todo)
        self.assertEqual(TicketLedger(self.workspace).record(self.receipt("claimed", 1))["next"], ["tested"])

    def test_only_live_fresh_eligible_implementation(self):
        for field, value in (
            ("source", "offline"), ("read_ms", self.start - 300_000), ("read_ms", self.start + 60_000),
            ("read_ms", True), ("issue_type", "Epic"), ("issue_type", " epic "), ("labels", []),
            ("labels", ["implementation", "iNvEsTiGaTiOn"]), ("summary", "Investigation requested"),
            ("status", "In Progress"), ("status", "Done"),
            ("key", "XYZ-1"), ("issue_id", 1234), ("current_user_id", None),
        ):
            with self.subTest(field=field, value=value):
                item = self.receipt("reserve")
                item["jira"][field] = value
                self.assert_rejected(item)
        self.assert_rejected(template()[0])
        with self.assertRaises(ValueError):
            TicketLedger(self.workspace, holds={KEY}).record(self.receipt("reserve"))
        with self.assertRaises(ValueError):
            TicketLedger(self.workspace, holds={KEY}).adopt(self.receipt("adopt"))

    def test_duplicate_and_malformed_git_targets(self):
        for update in ({"matching_commits": [COMMIT]}, {"repo": "https://somewhere/example"},
                       {"branch": "../main"}, {"branch": "feature//foo"}, {"remote_head": BASE[:8]},
                       {"remote_head": "0" * 40}, {"unknown": "private"}):
            item = self.receipt("reserve")
            item["targets"][0].update(update)
            self.assert_rejected(item)
        item = self.receipt("reserve")
        item["targets"].append(dict(item["targets"][0], repo="swg-source/dsrc"))
        self.assert_rejected(item)

    def test_status_and_ownership_are_verified_after_every_action(self):
        self.ledger.record(self.receipt("reserve"))
        for event in list(self.steps)[1:]:
            for change in ({"issue_id": "7890"}, {"assignee_id": None}, {"assignee_id": "other"},
                           {"current_user_id": "other", "assignee_id": "other"},
                           {"labels": ["implementation", "Investigation"]}, {"status": "Review"},
                           {"read_ms": self.start}):
                bad = self.receipt(event)
                bad["jira"].update(change)
                self.assert_rejected(bad)
            self.assert_rejected(dict(self.receipt(event), worker="other"))
            self.ledger.record(self.receipt(event))

    def test_adoption_needs_separate_authorization_and_live_owner(self):
        self.assert_rejected(self.receipt("adopt"))
        self.assert_rejected(self.receipt("reserve"), adopt=True)
        for key, value in (
            ("worker", "other"), ("account_id", "other"), ("from", "In Progress"), ("to", "Done"),
            ("verified", False), ("authorized", 1), ("key", "SWG-888"), ("issue_id", "789"),
            ("claimed_ms", self.start + 1), ("evidence_sha256", None),
        ):
            item = self.receipt("adopt")
            item["prior"][key] = value
            self.assert_rejected(item, adopt=True)
        for update in ({"status": "To Do"}, {"assignee_id": "other"}, {"source": "archive"}):
            item = self.receipt("adopt")
            item["jira"].update(update)
            self.assert_rejected(item, adopt=True)
        log = self.ledger.adopt(self.receipt("adopt"))
        self.assertEqual((log["event"], log["stage"], log["next"]), ("adopt", "claimed", ["tested"]))
        self.assertNotIn(ACCOUNT, json.dumps(log))
        self.assert_rejected(self.receipt("adopt", 1), adopt=True)
        self.ledger.record(self.receipt("tested", 1))

    def test_unfinished_or_synthetic_tests_do_not_allow_commits(self):
        self.through("claimed")
        for update in ({"implementation_complete": False}, {"passed": 1}, {"failed": 1},
                       {"kind": "simulation"}, {"kind": "unit"}, {"failed": False},
                       {"evidence_sha256": BASE}, {"passed": 0, "required": 0}):
            item = self.receipt("tested")
            item["game"].update(update)
            self.assert_rejected(item)
        for name in ("committed", "pushed", "commented", "done"):
            self.assert_rejected(self.receipt(name, 3))
        item = self.receipt("tested")
        item["targets"][0]["matching_commits"] = [COMMIT]
        self.assert_rejected(item)

    def test_commit_must_match_tested_target_and_push_must_match_commit(self):
        self.through("tested")
        for change in ({"branch": "main"}, {"repo": "other/project"}, {"remote_head": COMMIT},
                       {"parent": TREE}, {"tree": BASE}, {"commit": BASE}, {"matching_commits": [COMMIT]}):
            item = self.receipt("committed")
            item["target"].update(change)
            self.assert_rejected(item)
        self.ledger.record(self.receipt("committed"))
        for change in ({"branch": "main"}, {"remote_head": BASE}, {"commit": TREE}):
            item = self.receipt("pushed")
            item["target"].update(change)
            self.assert_rejected(item)
        self.assert_rejected(self.receipt("commented", 5))
        self.assert_rejected(self.receipt("done", 5))
        self.assertEqual(TicketLedger(self.workspace).record(self.receipt("pushed"))["stage"], "pushed")

    def test_comment_must_link_the_published_code_and_evidence_before_done(self):
        self.through("pushed")
        self.assert_rejected(self.receipt("done", 6))
        for change in ({"commits": {}}, {"commits": {"swg-source/dsrc": BASE}},
                       {"comment_id": ""}, {"evidence_sha256": "f" * 64}):
            self.assert_rejected(dict(self.receipt("commented"), **change))
        self.ledger.record(self.receipt("commented"))
        self.assert_rejected(dict(self.receipt("done"), comment_id="3333"))

    def test_multi_repo_rebase_after_partial_push_preserves_first_publication(self):
        other = "SWG-Source/client-assets"
        for action in ("reserve", "assigned", "claimed", "tested"):
            item = self.receipt(action)
            if "targets" in item:
                item["targets"].append(dict(item["targets"][0], repo=other))
            self.ledger.record(item)
        self.ledger.record(self.receipt("committed"))
        self.assert_rejected(self.receipt("pushed"))
        self.assert_rejected(self.receipt("committed", 5))
        extra = self.receipt("committed", 5)
        extra["target"].update(repo=other, commit="d" * 40)
        self.ledger.record(extra)
        self.ledger.record(self.receipt("pushed", 6))
        self.assert_rejected(self.receipt("pushed", 7))
        self.assert_rejected(self.receipt("commented", 7))
        retest = dict(self.receipt("tested", 7), event="retested")
        retest["targets"].append(dict(retest["targets"][0], repo=other, remote_head="e" * 40))
        self.assert_rejected(retest)
        retest["targets"][0].update(remote_head=COMMIT, matching_commits=[COMMIT])
        status = TicketLedger(self.workspace).record(retest)
        self.assertEqual(status["targets"]["swg-source/dsrc"]["published"], COMMIT)
        self.assertNotIn("commit", status["targets"][other.lower()])
        self.assert_rejected(self.receipt("committed", 8))
        extra = self.receipt("committed", 8)
        extra["target"].update(repo=other, parent="e" * 40, remote_head="e" * 40, commit="f" * 40)
        self.ledger.record(extra)
        extra = self.receipt("pushed", 9)
        extra["target"].update(repo=other, remote_head="f" * 40, commit="f" * 40)
        self.ledger.record(extra)
        self.assert_rejected(self.receipt("commented", 10))
        comments = self.receipt("commented", 10)
        comments["commits"][other.lower()] = "f" * 40
        self.ledger.record(comments)
        self.assertEqual(self.ledger.record(self.receipt("done", 11))["stage"], "done")

    def test_retesting_identical_tree_keeps_local_commit(self):
        self.through("committed")
        result = self.ledger.record(dict(self.receipt("tested", 5), event="retested"))
        self.assertEqual(result["stage"], "committed")
        self.assert_rejected(self.receipt("committed", 6))

    def test_lost_push_receipt_cannot_generate_a_duplicate_commit(self):
        self.through("committed")
        new_test = dict(self.receipt("tested", 5), event="retested")
        new_test["targets"][0]["remote_head"] = COMMIT
        self.assert_rejected(new_test)
        impossible = self.receipt("pushed")
        impossible["target"].update(remote_head=BASE, ancestry_sha256="e" * 64)
        self.assert_rejected(impossible)
        self.assertEqual(self.ledger.record(self.receipt("pushed"))["next"], ["commented"])

    def test_existing_change_is_a_candidate_until_tested_and_confirmed_remote(self):
        match = dict(commit=COMMIT, tree=TREE, complete=True, evidence_sha256="f" * 64)
        reserve = self.receipt("reserve")
        reserve["targets"][0].update(matching_commits=[COMMIT], remote_head=COMMIT, equivalent=match)
        for change in ({"complete": False}, {"commit": BASE}, {"evidence_sha256": ""}):
            bad = deepcopy(reserve)
            bad["targets"][0]["equivalent"].update(change)
            self.assert_rejected(bad)
        status = self.ledger.record(reserve)
        self.assertNotIn("commit", status["targets"]["swg-source/dsrc"])
        self.ledger.record(self.receipt("assigned"))
        self.ledger.record(self.receipt("claimed"))
        self.assert_rejected(self.receipt("tested"))
        self.assert_rejected(self.receipt("pushed", 3))
        tests = self.receipt("tested")
        tests["targets"][0].update(reserve["targets"][0], tree=BASE)
        self.assert_rejected(tests)
        tests["targets"][0]["tree"] = TREE
        state = self.ledger.record(tests)
        self.assertEqual(state["stage"], "committed")
        self.assertNotIn("published", state["targets"]["swg-source/dsrc"])
        self.assert_rejected(self.receipt("committed", 4))
        self.assert_rejected(self.receipt("commented", 4))
        self.ledger.record(self.receipt("pushed", 4))
        self.ledger.record(self.receipt("commented", 5))
        self.assertEqual(self.ledger.record(self.receipt("done", 6))["stage"], "done")

    def test_another_push_requires_ancestry_proof_and_exact_commit(self):
        self.through("committed")
        item = self.receipt("pushed")
        item["target"].update(remote_head="7" * 40)
        self.assert_rejected(item)
        item["target"]["ancestry_sha256"] = "wrong"
        self.assert_rejected(item)
        item["target"].update(ancestry_sha256="e" * 64, commit="9" * 40)
        self.assert_rejected(item)
        item["target"]["commit"] = COMMIT
        target = self.ledger.record(item)["targets"]["swg-source/dsrc"]
        self.assertEqual(target["published"], COMMIT)
        self.assertEqual(target["verified_head"], "7" * 40)

    def test_racing_selectors_win_once_per_issue(self):
        count = 16
        gate = threading.Barrier(count, timeout=20)

        def reserve(index):
            item = self.receipt("reserve")
            item["worker"] = f"coordinator-{index}"
            item["jira"]["key"] = f"SWG-{9000 + index % 2}"  # One ID, two competing key spellings.
            gate.wait()
            try:
                return TicketLedger(self.workspace).record(item)["worker"]
            except ValueError:
                return None

        with ThreadPoolExecutor(max_workers=count) as pool:
            winners = list(filter(None, pool.map(reserve, range(count))))
        self.assertEqual(winners, [self.ledger.list()[0]["worker"]])
        with self.assertRaises(ValueError):
            self.ledger.record(self.receipt("reserve"))

    def test_unrelated_tickets_can_be_claimed_in_parallel(self):
        def reserve(n):
            row = self.receipt("reserve")
            row["jira"].update(key=f"SWG-{10000+n}", issue_id=str(20000+n))
            return self.ledger.record(row)

        with ThreadPoolExecutor(max_workers=8) as pool:
            outcomes = list(pool.map(reserve, range(32)))
        self.assertEqual(len(outcomes), 32)
        self.assertEqual(len(self.ledger.list()), 32)

    def test_immutable_history_and_path_guards(self):
        self.through("claimed")
        with closing(sqlite3.connect(self.ledger.path)) as db:
            for sql in ("DELETE FROM history", "UPDATE history SET ticket='SWG-1900'",
                        "INSERT OR REPLACE INTO history SELECT * FROM history"):
                with self.assertRaises(sqlite3.IntegrityError):
                    db.execute(sql)
        self.assertEqual(len(self.ledger.show(KEY)["history"]), 3)
        self.ledger.path.rename(self.home / "moved")
        self.ledger.path.touch()
        with self.assertRaises(ValueError):
            self.ledger.list()

    def invoke(self, *args, code=0):
        output = StringIO()
        with redirect_stdout(output), patch("subprocess.Popen", side_effect=AssertionError("process")), \
                patch("socket.create_connection", side_effect=AssertionError("network")):
            rc = main(["--workspace", str(self.workspace), "ticket-workflow", *map(str, args)])
        self.assertEqual(rc, code, output.getvalue())
        self.assertNotIn(ACCOUNT, output.getvalue())
        return json.loads(output.getvalue())

    def test_cli_round_trip_and_strict_data(self):
        self.assertEqual(self.invoke("template"), template())
        self.assertEqual(self.invoke("list"), [])
        path = self.home / "fresh receipt.json"
        for raw in ('{"event":"reserve","event":"claimed"}', "{" + " " * 65537,
                    json.dumps(dict(self.receipt("reserve"), token="secret-value"))):
            path.write_text(raw, encoding="utf-8")
            error = self.invoke("record", "--file", path, code=1)
            self.assertNotIn("secret-value", str(error))
        for step in self.steps:
            path.write_text(json.dumps(self.receipt(step)), encoding="utf-8")
            if step == "reserve":
                self.invoke("record", "--file", path, "--hold", KEY, code=1)
            record = self.invoke("record", "--file", path)
            self.assertEqual(record["stage"], step)
        self.assertEqual(self.invoke("list"), [self.invoke("show", KEY)["current"]])

    def test_cli_adoption_requires_explicit_command(self):
        self.assertEqual(self.invoke("template", "--adopt"), template(adopt=True))
        path = self.home / "adopt.json"
        path.write_text(json.dumps(self.receipt("adopt")), encoding="utf-8")
        self.invoke("record", "--file", path, code=1)
        self.assertEqual(self.invoke("adopt", "--file", path)["stage"], "claimed")
        self.invoke("adopt", "--file", path, code=1)
        self.assertEqual(self.invoke("show", KEY)["current"]["prior"]["claimed_ms"], self.start - 3_600_000)
