"""Run adjacent to auto766.java.inc.in using unittest."""
from pathlib import Path
import re
import unittest

class StandingDeparture(unittest.TestCase):
    def test_only_two_origin_calls(self):
        s=Path(__file__).with_name('auto766.java.inc.in').read_text()
        calls=[line.strip() for line in s.splitlines() if 'd1335Sweep(' in line and '!back' in line]
        self.assertEqual(calls,[
            'd1335Sweep(s,getObjectCollisionRadius(s),q,q,false,false,!back);',
            'd1335Sweep(s,getObjectCollisionRadius(s),origin,origin,false,false,!back);'])
        self.assertIn('if(departure)jedi501Require(!before && !sight && s!=null && a==b && "tatooine".equals(a.area)',s)
        self.assertEqual(s.count('d1335Sweep(null,radius,q,q,true,false);'),1)
        self.assertEqual(s.count('d1335Sweep(s,radius,a,b,before,sight,false);'),1)
        self.assertIn('if(n==107){c838Proof(r,"read.107");d1335Send(s,r,true);return;}',s)
        self.assertIn('d1335Point(106):d1335Parse(d1335Origin(dir),scene)',s)
    def test_centre_and_body(self):
        s=Path(__file__).with_name('auto766.java.inc.in').read_text()
        f=s.split('private static location d1369Standing(')[1].split('private static void d1335Sweep(')[0]
        for x in ['getHeightAtLocation(x,z)','d1335XYZ(q)','!isBelowWater(q)','!isWaterInRect(x-1,z-1,x+1,z+1)',
                  'b825Distance(q,a)<=.12','getValidLocation(q,body,q,body)','fixed.x==x && fixed.z==z',
                  'Math.abs(fixed.y-y)<=.12','Math.max(.65f,body)','new float[]{.7f,1.3f}']:
            self.assertIn(x,f)
        self.assertNotRegex(f,r'(warpPlayer|setLocation|getGoodLocation|messageTo)\(')
        self.assertIn('departure?standing:d1335Ground(',s)
        self.assertIn('getCreaturesInRange(b,16f)',s)
        self.assertIn('>body+r,"dearic-blocked"',s)
if __name__=='__main__':
    unittest.main()
