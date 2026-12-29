import math
from pathlib import Path
import unittest

class Vendor1359(unittest.TestCase):
    def test_footprint(self):
        vendor=(.108892,.267105,-1.03995)
        obstacles=[vendor,(.146736,.267105,-.513848),(-2.57476,.662426,-.996889),
                   (1.49615,1.42315,-2.86355),(2.51887,.662426,-1.01965)]
        prev=(vendor[0],vendor[1],vendor[2]+3)
        extra=(vendor[0],vendor[1],vendor[2]+3.375)
        for p in obstacles:
            self.assertLess(p[2],prev[2]-.5)
            self.assertGreater(math.dist(extra,p),math.dist(prev,p))
        self.assertLess(math.dist(extra,vendor)+.5,4)
        # Existence proof of a missed clear point, never runtime radius data.
        self.assertTrue(all(r<=3.125 for r in (2,math.sqrt(4.5),3)))
        self.assertGreater(math.dist(extra,vendor),3.125)

    def test_scope(self):
        s=Path(__file__).with_name('auto766.java.inc.in').read_text()
        a=s.split('void e1162Place(')[1].split('String e1162Fields(')[0]
        self.assertEqual(a.count('warpPlayer('),1)
        self.assertEqual(a.count('{0,3.375f}'),1)
        self.assertLess(a.index('reached[0]!=2'),a.index('e1162Room('))
        self.assertLess(a.index('e1162Room('),a.index('e1162Plan('))
        self.assertIn('if(delta<=radius+other)return false;',s)
        self.assertIn('return !tent || v1191Floor(s,target,t,q,r,arrived);',s)
        self.assertIn('canSee(s,target) && canSee(target,s)',s)
        self.assertIn('r.putIfAbsent("move","1")==null',a)

if __name__=='__main__':
    unittest.main()
