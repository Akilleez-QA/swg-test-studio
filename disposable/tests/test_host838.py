"""Actual queue and private operator pipes. The child has only a synthetic validator."""
import json
import shutil
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
import time

import test_phase825
import fresh_operator as op
import fresh_input
import host838
from swg_test_studio.pull_board import transaction
from swg_test_studio.store import read_json

SYNTHETIC = """
import {createInterface} from 'node:readline'
const stdin=createInterface({input:process.stdin})
for await(const line of stdin){
 const {task,tasks,events}=JSON.parse(line)
 const {roles}=validated(task,tasks,events)
 const exits=Object.fromEntries(roles.map(k=>[k,k==='partner'?'disconnected':'loggedOut']))
 console.log(JSON.stringify({event:'ends',exits,result:{measured:false,issue:'scope',stage:'clock'}}))
 break
}
stdin.close();process.stdin.destroy()
"""

class Host(TestCase):
    def setUp(self):
        self.f=f=test_phase825.Phases()
        self.addCleanup(f.doCleanups)
        f.setUp()
        import fresh_exchange
        with transaction(*f.mgr) as (_,s):
            s["realm"]["build"]=fresh_exchange.NATIVE
        self.worker=f.root/'synthetic.mjs'
        src=Path(host838.__file__).with_name('runtime838.mjs').read_text()
        self.worker.write_text(src[:src.index('// Pin the complete parity_modules.json')]+SYNTHETIC)
        self.enterContext(patch.object(op,'_preflight',return_value=(f.root,f.root,host838,self.worker,shutil.which('node'))))
        self.enterContext(patch.object(fresh_input, 'select', side_effect=self.enter))
        self.enterContext(patch.object(host838.Lane,'arm',self.arm))

    @staticmethod
    def arm(lane):
        lane._target={}
        lane.request_sha=('4' if lane._serial else '3')*64
        lane._phase="setup"
        lane._nonce=('8' if lane._serial else '7')*32
        lane._start=lane._created
        lane._end=lane._start+180000
        lane._proof="fixture"+lane._role
        lane._current=lambda:{}

    @staticmethod
    def enter(task,guard):
        assert guard()
        return dict({k:task[k] for k in fresh_input.FIELDS},control='enter-world',event='keypress',
                    source='tester',processed=int(time.time()*1000))

    def test_real_config_scope_and_disjoint_exits(self):
        f=self.f
        for case in f.ctx:
            offer=f.assign(case)
            args=f.ctx[case],case,offer["attempt"],None,None
            result=op.run(*args)
            row=read_json(f.f.s.root/result["report"]["path"])["result"]
            self.assertEqual(row.get("stage"),"clock",row)
            self.assertFalse(row["measured"] or result["action"])
            self.assertTrue(result["exit"]["actor"]["ordinary_logout"])
            if case==test_phase825.BURST:
                self.assertIs(result["exit"]["partner"]["ordinary_logout"],False)
            self.assertRaises(ValueError,op.run,*args)
            with transaction(*f.mgr) as (_,s):
                self.assertFalse(s["fresh766"][case]["driver_active"])

    def test_end_is_not_a_response(self):
        frames=[dict(event='interaction',op='arm',args={}),
                dict(event='ends',exits=dict(actor='loggedOut'),result={})]
        process=SimpleNamespace(communicate=lambda timeout:(b'',None),poll=lambda:0)
        sent=[]
        def end(lines):
            peer=SimpleNamespace(send=sent.append,process=process,
                                 buffer=b''.join(json.dumps(v).encode()+b'\n' for v in lines))
            return host838._end(peer,None,{'actor':'qa01'},True)['actor']
        self.assertTrue(end(frames)['ordinary_logout'])
        self.assertIsNone(end(frames[1:]+frames[1:])['ordinary_logout'])
        self.assertEqual(sent,['leave','leave'])
