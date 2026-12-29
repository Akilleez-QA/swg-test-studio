import json,unittest
from diagnostic1561 import authenticated
import hashlib, diagnostic1561
def pin(row):
    return hashlib.sha256(json.dumps(row,sort_keys=True).encode()).hexdigest()

def setUpModule():
    from unittest.mock import patch
    allow=patch.object(diagnostic1561,'reasons',return_value={'m404-points'})
    allow.start()
    unittest.addModuleCleanup(allow.stop)

class Checks(unittest.TestCase):
    def project(self,recipe,result,**kw):
        common=dict(generation='a'*64,id='Controller-P10-404',recipe=recipe,attempt='2'*32,events=[],tester='W9')
        doc=dict(common,authorization='4'*64,observed=179,creation='5'*64,result=result)
        j=dict(common,authorization_sha=doc['authorization'],expected=pin(doc),started=100,issue=result.get('issue'),
            birth=dict(creation_receipt_sha=doc['creation']),baseline=dict(build='6'*64),action=False)
        j.update(kw)
        return authenticated(j,doc,pin)
    def test_points(self):
        p=self.project('medic404',dict(issue='setup-hold-m404-points',measured=False))
        self.assertEqual((p['actual']['hold'],p['sent'],p['setup_to_observation_seconds']),('m404-points',False,79))
        self.assertIsNone(p['exit']['ordinary_logout'])
    def test_transport(self):
        for value in ['617-index','617-index-self-duplicate','617-index-other-reordered',None]:
            p=self.project('fishing617',dict(issue='world-ValueError',site='fresh_operator.py:57',
                last_progress='ready',expected_event='objects',received_event='failed' if value else 'disconnected',matched_replies=0,world_stop=value))
            self.assertEqual((p['actual']['receiver'],p['actual']['replies'],p['expected']),(value,0,'objects'))
    def test_tamper(self):
        for change in [dict(expected='0'*64),dict(authorization_sha='0'*64),dict(events=[{}]),dict(attempt='1'*32)]:
            with self.assertRaises(ValueError):self.project('medic404',{},**change)
    def test_private(self):
        p=self.project('medic404',dict(issue='setup-hold-hidden',site='/hidden',world_stop='hidden',received_event='hidden'),action=True)
        self.assertNotIn('hidden',json.dumps(p))
        self.assertIsNone(p['sent'])
    def test_start(self):
        p=self.project('entertainer367',dict(issue='world-BrokenPipeError',site='parity.py:300'))
        self.assertEqual(p['actual']['error'],'BrokenPipeError')
