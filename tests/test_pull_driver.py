"""Separate real Studio supervisors and Node subprocesses, entirely synthetic peers."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from test_parity import MODULES
from test_pull import ROOT, command
from swg_test_studio import driver_claim, parity
from swg_test_studio.pull_rehearsal import Sandbox, profile
from swg_test_studio.store import read_json, write_json

# No production CLI flag can substitute these synthetic modules or move a lease.
CHILD = """
import sys, json, shutil
from pathlib import Path
from swg_test_studio import cli, parity
meta = json.loads(Path(sys.argv[1]).read_text())
parity.HASHES = meta["hashes"]
parity.LEASE = Path(meta["lease"])
parity.RELEASE_SECONDS = 4
parity.runtime = lambda: shutil.which("node")
sys.exit(cli.main(sys.argv[2:]))
"""


class WorkerDriverTests(unittest.TestCase):
    def setUp(self):
        node = shutil.which("node")
        if not node or int(subprocess.check_output([node,"-p","process.versions.node.split('.')[0]"])) < 24:
            self.skipTest("Synthetic Node modules need Node 24+")
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.s = Sandbox(temp.name)
        self.lease = self.base/"lease"
        self.meta = self.base/"mock.json"
        hashes = {}
        for key, text in MODULES.items():
            if key == "lib/world.js":
                # Hold only the slow synthetic peer until its companion has
                # exited. CLI startup time must not decide whether jobs overlap.
                tick = "()=>this.peer.clock("
                self.assertEqual(text.count(tick), 1)
                text = "import {existsSync} from 'node:fs'\n" + text.replace(
                    tick, "()=>(this.user !== 'synthetic2' || "
                    "!existsSync(new URL('../pause-beta', import.meta.url))) && this.peer.clock(")
            f = self.base/key
            f.parent.mkdir(exist_ok=True)
            f.write_text(text)
            hashes[key] = hashlib.sha256(f.read_bytes()).hexdigest()
        write_json(self.meta, dict(hashes=hashes, lease=str(self.lease)))
        self.env = {}

    def prepare(self, who, key, slot, *, follow=False):
        s = self.s
        folder = self.base/key
        folder.mkdir(mode=0o700)
        doc = s.file("procedures/"+key+".json", parity.admission([slot]))
        plan=dict(node=doc)
        if follow:
            check=dict(schema_version=1,backend=parity.BACKEND,mode="observe",clients=[slot],
                       runs=[dict(id="observe",suite="observe",bindings={"actor":slot})])
            plan=dict(admission=doc,node=s.file("procedures/"+key+"-observe.json",check))
        s.request(key, roles={"actor":[slot]}, kind="node", **plan)
        offer = s.assign(who, key)
        args = ("--id",key,"--attempt",offer["attempt"])
        command(s,who,"claim",*args)
        job = command(s,who,"start",*args)
        ref = s.proof(job,"refresh")
        write_json(folder/"ref.json",ref)
        command(s,who,"refresh",*args,"--file",folder/"ref.json")
        write_json(folder/(slot+".json"),profile(slot))
        self.env[key] = dict(os.environ, SWG_PULL_BOARD=str(s.root), SWG_PULL_ACTOR=who,
                             SWG_PULL_KEY_FILE=str(s.keys/who),SWG_PULL_ATTEMPT=job["attempt"],SWG_PULL_ID=key)
        return job

    def launch(self, j, n=0):
        key = j["id"]
        f = self.base/key
        permit = f/f"permit{n}.json"
        ref = "admission" if "admission" in j["plan"] and n==0 else "node"
        path = self.s.root/j["plan"][ref]["path"]
        digest = parity.preview(parity.prepare_node(path))["queue_sha256"]
        extra = {"admissions":{"alpha":j["admitted"]}} if j.get("admitted") else {}
        write_json(permit,dict(operator=j["tester"],server_sha256="a"*64,queue_sha256=digest, **extra,
                              expires=int(time.time())+120,exclusive=True,dedicated=True,web_client=str(self.base)))
        args = [sys.executable,"-c",CHILD,self.meta,"--workspace",f/"work","run-node",
                "--file",path,"--permit",permit]
        proc = subprocess.Popen(args,env=self.env[key],cwd=ROOT,stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE,text=True)
        def drain():
            if proc.poll() is None:
                proc.communicate(timeout=12)
        self.addCleanup(drain)
        return proc

    def launch_paused_beta(self, job):
        """Keep beta connected while another synthetic claim runs."""
        pause = self.base/"pause-beta"
        pause.touch(exist_ok=False)
        proc = self.launch(job)
        self.addCleanup(pause.unlink, missing_ok=True)
        return proc, pause.unlink

    def wait_for(self, j, proc, event):
        end = time.monotonic()+10
        while time.monotonic()<end:
            for path in (self.base/j["id"]/"work").glob("batches/*/" + ("observe" if j.get("admitted") else "admit") + "/events.jsonl"):
                if event in path.read_text():
                    return path.parent
            if proc.poll() is not None:
                self.fail(proc.communicate())
            time.sleep(.01)
        self.fail("Synthetic peer did not reach " + event)

    def release(self, j, proc):
        folder = self.wait_for(j,proc,"loggedOut_and_exited")
        self.assertFalse((folder/"release-request.json").exists())
        out,err = proc.communicate(timeout=10)
        self.assertEqual(proc.returncode,0,(out,err))
        self.assertTrue(json.loads(out.splitlines()[-1])["passed"])
        if "admission" not in j["plan"] or j.get("admitted"):
            self.s.finish(j)
        return {v["event"]:v["monotonic_ns"] for v in
                map(json.loads,(folder/"events.jsonl").read_text().splitlines())}

    def test_two_workers_overlap_backfill_and_reject_replay(self):
        slow = self.prepare("W2","W5-slow","beta")
        fast = self.prepare("W3","W5-fast","alpha")
        b, resume_beta = self.launch_paused_beta(slow)
        self.wait_for(slow,b,"ready")
        a = self.launch(fast)
        self.wait_for(fast,a,"ready")
        self.assertEqual(2,len(driver_claim.manifest(self.lease)["members"]))
        with self.assertRaisesRegex(ValueError,"Driver still holds"):
            self.s.call("W3","finish",fast["id"],attempt=fast["attempt"],data={})
        first = self.release(fast,a)
        replay = self.launch(fast,1)
        out,err = replay.communicate(timeout=8)
        self.assertIn("Stale or foreign",out,(out,err))
        reuse = self.prepare("W3","W6-reuse","alpha")
        second = self.release(reuse,self.launch(reuse))
        self.assertIsNone(b.poll())
        resume_beta()
        long = self.release(slow,b)
        self.assertLess(long["ready"],first["ready"])
        self.assertLess(first["loggedOut_and_exited"],second["ready"])
        self.assertLess(second["loggedOut_and_exited"],long["loggedOut_and_exited"])
        self.assertFalse(self.lease.exists())

    def test_dirty_driver_retains_only_its_own_resources(self):
        dirty = self.prepare("W2","W5-dirty","alpha")
        # The first client loses its connection instead of completing logout.
        world = self.base/"lib/world.js"
        world.write_text(world.read_text().replace("this.user.startsWith('lost')", "this.user === 'synthetic1'"))
        meta = read_json(self.meta)
        meta["hashes"]["lib/world.js"] = hashlib.sha256(world.read_bytes()).hexdigest()
        write_json(self.meta,meta,replace=True)
        a = self.launch(dirty)
        out,err = a.communicate(timeout=12)
        self.assertEqual(a.returncode,1,(out,err))
        self.assertEqual("quarantined",self.s.call("W1","show",dirty["id"])["status"])
        self.s.request("W6-held",roles={"owner":["alpha"]})
        with self.assertRaisesRegex(ValueError,"held"):
            self.s.assign("W3","W6-held")
        other = self.prepare("W3","W5-other","gamma")
        self.release(other,self.launch(other))
        self.assertEqual(1,len(driver_claim.manifest(self.lease)["members"]))
        with patch.object(parity,"LEASE",self.lease):
            proof = self.s.report(dirty,outcome="aborted")
            j=self.s.call("W2","reconcile",dirty["id"],attempt=dirty["attempt"],data=proof)
        self.assertFalse(self.lease.exists())
        self.s.call("W1","recover",dirty["id"],attempt=dirty["attempt"],expected=str(j["version"]),
                    reason="Synthetic cleanup verified")
        self.s.assign("W3","W6-held")

    def test_real_private_overlap_legacy_and_different_generation_are_denied(self):
        owner = dict(operation="first")
        grant = dict(group="c"*64,attempt="original",world=False,locks=[])
        driver_claim.enter(self.lease,owner,grant,{"a":profile("alpha")},{"x":{"item":"4"}})
        other = dict(grant,attempt="other")
        for second, actor, items in ((dict(other,group="f"*64),profile("beta"),{}),
                    (other,dict(profile("beta"),username="SYNTHETIC1"),{}),
                    (other,profile("gamma"),{"y":{"itemId":"4"}})):
            with self.assertRaises(FileExistsError):
                driver_claim.enter(self.lease,dict(operation="second"),second,{"b":actor},items)
        driver_claim.leave(self.lease,owner,"original")
        self.lease.mkdir(mode=0o700)
        write_json(self.lease/"owner.json",owner)
        with self.assertRaisesRegex(ValueError,"legacy"):
            driver_claim.enter(self.lease,owner,grant,{}, {})

    def test_one_claim_can_admit_and_run_only_the_approved_observation(self):
        j=self.prepare("W3","W6-confirm","alpha",follow=True)
        self.release(j,self.launch(j))
        admitted=self.s.call("W1","show",j["id"])
        self.assertTrue(admitted["admitted"])
        self.assertFalse(admitted["checked"])
        fresh=self.s.proof(j,"second",step=1)
        assigned=self.s.call("W3","refresh",j["id"],attempt=j["attempt"],data=fresh)
        self.release(assigned,self.launch(assigned,1))
        self.assertEqual(self.s.call("W1","show",j["id"])["status"],"submitted")
        self.assertFalse(self.lease.exists())
