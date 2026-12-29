from pathlib import Path
import unittest


def read(name):
    return Path(__file__).with_name(name + ".in").read_text(encoding="utf-8")


class Inputs(unittest.TestCase):
    def test_guild(self):
        self.assertIn('g1220Tester="W2"', read("founders.inc"))
        self.assertIn("g1220Full=true", read("founders.inc"))
        header = read("Observer1223.h")
        for guard in ('k.tester!="W2"', 'k.recipe!="guild292"', '@@REQUEST@@', '@@BUILD@@'):
            self.assertIn(guard, header)

    def test_single_run(self):
        self.assertIn('"W7".equals(p[1])', read("dispatch.inc"))
        self.assertIn('!r.containsKey("gcw.held")', read("dispatch.inc"))
        self.assertIn('verifyCredit(', read("post.inc"))
        self.assertIn('u1221Tree(', read("tree.inc"))

    def test_clean(self):
        for path in Path(__file__).parent.glob("*.in"):
            self.assertNotRegex(path.read_text(), r"[a-f0-9]{24,}|/(Users|private|tmp|home)/")


if __name__ == "__main__":
    unittest.main()
