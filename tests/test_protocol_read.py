import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from test_pull import command
from test_pull_driver import CHILD, ROOT
from test_gameplay import gameplay_modules
from swg_test_studio.pull_rehearsal import Sandbox, profile
from swg_test_studio.store import write_json
from swg_test_studio import driver_claim


class ProtocolTests(unittest.TestCase):
    def test_two_existing_protocol_reservations(self):
        self.exercise(both_held=False)

    def test_two_simultaneous_retained_exits(self):
        self.exercise(both_held=True)

    def exercise(self, both_held):
        if not shutil.which("node") or int(subprocess.check_output(["node","-p","process.versions.node.split('.')[0]"]))<24:
            self.skipTest("Requires Node 24")
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        p=Path(tmp.name).resolve()
        s=Sandbox(tmp.name)
        modules=gameplay_modules()
        modules['lib/login.js']="export const opcode=s=>s; export class Reader{}"
        modules['lib/entities.js']=modules['lib/entities.js'].replace('  clear()','  values(){return this.items.values()}\n  clear()')
        modules['lib/world.js']=modules['lib/world.js'].replace('shared_character_inventory.iff','unrelated.iff').replace("    this.emit({type:'chat'", """
    for(const [id,parent,template] of [['90',this.#actor.id,'object/tangible/inventory/shared_character_inventory.iff'],
      ['91','90','object/tangible/furniture/decorative/shared_banner_jedi.iff'],
      ['92',this.#actor.id,'object/tangible/datapad/shared_character_datapad.iff'],
      ['93','92','object/intangible/ship/shared_yt2400_pcd.iff'],
      ['94','0','object/tangible/terminal/shared_terminal_character_builder.iff']])
      this.receive({type:'object',id,parent,template,present:true,position:[2,0,0]})
    this.emit({type:'chat'""")
        hashes={}
        for name,src in modules.items():
            f=p/name
            f.parent.mkdir(exist_ok=True)
            f.write_text(src)
            hashes[name]=hashlib.sha256(f.read_bytes()).hexdigest()
        write_json(p/'meta',dict(hashes=hashes,lease=str(p/'lease')))
        base=[sys.executable,'-c',CHILD,p/'meta']
        launches=[]
        for who,key,slot in [('W3','W7-636-city-banners','beta'),('W2','W3-185-redeed','gamma')]:
            s.request(key,kind='protocol',roles={'actor':[slot]})
            j=s.take(who)
            folder=p/slot
            folder.mkdir(mode=0o700)
            write_json(folder/(slot+'.json'),profile(slot))
            for actor in ['W1','W8']:
                command(s,actor,'protocol-observe','--id',key,'--attempt',j['attempt'],
                        '--directory',folder,'--library',p,ok=False)
            env=dict(os.environ,SWG_PULL_BOARD=str(s.root),SWG_PULL_KEY_FILE=str(s.keys/who),
                     SWG_PULL_ACTOR=who,SWG_PULL_ID=key,SWG_PULL_ATTEMPT=j["attempt"])
            args=base+['pull','protocol-observe','--id',key,'--attempt',j['attempt'],
                       '--directory',folder,'--library',p]
            if slot=='beta' or both_held:
                # Recreate the previous supervisor's historical quarantine
                # only inside this synthetic child for the migration test.
                args[2]=CHILD.replace("sys.exit(cli.main", """
from swg_test_studio import pull, driver_claim
driver_claim.leave = lambda *args: None
original = pull.operate
def prior_policy(*args, **kwargs):
    if args[3] == "node-ended":
        kwargs["data"]["clean"] = False
    return original(*args, **kwargs)
pull.operate = prior_policy
sys.exit(cli.main""")
            launches.append((args,env,folder,j))
        # Finish both negative CLI checks for each assignment before starting
        # either observation. A cold interpreter can outlast the first peer.
        procs=[]
        for args,env,folder,j in launches:
            proc=subprocess.Popen(args,cwd=ROOT,text=True,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
            procs.append((proc,folder,env,args,j))
            self.addCleanup(proc.communicate,timeout=8)
        until=time.monotonic()+6
        while time.monotonic()<until:
            if (p/'lease/owner.json').exists() and len(driver_claim.manifest(p/'lease')["members"])==2:
                break
            if any(pr.poll()!=None for pr,*_ in procs):
                self.fail([q.communicate() for q,*_ in procs])
            time.sleep(.01)
        else: self.fail("Missing overlapping operators")
        for proc,folder,env,args,j in procs:
            out,err=proc.communicate(timeout=8)
            self.assertEqual(proc.returncode,0,(out,err))
            report=json.loads(out.splitlines()[-1])
            self.assertTrue(report['ordinary_logout_and_exit'],report)
            self.assertTrue(report['measured'],report)
            self.assertNotIn('synthetic',out)
            self.assertNotIn('private label',out)
            info=report['observations']
            self.assertEqual(info['inventory'],1)
            if folder.name=='beta':
                self.assertEqual(info['banner_templates'][0]['menu111'],'unverified_unplaced')
                self.assertEqual(info['citizenship_at_baseline'],'unknown')
                self.assertEqual(s.call('W1','show',j['id'])['status'],'quarantined')
            else:
                self.assertEqual(info['yt_templates'][0]['kind'],'device')
                self.assertEqual(info['terminal_menu'],[[7,'enabled']])
                if both_held:
                    self.assertEqual(s.call('W1','show',j['id'])['status'],'quarantined')
                else:
                    self.assertTrue(report['release_verified'])
                    self.assertFalse(list(folder.rglob("release-request.json")))
                    facts = s.report(j, outcome="partial")
                    facts.pop("cleanup")
                    facts.pop("release")
                    result = s.call("W2","finish",j["id"],attempt=j["attempt"],data=facts)
                    self.assertEqual(result["status"],"submitted")
                    s.call("W1","collect",j["id"],expected=result["report_sha256"],reason="Observed only")
            again=subprocess.run(args,env=env,cwd=ROOT,text=True,capture_output=True)
            self.assertNotEqual(again.returncode,0)
        self.assertEqual(len(driver_claim.manifest(p/'lease')['members']),2 if both_held else 1)
        if both_held:
            return self.check_both(s, p, base, procs)
        self.check_detachment(s, p, base, procs[0])

    def check_detachment(self, s, p, base, original):
        _, folder, env, _, j = original
        key, token = j["id"], j["attempt"]
        before = s.call("W1", "show", key)
        lease = driver_claim.manifest(p/"lease")
        report = s.report(j, outcome="partial", clean=False)
        report["cleanup"].update(saved_or_unchanged=False, actors_restored=False)
        receipt = dict(id=key, attempt=token, tester="W3", bindings=j["bindings"], build=j["baseline"]["build"],
                       cleanup=report["cleanup"], observations="Synthetic exit, no save or unload evidence")
        report["release"] = s.file("evidence/"+token+"/retained.json", receipt)
        write_json(folder/"report.json", report)

        def call(who, action, *opts, ok=False, attempt=token):
            local = dict(env, SWG_PULL_ACTOR=who, SWG_PULL_KEY_FILE=str(s.keys/who))
            result = subprocess.run(base+["pull", action, "--id", key, "--attempt", attempt, *opts],
                                    env=local,cwd=ROOT,capture_output=True,text=True,timeout=5)
            self.assertEqual(result.returncode == 0, ok, (result.stdout, result.stderr))
            self.assertNotIn(str(folder), result.stdout + result.stderr)
            if ok:
                return json.loads(result.stdout)

        attest = ["attest-exit", "--file", folder/"report.json", "--directory", folder]
        detach = ["detach", "--reason", "Original exit reviewed. Retain actor", "--expect"]
        call("W8", *attest)
        call("W1", *attest)
        call("W3", *attest, attempt="b"*32)
        call("W1", *detach, "d"*64)
        timeline = next(folder.glob("protocol-*/*/ordinary/events.jsonl"))
        original = timeline.read_text()
        rows = [json.loads(line) for line in original.splitlines()]
        for changed in (rows[:-1], [dict(rows[0],pid=os.getpid()),*rows[1:]],
                        [*rows[:-2],dict(rows[-2],code=3),rows[-1]]):
            timeline.write_text("".join(json.dumps(row)+"\n" for row in changed))
            call("W3", *attest)
        timeline.write_text(original)
        write_json(folder/"report.json",dict(report,outcome="pass"),replace=True)
        call("W3", *attest)
        write_json(folder/"report.json",report,replace=True)
        self.assertEqual(before, s.call("W1","show",key))
        proof = call("W3", *attest, ok=True)
        self.assertFalse(proof["tester_detached"])
        self.assertNotIn("W3", s.call("W1","idle")["idle"])
        call("W3", *attest)
        call("W3", *detach, proof["proof"])
        call("W1", *detach, "a"*64)
        evidence = s.root/report["evidence"]["path"]
        old = evidence.read_bytes()
        evidence.write_text("modified")
        call("W1", *detach, proof["proof"])
        evidence.write_bytes(old)
        result = call("W1", *detach, proof["proof"], ok=True)
        self.assertTrue(result["tester_detached"])
        self.assertFalse(result["release_verified"])
        call("W1", *detach, proof["proof"])
        held = s.call("W1","show",key)
        self.assertEqual(report, held["report"])
        for field in ("status","reason","locks","tester","plan","bindings","driver_owner","driver_active"):
            self.assertEqual(before[field],held[field])
        self.assertEqual(s.call("W1","idle")["retained"],[key])
        self.assertIn("W3",s.call("W1","idle")["idle"])
        with self.assertRaises(ValueError):
            s.call("W1","collect",key,expected=result["report_sha256"],reason="Attempt to pass")
        s.request("W5-conflict",kind="protocol",roles={"actor":["beta"]})
        s.request("W6-drain",kind="manual",world=True)
        for other in ("W5-conflict","W6-drain"):
            with self.assertRaises(ValueError):
                s.assign("W3",other)
        s.request("W5-next",kind="protocol",roles={"actor":["alpha"]})
        nxt = s.take("W3")
        self.assertEqual(nxt["bindings"],{"actor":"alpha"})
        self.assertEqual(s.call("W1","idle")["occupied"]["W3"]["id"],"W5-next")
        with self.assertRaises(ValueError):
            s.call("W3","reconcile",key,attempt=token,data={})
        self.assertEqual(lease,driver_claim.manifest(p/"lease"))

    def check_both(self, s, p, base, procs):
        lease = driver_claim.manifest(p/"lease")
        workers = []
        for _, folder, env, _, job in procs:
            report = s.report(job, outcome="partial", clean=False)
            report["cleanup"].update(saved_or_unchanged=False, actors_restored=False)
            receipt = {k:report[k] for k in ("id","attempt","tester","bindings","build","cleanup")}
            receipt["observations"] = "Client shutdown only"
            report["release"] = s.file("evidence/"+job["attempt"]+"/exit.json", receipt)
            write_json(folder/"held.json",report)
            argv = ["--id",job["id"],"--attempt",job["attempt"]]
            worker = subprocess.Popen(base+["pull","attest-exit",*argv,"--directory",folder,
                                            "--file",folder/"held.json"], env=env,cwd=ROOT,text=True,
                                      stdout=subprocess.PIPE,stderr=subprocess.PIPE)
            workers.append((worker,argv,env))
            self.addCleanup(worker.communicate,timeout=8)
        for proc,argv,env in workers:
            out,err = proc.communicate(timeout=8)
            self.assertEqual(proc.returncode,0,(out,err))
            manager = dict(env,SWG_PULL_ACTOR="W1",SWG_PULL_KEY_FILE=str(s.keys/"W1"))
            approved = subprocess.run(base+["pull","detach",*argv,"--expect",json.loads(out)["proof"],
                                            "--reason","Client exit only"],env=manager,cwd=ROOT,
                                      capture_output=True,text=True,timeout=8)
            self.assertEqual(approved.returncode,0,approved.stderr)
        self.assertEqual(lease,driver_claim.manifest(p/"lease"))
        self.assertEqual(set(s.call("W1","idle")["idle"]),{"W2","W3","W7","W8"})
        self.assertEqual(len(s.call("W1","idle")["retained"]),2)
        for key,slot in (("W5-first","alpha"),("W6-second","delta")):
            s.request(key,kind="protocol",roles={"actor":[slot]})
        wave = s.call("W1","assign",data={"W2":dict(id="W5-first",version=2),
                                         "W3":dict(id="W6-second",version=2)})
        self.assertEqual(set(wave),{"W2","W3"})
        self.assertEqual(lease,driver_claim.manifest(p/"lease"))

        # Existing partial observations can close independently, even after
        # the original tester has received unrelated work.
        for n, (_, _, env, _, j) in enumerate(procs):
            key,token=j["id"],j["attempt"]
            original=s.call("W1","show",key)
            cmd=base+["pull","close-ticket","--id",key,"--attempt",token,"--reason","Ordinary exit, no pending changes","--expect"]
            manager=dict(env,SWG_PULL_ACTOR="W1",SWG_PULL_KEY_FILE=str(s.keys/"W1"))
            for actor,version,ok in [(env,original["version"],False),(manager,1,False),
                                     (manager,original["version"],True),(manager,original["version"],False)]:
                result=subprocess.run(cmd+[str(version)],cwd=ROOT,env=actor,text=True,capture_output=True,timeout=6)
                self.assertEqual(result.returncode==0,ok,(result.stdout,result.stderr))
            done=s.call("W1","show",key)
            self.assertEqual(done["status"],"collected")
            self.assertEqual(done["report"],original["report"])
            self.assertEqual(done["report"]["outcome"],"partial")
            self.assertFalse(done["driver_active"])
            self.assertEqual(s.call("W1","idle")["occupied"][j["tester"]]["attempt"],wave[j["tester"]]["attempt"])
            if not n:
                survivor=driver_claim.manifest(p/"lease")["members"]
                self.assertEqual(len(survivor),1)
                self.assertEqual(survivor,{o:lease["members"][o] for o in survivor})
        self.assertFalse((p/"lease").exists())

    def test_legacy_landed_pilot_only(self):
        with tempfile.TemporaryDirectory() as temp:
            s=Sandbox(temp)
            key="W4-1017-radar-pair"
            s.request(key,kind="gui",surface="left",procedure=s.file("procedures/radar-pilot.md","One pilot"))
            j=s.take("W7")
            args=["--id",key,"--attempt",j["attempt"],"--reason","Landed, repacked and exited","--expect"]
            command(s,"W1","close-ticket",*args,str(j["version"]),ok=False)
            held=s.finish(j,clean=False,outcome="partial")
            command(s,"W7","close-ticket",*args,str(held["version"]),ok=False)
            command(s,"W1","close-ticket",*args,str(held["version"]))
            done=s.call("W1","show",key)
            self.assertEqual(done["report"],held["report"])
            self.assertEqual(done["status"],"collected")
            self.assertIn("W7",s.call("W1","idle")["idle"])
            s.request("W5-maintenance",kind="manual",world=True)
            self.assertEqual(s.call("W1","why")["W2"]["W5-maintenance"],"eligible")
