"""Offline receipt handoff into a single real Node subprocess with a synthetic World."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import unittest

import test_fixture738
from test_gameplay import gameplay_modules
from test_pull_driver import CHILD, ROOT
from swg_test_studio import parity, driver_claim
from swg_test_studio.fixture738 import CASE
from swg_test_studio.store import write_json
from swg_test_studio.pull_rehearsal import profile


def manifest():
    return dict(schema_version=1, backend=parity.BACKEND, mode="view738", clients=["alpha"],
                runs=[dict(id="view738", suite="view738", bindings={"fresh":"alpha"},
                           resources=["bandolier738"])],
                observation=dict(anchor=dict(key="volume",value="1"),
                                 templates={"77":"object/tangible/wearables/bandolier/shared_lifeday_08_bandolier.iff"}))


class Observe(unittest.TestCase):
    def setUp(self):
        self.f = test_fixture738.FixtureTests()
        self.addCleanup(self.f.doCleanups)
        self.f.setUp()
        self.s = self.f.sim
        self.root = self.f.private
        self.lease = self.root/"lease"

    def test_cannot_override_scope_or_supply_a_target(self):
        for change in ({"clients":["alpha","beta"]}, {"itemId":"33"}, {"clients":["epsilon"]},
                       {"observation":dict(anchor=dict(key="no_trade",value="x"),templates={})},
                       {"runs":manifest()["runs"]*2}):
            f = self.root/"bad.json"
            f.write_text(json.dumps(dict(manifest(),**change)))
            with self.assertRaises(ValueError):
                parity.prepare_node(f)
        a,b = dict(operation="first"),dict(operation="second")
        grant = dict(group="a"*64, attempt="one", world=False, locks=[])
        driver_claim.enter(self.lease,a,grant,{},{})
        driver_claim.enter(self.lease,b,dict(grant,attempt="two"),{},{"item":"33"})
        with self.assertRaises(ValueError):
            driver_claim.extend_item(self.lease,a,"one","33","22")

    def test_same_connection_evidence_and_settlement(self):
        self.observe(False)

    def test_lazy_mount_proves_execution_on_the_only_connection(self):
        self.observe(True)

    def observe(self, mounted):
        node = shutil.which("node")
        if not node or int(subprocess.check_output([node, "-p", "process.versions.node.split('.')[0]"])) < 24:
            self.skipTest("Synthetic Node modules need Node 24+")
        f,s,p = self.f,self.s,self.root
        f.session(node=s.file("procedures/view.json",manifest()),temporary=True,mounted=mounted)
        j = f.actor
        with self.assertRaises(ValueError):
            f.perform("watch")  # No driver.
        modules = gameplay_modules()
        modules["lib/login.js"]="export const opcode=s=>s; export class Reader{}"
        modules["lib/entities.js"]=modules["lib/entities.js"].replace("  clear()", "  values(){return this.items.values()}\n  clear()")
        # The synthetic World delivers the single new object only after a separate
        # fake server has observed the issue step. Never look up real objects.
        modules["lib/world.js"] = modules["lib/world.js"].replace("id:'888'", "id:'22'").replace(
            "if (request.id !== '903')", "if (request.id !== '33')").replace(
            "const entries =", "if (request.id !== '33') throw Error(); const entries =").replace(
            "    this.emit({type:'chat'", """
    const deliver = setInterval(() => {
      if (existsSync(PATH)) {
        clearInterval(deliver)
        this.receive({type:'object', id:'33', present:true, parent:'22', template:77})
      }
    }, 10)
    deliver.unref()
    this.emit({type:'chat'""".replace("PATH",json.dumps(str(f.spool/"issued.receipt"))))
        hashes = {}
        for name, text in modules.items():
            path = p/name
            path.parent.mkdir(exist_ok=True)
            path.write_text(text)
            hashes[name] = hashlib.sha256(path.read_bytes()).hexdigest()
        write_json(p/"mock.json", dict(hashes=hashes,lease=str(self.lease)))
        path = s.root/j["plan"]["node"]["path"]
        permit = p/"permit.json"
        write_json(permit,dict(operator="W8",server_sha256=j["realm"]["build"],queue_sha256=j["node_digest"],
                              expires=int(time.time())+120,exclusive=True,dedicated=True,web_client=str(p)))
        env = dict(os.environ,SWG_PULL_BOARD=str(s.root), SWG_PULL_ACTOR="W8",SWG_PULL_KEY_FILE=str(s.keys/"W8"),
                   SWG_PULL_ATTEMPT=j["attempt"], SWG_PULL_ID=CASE)
        cmd = [sys.executable,"-c",CHILD,p/"mock.json"]
        proc = subprocess.Popen(cmd+["--workspace",p/"work","run-node","--file",path,"--permit",permit],
                                cwd=ROOT,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        def cleanup():
            if proc.poll() is None:
                for batch in (p/"work/batches").glob("*"):
                    (batch/"cancel").touch()
                proc.communicate(timeout=12)
        self.addCleanup(cleanup)
        def wait(event):
            end=time.monotonic()+10
            while time.monotonic()<end:
                for log in p.glob("work/batches/*/view738-fresh/events.jsonl"):
                    for line in log.read_text().splitlines():
                        row=json.loads(line)
                        if row["event"]==event:
                            return log.parent,row
                if proc.poll() is not None:
                    self.fail((proc.communicate(),[x.read_text() for x in p.glob("work/**/result.json")]))
                time.sleep(.025)
            self.fail(event)
        folder,_=wait("objects")
        # Same staged generation, unrelated one-character worker. Exercise
        # both actual CLI supervisors and the private per-client lease.
        key = "W7-636-city-banners"
        s.request(key, kind="protocol", roles={"actor":["beta"]}, setup=j["realm"]["setup"])
        attempt = s.assign("W3",key)["attempt"]
        s.call("W3","claim",key,attempt=attempt)
        peer = s.call("W3","start",key,attempt=attempt)
        check = s.proof(peer,"refresh",started_utc="2026-01-02T00:00:00Z",generation=j["realm"]["generation"])
        peer = s.call("W3","refresh",key,attempt=attempt,data=check)
        private = p/"beta-private"
        private.mkdir(mode=0o700)
        write_json(private/"beta.json",profile("beta"))
        other = dict(env,SWG_PULL_ACTOR="W3",SWG_PULL_KEY_FILE=str(s.keys/"W3"),
                     SWG_PULL_ID=key,SWG_PULL_ATTEMPT=attempt)
        with subprocess.Popen(cmd+["pull","protocol-observe","--id",key,"--attempt",attempt,
                                   "--directory",private,"--library",p], cwd=ROOT,env=other,
                              stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True) as ordinary:
            deadline = time.monotonic()+5
            while ordinary.poll() is None and time.monotonic()<deadline:
                members = driver_claim.manifest(self.lease)["members"].values()
                if {m["attempt"] for m in members} == {j["attempt"],attempt}:
                    break
                time.sleep(.01)
            else:
                self.fail(("No overlapping clients",ordinary.communicate(timeout=8)))
            out,err = ordinary.communicate(timeout=8)
            self.assertEqual(ordinary.returncode,0,(out,err))
            self.assertTrue(json.loads(out.splitlines()[-1])["ordinary_logout_and_exit"])
        s.finish(peer,outcome="partial")
        self.assertIsNone(proc.poll())
        self.assertEqual(len(driver_claim.manifest(self.lease)["members"]),1)
        f.receipt("ready")
        with self.assertRaises(ValueError):
            f.perform("issue")
        if mounted:
            used=f.spool/"arm.used"
            actual=used.read_text()
            used.write_text("0"*64)
            with self.assertRaisesRegex(ValueError,"consumption"):
                f.perform("watch")
            used.write_text(actual)
        watch=f.perform("watch")
        wait("watching738")
        execution={}
        if mounted:
            for extra in ({},dict(loaded_build_verified=True,helper_ready_sha256="9"*64)):
                with self.assertRaisesRegex(ValueError,"running helper"):
                    f.perform("issue",session_matches=True,initialization_complete=True,space_verified=True,
                              active_tables_verified=True,unchanged_inventory=True,**extra)
                self.assertFalse((f.spool/"issue.permit").exists())
                (s.root/f'evidence/{j["attempt"]}/issue.json').unlink()
            execution=dict(loaded_build_verified=True,helper_ready_sha256=watch["ready"])
        f.perform("issue",session_matches=True,initialization_complete=True,space_verified=True,
                  active_tables_verified=True,unchanged_inventory=True,**execution)
        f.change_helper("restore",reject=True)
        f.receipt("issued")
        tag=f.perform("inspect")["item_tag"]
        f.receipt("before")
        before=f.perform("view")["before"]
        _,rec=wait("measured738")
        self.assertEqual("pass",rec["evidence"]["outcome"])
        self.assertEqual("absent",rec["evidence"]["menu157"])
        self.assertEqual("match",rec["evidence"]["attributes"])
        self.assertIsNone(proc.poll())
        self.assertEqual(len(next(iter(driver_claim.manifest(self.lease)["members"].values()))["private"]),4)
        proof=dict(same_item=True,inspection_concluded=True,no_transfer=True,no_mutation=True,
                   before=before,observation="pass")
        with self.assertRaises(ValueError):
            f.perform("checked",tag,measurement="b"*64,**proof)
        (s.root/f'evidence/{j["attempt"]}/checked.json').unlink()
        f.perform("checked",tag,measurement=rec["measurement"],**proof)
        f.receipt("after")
        f.perform("remove",tag,exact_new_item=True,empty_rechecked=True,no_other_inventory_change=True,
                  safe_removal=True)
        f.receipt("pending")
        self.assertIsNone(proc.poll())
        f.receipt("absent")
        chain=f.perform("verify",tag,same_authority=True,later_turn=True,absence_verified=True,
                        no_pending_operation=True,remaining_state_unchanged=True)
        wait("loggedOut_and_exited")
        self.assertFalse((folder/"release-request.json").exists())
        output=proc.communicate(timeout=10)
        self.assertEqual(proc.returncode,0,output)
        self.assertFalse(self.lease.exists())
        self.assertEqual((folder/"events.jsonl").read_text().count('"event": "connecting"'),1)
        self.assertNotIn(f.session_id,(folder/"events.jsonl").read_text())
        self.assertNotIn("synthetic1",json.dumps(s.call("W1","show",CASE)))
        f.change_helper("restore")
        self.assertEqual(s.call("W1","status")["realm"]["build"],"a"*64)
        report=s.report(j)
        report.pop("cleanup")
        report.pop("release")
        report["evidence"]=s.file(f'evidence/{j["attempt"]}/settled.json',dict(id=CASE,tester="W8",
            attempt=j["attempt"],bindings=j["bindings"],stage="settled",item_tag=tag,
            generation=j["realm"]["generation"],
            remaining_state_unchanged=True,chain=chain["chain"],measurement=rec["measurement"]))
        done=s.call("W8","finish",CASE,attempt=j["attempt"],data=report)
        self.assertEqual("submitted",done["status"])
        s.call("W1","collect",CASE,expected=done["report_sha256"],reason="Ticket outcome")
