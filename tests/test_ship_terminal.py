"""One actual CLI supervisor, a synthetic gamma and a synthetic server."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from test_gameplay import gameplay_modules
from test_pull_driver import CHILD, ROOT
from swg_test_studio.pull_rehearsal import Sandbox, profile
from swg_test_studio.store import write_json


class ShipTerminal(unittest.TestCase):
    def test_named_gamma_terminal_under_protocol_claim(self):
        if not shutil.which("node") or int(subprocess.check_output(["node","-p","process.versions.node.split('.')[0]"]))<24:
            self.skipTest("Requires Node 24")
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        p=Path(tmp.name).resolve()
        s=Sandbox(tmp.name)
        modules=gameplay_modules()
        modules["lib/login.js"]="export const opcode=s=>s; export class Reader{}"
        modules["lib/entities.js"]=modules["lib/entities.js"].replace('  clear()','  values(){return this.items.values()}\n  clear()')
        modules["lib/sui.js"]="""
export function buildPage(e) {
  const [prompt,rows]=[
    ['Current Testing Options:',Array(9).fill('untouched').concat('Ships')],
    ['Select the desired deed option',['Ship Components','Ship Chassis']],
    ['Select the desired testing option.',['wrong','Factionless YT-2400']]][e.page-1]
  return {subscriptions:[9,10].map(type=>({type,props:['list.lstlist.selectedrow']})),
    options:new Map(rows.map((v,i)=>[String(i),v])),
    view:{title:'Test Center Terminal',prompt,rows,list:true,layout:'list',
    buttons:[{role:'ok',event:0},{role:'cancel',event:1}]}}
}
export const pageValues=(state,{event,row})=>({close:true,index:event,values:[String(row)]})
"""
        modules["lib/world.js"]=modules["lib/world.js"].replace("const wire = {","""
const wire = {
  notifyMenu(id,type){if(id!=='94'||type!==21) throw Error();return {type:'page',page:1,object:id,range:16}},
  pageResponse(page,index,values) {
    if (index!==(page===3?1:0)||values[0]!==['9','1','-1'][page-1]) throw Error()
    return page===3 ? {type:'pageClose',page} : {type:'page',page:page+1,object:'0',range:0}
  },""").replace('    const rows =',"""
    if(request.id==='94') entries.push({item:2,parent:0,type:21,flags:3,label:''})
    if(request.id==='93') entries.push({item:2,parent:0,type:112,flags:3,label:''})
    const rows =""").replace("    this.emit({type:'chat'", """
    for(const [id,parent,template,visible] of [
      ['92',this.#actor.id,'object/tangible/datapad/shared_character_datapad.iff',false],
      ['93','92','object/intangible/ship/shared_yt2400_pcd.iff',true],
      ['94','0','object/tangible/terminal/shared_terminal_character_builder.iff',true],
      ['95','0','object/tangible/terminal/shared_terminal_character_builder.iff',true],
      ['96','888','object/tangible/ship/crafted/chassis/shared_yt2400_deed.iff',true]])
      this.receive({type:'object',id,parent,template,present:true,visible,position:[id==='95'?15:2,0,0]})
    this.emit({type:'chat'""")
        hashes={}
        for name,src in modules.items():
            f=p/name
            f.parent.mkdir(exist_ok=True)
            f.write_text(src)
            hashes[name]=hashlib.sha256(f.read_bytes()).hexdigest()
        write_json(p/'meta',dict(hashes=hashes,lease=str(p/'lease')))
        for who,key,slot in [('W3','W7-636-city-banners','beta'),('W2','W3-185-redeed','gamma')]:
            s.request(key,kind='protocol',roles={'actor':[slot]},resources=['shipTerminal185'] if slot=='gamma' else [])
            j=s.take(who)
            folder=p/slot
            folder.mkdir(mode=0o700)
            write_json(folder/(slot+'.json'),profile(slot))
            env=dict(os.environ,SWG_PULL_BOARD=str(s.root),SWG_PULL_KEY_FILE=str(s.keys/who),
                     SWG_PULL_ACTOR=who,SWG_PULL_ID=key,SWG_PULL_ATTEMPT=j["attempt"])
            args=[sys.executable,'-c',CHILD,p/'meta','pull','protocol-terminal','--id',key,
                  '--attempt',j['attempt'],'--directory',folder,'--library',p]
            proc=subprocess.run(args,cwd=ROOT,text=True,env=env,capture_output=True,timeout=15)
            if slot=='beta':
                self.assertNotEqual(proc.returncode,0)
                self.assertFalse(s.call("W1","show",key)["node_started"])
                continue
            self.assertEqual(proc.returncode,0,(proc.stdout,proc.stderr))
            report=json.loads(proc.stdout.splitlines()[-1])
            self.assertTrue(report['ordinary_logout_and_exit'],report)
            self.assertFalse((p/'lease').exists())
            self.assertNotIn('synthetic',proc.stdout)
            self.assertNotIn('untouched',proc.stdout)
            info=report['observations']
            self.assertEqual(info['chassis'],dict(pages=3,yt2400='listed',cancel_sent=True))
            self.assertEqual(info['datapad_source'],'direct_slot')
            self.assertEqual(info['visible_terminal_count'],2)
            self.assertEqual(info['nearby_terminal_count'],1)
            self.assertEqual(info['pack112'],'enabled')
            self.assertEqual(info['create111'],'absent')
