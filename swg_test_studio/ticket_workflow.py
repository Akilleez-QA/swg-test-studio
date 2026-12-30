"""Local, append-only checkpoints for a trusted Jira connector and Git operator.

The operator performs all remote actions. A reservation coordinates workers in
one Studio workspace. Only a subsequent Jira readback can establish ownership.
"""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import stat
import time

from .model import exact
from .store import read_json


_APP_ID = 0x53574754  # SWGT
_EVENTS = {
    "reserve": ("targets",),
    "adopt": ("targets", "prior"),
    "assigned": (),
    "claimed": (),
    "implemented": ("targets", "game"),
    "corrected": ("targets", "game"),
    "rechecked": ("targets", "game"),
    "tested": ("targets", "game"),
    "retested": ("targets", "game"),
    "committed": ("target",),
    "pushed": ("target",),
    "commented": ("comment_id", "commits", "evidence_sha256"),
    "updated": ("comment_id", "commits", "evidence_sha256", "test_status", "game"),
    "done": ("comment_id",),
}
_NEXT = {
    None: ("reserve", "adopt"), "reserve": ("assigned", "claimed"), "assigned": ("claimed",),
    "claimed": ("implemented", "tested"), "tested": ("committed", "retested"),
    "committed": ("pushed", "retested"), "pushed": ("commented",),
    "commented": ("done",), "done": (),
}
_REVIEW_NEXT = {
    "implemented": ("committed", "rechecked"),
    "committed": ("pushed", "rechecked"),
    "commented": ("updated", "corrected"),
}


def _next(state):
    """An explicit test status fixes the review route for the rest of this claim."""
    stage = state.get("stage")
    if "status" in state.get("game", {}) and stage in _REVIEW_NEXT:
        return _REVIEW_NEXT[stage]
    return _NEXT[stage]


def _current(state):
    # Advertise both choices on older claims without modifying a historical snapshot.
    return dict(state, next=list(_next(state)))


def _check(condition, message):
    if not condition:
        raise ValueError(message)


def _field(value, pattern, label):
    _check(isinstance(value, str) and re.fullmatch(pattern, value), "Invalid " + label)
    return value


def _key(value):
    return _field(value, r"SWG-[1-9][0-9]{0,9}", "ticket key")


def _number(value):
    return _field(value, r"[1-9][0-9]{0,23}", "Jira ID")


def _digest(value, length=40):
    _field(value, r"[0-9a-f]{%d}" % length, "digest")
    _check(value.strip("0"), "An empty digest is invalid")
    return value


def _identity(value):
    account = _field(value, r"[A-Za-z0-9:_-]{1,128}", "Atlassian account ID")
    return hashlib.sha256(account.encode("ascii")).hexdigest()


def _readback(jira, event, now, previous):
    exact(jira, ("source", "read_ms", "key", "issue_id", "current_user_id", "assignee_id",
                 "status", "issue_type", "summary", "labels"), "Jira readback")
    _check(jira["source"] == "atlassian-connector", "A live connector readback is required")
    when = jira["read_ms"]
    _check(type(when) is int and 0 <= now - when <= 300_000 and when > previous,
           "Refresh the issue through the connector before recording this step")
    kind = jira["issue_type"]
    summary, labels = jira["summary"], jira["labels"]
    _check(isinstance(kind, str) and kind.strip() and kind.strip().casefold() != "epic"
           and isinstance(summary, str) and summary.strip() and not re.search(r"\binvestigation\b", summary, re.I)
           and isinstance(labels, list) and "implementation" in labels
           and all(isinstance(x, str) and x.strip().casefold() != "investigation" for x in labels),
           "Only eligible SWG implementation issues can enter this workflow")
    expected = "To Do" if event in ("reserve", "assigned") else "Done" if event == "done" else "In Progress"
    _check(jira["status"] == expected, "Unexpected Jira status. Reconcile the issue before continuing")
    actor = _identity(jira["current_user_id"])
    assigned = _identity(jira["assignee_id"]) if jira["assignee_id"] is not None else None
    _check(event == "reserve" or assigned == actor, "Jira has not confirmed assignment to the connected account")
    scope = hashlib.sha256(json.dumps([kind, summary], separators=(",", ":")).encode()).hexdigest()
    return {"key": _key(jira["key"]), "issue_id": _number(jira["issue_id"]), "account_sha256": actor,
            "scope_sha256": scope,
            "read_ms": when, "status": expected, "assigned_to_me": assigned == actor}


def _repository(row):
    repo = _field(row["repo"], r"[A-Za-z0-9][A-Za-z0-9_-]{0,99}/[A-Za-z0-9][A-Za-z0-9._-]{0,99}", "repository")
    branch = _field(row["branch"], r"[A-Za-z0-9_][A-Za-z0-9_./-]{0,199}", "branch")
    _check(".." not in branch and all(p and not p.startswith(".") and not p.endswith((".", ".lock"))
                                       for p in branch.split("/")), "Invalid branch")
    return repo.lower()


def _prior(prior, current):
    exact(prior, ("worker", "key", "issue_id", "account_id", "from", "to", "verified",
                  "authorized", "claimed_ms", "evidence_sha256"), "prior ownership")
    _check(prior["authorized"] is True and prior["verified"] is True
           and prior["from"] == "To Do" and prior["to"] == "In Progress"
           and type(prior["claimed_ms"]) is int and 0 < prior["claimed_ms"] < current["read_ms"]
           and all(prior[k] == current[k] for k in ("worker", "key", "issue_id"))
           and _identity(prior["account_id"]) == current["account_sha256"],
           "Require the same worker's authorized, verified earlier claim for this account and issue")
    return {"claimed_ms": prior["claimed_ms"], "evidence_sha256": _digest(prior["evidence_sha256"], 64)}


def _matches(target):
    return [entry["commit"] for entry in target.get("supersedes", ())]


def _superseded(target, sha):
    return any(sha in (entry["commit"], entry.get("base")) for entry in target.get("supersedes", ()))


def _remote(row, target):
    """Require an explicit reachability check if another push has advanced the branch."""
    head = _digest(row["remote_head"])
    _check(not _superseded(target, head), "An earlier publication cannot prove the new commit")
    proof = {"verified_head": head}
    if head != target["commit"]:
        _check(head != target.get("base") or "equivalent" in target,
               "The parent of a new commit cannot prove its publication")
        proof["ancestry_sha256"] = _digest(row.get("ancestry_sha256"), 64)
    else:
        _check("ancestry_sha256" not in row, "An exact tip match needs no ancestry receipt")
    return proof


def _correction(row, old, target):
    """Review a new tree against the last published change on this branch."""
    history = old.get("supersedes", [])
    if "published" in old:
        # An equivalent tree may have been found below the then-current tip.
        # Only a newly recorded commit has a known parent.
        prior = {k: old[k] for k in ("commit", "tree")}
        if "equivalent" not in old:
            prior["base"] = old["base"]
        history = [prior, *history]
    target["supersedes"] = history
    _check("equivalent" not in row and row["matching_commits"] == _matches(target),
           "Reconcile the complete published history before making a correction")
    _check(all(target["tree"] != t["tree"] and target["base"] != t.get("base") for t in history)
           and target["base"] not in _matches(target)[1:], "An earlier release cannot replace the current fix")
    target["prior_remote"] = _remote(row, history[0])
    return target


def _targets(rows, previous, *, correction=False):
    """Recheck the full target set. Retain verified publications across branch changes."""
    _check(isinstance(rows, list) and 1 <= len(rows) <= 32, "Supply the release targets")
    targets = {}
    for row in rows:
        fields = {"repo", "branch", "remote_head", "matching_commits"}
        if previous:
            fields.add("tree")
        if isinstance(row, dict):
            fields.update(row.keys() & {"equivalent", "ancestry_sha256"})
        exact(row, fields, "target")
        name = _repository(row)
        _check(name not in targets, "Use one branch per repository")
        head = _digest(row["remote_head"])
        target = {"repo": row["repo"], "branch": row["branch"], "base": head}
        old = previous.get(name) if previous else {}
        if previous:
            _check(old and row["branch"] == old["branch"], "The release target changed")
            target["tree"] = _digest(row["tree"])
            if "published" in old:
                if correction and target["tree"] != old["tree"]:
                    targets[name] = _correction(row, old, target)
                    continue
                _check("equivalent" not in row and row["matching_commits"] == [old["commit"], *_matches(old)]
                       and target["tree"] == old["tree"], "Previously pushed work needs reconciliation")
                targets[name] = {k: v for k, v in old.items() if k != "ancestry_sha256"}
                targets[name].update(_remote(row, old))
                continue
            _check("equivalent" in old or head != old.get("commit"),
                   "The pending commit is already on the branch. Verify its publication first")
            # A renewed test on unchanged content must never ask the operator
            # to create a second copy of an already recorded local commit.
            if head == old["base"] and target["tree"] == old.get("tree"):
                target = old
            if "supersedes" in old:
                targets[name] = _correction(row, old, target)
                continue
        _check("ancestry_sha256" not in row, "Verify ancestry only on a remote publication readback")
        if "equivalent" in row:
            match = row["equivalent"]
            exact(match, ("commit", "tree", "complete", "evidence_sha256"), "existing implementation")
            sha, tree = _digest(match["commit"]), _digest(match["tree"])
            _digest(match["evidence_sha256"], 64)
            _check(match["complete"] is True and row["matching_commits"] == [sha]
                   and ("equivalent" not in old or old["equivalent"] == match)
                   and ("commit" not in old or old["commit"] == sha), "Resolve the existing change first")
            target["equivalent"] = match
            if previous:
                _check(tree == target["tree"], "Review the exact existing Git tree")
                target["commit"] = sha
        else:
            _check("equivalent" not in old and row["matching_commits"] == [],
                   "Review existing commits before proceeding")
        targets[name] = target
    _check(not previous or targets.keys() == previous.keys(), "A release target is missing")
    if correction:
        _check(sum("published" not in t for t in targets.values()) == 1,
               "Review exactly one changed repository per correction")
    return targets


def _game(game, *, review):
    fields = ("implementation_complete", "kind", "required", "passed", "failed", "evidence_sha256")
    exact(game, fields + (("status",) if review else ()), "game")
    _check(game["implementation_complete"] is True and game["kind"] == "in-game"
           and all(type(game[k]) is int for k in ("required", "passed", "failed"))
           and game["required"] > 0 and min(game["passed"], game["failed"]) >= 0
           and game["passed"] + game["failed"] <= game["required"],
           "Confirm a complete implementation and supply valid in-game check counts")
    if review:
        if game["failed"]:
            status = "failed"
        elif game["passed"] == game["required"]:
            status = "passed"
        else:
            status = "partial" if game["passed"] else "untested"
        _check(game["status"] == status, "The reported test status must match the in-game check counts")
    else:
        _check(game["passed"] == game["required"], "Pass every in-game check for the tested workflow")
    _digest(game["evidence_sha256"], 64)
    return game


def _check_history(db, state):
    """Keep the acceptance count fixed and prevent replay of superseded reports."""
    if state["event"] not in ("rechecked", "retested", "updated", "corrected"):
        return
    game = state["game"]
    # A branch recheck can carry forward only the current, unchanged evidence.
    # Read inside the write transaction, including receipts from earlier versions.
    current = state["event"] in ("rechecked", "retested")
    rows = db.execute("SELECT snapshot FROM history WHERE ticket=? ORDER BY revision DESC",
                      (state["key"],))
    for row in rows:
        previous = json.loads(row[0])
        prior = previous.get("game")
        if not prior:
            continue
        _check(prior["required"] == game["required"], "Keep the original number of required game checks")
        if prior["evidence_sha256"] != game["evidence_sha256"]:
            current = False
            continue
        _check(current and prior == game and
               all(t["tree"] == previous["targets"][repo]["tree"] for repo, t in state["targets"].items()),
               "Supply a new report for changed trees, changed results and later Jira updates")


def _publication(state, event, row):
    fields = ("repo", "branch", "remote_head", "commit")
    commit = event == "committed"
    if not commit and isinstance(row, dict) and "ancestry_sha256" in row:
        fields += ("ancestry_sha256",)
    exact(row, fields + (("parent", "tree", "matching_commits") if commit else ()), "Git receipt")
    targets = state["targets"]
    target = targets.get(_repository(row))
    _check(target and row["branch"] == target["branch"], "Unexpected repository or branch")
    sha = _digest(row["commit"])
    if commit:
        _check("commit" not in target and row["matching_commits"] == _matches(target)
               and not _superseded(target, sha) and sha != target["base"]
               and row["parent"] == row["remote_head"] == target["base"] and row["tree"] == target["tree"],
               "Recheck the upstream tip, existing commits and exact reviewed tree before publishing")
        target["commit"] = sha
    else:
        _check("published" not in target and sha == target["commit"],
               "The intended commit must be verified on the remote branch exactly once")
        target.update(_remote(row, target))
        target["published"] = sha
    field = "commit" if commit else "published"
    if all(field in t for t in targets.values()):
        state["stage"] = event


def _advance(state, receipt, now, holds):
    event = receipt.get("event") if isinstance(receipt, dict) else None
    _check(isinstance(event, str) and event in _EVENTS, "Unknown ticket event")
    review = "status" in state.get("game", {})
    extra = ("test_status",) if review and event == "commented" else ()
    exact(receipt, ("event", "revision", "worker", "jira", *_EVENTS[event], *extra), "ticket receipt")
    _check(type(receipt["revision"]) is int and receipt["revision"] == state.get("revision", 0),
           "Stale revision. Inspect the recorded work before taking any action")
    _check(event in _next(state), "Out of sequence. Inspect the recorded work before continuing")
    read = _readback(receipt["jira"], event, now, state.get("read_ms", 0))
    _check(read["key"] not in holds, "This ticket is on hold")
    worker = _field(receipt["worker"], r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", "worker ID")
    if state:
        _check(worker == state["worker"] and all(read[k] == state[k] for k in ("key", "issue_id", "account_sha256")),
               "The ticket, worker or connected account changed")
        _check("scope_sha256" not in state or state["scope_sha256"] == read["scope_sha256"],
               "The issue type or summary changed. Reconcile its scope before continuing")
    state.update(read, worker=worker, event=event, revision=receipt["revision"] + 1)
    if event == "adopt":
        state["prior"] = _prior(receipt["prior"], state)
        state["targets"] = _targets(receipt["targets"], None)
        event = "claimed"
    if event == "reserve":
        state["targets"] = _targets(receipt["targets"], None)
    if event in ("implemented", "corrected", "rechecked", "tested", "retested"):
        review = event in ("implemented", "corrected", "rechecked")
        targets = _targets(receipt["targets"], state["targets"], correction=event == "corrected")
        if event == "corrected":
            del state["comment_id"]
        state["targets"] = targets
        state["game"] = _game(receipt["game"], review=review)
        state["stage"] = "implemented" if review else "tested"
        if all("commit" in t for t in targets.values()):
            state["stage"] = "committed"
    elif event in ("committed", "pushed"):
        _publication(state, event, receipt["target"])
    else:
        if event in ("commented", "updated"):
            if event == "updated":
                state["game"] = _game(receipt["game"], review=True)
            commits = {repo: t["published"] for repo, t in state["targets"].items()}
            _check(receipt["commits"] == commits and receipt["evidence_sha256"] == state["game"]["evidence_sha256"],
                   "Verify the evidence comment and every published commit")
            if review:
                _check(receipt["test_status"] == state["game"]["status"],
                       "Verify the test status in the Jira comment")
            state["comment_id"] = _number(receipt["comment_id"])
        elif event == "done":
            _check(receipt["comment_id"] == state["comment_id"], "Verify the original evidence comment in Jira")
        state["stage"] = "commented" if event == "updated" else event
    return _current(state)


class TicketLedger:
    """Share one local workspace across workers. Never expire or silently steal a reservation."""

    def __init__(self, workspace, *, holds=()):
        self.path = Path(workspace).absolute() / "ticket-workflow" / "ledger.sqlite3"
        self.holds = frozenset(_key(key) for key in holds)
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        _check(not self.path.parent.is_symlink(), "A local ledger directory is required")
        try:
            os.close(os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600))
        except FileExistsError:
            pass
        self.identity = self._identity()

    def _identity(self):
        info = self.path.lstat()
        _check(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "Use a regular local ledger without links")
        return info.st_dev, info.st_ino

    @contextmanager
    def _transaction(self):
        _check(self.identity == self._identity(), "The ledger was replaced")
        db = sqlite3.connect(self.path.as_uri() + "?mode=rw", uri=True, timeout=30, isolation_level=None)
        try:
            db.execute("PRAGMA synchronous=FULL")
            db.execute("BEGIN IMMEDIATE")
            app = db.execute("PRAGMA application_id").fetchone()[0]
            if app == 0 and not db.execute("SELECT 1 FROM sqlite_master LIMIT 1").fetchone():
                db.execute("""CREATE TABLE history (
                    ticket TEXT NOT NULL, issue TEXT NOT NULL, revision INTEGER NOT NULL,
                    snapshot TEXT NOT NULL, PRIMARY KEY(ticket, revision), UNIQUE(issue, revision)) WITHOUT ROWID""")
                for action in ("UPDATE", "DELETE"):
                    db.execute(f"""CREATE TRIGGER no_{action} BEFORE {action} ON history
                                   BEGIN SELECT RAISE(ABORT, 'Append only'); END""")
                db.execute("""CREATE TRIGGER no_replace BEFORE INSERT ON history
                              WHEN EXISTS (SELECT 1 FROM history WHERE revision=NEW.revision
                              AND (ticket=NEW.ticket OR issue=NEW.issue))
                              BEGIN SELECT RAISE(ABORT, 'Append only'); END""")
                db.execute(f"PRAGMA application_id={_APP_ID}")
                db.execute("PRAGMA user_version=1")
            else:
                _check(app == _APP_ID and db.execute("PRAGMA user_version").fetchone()[0] == 1,
                       "Unrecognized ticket ledger")
            yield db
            db.commit()
        finally:
            db.close()

    def record(self, receipt):
        """Record a normal checkpoint. Adoption requires a separate explicit operation."""
        _check(isinstance(receipt, dict) and receipt.get("event") != "adopt", "Use adopt for an earlier claim")
        return self._record(receipt)

    def adopt(self, receipt):
        """Resume an established claim using fresh live evidence. Never overwrite a reservation."""
        _check(isinstance(receipt, dict) and receipt.get("event") == "adopt", "An adoption receipt is required")
        return self._record(receipt)

    def _record(self, receipt):
        jira = receipt.get("jira") if isinstance(receipt, dict) else None
        key = _key(jira.get("key") if isinstance(jira, dict) else None)
        with self._transaction() as db:
            row = db.execute("SELECT snapshot FROM history WHERE ticket=? ORDER BY revision DESC LIMIT 1",
                             (key,)).fetchone()
            state = _advance(json.loads(row[0]) if row else {}, receipt, time.time_ns() // 1_000_000, self.holds)
            _check_history(db, state)
            try:
                db.execute("INSERT INTO history VALUES(?,?,?,?)",
                           (key, state["issue_id"], state["revision"], json.dumps(state, allow_nan=False)))
            except sqlite3.IntegrityError:
                raise ValueError("This Jira issue ID already has a reservation") from None
        return state

    def list(self):
        with self._transaction() as db:
            return [_current(json.loads(row[0])) for row in db.execute(
                """SELECT snapshot FROM history JOIN
                   (SELECT ticket, MAX(revision) revision FROM history GROUP BY ticket)
                   USING(ticket,revision) ORDER BY ticket""")]

    def show(self, key):
        with self._transaction() as db:
            rows = [json.loads(row[0]) for row in db.execute(
                "SELECT snapshot FROM history WHERE ticket=? ORDER BY revision", (_key(key),))]
        _check(rows, "No reservation for this ticket")
        return {"current": _current(rows[-1]), "history": rows}


def template(*, adopt=False, review=False):
    """An inert, single-repository example. The connector must replace each readback."""
    target = dict(repo="SWG-Source/dsrc", branch="example-parity",
                  remote_head="a" * 40, matching_commits=[])
    jira = dict(source="example", read_ms=0, key="SWG-99999", issue_id="12345",
                current_user_id="example", assignee_id=None, status="To Do", issue_type="Task",
                summary="Example ticket", labels=["implementation"])
    reviewed = dict(target, tree="b" * 40)
    commit = "c" * 40
    game = dict(implementation_complete=True, kind="in-game", required=2, passed=2, failed=0, evidence_sha256="d" * 64)
    if review:
        game.update(status="untested", passed=0)
    comment = dict(comment_id="98765", commits={target["repo"].lower(): commit},
                   evidence_sha256=game["evidence_sha256"])
    if review:
        comment["test_status"] = game["status"]
    steps = [
        ("reserve", dict(targets=[target])),
        ("assigned", {}),
        ("claimed", {}),
        ("implemented" if review else "tested", dict(targets=[reviewed], game=game)),
        ("committed", dict(target=dict(reviewed, parent=target["remote_head"], commit=commit))),
        ("pushed", dict(target=dict(repo=target["repo"], branch=target["branch"], remote_head=commit, commit=commit))),
        ("commented", comment),
    ]
    if not review:
        steps.append(("done", dict(comment_id="98765")))
    result = []
    for revision, (event, fields) in enumerate(steps):
        if revision:
            jira["assignee_id"] = jira["current_user_id"]
        if event == "claimed":
            jira["status"] = "In Progress"
        if event == "done":
            jira["status"] = "Done"
        result.append(dict(event=event, revision=revision, worker="example-01", jira=dict(jira), **fields))
    if adopt:
        prior = dict(worker="example-01", key=jira["key"], issue_id=jira["issue_id"],
                     account_id=jira["current_user_id"], verified=True, authorized=True,
                     claimed_ms=0, evidence_sha256="e" * 64, to="In Progress")
        prior["from"] = "To Do"
        return dict(result[0], event="adopt", jira=result[2]["jira"], prior=prior)
    return result


def register(commands):
    child = commands.add_parser("ticket-workflow", help="Check Jira ownership, game tests and release receipts")
    verbs = child.add_subparsers(dest="ticket_action", required=True)
    mode = verbs.add_parser("template", help="Print an inert example sequence").add_mutually_exclusive_group()
    mode.add_argument("--review", action="store_true", help="Publish for review and leave Jira In Progress")
    mode.add_argument("--adopt", action="store_true", help="Show one explicit adoption receipt instead")
    for action, help_text in (("record", "Validate and append one connector checkpoint"),
                              ("adopt", "Verify an earlier external claim and current ownership")):
        insert = verbs.add_parser(action, help=help_text)
        insert.add_argument("--file", required=True, type=Path)
        insert.add_argument("--hold", action="append", default=[], help="Held ticket key. Repeat for each active hold.")
    verbs.add_parser("list", help="List the latest verified checkpoint for each ticket")
    verbs.add_parser("show", help="Inspect a ticket and its history").add_argument("key")


def execute(args, workspace, emit):
    if args.ticket_action == "template":
        emit(template(adopt=args.adopt, review=args.review))
    else:
        ledger = TicketLedger(workspace, holds=getattr(args, "hold", ()))
        if args.ticket_action in ("record", "adopt"):
            write = ledger.adopt if args.ticket_action == "adopt" else ledger.record
            emit(write(read_json(args.file, max_bytes=65536)))
        elif args.ticket_action == "show":
            emit(ledger.show(args.key))
        else:
            emit(ledger.list())
    return 0
