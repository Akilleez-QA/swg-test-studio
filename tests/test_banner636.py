"""Authenticated fake board, private mock receipts, real CLI and isolated Node peer."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from test_gameplay import gameplay_modules
from test_pull_driver import CHILD, ROOT
from swg_test_studio import banner636 as banner, pull_realm as realm
from swg_test_studio.pull_board import fingerprint, sha
from swg_test_studio.pull_rehearsal import Sandbox, profile
from swg_test_studio.store import write_json


class BannerTest(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.p=p=Path(temp.name).resolve()
        self.s=s=Sandbox(temp.name)
        self.key=key=banner.CASE
        write_json(p/"beta.json",profile("beta"))
        self.approval=s.file("approvals/fixture.md","Synthetic only")
        mock=patch.object(banner,"APPROVAL",self.approval)
        mock.start()
        self.addCleanup(mock.stop)
        s.request(key,kind="preflight",designated="W3")
        pre=s.take("W3")
        raw=b"class base_player {\n"+b"".join(
            b"    public int On"+hook+b"(obj_id self) throws InterruptedException\n    {\n        return SCRIPT_CONTINUE;\n    }\n"
            for hook in (b'Login',b'Logout'))+b"}"
        (p/"stock").write_bytes(raw)
        params=dict(directory=p,base=p/"stock",out=p/"base_player.java")
        with patch.object(banner,"PLAYER_SHA",sha(raw)):
            with self.assertRaises(ValueError):
                s.call("W2","prepare-636",key,attempt=pre["attempt"],data=params)
            self.prepared=s.call("W3","prepare-636",key,attempt=pre["attempt"],data=params)
        source=(p/"base_player.java").read_text()
        self.assertEqual(source.count("static_item.createNewItemFunction("),1)
        self.assertEqual(source.count("destroyObject("),1)
        self.assertNotIn("setObjVar(",source)
        self.assertNotIn("studio738",source)
        done=s.finish(pre)
        sent=s.call("W1","collect",key,expected=done["report_sha256"],reason="Offline")
        self.assertEqual(sent["requester"],"W7")
        reviewed=s.call("W1","show",key)
        ref=s.file("approvals/next.json",dict(id=key,prior_attempt=pre["attempt"],requester="W7",
            report_sha256=done["report_sha256"],scope="Nonmayor",authority="Synthetic only"))
        nxt=s.call("W1","advance",key,expected=str(reviewed["version"]),data=ref,reason="Synthetic")
        self.old=s.call("W1","status")["realm"]
        self.target=dict(realm.baseline(self.old),setup="7"*64,build="8"*64)
        self.plan=dict(pre["plan"],kind="protocol",world=True,roles={"actor":["beta"]},
            generation=self.old["generation"],resources=["banner636","betaSite636","playerClass"],scenes=["tatooine"],
            window=dict(source=self.prepared["source"],target=self.target,helper="c"*64,approval=self.approval,
                        rollback=s.file("procedures/restore.md","Restore")))
        self.version=str(nxt["version"])

    def start(self):
        s,key=self.s,self.key
        s.call("W1","ready",key,expected=self.version,data=self.plan)
        self.token=t=s.assign("W3",key)["attempt"]
        s.call("W3","claim",key,attempt=t)
        self.job=s.call("W3","start",key,attempt=t)
        self.spool=self.p/("studio636-"+self.prepared["scope"])
        self.spool.mkdir(mode=0o700)

    def transition(self,phase):
        s,key,t=self.s,self.key,self.token
        j=self.job
        stamp="2026-01-0"+("2" if phase=="stage" else "3")+"T00:00:00Z"
        before=s.proof(j,phase+"0",phase=phase,drained=True,actors_ordinary=True,sessions_closed=True,
                       rollback_verified=True,generation=s.call("W1","status")["realm"]["generation"],
                       **dict.fromkeys(realm.CHECKS,True))
        change=s.call("W3","begin-change",key,attempt=t,data=before)
        self.live=dict(change["target"],started_utc=stamp,generation=fingerprint([self.old["instance"],stamp]))
        after=s.proof(j,phase+"1",phase=phase,action=phase,previous=change["previous"],
            mounted_helper="c"*64,mount_verified=True,source=self.prepared["source"],local_only=True,guards_checked=True,
            original_configuration_restored=True,original_class_restored=True,temporary_files_removed=True,**self.live)
        s.call("W3","end-change",key,attempt=t,data=after)
        s.call("W1","review-change",key,attempt=t,expected=after["sha256"],reason="Synthetic")
        if phase=="stage":
            self.job=s.call("W3","refresh",key,attempt=t,data=s.proof(j,"fresh",**self.live))

    def arm(self):
        return self.s.call("W3","arm-636",self.key,attempt=self.token,data={"directory":self.spool})

    def test_scope_and_receipts(self):
        s=self.s
        for plan in (dict(self.plan,designated="W2"),dict(self.plan,roles={"actor":["gamma"]}),
                     dict(self.plan,window=dict(self.plan["window"],source="0"*64))):
            with self.assertRaises(ValueError):
                s.call("W1","ready",self.key,expected=self.version,data=plan)
        self.start()
        with self.assertRaises(ValueError):
            s.call("W3","arm-636",self.key,attempt=self.token,data={"directory":self.spool})
        self.transition("stage")
        arm=self.arm()
        spec=dict(banner=arm,generation=self.live["generation"],build=self.live["build"])
        bridge=banner.Exchange(s.root,self.spool,spec,self.token,"2")
        self.record("ready","0")
        marker=self.spool/"arm.used"
        original=marker.read_text()
        marker.write_text("0"*64)
        with self.assertRaisesRegex(ValueError,"marker"):
            bridge.receipt("ready",lambda:None,1)
        marker.write_text(original)
        bridge.receipt("ready",lambda:None,1)
        banner.write_private(self.spool/"issue.permit",("issue "+bridge.proof["ready"]).encode())
        self.record("returned","83",city=4)
        self.record("issued","83",city=4)
        with self.assertRaises(ValueError):
            bridge.receipt("issued",lambda:None,1)
        with self.assertRaises(ValueError):
            s.call("W3","arm-636",self.key,attempt=self.token,data={"directory":self.spool})

    def record(self,stage,item,city=0):
        prefix=(self.spool/"arm.permit").read_text()
        text=f"{prefix} {'d'*32} {stage} 2 888 {item} {'4'*64} 4 {'5'*64} {city} false false"
        if stage in ("ready","returned"):
            action="arm" if stage=="ready" else "issue"
            banner.write_private(self.spool/(action+".used"),sha((self.spool/(action+".permit")).read_bytes()).encode())
        name="new-id" if stage=="returned" else stage
        tmp=self.spool/(name+".writing")
        banner.write_private(tmp,text.encode())
        tmp.rename(self.spool/(name+".receipt"))
        return sha(text.encode())

    def simulate(self):
        def wait(step,digest):
            path=self.spool/(step+".permit")
            end=time.monotonic()+7
            while not path.exists() and time.monotonic()<end:
                time.sleep(.01)
            self.assertEqual(path.read_text(),step+" "+digest)
        wait("issue",self.record("ready","0"))
        self.record("returned","83")
        wait("remove",self.record("issued","83"))
        self.record("absent","83")

    def test_one_dynamic_item_same_connection_and_restoration(self):
        self.observe()

    def test_missing_menu_is_inconclusive_and_still_removes(self):
        self.observe(missing=True)

    def observe(self,missing=False):
        if not shutil.which("node") or int(subprocess.check_output(["node","-p","process.versions.node.split('.')[0]"]))<24:
            self.skipTest("Requires Node 24")
        self.start()
        self.transition("stage")
        self.arm()
        s,key,p,t=self.s,self.key,self.p,self.token
        modules=gameplay_modules()
        modules['lib/login.js']="export const opcode=s=>s; export class Reader{}"
        modules['lib/entities.js']=modules['lib/entities.js'].replace('  clear()','  values(){return this.items.values()}\n  clear()')
        modules['lib/world.js']=modules['lib/world.js'].replace("    this.emit({type:'chat'", """
    const delivery=setInterval(()=>{
      if (existsSync(PATH)) {
        clearInterval(delivery)
        this.receive({type:'object',id:'83',present:true,parent:'888',
          template:'object/tangible/furniture/decorative/shared_banner_jedi.iff'})
      }
    },12)
    delivery.unref()
    this.emit({type:'chat'""".replace("PATH",json.dumps(str(self.spool/"issued.receipt")))).replace(
            "    const entries =", "    if(request.id!=='83'||request.sequence!==1) throw Error(); const entries =")
        if missing:
            modules['lib/world.js']=modules['lib/world.js'].replace("const entries =", "return; const entries =")
        hashes={}
        for name,text in modules.items():
            f=p/name
            f.parent.mkdir(exist_ok=True)
            f.write_text(text)
            hashes[name]=sha(f.read_bytes())
        write_json(p/"meta",dict(hashes=hashes,lease=str(p/"lease"),approval=self.approval))
        child=CHILD.replace("sys.exit(cli.main", "from swg_test_studio import banner636\nbanner636.APPROVAL=meta['approval']\nsys.exit(cli.main")
        args=[sys.executable,"-c",child,p/"meta","pull","protocol-banner","--id",key,
              "--attempt",t,"--directory",p,"--library",p,"--exchange",self.spool]
        env=dict(os.environ,SWG_PULL_BOARD=str(s.root),SWG_PULL_KEY_FILE=str(s.keys/"W3"),
                 SWG_PULL_ACTOR="W3",SWG_PULL_ID=key,SWG_PULL_ATTEMPT=t)
        with ThreadPoolExecutor(1) as pool:
            task=pool.submit(self.simulate)
            proc=subprocess.run(args,cwd=ROOT,text=True,env=env,capture_output=True,timeout=20)
            self.assertEqual(proc.returncode,0,(proc.stdout,proc.stderr))
            task.result()
        report=json.loads(proc.stdout.splitlines()[-1])
        self.assertTrue(report["ordinary_logout_and_exit"],report)
        self.assertEqual(report["measured"], not missing)
        self.assertEqual(report["observations"]["menu111"],"unknown" if missing else "absent")
        self.assertTrue(report["observations"]["restored"])
        self.assertNotIn("synthetic",proc.stdout)
        self.assertNotIn("d"*32,proc.stdout)
        self.assertFalse((p/"lease").exists())
        self.assertNotEqual(subprocess.run(args,cwd=ROOT,text=True,env=env,capture_output=True).returncode,0)
        self.transition("restore")
        self.assertEqual(s.call("W1","status")["realm"]["build"],self.old["build"])
        if missing:
            with self.assertRaisesRegex(ValueError,"nonmayor"):
                s.finish(self.job)
        self.assertEqual(s.finish(self.job,outcome="partial" if missing else "pass")["status"],"submitted")
