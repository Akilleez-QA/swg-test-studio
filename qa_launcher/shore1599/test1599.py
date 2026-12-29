from unittest import TestCase
from bank1599 import lane,project
class Bank(TestCase):
    def test_boundary(self):
        for i in range(6):
            z=-2632.25-.25*i
            self.assertEqual(lane(-5434,z,0),i)
            self.assertEqual(lane(-5433.9,z,360),i)
            for x,d,a in [(0,.125,0),(.1,.1,0),(.13,0,0),(0,0,.02),(float('nan'),0,0)]:
                self.assertRaises(ValueError,lane,-5434+x,z+d,a)
        self.assertRaises(ValueError,lane,-5434,-2633.75,0)
    def test_first(self):
        r=dict.fromkeys('x z radius body y valid wet rect dx dz sample top'.split())
        r.update(index=0,phase='select',reason='dry',wet=False,radius=0)
        d=dict(first=r,last=dict(r,index=2,phase='landed',reason='position'),selected=2)
        check=lambda v:project(v,'position',{'dry','position'})
        self.assertIs(check(d)['first']['wet'],False)
        self.assertEqual(check(d)['first']['radius'],0)
        self.assertIsNone(check(d)['last']['rect'])
        for v in [dict(d,selected=True),dict(d,selected=None),dict(d,last=None),
                  dict(d,first=dict(r,wet=0)),dict(d,last=dict(r,reason='other'))]:
            self.assertRaises(ValueError,check,v)

    def test_nested_site_reasons(self):
        from bank1599 import LABELS
        for name in ('area','interference','landing','unresolved'):
            r=dict.fromkeys('x z radius body y valid wet rect dx dz sample top'.split())
            r.update(index=1,phase='landed',reason='617-'+name)
            proof=dict(first=r,last=r,selected=1)
            project(proof,r['reason'],LABELS)
