"""Offline rehearsal with the installed queue and synthetic credentials only."""
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(sys.argv.pop(1)).resolve(strict=True))]
from swg_test_studio.pull_board import transaction
from swg_test_studio.pull_rehearsal import Sandbox, setup
import renew


class Renewal(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        scenes = ['talus','corellia','tatooine','naboo','endor','dantooine']
        with patch('swg_test_studio.pull_rehearsal.setup', return_value=dict(setup(), scenes=scenes)):
            self.sim = s = Sandbox(tmp.name)
        self.ctx = s.root, 'W1', s.keys/'W1'
        s.request(renew.CASE, kind='health', roles={}, designated='W2', resources=['observer'])
        s.accept(s.take('W2'))
        self.original = s.call('W1','show',renew.CASE)
        self.row = dict(id='Controller-test', expected='a'*64, stage='retired', status='submitted',
                        review=dict(expected='a'*64,reviewer='W1'), driver_active=False,action=False,events=[])
        with transaction(*self.ctx) as (_,state):
            state['fresh766'] = {self.row['id']: self.row}
        self.now = int(time.time()) + 901
        timer = patch('time.time',return_value=self.now)
        timer.start()
        self.addCleanup(timer.stop)
        self.resumed = []
        self.notifications = []

    def run_gate(self, action, **kwargs):
        return renew.ensure(self.ctx, self.row['id'], self.row['expected'],
                            lambda root,s,j: self.assertEqual(j['stage'],'retired'),
                            lambda: self.resumed.append(True) or 'continued',
                            action, interval=.005, **kwargs)

    def submit(self, case, who, prefix, outcome='pass'):
        self.notifications.append(prefix)
        s = self.sim
        j = s.call('W1','show',case)
        self.assertEqual(who,'W2')
        self.assertEqual(prefix,j['attempt'][:10])
        self.assertNotEqual(j['attempt'],self.original['attempt'])
        self.assertEqual(j['locks'],['resource:observer'])
        self.assertEqual(j['history'][-1]['report'],self.original['report'])
        self.assertNotEqual(j['plan']['procedure'],self.original['plan']['procedure'])
        s.call(who,'claim',case,attempt=j['attempt'])
        j = s.call(who,'start',case,attempt=j['attempt'])
        r = s.report(j,outcome=outcome)
        r['evidence'] = s.proof(j,'post')
        s.call(who,'finish',case,attempt=j['attempt'],data=r)

    def test_renewal(self):
        self.assertEqual(self.run_gate(self.submit),'continued')
        self.assertEqual(len(self.notifications),1)
        self.assertEqual(self.sim.call('W1','show',renew.CASE)['status'],'collected')
        self.assertEqual(self.sim.call('W1','status')['healthy'],True)
        with transaction(*self.ctx) as (_,s):
            self.assertEqual(s['fresh766'][self.row['id']],self.row)
        self.run_gate(self.fail)
        self.assertEqual(self.resumed,[True,True])

    def test_dedup_and_timeout(self):
        with self.assertRaises(TimeoutError):
            self.run_gate(lambda *args: self.notifications.append(args),timeout=.1)
        self.assertEqual(self.resumed,[])
        args, = self.notifications
        self.submit(*args)
        self.run_gate(self.fail)
        self.assertEqual(self.resumed,[True])

    def test_change_after_submit(self):
        def alter(*args):
            self.submit(*args)
            with transaction(*self.ctx) as (_,s):
                s['fresh766'][self.row['id']]['changed'] = True
        with self.assertRaises(ValueError):
            self.run_gate(alter)
        self.assertEqual(self.resumed,[])
        self.assertEqual(self.sim.call('W1','show',renew.CASE)['status'],'submitted')

    def test_changed_generation(self):
        def switch(*args):
            self.submit(*args)
            with transaction(*self.ctx) as (_,s):
                s['realm']['generation'] = 'e'*64
        with self.assertRaises(ValueError):
            self.run_gate(switch)
        self.assertEqual(self.resumed,[])

    def test_partial(self):
        with self.assertRaises(ValueError):
            self.run_gate(lambda *args: self.submit(*args, outcome='partial'))
        self.assertEqual(self.resumed,[])
        self.assertEqual(self.sim.call('W1','show',renew.CASE)['status'],'submitted')

    def test_blocked(self):
        with transaction(*self.ctx) as (_,s):
            s['holds']['busy'] = dict(world=False, locks=['resource:observer'])
        with self.assertRaises(ValueError):
            self.run_gate(self.fail)
        self.assertEqual(self.original,self.sim.call('W1','show',renew.CASE))

    def test_concurrent_waiters(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Event
        assigned = Event()
        proceed = Event()
        def wait_for_second(*args):
            assigned.set()
            self.assertTrue(proceed.wait(3))
            self.submit(*args)
        with ThreadPoolExecutor(2) as workers:
            first = workers.submit(self.run_gate, wait_for_second)
            self.assertTrue(assigned.wait(3))
            with self.assertRaises(TimeoutError):
                self.run_gate(self.fail,timeout=.1)
            proceed.set()
            self.assertEqual(first.result(timeout=3),'continued')
        self.assertEqual(len(self.notifications),1)
        self.assertEqual(self.resumed,[True])

    def test_unchanged_scope_older_health_plan(self):
        with transaction(*self.ctx) as (_,s):
            s['jobs'][renew.CASE]['plan']['generation'] = 'd'*64
        self.run_gate(self.submit)
        j = self.sim.call('W1','show',renew.CASE)
        self.assertEqual(j['history'][-1]['plan']['generation'],'d'*64)
        self.assertEqual(j['plan']['generation'],self.sim.call('W1','status')['realm']['generation'])

    def test_drifted_receipt(self):
        def alter(*args):
            self.submit(*args)
            j = self.sim.call('W1','show',renew.CASE)
            (self.sim.root / j['report']['evidence']['path']).write_text('{}')
        with self.assertRaises(ValueError):
            self.run_gate(alter)
        self.assertEqual(self.resumed,[])
        self.assertEqual(self.sim.call('W1','show',renew.CASE)['status'],'submitted')

    def test_pause_and_fault(self):
        for pause in (True,False):
            with transaction(*self.ctx) as (_,s):
                s['paused'] = pause
                s['fault'] = None if pause else 'service transition'
            with self.assertRaises(ValueError):
                self.run_gate(self.fail)
            self.assertEqual(self.original,self.sim.call('W1','show',renew.CASE))

    def test_first_admission(self):
        with transaction(*self.ctx) as (_,s):
            del s['fresh766'][self.row['id']]
        seen = []
        def first(root, s, case):
            self.assertNotIn(case, s['fresh766'])
            seen.append(s['jobs'][renew.CASE]['status'])
            return self.row['expected']
        self.assertEqual(self.run_gate(self.submit, first=first),'continued')
        self.assertIn('submitted',seen)
        self.assertEqual(seen[-1],'collected')
        with transaction(*self.ctx) as (_,s):
            s['fresh766'][self.row['id']] = self.row
        with self.assertRaises(ValueError):
            self.run_gate(self.fail, first=first)
        self.assertEqual(self.resumed,[True])

    def test_first_admission_changed_source(self):
        with transaction(*self.ctx) as (_,s):
            del s['fresh766'][self.row['id']]
        def first(root, s, case):
            if s['jobs'][renew.CASE]['status'] == 'submitted':
                return 'f'*64
            return self.row['expected']
        with self.assertRaises(ValueError):
            self.run_gate(self.submit, first=first)
        self.assertEqual(self.resumed,[])

    def test_same_observer_later_tester(self):
        self.row['tester'] = 'W2'
        with transaction(*self.ctx) as (_,s):
            s['fresh766'][self.row['id']] = self.row
        self.assertEqual(self.run_gate(self.submit),'continued')
        self.assertIn('W2',self.sim.call('W1','idle')['idle'])

    def test_no_authority(self):
        self.ctx = self.sim.root,'W2',self.sim.keys/'W2'
        with self.assertRaises(ValueError):
            self.run_gate(self.fail)
        self.assertEqual(self.original,self.sim.call('W1','show',renew.CASE))


if __name__ == '__main__':
    unittest.main()
