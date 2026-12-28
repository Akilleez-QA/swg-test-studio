"""W1 inbox tests. All authority records are from an independent synthetic fixture."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
from threading import Barrier
import unittest
from unittest.mock import patch

import test_actions as simulation
from swg_test_studio import action_evidence as inbox, cli, parity
from swg_test_studio.store import write_json


def observation(tag):
    """Only use public challenge tags for correlation, never the proposed state."""
    number = str(1 + parity.SLOTS.index(tag["job"]))
    base = dict(actor=number, item="2"+number, inventory="1"+number, parent="1"+number,
                arrangement=-1, hold_r=[])
    worn = dict(base,parent=number,arrangement=4,hold_r=["2"+number])
    stage = tag["stage"]
    if stage == "release":
        data = dict(actor=number,slot=tag["job"],role="wearer",exited=True,saved=True,
                    removed=True,no_pending=True)
    elif stage == "final":
        data = dict(baseline={"wearer":base},outcome="completed",final={"wearer":base},
                    settled=True,order=[1,2,3,4],action=dict(state={"wearer":worn},commands=1))
    else:
        data = dict(view=dict(actor=number,generation=1,revision=tag["revision"]),
                    complete=True,hold_r=worn["item"] if stage == "worn" else None,
                    wearer=worn if stage == "worn" else base)
    return dict({key:tag[key] for key in inbox.ENVELOPE}, build="a"*64, roles={"wearer":number},
                kind="equip", case="equip", data=data, evidence_sha256=inbox.digest(tag["nonce"].encode()))


class OperatorInbox(unittest.TestCase):
    def setUp(self):
        self.t = simulation.TestActions()
        self.t.setUp()
        self.addCleanup(self.t.doCleanups)

    def invoke(self, *args):
        stream = io.StringIO()
        with redirect_stdout(stream):
            status = cli.main(list(args))
        self.assertEqual(status,0,stream.getvalue())
        return json.loads(stream.getvalue())

    def test_four_roles_five_concurrent_waves_with_no_automatic_writes(self):
        t = self.t
        t.prepare(*(simulation.run(slot,"equip_return",slot) for slot in parity.SLOTS))
        seen = []
        waiting = Barrier(4, timeout=6)
        handled = Barrier(4, timeout=6)

        def operator(event):
            if event["event"] not in ("verify_action_stage","verify_save_and_unload","verify_action_and_restoration"):
                return
            root = Path(event["attempt"]).parent
            if waiting.wait() == 0:
                try:
                    tags = self.invoke("action-pending","--operation",str(root))["pending"]
                    self.assertEqual(len(tags),4)
                    self.assertEqual({t["job"] for t in tags},set(parity.SLOTS))
                    self.assertFalse(any(set(t)&{"state","baseline","roles"} for t in tags))
                    seen.append(tags[0]["stage"])
                    path = t.f.root / (seen[-1]+".json")
                    write_json(path,dict(operation=root.name,observations=list(map(observation,reversed(tags)))))
                    args = ("action-evidence","--operation",str(root),"--file",str(path))
                    self.assertTrue(self.invoke(*args)["passed"])
                    self.assertEqual(inbox.challenges(root)["pending"],tags)
                    review = inbox.digest(path.read_bytes())
                    report = self.invoke(*args,"--submit-reviewed-sha256",review)
                    self.assertEqual([r["status"] for r in report["results"]],["submitted"]*4)
                except Exception:
                    handled.abort()
                    raise
            handled.wait()

        t.emit = operator
        with patch.object(parity,"RELEASE_SECONDS",4):
            self.assertTrue(t.execute(),t.rows)
        self.assertEqual(seen,["ready","worn","stored","release","final"])
        self.assertTrue(all(row["restored"] for row in t.rows.values()))

    def test_unsent_pair_only_allows_recovery_with_original_balances(self):
        t = self.t
        t.prepare(simulation.run("badsubject","trade_cancel","alpha","beta"))
        original = t.emit
        def operator(event):
            if event["event"] != "verify_action_and_restoration":
                return original(event)
            path = Path(event["attempt"])
            self.assertFalse((path/"ready-request.json").exists())
            (entry,) = inbox.pending(path.parent)
            tag, expected, _, dest = entry
            data = dict(baseline=expected["baseline"], final=expected["baseline"], order=[1,2,3,4],
                        outcome="aborted", action=None, settled=True, credits={"first":11,"second":12})
            row = dict(tag, **{k:expected[k] for k in ("kind","case","build","roles")},
                       data=data, evidence_sha256="f"*64)
            with self.assertRaises(ValueError):
                inbox.match(row,entry)
            data["credits"]["first"] = 10
            data.update(outcome="cancelled", action={})
            with self.assertRaises(ValueError):
                inbox.match(row,entry)
            data.update(outcome="aborted", action=None)
            inbox.install(dest, inbox.match(row,entry))
        t.emit = operator
        with patch.object(parity,"RELEASE_SECONDS",3):
            self.assertFalse(t.execute())
        self.assertFalse(t.f.lease.exists())
        self.assertTrue(t.rows["badsubject"]["restored"])
        self.assertFalse(t.rows["badsubject"]["action_observed"])
        self.assertFalse((t.root/"badsubject.jsonl").exists())
        timeline = (t.root/"badsubject-first"/"events.jsonl").read_text()
        self.assertIn("status_subject",timeline)

    def test_wrong_attempt_or_changed_approval_never_writes_other_slot(self):
        root = self.t.f.root / ("3"*32)
        root.mkdir(mode=0o700)
        self.t.f.lease.mkdir(mode=0o700)
        for folder in (root,self.t.f.lease):
            write_json(folder/"owner.json",dict(operation=root.name))
        records = []
        for i,slot in enumerate(("alpha","beta"),1):
            folder = root / slot
            folder.mkdir(mode=0o700)
            entry = dict(operation=root.name,job=slot,attempt=str(i)*32,kind="equip",
                         case="equip",roles={"wearer":str(i)},build="a"*64,baseline={})
            write_json(folder/"action-request.json",entry)
            tag = dict(job=slot,attempt=entry["attempt"],nonce=str(i+2)*32,stage="ready",revision=5)
            obs = observation(tag)
            write_json(folder/"ready-request.json",dict(entry,nonce=tag["nonce"],stage="ready",state=obs["data"]))
            records.append(obs)
        records[0]["attempt"]="stale"
        path = root/"source.json"
        write_json(path,dict(operation=root.name,observations=records))
        with self.assertRaises(ValueError):
            inbox.submit(root,path,"8"*64)
        self.assertFalse((root/"beta/ready.json").exists())
        approved = inbox.digest(path.read_bytes())
        report = inbox.submit(root,path,approved)
        self.assertEqual([r["status"] for r in report["results"]],["blocked","submitted"])
        self.assertFalse((root/"alpha/ready.json").exists())
        self.assertTrue((root/"beta/ready.json").exists())
        self.assertFalse(inbox.submit(root,path,approved)["passed"])
        records[0]["attempt"] = "1"*32
        records[0]["data"]["wearer"]["item"] = "777"
        write_json(path,dict(operation=root.name,observations=records[:1]),replace=True)
        self.assertFalse(inbox.submit(root,path,inbox.digest(path.read_bytes()))["passed"])
        self.assertFalse((root/"alpha/ready.json").exists())
        write_json(self.t.f.lease/"owner.json",dict(operation="different"),replace=True)
        with self.assertRaises(ValueError):
            inbox.challenges(root)
