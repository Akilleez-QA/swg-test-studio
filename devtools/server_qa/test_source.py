"""Portable source checks. No role, filesystem exchange or session required."""
import json
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parent
SOURCE = (ROOT / "auto766.java.inc.in").read_text(encoding="utf-8")


class SourceTests(unittest.TestCase):
    def test_template(self):
        names = re.findall(r"@@([A-Z0-9_]+)@@", SOURCE)
        self.assertEqual(len(names), 15)
        self.assertEqual(len(set(names)), len(names))
        self.assertNotRegex(SOURCE, r"[a-f0-9]{32,}|/(?:Users|private|home|tmp)/")
        self.assertIn("a766Native=@@NATIVE@@", SOURCE)
        self.assertIn("p[11].equals(jedi501Seal(certificate))", SOURCE)
        self.assertIn("lo<=now && now<hi", SOURCE)

    def test_single_market(self):
        self.assertEqual(SOURCE.count("int m1268Legs=8"), 1)
        self.assertIn("m1268Sweep(s,at,next,true)", SOURCE)
        self.assertIn('if("market769".equals(p[2]))jedi501Require("W7".equals(p[1])', SOURCE)
        data = SOURCE.encode()
        start = data.index(b'    private static final int m1268Legs=8;')
        self.assertIn(b'm1268Sweep', data[start:])

    def test_approach(self):
        import math
        start = SOURCE.index("    // A1269 integer apron")
        inc = SOURCE[start:SOURCE.index("    private static void a766Palace(", start)]
        self.assertEqual(inc.count("a766Place("), 1)
        self.assertEqual(inc.count("m1028Ground()"), 1)
        for op in ("warpPlayer(", "setLocation(", "queueCommand(", "sendSignal(", "grantQuest(", "preload"):
            self.assertNotIn(op, inc)
        for guard in ("if(command==null)", "c838Used(r,label,command)", ">=15000L",
                      "n<=m1268Legs+2", "-6131f-1.375f*i,1860f+.25f*i"):
            self.assertIn(guard, inc)
        self.assertEqual(inc.count("{"), inc.count("}"))
        self.assertEqual(SOURCE.count("m1028Resident(q,"), 23)
        points = [(-6131-1.375*i,1860+.25*i) for i in range(9)]
        self.assertEqual(points[-1], (-6142, 1862))
        self.assertTrue(all(math.dist(a,b)<1.5 for a,b in zip(points,points[1:])))
        reasons = set(re.findall(r'"(market-[a-z-]+)"', inc)) - {"market-walk"}
        self.assertEqual(sorted(reasons), json.loads((ROOT / "market_labels.json").read_text()))

    def test_terminal(self):
        self.assertIn("getObjId(6076118L)", SOURCE)
        self.assertIn("t1192Ground(s,p,why,reason)", SOURCE)
        self.assertIn("t1192Ground(s,actor,why,reason)", SOURCE)
        self.assertIn('?"W3":("chronicles219".equals(p[2])?"W8":"W7")', SOURCE)

    def test_vendor(self):
        for guard in ("v1191Standing(target,t,frame)", "v1191Standing(s,q,frame)",
                      "v1191Bracket(t,", "v1191Bracket(q,", "isIdNull(getMaster(v))",
                      "isInvulnerable(v)", "!pvpCanAttack(s,v)", "if(!supported)return false;"):
            self.assertIn(guard, SOURCE)

    def test_public_causes(self):
        for name, prefix in (("terminal", "terminal-"), ("vendor", "chronicles-site-")):
            labels = json.loads((ROOT / (name + "_labels.json")).read_text())
            self.assertTrue(labels)
            self.assertEqual(sorted(set(labels)), labels)
            self.assertTrue(all(label.startswith(prefix) for label in labels))


if __name__ == "__main__":
    unittest.main()
