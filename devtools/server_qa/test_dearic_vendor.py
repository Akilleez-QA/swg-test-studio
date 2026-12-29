"""Portable QA source contracts. Run beside auto766.java.inc.in."""
from pathlib import Path
import re
import unittest

class Setup(unittest.TestCase):
    def setUp(self):
        self.s = Path(__file__).with_name('auto766.java.inc.in').read_text()

    def test_scoped(self):
        s=self.s
        self.assertIn('if(dearic)jedi501Require("W3".equals(p[1])',s)
        self.assertIn('hi-lo<=(dearic?600000L:180000L)',s)
        self.assertLess(s.index('now-Long.parseLong(p[8])<=180000L'),s.index('a766Once(id,"setup.used"'))
        pat=re.search(r'boolean dearicFile=name.matches\("([^"]+)"',s)[1]
        for n in range(1000):
            self.assertEqual(bool(re.fullmatch(pat,'read.%d.used'%n)),25<=n<=107)
        for name in ['out','in','land','back','home','end']:
            self.assertIsNotNone(re.fullmatch(pat,'dearic.'+name))
        for name in ['dearic.retry','read.025.used','read.107.arm','read.108.used']:
            self.assertIsNone(re.fullmatch(pat,name))
        self.assertIn('if(n==107){c838Proof(r,"read.107");d1335Send(s,r,true);return;}',s)
        self.assertEqual(s.count('void d1335Tick('),1)

    def test_sight(self):
        s=self.s
        self.assertIn('} else if(!canSee(target,q))return false;',s)
        self.assertNotIn('canSee(target,sight)',s)
        place=s.split('void e1162Place(')[1].split('String e1162Fields(')[0]
        self.assertEqual(place.count('warpPlayer('),1)
        self.assertLess(place.index('e1162Room('),place.index('putIfAbsent("move"'))
        self.assertIn('warpPlayer(s,w.area,w.x,w.y,w.z,t.cell,x,y,z,"auto766Arrived",true);\n            return;',place)
        fields=s.split('String e1162Fields(')[1].split('return ",')[0]
        for guard in ['isOnAFloor(s)','e1162Room(s,target,a,tent,r,true)','distance<(tent?4:6)','jedi501Local(s) && s.isInitialized() && jedi501Local(target) && target.isInitialized()','canSee(s,target) && canSee(target,s)']:
            self.assertIn(guard,fields)
        tick=s.split('void v219Tick(')[1]
        for guard in ['if("arriving".equals(phase))','createNewItemFunction','a766Ready(s,r,fields']:
            self.assertLess(tick.index('e1162Fields(s,r,target,true)'),tick.index(guard))
if __name__=='__main__':
    unittest.main()
