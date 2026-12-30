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
        self.assertEqual(TicketLedger(self.workspace).record(self.receipt("claimed", 1))["next"],
                         ["implemented", "tested"])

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
        self.assertEqual((log["event"], log["stage"], log["next"]),
                         ("adopt", "claimed", ["implemented", "tested"]))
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

    def review_steps(self, status="untested", *, passed=0, failed=0):
        self.steps = {row["event"]: row for row in template(review=True)}
        self.steps["implemented"]["game"].update(status=status, passed=passed, failed=failed)
        self.steps["commented"]["test_status"] = status

    def test_review_accepts_every_honest_outcome_and_always_retains_in_progress(self):
        for status, passed, failed in (("untested", 0, 0), ("partial", 1, 0), ("passed", 2, 0),
                                       ("failed", 0, 1), ("failed", 1, 1)):
            with self.subTest(status=status, passed=passed, failed=failed):
                self.review_steps(status, passed=passed, failed=failed)
                path = self.workspace / f"{status}{passed}"
                self.ledger = TicketLedger(path)
                state = self.through("commented")
                self.assertEqual(state["next"], ["updated", "corrected"])
                self.assertEqual(state["status"], "In Progress")
                self.assertEqual(state["game"]["status"], status)
                self.assertEqual(state["targets"]["swg-source/dsrc"]["published"], COMMIT)
                log = TicketLedger(path).show(KEY)
                self.assertEqual([row["event"] for row in log["history"]], list(self.steps))
                self.assertEqual(log["current"], state)
                self.assertNotIn(ACCOUNT, json.dumps(log))
                self.assertNotIn(self.steps["reserve"]["jira"]["summary"], json.dumps(log))
                self.steps["done"] = template()[-1]
                self.assert_rejected(self.receipt("done"))

    def test_review_rejects_incomplete_work_and_inconsistent_game_status(self):
        self.review_steps()
        self.through("claimed")
        for update in ({"implementation_complete": 1}, {"implementation_complete": False},
                       {"kind": "simulation"}, {"status": "partial"}, {"status": "passed"},
                       {"status": "failed"}, {"status": "pending"}, {"status": None},
                       {"passed": -1}, {"failed": -1}, {"required": 0}, {"passed": 1},
                       {"passed": False}, {"failed": True}, {"required": 2.0}, {"required": True},
                       {"failed": 2, "passed": 1, "status": "failed"},
                       {"failed": 1, "passed": 1, "status": "partial"},
                       {"status": "partial", "passed": 2}, {"evidence_sha256": "0" * 64}):
            with self.subTest(change=update):
                item = self.receipt("implemented")
                item["game"].update(update)
                self.assert_rejected(item)
        item = self.receipt("implemented")
        del item["game"]["status"]
        self.assert_rejected(item)
        self.assert_rejected(self.receipt("committed", 3))

    def test_review_checks_ownership_scope_targets_and_comment_status(self):
        self.review_steps()
        self.through("claimed")
        for field, value in (("issue_type", "Bug"), ("summary", "New scope"), ("assignee_id", None),
                             ("status", "Done"), ("current_user_id", "new-user")):
            bad = self.receipt("implemented")
            bad["jira"][field] = value
            self.assert_rejected(bad)
        for update in ({"matching_commits": [COMMIT]}, {"branch": "main"}, {"tree": TREE[:8]}):
            bad = self.receipt("implemented")
            bad["targets"][0].update(update)
            self.assert_rejected(bad)
        self.ledger.record(self.receipt("implemented"))
        for update in ({"tree": BASE}, {"parent": COMMIT}, {"remote_head": TREE},
                       {"matching_commits": [COMMIT]}):
            bad = self.receipt("committed")
            bad["target"].update(update)
            self.assert_rejected(bad)
        self.ledger.record(self.receipt("committed"))
        self.assert_rejected(self.receipt("commented", 5))
        wrong = self.receipt("pushed")
        wrong["target"]["commit"] = BASE
        self.assert_rejected(wrong)
        self.ledger.record(self.receipt("pushed"))
        bad = self.receipt("commented")
        del bad["test_status"]
        self.assert_rejected(bad)
        for update in ({"test_status": "passed"}, {"commits": {}}, {"comment_id": "0"},
                       {"evidence_sha256": "a" * 64}):
            self.assert_rejected(dict(self.receipt("commented"), **update))
        bad = self.receipt("commented")
        bad["jira"]["status"] = "Done"
        self.assert_rejected(bad)
        self.ledger.record(self.receipt("commented"))

    def test_review_updated_records_later_results_for_only_the_published_commits(self):
        self.review_steps()
        initial = self.through("commented")
        game = dict(initial["game"], status="passed", passed=2, evidence_sha256="a" * 64)
        update = dict(self.receipt("commented", 7), event="updated", test_status="passed",
                      game=game, evidence_sha256=game["evidence_sha256"])
        for fields in ({"game": initial["game"], "test_status": "untested",
                        "evidence_sha256": initial["game"]["evidence_sha256"]},
                       {"game": dict(game, required=1, passed=1)}, {"game": dict(game, passed=0)},
                       {"commits": {"swg-source/dsrc": BASE}}, {"test_status": "partial"},
                       {"evidence_sha256": "b" * 64}, {"jira": dict(update["jira"], status="Done")},
                       {"jira": dict(update["jira"], assignee_id="different")}):
            self.assert_rejected(dict(update, **fields))
        amended = TicketLedger(self.workspace).record(update)
        self.assertEqual(amended["stage"], "commented")
        self.assertEqual(amended["status"], "In Progress")
        self.assertEqual(amended["game"], game)
        self.assertEqual(amended["targets"], initial["targets"])
        self.assertEqual(self.ledger.show(KEY)["history"][-2], initial)
        self.assert_rejected(self.receipt("pushed", 8))
        self.assert_rejected(self.receipt("committed", 8))
        game = dict(game, status="failed", passed=1, failed=1, evidence_sha256="f" * 64)
        another = dict(self.receipt("commented", 8), event="updated", test_status="failed",
                       game=game, comment_id="98766", evidence_sha256=game["evidence_sha256"])
        self.assertEqual(self.ledger.record(another)["comment_id"], "98766")

    def test_review_recheck_preserves_local_commit_or_requires_new_parent(self):
        self.review_steps()
        self.through("committed")
        retry = dict(self.receipt("implemented", 5), event="rechecked")
        lost = deepcopy(retry)
        lost["targets"][0]["remote_head"] = COMMIT
        self.assert_rejected(lost)
        self.assertEqual(self.ledger.record(retry)["stage"], "committed")
        self.assert_rejected(self.receipt("committed", 6))
        moved = dict(self.receipt("implemented", 6), event="rechecked")
        self.assert_rejected(dict(moved, game=dict(moved["game"], passed=2, status="passed")))
        moved["targets"][0].update(remote_head="f" * 40, tree="e" * 40)
        self.assert_rejected(moved)
        moved["game"]["evidence_sha256"] = "a" * 64
        self.assertEqual(self.ledger.record(moved)["stage"], "implemented")
        self.assert_rejected(self.receipt("committed", 7))
        commit = self.receipt("committed", 7)
        commit["target"].update(parent="f" * 40, remote_head="f" * 40, tree="e" * 40, commit="d" * 40)
        self.assertEqual(self.ledger.record(commit)["next"], ["pushed", "rechecked"])

    def test_recheck_and_retest_keep_original_required_count(self):
        for review in (False, True):
            with self.subTest(review=review):
                self.ledger = TicketLedger(self.workspace / str(review))
                if review:
                    self.review_steps()
                self.through("committed")
                for count in (1, 3):
                    item = dict(self.receipt("implemented" if review else "tested", 5),
                                event="rechecked" if review else "retested")
                    item["game"].update(required=count, passed=count, evidence_sha256="1" * 64)
                    if review:
                        item["game"]["status"] = "passed"
                    self.assert_rejected(item)
                    item["targets"][0]["tree"] = "f" * 40
                    self.assert_rejected(item)

    def test_review_recheck_cannot_reuse_a_superseded_report(self):
        self.review_steps()
        initial = self.through("committed")
        partial = dict(self.receipt("implemented", 5), event="rechecked")
        partial["game"].update(status="partial", passed=1, evidence_sha256="1" * 64)
        self.ledger.record(partial)
        self.ledger = TicketLedger(self.workspace)
        replay = dict(self.receipt("implemented", 6), event="rechecked")
        self.assert_rejected(replay)
        replay["game"].update(status="passed", passed=2)
        self.assert_rejected(replay)
        replay["game"]["evidence_sha256"] = "2" * 64
        current = self.ledger.record(replay)
        self.assertEqual(current["targets"], initial["targets"])
        self.assertEqual(current["game"]["status"], "passed")

    def test_review_later_results_require_new_evidence_across_the_whole_ticket(self):
        self.review_steps()
        self.through("implemented")
        recheck = dict(self.receipt("implemented", 4), event="rechecked")
        recheck["game"]["evidence_sha256"] = "1" * 64
        self.ledger.record(recheck)
        self.ledger.record(self.receipt("committed", 5))
        self.ledger.record(self.receipt("pushed", 6))
        self.ledger.record(dict(self.receipt("commented", 7), evidence_sha256="1" * 64))
        initial = self.receipt("implemented")["game"]
        first = dict(self.receipt("commented", 8), event="updated", test_status="partial",
                     evidence_sha256="2" * 64, game=dict(initial, status="partial", passed=1,
                                                        evidence_sha256="2" * 64))
        self.ledger.record(first)
        self.ledger = TicketLedger(self.workspace)
        for digest in (initial["evidence_sha256"], "1" * 64, "2" * 64, "3" * 64):
            later = dict(self.receipt("commented", 9), event="updated", test_status="passed",
                         evidence_sha256=digest, game=dict(initial, status="passed", passed=2,
                                                          evidence_sha256=digest))
            if digest != "3" * 64:
                self.assert_rejected(later)
            else:
                state = self.ledger.record(later)
                self.assertEqual(state["game"]["status"], "passed")
                self.assertEqual(state["status"], "In Progress")
                self.assertEqual(state["next"], ["updated", "corrected"])

    def test_claim_cannot_switch_review_and_tested_routes_after_publication_begins(self):
        candidate = self.receipt("tested", 5)
        self.review_steps("passed", passed=2)
        self.through("committed")
        self.assert_rejected(dict(candidate, event="retested"))
        self.ledger = TicketLedger(self.workspace / "tested")
        other = dict(self.receipt("implemented", 5), event="rechecked")
        self.steps = {row["event"]: row for row in template()}
        self.through("committed")
        self.assert_rejected(other)

    def test_review_equivalent_implementation_requires_remote_proof_and_no_duplicate(self):
        self.review_steps()
        match = dict(commit=COMMIT, tree=TREE, complete=True, evidence_sha256="e" * 64)
        for event in ("reserve", "implemented"):
            self.steps[event]["targets"][0].update(matching_commits=[COMMIT], remote_head=COMMIT,
                                                     equivalent=match)
        self.assertEqual(self.through("implemented")["stage"], "committed")
        self.assert_rejected(self.receipt("committed"))
        self.assert_rejected(self.receipt("commented", 4))
        self.ledger.record(self.receipt("pushed", 4))
        self.assertEqual(self.ledger.record(self.receipt("commented", 5))["status"], "In Progress")

    def test_current_view_of_older_claim_keeps_original_history(self):
        # Write a receipt using the earlier version's claim choices.
        with patch.dict("swg_test_studio.ticket_workflow._NEXT", claimed=("tested",)):
            prior = self.through("claimed")
        self.assertEqual(prior["next"], ["tested"])
        log = TicketLedger(self.workspace).show(KEY)
        self.assertEqual(log["history"][-1], prior)
        self.assertEqual(log["current"]["next"], ["implemented", "tested"])
        self.assertEqual(self.ledger.list(), [log["current"]])
        self.review_steps()
        self.ledger.record(self.receipt("implemented"))
        self.assertEqual(self.ledger.show(KEY)["history"][-2], prior)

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

    def test_review_cli_keeps_verified_ticket_open(self):
        self.review_steps()
        self.assertEqual(self.invoke("template", "--review"), template(review=True))
        self.assertNotIn("done", self.steps)
        path = self.home / "review.json"
        for action in self.steps:
            path.write_text(json.dumps(self.receipt(action)), encoding="utf-8")
            self.invoke("record", "--file", path)
        current = self.invoke("show", KEY)["current"]
        self.assertEqual(current["status"], "In Progress")
        self.assertEqual(current["next"], ["updated", "corrected"])
        self.assertEqual(current["game"]["status"], "untested")

    def correction(self, revision, *, matches=(COMMIT,), tree="e" * 40, digest="e" * 64):
        item = dict(self.receipt("implemented", revision), event="corrected")
        item["game"].update(evidence_sha256=digest)
        item["targets"] = item["targets"][:1]
        item["targets"][0].update(tree=tree, matching_commits=list(matches), remote_head=matches[0])
        return item

    def publication(self, change, sha):
        revision = change["revision"]
        row = change["targets"][0]
        commit = self.receipt("committed", revision + 1)
        commit["target"] = dict(row, parent=row["remote_head"], commit=sha)
        commit["target"].pop("ancestry_sha256", None)
        push = self.receipt("pushed", revision + 2)
        push["target"].update(repo=row["repo"], commit=sha, remote_head=sha)
        comment = self.receipt("commented", revision + 3)
        comment.update(comment_id=str(10000 + revision), commits={row["repo"].lower(): sha},
                       evidence_sha256=change["game"]["evidence_sha256"])
        return commit, push, comment

    def test_two_corrections_resume_without_republishing_or_reusing_evidence(self):
        self.review_steps()
        first = self.through("commented")
        second, third = "2" * 40, "3" * 40
        change = self.correction(7)
        commit, push, comment = self.publication(change, second)
        state = self.ledger.record(change)
        self.assertNotIn("comment_id", state)
        self.assertEqual(state["next"], ["committed", "rechecked"])
        self.assert_rejected(self.receipt("committed", 8))
        self.ledger.record(commit)
        self.assert_rejected(dict(change, revision=9))
        self.ledger.record(push)
        self.ledger = TicketLedger(self.workspace)
        self.assertEqual(self.ledger.list()[0]["next"], ["commented"])
        self.assert_rejected(self.receipt("pushed", 10))
        self.assert_rejected(self.receipt("commented", 10))
        self.ledger.record(comment)
        game = dict(change["game"], status="partial", passed=1, evidence_sha256="4" * 64)
        self.ledger.record(dict(comment, event="updated", revision=11, test_status="partial",
                                jira=self.receipt("claimed", 11)["jira"], game=game,
                                evidence_sha256=game["evidence_sha256"]))
        change = self.correction(12, matches=[second, COMMIT], tree="f" * 40, digest="5" * 64)
        for digest in ("d" * 64, "e" * 64, "4" * 64):
            self.assert_rejected(dict(change, game=dict(change["game"], evidence_sha256=digest)))
        for matches in ([second], [COMMIT, second], [second, COMMIT, third], [second, second]):
            self.assert_rejected(dict(change, targets=[dict(change["targets"][0], matching_commits=matches)]))
        for head in (BASE, COMMIT):
            bad = dict(change["targets"][0], remote_head=head, ancestry_sha256="f" * 64)
            self.assert_rejected(dict(change, targets=[bad]))
        self.assert_rejected(dict(change, targets=[dict(change["targets"][0], tree=TREE)]))
        self.ledger.record(change)
        commit, push, comment = self.publication(change, third)
        for wrong in (dict(commit["target"], commit=COMMIT), dict(commit["target"], commit=BASE),
                      dict(commit["target"], matching_commits=[])):
            self.assert_rejected(dict(commit, target=wrong))
        self.ledger.record(commit)
        self.assert_rejected(dict(push, target=dict(push["target"], remote_head=COMMIT, ancestry_sha256="a" * 64)))
        self.ledger.record(push)
        state = self.ledger.record(comment)
        self.assertEqual(state["status"], "In Progress")
        self.assertEqual(state["next"], ["updated", "corrected"])
        history = self.ledger.show(KEY)["history"]
        self.assertEqual(history[6], first)
        self.assertEqual([r["targets"]["swg-source/dsrc"]["published"] for r in history
                          if r["event"] == "commented"], [COMMIT, second, third])

    def test_correction_requires_same_owner_new_tree_complete_history_and_prior_ancestry(self):
        self.review_steps()
        self.through("pushed")
        self.assert_rejected(self.correction(6))
        self.ledger.record(self.receipt("commented"))
        change = self.correction(7)
        for field in ({"worker": "other"}, {"revision": 6}, {"targets": []},
                      {"game": dict(change["game"], required=3)},
                      {"game": dict(change["game"], implementation_complete=False)}):
            self.assert_rejected(dict(change, **field))
        for fields in ({"assignee_id": "other"}, {"status": "Done"}, {"summary": "New scope"}):
            self.assert_rejected(dict(change, jira=dict(change["jira"], **fields)))
        with self.assertRaises(ValueError):
            TicketLedger(self.workspace, holds={KEY}).record(change)
        for fields in ({"tree": TREE}, {"matching_commits": []}, {"branch": "other"},
                       {"repo": "other/repo"}, {"equivalent": {}}, {"ancestry_sha256": "6" * 64},
                       {"remote_head": "f" * 40}, {"remote_head": BASE, "ancestry_sha256": "f" * 64}):
            self.assert_rejected(dict(change, targets=[dict(change["targets"][0], **fields)]))
        change["targets"][0].update(remote_head="f" * 40, ancestry_sha256="6" * 64)
        self.ledger.record(change)
        commit, _, _ = self.publication(change, "2" * 40)
        self.ledger.record(commit)
        check = dict(change, event="rechecked", revision=9, jira=self.receipt("claimed", 9)["jira"])
        self.assertEqual(self.ledger.record(check)["stage"], "committed")
        check.update(revision=10, jira=self.receipt("claimed", 10)["jira"])
        check["targets"][0].update(remote_head="2" * 40)
        self.assert_rejected(check)
        check["targets"][0].update(remote_head="9" * 40, tree="8" * 40)
        del check["targets"][0]["ancestry_sha256"]
        self.assert_rejected(check)
        check["targets"][0]["ancestry_sha256"] = "9" * 64
        self.assert_rejected(check)
        check["game"]["evidence_sha256"] = "7" * 64
        self.assertEqual(self.ledger.record(check)["stage"], "implemented")
        self.assert_rejected(dict(commit, revision=11, jira=self.receipt("claimed", 11)["jira"]))
        for receipt in self.publication(check, "3" * 40):
            self.ledger.record(receipt)

    def test_correction_keeps_other_publications_and_cannot_change_two_targets(self):
        self.review_steps()
        other, companion = "swg-source/client-assets", "9" * 40
        match = dict(commit=companion, tree=TREE, complete=True, evidence_sha256="1" * 64)
        for step in ("reserve", "implemented"):
            row = self.steps[step]["targets"][0]
            self.steps[step]["targets"].append(dict(row, repo=other, matching_commits=[companion],
                                                    equivalent=match, remote_head=companion))
        self.through("pushed")
        pair = self.receipt("pushed", 6)
        pair["target"].update(repo=other, remote_head=companion, commit=companion)
        self.ledger.record(pair)
        initial = self.receipt("commented", 7)
        initial["commits"][other] = companion
        self.ledger.record(initial)
        change = self.correction(8)
        self.assert_rejected(change)
        row = dict(change["targets"][0], repo=other, remote_head=companion, matching_commits=[companion])
        change["targets"].append(row)
        self.assert_rejected(change)
        row.update(tree=TREE, remote_head="7" * 40)
        self.assert_rejected(change)
        row["ancestry_sha256"] = "8" * 64
        state = self.ledger.record(change)
        self.assertEqual(state["targets"][other]["published"], companion)
        commit, push, comment = self.publication(change, "6" * 40)
        self.ledger.record(commit)
        self.assert_rejected(dict(pair, revision=10, jira=self.receipt("claimed", 10)["jira"]))
        self.ledger.record(push)
        self.assert_rejected(comment)
        comment["commits"][other] = companion
        self.ledger.record(comment)

        # Correct the equivalent companion next, keeping both previous primary SHAs.
        primary = "6" * 40
        change = self.correction(12, matches=[companion], tree="a" * 40, digest="2" * 64)
        row = change["targets"][0]
        row.update(repo=other, remote_head="7" * 40, ancestry_sha256="8" * 64)
        change["targets"].append(dict(repo=commit["target"]["repo"], branch=row["branch"],
                                      tree=commit["target"]["tree"], remote_head=primary,
                                      matching_commits=[primary]))
        self.assert_rejected(change)
        change["targets"][1]["matching_commits"].append(COMMIT)
        self.ledger.record(change)
        commit, push, comment = self.publication(change, "8" * 40)
        comment["commits"]["swg-source/dsrc"] = primary
        push["target"].update(remote_head="4" * 40, ancestry_sha256="5" * 64)
        for receipt in (commit, push, comment):
            self.ledger.record(receipt)

    def test_tested_policy_cannot_start_a_correction(self):
        self.through("commented")
        self.review_steps()
        self.assert_rejected(self.correction(7))
