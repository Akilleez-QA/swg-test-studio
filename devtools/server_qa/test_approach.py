import math
from pathlib import Path
import re
import unittest

SOURCE = (Path(__file__).parent / "auto766.java.inc.in").read_text()
class Approach(unittest.TestCase):
    def test_disc(self):
        body=SOURCE.split("private static float[][] u1306Lanes()",1)[1].split(";",1)[0]
        lanes=[(float(x),3+float(z)) for x,z in re.findall(r"\{([.0-9-]+)f?,([.0-9-]+)f?\}",body)]
        self.assertEqual(len(set(lanes)),14)
        self.assertEqual(lanes[9:],[(0,4),(1,4),(-1,4),(0,5),(1,5)])
        anchors=[(0,3)]+lanes[9:]
        allowed=lambda p:any(math.dist(p,q)<=.5 for q in anchors)
        self.assertTrue(all(map(allowed,lanes)))
        for p in [(-1,5),(2,4),(0,5.501),(1,3),(0,0),(math.nan,4)]:
            self.assertFalse(allowed(p))
        for x,z in anchors:
            self.assertLess(math.hypot(math.hypot(x,z)+.5,.5),6)
        witnesses=re.findall(r't1192Resident\(list,[-0-9]+,"[^"]+",([\d.]+)f\+2048f,([\d.]+)f,([\d.]+)f-6144f',SOURCE)
        self.assertEqual(len(witnesses),12)
        for x,z in anchors:
            for a,b,c in witnesses:
                d=math.dist((1425.98+x,5,1356.85+z),tuple(map(float,(a,b,c))))
                self.assertLess(d+math.hypot(.5,.5),15)

    def test_guards(self):
        for key in ('else if(!canSee(target,q))return false;','jedi501Local(q.cell)','canSee(s,target) && canSee(target,s)',
                    'v1191Floor(s,target,t,q,r,arrived)','b825Distance(a,planned)<=.5',
                    't1192Ground(s,actor,why,reason)','e1162Room(s,term,q,false,r,false)',
                    'u1306Approach(actor,end)','delta<=radius+other'):
            self.assertIn(key,SOURCE)
        self.assertEqual(SOURCE.count('e1162Plan(s,r,term,q);a766Place(s,r,q);'),1)

if __name__=='__main__':
    unittest.main()
