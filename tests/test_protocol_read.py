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
        procs=[]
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
            if slot=='beta':
                args+=['--unverified-hold']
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
            if folder.name=='gamma':
                for _ in range(250):
                    receipt=next(folder.glob("protocol-*/*/ordinary/release-request.json"),None)
                    if receipt: break
                    time.sleep(.01)
                self.assertTrue(receipt)
                c=subprocess.run(base+['confirm-node','--attempt',receipt.parent,'--verified-save-removal-sha256','a'*64],
                                 env=env,cwd=ROOT,capture_output=True,text=True)
                self.assertEqual(c.returncode,0,c.stdout)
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
                self.assertTrue(report['held'])
                self.assertEqual(s.call('W1','show',j['id'])['status'],'quarantined')
            else:
                self.assertEqual(info['yt_templates'][0]['kind'],'device')
                self.assertEqual(info['terminal_menu'],[[7,'enabled']])
                self.assertTrue(report['release_verified'])
                self.assertEqual(s.finish(j,outcome='partial')['status'],'submitted')
            again=subprocess.run(args,env=env,cwd=ROOT,text=True,capture_output=True)
            self.assertNotEqual(again.returncode,0)
        self.assertEqual(len(driver_claim.manifest(p/'lease')['members']),1)
