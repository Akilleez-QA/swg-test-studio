from types import SimpleNamespace as NS
from unittest import TestCase
from copy import deepcopy
from capacity1388 import summary
class Capacity(TestCase):
 def test_locks(self):
    m={'W2':dict(actor='W2',capabilities=['gui'],surfaces=['wine-swg','alias','qa']),
       'W7':dict(actor='W7',capabilities=['protocol'])}
    s=dict(setup=dict(surfaces={'wine-swg':'swg-console','alias':'SWG-CONSOLE','qa':'qa-input'}),members=m,
           holds={'r':dict(locks=['input:qa-input'])})
    occupied=[]
    q=NS(pull=NS(configure=lambda x:x,member_ok=lambda a,b,c:m[c]),_held=lambda s,testers=False:occupied if testers else [])
    start=deepcopy(s)
    def result():return summary('W1',None,s,q,m)
    self.assertEqual(result(),{'W2':dict(independent_surface_input=False,available=False)})
    self.assertEqual(start,s)
    self.assertRaises(ValueError,summary,'W2',None,s,q,m)
    s['holds'].clear()
    self.assertTrue(result()['W2']['available'])
    occupied.append(dict(tester='W2'))
    self.assertFalse(result()['W2']['available'])
    m['W2']['surfaces'].remove('qa')
    self.assertFalse(result()['W2']['independent_surface_input'])
