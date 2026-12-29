import re
from pathlib import Path
import unittest

class Contract(unittest.TestCase):
    def test_guards(self):
        text=Path(__file__).with_name('Host1319.h.in').read_text()
        self.assertNotRegex(text,r'[0-9a-f]{32,}|/(Users|private|tmp)/')
        for expr in ('thread==d.simulation','d.measuredBuild!=@@RETIRED_1223@@',
                     'd.measuredBuild!=@@RETIRED_1268@@','owner.measuredSuccessor(d)',
                     'live.get()==original.get()', '!live.owner_before(original)',
                     '!original.owner_before(live)', 'd.lease.tester=="W2"',
                     '!d.founders[0].lifetime.expired()', '!d.founders[1].lifetime.expired()'):
            self.assertIn(expr,text)
        self.assertEqual(text.count('Clock::now()<d.expires'),2)
        self.assertEqual(text.count('new Pair1315('),1)
        self.assertEqual(text.count('native.attach('),1)
        self.assertIn('~Binding1319() noexcept { close(); }', text)

if __name__=='__main__':
    unittest.main()
