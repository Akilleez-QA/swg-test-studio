import unittest
from test1222 import pair
from supervisor1223 import Pair1223, REQUEST
from supervisor1222 import project
from supervisor import authorization
from copy import deepcopy

class Observer(unittest.TestCase):
    def setup_pair(self):
        h,j=pair()
        j['request_sha']=REQUEST
        j['authorization_sha']=authorization(h.ctx['state'],j)
        h.a=project(j)
        seen=[]
        h.observer_port_once=lambda pin,b:seen.append(b)
        ex=Pair1223(j,h)
        ex.prepare(lambda s:(h.births,h.profiles))
        h.receipt('partner')
        self.assertIsNone(ex.poll())
        with self.assertRaises(ValueError):ex.observe(None)
        h.receipt('actor')
        return h,ex,ex.poll(),seen

    def test_single_authenticated_port(self):
        h,x,proof,seen=self.setup_pair()
        x.observe(proof)
        self.assertEqual(len(seen),1)
        self.assertEqual([o['actor'] for o in seen[0]['owners']],['100','200'])
        self.assertEqual(seen[0]['id'],'Controller-P11-292')
        self.assertNotIn('username',str(seen))
        with self.assertRaises(ValueError):x.observe(proof)
    def test_changed_and_lost_scope(self):
        h,x,p,seen=self.setup_pair()
        swapped=deepcopy(p)
        swapped['partner']=swapped['actor']
        with self.assertRaises(ValueError):x.observe(swapped)
        h.ctx['current']=False
        with self.assertRaises(ValueError):x.observe(p)
        self.assertFalse(seen)
    def test_unreleased(self):
        from supervisor1223 import operate1223
        with self.assertRaisesRegex(ValueError,'inactive'):operate1223((None,'W2',None),None)
