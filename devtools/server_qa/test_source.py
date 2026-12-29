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
        self.assertEqual(SOURCE.count("    // A1323."), 1)
        self.assertNotIn("m1268Legs", SOURCE)
        self.assertIn('if("market769".equals(p[2]))jedi501Require("W7".equals(p[1])', SOURCE)

    def test_direct(self):
        start = SOURCE.index("    // A1323.")
        inc = SOURCE[start:SOURCE.index("    private static void a766Palace(", start)]
        self.assertEqual(inc.count("a766Place("), 1)
        for op in ("warpPlayer(", "setLocation(", "queueCommand(", "sendSignal(", "grantQuest(", "preload", "read.2"):
            self.assertNotIn(op, inc)
        for guard in ('c838Used(r,label,cmd)', '>=15000L', 'c838Record(r,"setup.json")',
                      'c838Arm(r,"read.1")==null', 'end?"done":"survey"', 'm1268Ground(s,-6142f,1862f)'):
            self.assertIn(guard, inc)
        reasons = set(re.findall(r'"(market-[a-z-]+)"', inc)) - {"market-rest"}
        gates = {"market-site-", "market-arrival-"}
        self.assertTrue(gates <= reasons)
        suffixes = set(re.findall(r'gate\+"([a-z]+)"', inc))
        self.assertEqual(suffixes, {"empty","unmarked","rows","nested","drift"})
        reasons = (reasons - gates) | {gate + suffix for gate in gates for suffix in suffixes}
        reasons.update(gate + "cold" for gate in gates)  # Historic receipts
        self.assertEqual(sorted(reasons), json.loads((ROOT / "market_labels.json").read_text()))

    def test_terminal(self):
        self.assertIn("getObjId(6076126L)", SOURCE)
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
