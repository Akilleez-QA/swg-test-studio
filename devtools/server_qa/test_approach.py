import math
from pathlib import Path
import re
import unittest

SOURCE = (Path(__file__).parent / "auto766.java.inc.in").read_text()
class Approach(unittest.TestCase):
    def test_one_board(self):
        self.assertEqual(SOURCE.count('6076126'),4)
        self.assertNotIn('6076118',SOURCE)
        self.assertNotIn('u1306Lanes',SOURCE)
        self.assertIn('new location(3711.5f,t.y,1281.9f-6144f+5f,t.area)',SOURCE)
        self.assertLess(math.hypot(math.sqrt(26)+.5,.5),6)
        self.assertIn('Math.hypot(p.x-end.x,p.z-end.z)<=.5',SOURCE)
        witnesses=re.findall(r't1192Resident\(list,([-0-9]+),"[^"]+",([\d.]+)f\+2048f,([\d.]+)f,([\d.]+)f-6144f',SOURCE)
        self.assertEqual([int(row[0]) for row in witnesses],[6076126,1311844,6076128,-1121000001])
        for _,x,y,z in witnesses:
            self.assertLess(math.dist((1663.5,5,1286.9),tuple(map(float,(x,y,z))))+math.hypot(.5,.5),15)
        for key in ['getCollidesWithObject(at,radius)','hit.x==point.x && hit.z==point.z',
                    'getCreaturesInRange(q,12f)','!aiIsAggressive(o)','getLevel(s)==90',
                    'b825Distance(hit,p)>radius+other && b825Distance(point,p)>radius+other',
                    'distance<(tent?4:6)','getIntObjVar(term,"intEntertainer")==1']:
            self.assertIn(key,SOURCE)

    def test_guards(self):
        for key in ('else if(!canSee(target,q))return false;','jedi501Local(q.cell)','canSee(s,target) && canSee(target,s)',
                    'v1191Floor(s,target,t,q,r,arrived)','b825Distance(a,planned)<=.5',
                    't1192Ground(s,actor,why,reason)','e1162Room(s,term,q,false,r,false)',
                    'u1306Approach(actor,end)','delta<=radius+other'):
            self.assertIn(key,SOURCE)
        self.assertEqual(SOURCE.count('e1162Plan(s,r,term,q);a766Place(s,r,q);'),1)

if __name__=='__main__':
    unittest.main()
