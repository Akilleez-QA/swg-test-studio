import os
import unittest
from pathlib import Path
from supervisor1222 import *
from test_scope import Local
from supervisor import authorization

def pair():
    h=Local(i.PAIR)
    c=h.ctx
    d=c['deployment']=c['measured']
    d.update(zip(('input_sha','auto766','player_source'),GUILD_ONLY))
    j=c['job']
    j.update(deployment=d,stage='creating',status='running',driver_active=False,started=c['state']['now'],events=[],action=False)
    j['plan'].update(kind='protocol',designated='W2',scenes=['tatooine'])
    j['authorization_sha']=authorization(c['state'],j)
    h.a=project(j)
    return h,j

class Offline(unittest.TestCase):
    def test_source(self):
        req=i.definition(Path(os.environ['STUDIO_TEST_INPUTS'])/'studio')
        self.assertEqual(req['request_sha'],'454647b5afbacfe5e524860b6e4484d8fee7497d1513be8e759682ab205f45bb')
        self.assertEqual(len(set(i.capacity.reserve(req['spec'],2,[],interaction=req['interaction']).values())),2)
        for k in ['Controller-P14-295','W2-P11-292']:
            with self.assertRaisesRegex(ValueError,'duplicate'):i.exclusive({'jobs':{k:{}}},req)
        with self.assertRaisesRegex(ValueError,'inactive'):i.intake((None,'W1',None))
        with self.assertRaisesRegex(ValueError,'inactive'):operate((None,'W2',None),None)
    def test_pair(self):
        h,j=pair()
        b=Exchange(j,h)
        task,tasks,a=b.prepare(lambda s:(h.births,h.profiles))
        self.assertEqual(tasks['actor']['scope'],j['authorization_sha'])
        h.receipt('partner')
        self.assertIsNone(b.poll())
        h.receipt('actor')
        self.assertEqual(set(b.poll()),set(i.ROLES))
        with self.assertRaises(ValueError):b.poll()
    def test_conflict(self):
        for k,v in [('tester','W7'),('action',True),('driver_active',True),('status','collected')]:
            h,j=pair();j[k]=v
            with self.assertRaises(ValueError):Exchange(j,h)
            self.assertFalse(h.reserved)
        h,j=pair()
        j['deployment']['input_sha']='b'*64
        with self.assertRaises(ValueError):Exchange(j,h)
    def test_local_offer_guards(self):
        from unittest.mock import patch
        root=Path(os.environ['STUDIO_TEST_INPUTS'])/'studio'
        req=i.definition(root)
        realm=dict(realm='synthetic',endpoint=i.q.realm.ENDPOINT,scenes=['tatooine'],
                   setup=i.SETUP,build=i.GAME)
        state=dict(holds={},jobs={},setup=dict(realm,slots={},surfaces={}),realm=dict(realm,generation='a'*64),
                   now=1800000000,instance='synthetic',inode=9,epoch=4)
        dep=dict(revision='e'*64)
        with patch.object(i.q.pull,'member_ok',return_value={'capabilities':['protocol']}),patch.object(i,'accepted',return_value=dep):
            j=i.offer(root,state,req,dep)
            state['fresh766']={i.CASE:j}
            i.check(root,state,j)
            j['locks'].pop()
            with self.assertRaisesRegex(ValueError,'drift'):i.check(root,state,j)
