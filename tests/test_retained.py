import sqlite3
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'disposable'))
try:
    import fresh_queue as queue
finally:
    sys.path.pop(0)
from swg_test_studio import pull, pull_board as board, pull_realm as realm
from swg_test_studio.pull_rehearsal import Sandbox
from swg_test_studio.retained import Manager, maintenance_sessions, allocation

pin = board.fingerprint


class Archive(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.s = s = Sandbox(Path(folder))
        self.ctx = s.root, 'W1', s.keys/'W1'
        self.case = case = 'example'
        self.ref = s.file('results/denial.md','Synthetic original denial')
        self.prior = dict(id=case, version=3, attempt='1'*32)
        with board.transaction(*self.ctx) as (con,state):
            self.db = s.root/board.DIRECTORY/'queue.sqlite3'
            self.old = old = state['realm']
            issued = int(time.time())-pull.TTL-10
            self.row = j = dict(id=case, version=5, attempt='2'*32, status='assigned', stage='offered',
                driver_active=False, action=False, world=False, events=[], started=None, issued=issued,
                deadline=issued+pull.TTL, serial=2, epoch=state['epoch'], tester='W3',
                generation=old['generation'], member=pin(pull.member_ok(s.root,state,'W3')),
                parent=pin(self.prior), request_sha=pin('request'), deployment={}, revision=pin('code'),
                bindings={'actor':'extra'}, locks=['resource:site','slot:extra'], spec={'actors':1},
                history=[dict(prior=self.prior,commitment=pin(self.prior))], baseline=realm.baseline(old),
                plan=dict(kind='protocol',designated='W3',roles={'actor':['extra']},world=False,
                          resources=['site'],scenes=['tatooine'],expires=issued+3600,generation=old['generation']))
            state['fresh766']={case:j}
            j['authorization_sha']=queue._authorize(state,j)
            queue._protect(con)
            board.audit(con,'W1','fresh-assign',case,queue.public(j))
            board.audit(con,'W1','fresh-separated',case,dict(prior=pin(self.prior),attempt=j['attempt']))
        self.enterContext(patch.object(queue,'requested',return_value=self.row['spec']))
        self.manager=Manager(self.ctx,queue,lambda *_:(self.row,self.prior),lambda *_:True)
        self.args=case,5,j['attempt'],pin(j),self.ref

    def test_retention_and_maintenance(self):
        s,old=self.s,self.old
        result=self.manager.archive_unentered(*self.args)
        self.assertEqual(result.reservation,allocation(self.row))
        with self.assertRaises(ValueError):
            self.manager.archive_unentered(*self.args)
        with board.authenticated(*self.ctx) as (_,state):
            self.assertFalse(maintenance_sessions(state))
            self.assertEqual(queue._resources(state),(0,set(self.row['locks'])))
            self.assertFalse(pull.occupied(state))
            self.assertFalse(queue._held(state,testers=True))
        with sqlite3.connect(self.db) as legacy,self.assertRaises(sqlite3.DatabaseError):
            legacy.execute("UPDATE board SET body=json_remove(body,'$.fresh766.example')")
        for edit in [lambda st:st['fresh766'].clear(),
                     lambda st:st['jobs'].update(example={}),
                     lambda st:st['holds'].update(other={'locks':['resource:site']}),
                     lambda st:st['holds'].update(other={'locks':['slot:'+str(n) for n in range(11)]}),
                     lambda st:st['fresh766'].update(other=dict(self.row, id='other', attempt='3'*32)),
                     lambda st:st.setdefault('fresh_actors',{}).update({self.row['attempt']:{}}),
                     lambda st:st['fresh766']['example'].update(status='running')]:
            with self.assertRaises(sqlite3.DatabaseError),board.transaction(*self.ctx) as (_,state):
                edit(state)
        with board.transaction(*self.ctx) as (_,state):
            state['holds']['ten'] = dict(locks=['slot:'+str(n) for n in range(10)])
        with board.transaction(*self.ctx) as (_,state):
            self.assertEqual(queue._resources(state)[0],10)
            del state['holds']['ten']
        target=realm.baseline(old)
        target.update(setup='f'*64)
        s.request('W5-live')
        first=s.take('W2')
        key='Controller-maintenance'
        s.request(key,kind='maintenance',world=True,designated='W7',generation=old['generation'],
                  approval=s.file('approvals/change.md','Synthetic approval'),
                  rollback=s.file('procedures/rollback.md','Original'),target=target)
        j=s.take('W7')
        with self.assertRaisesRegex(ValueError, 'W5-live'):
            s.call('W7','inspect-service',key,attempt=j['attempt'],data=s.proof(j,'not_drained'))
        s.finish(first)
        s.inspect(j,state='healthy',generation=old['generation'],drained=True,rollback_verified=True)
        report=s.report(j)
        stamp='2026-01-02T00:00:00Z'
        new=pin([old['instance'],stamp])
        report['evidence']=s.proof(j,'after',**target,started_utc=stamp,generation=new,
                                   verified_target=True,rollback_available=True)
        done=s.call('W7','finish',key,attempt=j['attempt'],data=report)
        s.call('W1','collect',key,expected=done['report_sha256'],reason='Verified synthetic change')
        with board.authenticated(*self.ctx) as (_,state):
            self.assertEqual(state['realm']['generation'],new)
            self.assertEqual(pin(state['fresh766'][self.case]),result.after)

    def test_detached_owner_and_resource_exclusion(self):
        with board.transaction(*self.ctx) as (_,state):
            state['jobs']['detached'] = dict(id='detached', status='quarantined', tester='W3',
                tester_detached={'ended':True}, locks=['slot:other'], bindings={'actor':'other'})
        self.manager.archive_unentered(*self.args)
        with board.authenticated(*self.ctx) as (_,state):
            self.assertFalse(pull.occupied(state))
            self.assertEqual(queue._resources(state),(1,set(self.row['locks']+['slot:other'])))
            self.assertEqual([j['id'] for j in maintenance_sessions(state)],['detached'])
        with self.assertRaises(sqlite3.DatabaseError),board.transaction(*self.ctx) as (_,state):
            state['jobs']['detached']['locks'].append('resource:site')

    def test_reject_unproved(self):
        for bad in [False,None,1]:
            self.manager.verify_absence=lambda *_:bad
            with self.assertRaises(ValueError):
                self.manager.archive_unentered(*self.args)
        with board.authenticated(*self.ctx) as (_,state):
            self.assertEqual(maintenance_sessions(state),[self.row])
