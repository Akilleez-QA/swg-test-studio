from unittest import TestCase
from managed1313 import offered
class Gate(TestCase):
 def test_only_current_pair(self):
    k='Controller-P11-292'
    row=dict(id=k,recipe='guild292',tester='W2',spec=dict(actors=2,ordinary=True,fresh=True),
       interaction=dict(owners=dict(actor='W2',partner='W2')),plan=dict(kind='protocol',designated='W2',expires=8),
       version=2,serial=1,status='assigned',stage='offered',started=None,events=[],action=False,driver_active=False,
       generation='g',issued=1,deadline=7,bindings=dict(actor='a',partner='b'))
    def check(role='W2',now=4,**kw):
        return offered(dict(now=3,realm=dict(generation='g'),fresh766={k:dict(row,**kw)}),role,now)
    self.assertEqual(check(),row)
    for bad in [dict(role='W1'),dict(now=7),dict(started=2),dict(birth={}),dict(events=[1]),dict(action=True),
                dict(driver_active=True),dict(bindings=dict(actor='a',partner='a')),dict(generation='x')]:
        with self.assertRaises(ValueError):check(**bad)
